// Showcase website: measures the visit in the browser, sends it to the CRM only with the contact form.
import { request, type Entity } from './api'
import { elements, showHeatmap, type Click } from './heatmap'

const MAX_CLICKS = 100 // the notes of an activity are limited to 5,000 characters

const params = new URLSearchParams(location.search)
const heatmap = params.has('heatmap') // looking at the results is not a visit
const saved = JSON.parse(localStorage.getItem('visit') ?? '{}')
const visit = {
  // The latest campaign link wins. It comes from the URL, so its length is limited.
  campaign: (params.get('utm_campaign') || saved.campaign || 'direct').slice(0, 60),
  seconds: (saved.seconds ?? {}) as Record<string, number>,
  clicks: (saved.clicks ?? []) as Click[],
}
const save = () => localStorage.setItem('visit', JSON.stringify(visit))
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

const form = document.querySelector('form')!
const button = form.querySelector('button')!
const status = form.querySelector('[role=status]')!
let customer: Entity | undefined // kept when only the second call fails, so a retry adds no duplicate

form.addEventListener('submit', async (event) => {
  event.preventDefault()
  const { name, email, message } = Object.fromEntries(new FormData(form)) as Record<string, string>
  const read = Object.entries(visit.seconds).sort((a, b) => b[1] - a[1])
  const notes = [
    `Campaign: ${visit.campaign}`,
    `Read: ${read.map(([section, seconds]) => `${section} ${seconds} s`).join(', ') || 'nothing measured'}`,
    `Clicks: ${visit.clicks.map(([section, index, x, y]) => `${section}.${index} ${x} ${y}`).join(', ')}`,
    `Message: ${message || '–'}`,
  ].join(' | ')
  button.disabled = true
  try {
    customer ??= await request<Entity>('customers', 'POST', { name, email, notes })
    await request('activities', 'POST', {
      customer_id: customer.id,
      type: 'note',
      subject: `Website lead from ${visit.campaign}`,
      notes,
      status: 'done',
    })
    customer = undefined
    visit.seconds = {}
    visit.clicks = []
    save()
    form.reset()
    status.textContent = 'Merci, votre demande est enregistrée.'
  } catch {
    status.textContent = "L'envoi a échoué. Réessayez dans un instant."
  } finally {
    button.disabled = false
  }
})
