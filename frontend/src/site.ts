// Demonstration shop, without a backend of its own. What visitors look at goes to the CRM: with their
// order, or without a name when they leave.
import { request, type Customer, type Entity, type Page } from './api'
import { elements, showHeatmap } from './heatmap'
import { PRODUCTS } from './products'
import { write, type Click } from './visits'

const MAX_CLICKS = 100 // the notes of an activity are limited to 5,000 characters

const prices = new Map(Object.values(PRODUCTS).flatMap((list) => list))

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
const total = () =>
  Number(Object.entries(visit.cart).reduce((sum, [name, n]) => sum + n * (prices.get(name) ?? 0), 0).toFixed(2))

const cartText = () => Object.entries(visit.cart).map(([name, n]) => `${name} ×${n}`).join(', ')

/** The category with the most articles in the cart. */
function interest() {
  const articles = (list: [name: string, price: number][]) =>
    list.reduce((sum, [name]) => sum + (visit.cart[name] ?? 0), 0)
  return Object.entries(PRODUCTS).sort(([, a], [, b]) => articles(b) - articles(a))[0]![0]
}

function showCart() {
  const lines = Object.entries(visit.cart)
  // Text only: the heatmap finds elements by their position, so none may come or go
  document.querySelector('#order')!.textContent = lines.length
    ? `${cartText()}: TND ${total()}`
    : 'Your cart is empty.'
  document.querySelector('#cart')!.textContent = `My cart: ${lines.reduce((sum, [, n]) => sum + n, 0)}`
}

for (const card of document.querySelectorAll<HTMLElement>('[data-product]')) {
  if (card.closest('#deals')) continue // no price there: the same products are sold further down
  const name = card.dataset.product!
  const button = document.createElement('button')
  button.type = 'button'
  button.className = 'mt-2 block text-xs font-medium text-blue-600 hover:underline'
  button.textContent = 'Add to cart'
  button.setAttribute('aria-label', `Add to cart: ${name}`)
  button.onclick = () => {
    visit.cart[name] = (visit.cart[name] ?? 0) + 1
    save()
    showCart()
  }
  card.querySelector('p')!.parentElement!.append(button)
}
document.querySelector<HTMLButtonElement>('#empty')!.onclick = () => {
  visit.cart = {}
  save()
  showCart()
}
showCart()

// Tells Grafana that this page is open, without saying whose it is. The interval is also in its query.
const present = () => navigator.sendBeacon('/api/presence')

if (heatmap) showHeatmap()
else {
  save()
  present()
  setInterval(present, 5000)
}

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
    const name = elements(section)[index]?.closest<HTMLElement>('[data-product]')?.dataset.product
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
// Kept when a later call fails, so a retry adds no duplicate
let customer: Entity | undefined
let order: Entity | undefined

form.addEventListener('submit', async (event) => {
  event.preventDefault()
  if (!Object.keys(visit.cart).length) {
    status.textContent = 'Your cart is empty.'
    return
  }
  const { name, email } = Object.fromEntries(new FormData(form)) as Record<string, string>
  button.disabled = true
  try {
    customer ??= await request<Entity>('customers', 'POST', { name, email, status: 'active', industry: interest() })
    // The cart may have changed since a failed attempt: the order then follows it
    const lines = { title: cartText().slice(0, 200), value: String(total()) }
    order = order
      ? await request<Entity>(`deals/${order.id}`, 'PATCH', lines)
      : await request<Entity>('deals', 'POST', { ...lines, customer_id: customer.id })
    await request('activities', 'POST', activity('order', customer.id))
    customer = order = undefined
    ordered = true
    visit.cart = {}
    forget()
    showCart()
    form.reset()
    status.textContent = 'Thank you, your order is recorded.'
  } catch {
    status.textContent = 'Sending failed. Try again in a moment.'
  } finally {
    button.disabled = false
  }
})
