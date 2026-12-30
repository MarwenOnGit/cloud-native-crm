// Demonstration shop, without a backend of its own. What visitors look at goes to the CRM: with their
// order, or without a name when they leave.
import { request, type Customer, type Entity, type Page } from './api'
import { elements, showHeatmap } from './heatmap'
import { PRODUCTS } from './products'
import { write, type Click } from './visits'

const MAX_CLICKS = 100 // the notes of an activity are limited to 5,000 characters

const prices = new Map(Object.values(PRODUCTS).flatMap((list) => list.map(([name, , price]) => [name, price])))

const params = new URLSearchParams(location.search)
const heatmap = params.has('heatmap') // looking at the results is not a visit
const saved = JSON.parse(localStorage.getItem('visit') ?? '{}')
const visit = {
  // The latest campaign link wins. It comes from the URL: only letters, digits and dashes are kept.
  campaign: (params.get('utm_campaign') || saved.campaign || 'direct').replace(/[^\w-]+/g, '-').slice(0, 60),
  seconds: (saved.seconds ?? {}) as Record<string, number>,
  clicks: (saved.clicks ?? []) as Click[],
  cart: (saved.cart ?? {}) as Record<string, number>,
}
const save = () => localStorage.setItem('visit', JSON.stringify(visit))
const total = () => Object.entries(visit.cart).reduce((sum, [name, n]) => sum + n * (prices.get(name) ?? 0), 0)

function showCart() {
  const lines = Object.entries(visit.cart)
  // Text only: the heatmap finds elements by their position, so none may come or go
  document.querySelector('#order')!.textContent = lines.length
    ? `${lines.map(([name, n]) => `${name} ×${n}`).join(', ')} : ${total()} TND`
    : 'Votre panier est vide.'
  document.querySelector('.cart')!.textContent = `Panier : ${lines.reduce((sum, [, n]) => sum + n, 0)}`
}

for (const [section, products] of Object.entries(PRODUCTS)) {
  const grid = document.createElement('div')
  grid.className = 'products'
  for (const [name, picture, price] of products) {
    const card = document.createElement('article')
    card.innerHTML = `<p class="picture" aria-hidden="true">${picture}</p><h3>${name}</h3><p>${price} TND</p>
      <button type="button" aria-label="Ajouter au panier : ${name}">Ajouter au panier</button>`
    card.querySelector('button')!.onclick = () => {
      visit.cart[name] = (visit.cart[name] ?? 0) + 1
      save()
      showCart()
    }
    grid.append(card)
  }
  document.getElementById(section)!.append(grid)
}
document.querySelector<HTMLButtonElement>('#empty')!.onclick = () => {
  visit.cart = {}
  save()
  showCart()
}
showCart()

if (heatmap) showHeatmap()
else save()

setInterval(() => {
  const section = document.elementFromPoint(innerWidth / 2, innerHeight / 2)?.closest('section')?.id
  if (heatmap || document.hidden || !section) return
  visit.seconds[section] = (visit.seconds[section] ?? 0) + 1
  save()
}, 1000)

document.addEventListener('click', (event) => {
  const target = event.target as Element
  const section = target.closest('section')?.id
  if (heatmap || !section || visit.clicks.length >= MAX_CLICKS) return
  const box = target.getBoundingClientRect()
  const x = Math.round((100 * (event.clientX - box.left)) / box.width)
  const y = Math.round((100 * (event.clientY - box.top)) / box.height)
  // Outside its own target: made by the keyboard or by a label, not by the pointer
  if (!(x >= 0 && x <= 100 && y >= 0 && y <= 100)) return
  visit.clicks.push([section, elements(section).indexOf(target), x, y])
  save()
})

function activity(kind: 'visit' | 'order', customer_id: string) {
  const products: Record<string, number> = {}
  for (const [section, index] of visit.clicks) {
    const name = elements(section)[index]?.closest('article')?.querySelector('h3')?.textContent
    if (name) products[name] = (products[name] ?? 0) + 1
  }
  const bought = kind === 'order'
  const notes = write({ ...visit, products, order: bought ? visit.cart : {}, total: bought ? total() : 0 })
  return { customer_id, type: 'note', subject: `Shop ${kind} from ${visit.campaign}`, notes, status: 'done' }
}
function forget() {
  visit.seconds = {}
  visit.clicks = []
  save()
}

// Visitors who do not order share one record without a name: the CRM links every activity to a customer
const ANONYMOUS = 'Anonymous visitors'
let anonymous: string | undefined
let ordered = false
async function findAnonymous() {
  const { items } = await request<Page<Customer>>(`customers?q=${encodeURIComponent(ANONYMOUS)}`)
  const found = items.find((c) => c.name === ANONYMOUS)
  anonymous = (found ?? (await request<Entity>('customers', 'POST', { name: ANONYMOUS }))).id
}
if (!heatmap) findAnonymous().catch(() => {}) // the visit then stays in the browser until the next one

addEventListener('pagehide', () => {
  const seen = visit.clicks.length || (!ordered && Object.keys(visit.seconds).length)
  if (heatmap || !anonymous || !seen) return
  // keepalive: the browser finishes this request after the page is gone
  fetch('/api/activities', {
    method: 'POST',
    keepalive: true,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(activity('visit', anonymous)),
  }).catch(() => {})
  forget()
})

const form = document.querySelector('form')!
const button = form.querySelector('button')!
const status = form.querySelector('[role=status]')!
let customer: Entity | undefined // kept when only the second call fails, so a retry adds no duplicate

form.addEventListener('submit', async (event) => {
  event.preventDefault()
  if (!Object.keys(visit.cart).length) {
    status.textContent = 'Votre panier est vide.'
    return
  }
  const { name, email } = Object.fromEntries(new FormData(form)) as Record<string, string>
  button.disabled = true
  try {
    customer ??= await request<Entity>('customers', 'POST', { name, email })
    await request('activities', 'POST', activity('order', customer.id))
    customer = undefined
    ordered = true
    visit.cart = {}
    forget()
    showCart()
    form.reset()
    status.textContent = 'Merci, votre commande est enregistrée.'
  } catch {
    status.textContent = "L'envoi a échoué. Réessayez dans un instant."
  } finally {
    button.disabled = false
  }
})
