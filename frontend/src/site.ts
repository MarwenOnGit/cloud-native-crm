// Showcase website: measures the visit in the browser, sends it to the CRM only with the contact form.
import { request, type Entity } from './api'

const saved = JSON.parse(localStorage.getItem('visit') ?? '{}')
const visit = {
  // The latest campaign link wins. It comes from the URL, so its length is limited.
  campaign: (new URLSearchParams(location.search).get('utm_campaign') || saved.campaign || 'direct').slice(0, 60),
  seconds: (saved.seconds ?? {}) as Record<string, number>,
}
const save = () => localStorage.setItem('visit', JSON.stringify(visit))
save()

setInterval(() => {
  const section = document.elementFromPoint(innerWidth / 2, innerHeight / 2)?.closest('section')?.id
  if (document.hidden || !section) return
  visit.seconds[section] = (visit.seconds[section] ?? 0) + 1
  save()
}, 1000)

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
    save()
    form.reset()
    status.textContent = 'Merci, votre demande est enregistrée.'
  } catch {
    status.textContent = "L'envoi a échoué. Réessayez dans un instant."
  } finally {
    button.disabled = false
  }
})
