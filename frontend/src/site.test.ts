import { fireEvent, waitFor } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { elements } from './heatmap'
import { read } from './visits'
import html from '../site.html?raw'

test('an order sends the cart, the campaign and the reading time, and a retry adds no second customer', async () => {
  document.body.innerHTML = html.match(/<body>[\s\S]*<\/body>/)![0]
  history.replaceState(null, '', '/site.html?utm_campaign=facebook')
  localStorage.setItem('visit', '{"campaign":"old","seconds":{"sport":12}}')
  const answers = [
    Response.json({ items: [{ id: 'a0', name: 'Anonymous visitors' }], total: 1 }),
    Response.json({ id: 'c1' }, { status: 201 }),
    Response.json({ detail: 'unavailable' }, { status: 503 }),
    Response.json({ id: 'a1' }, { status: 201 }),
    Response.json({ id: 'a2' }, { status: 201 }),
  ]
  const fetch = vi.spyOn(globalThis, 'fetch').mockImplementation(async () => answers.shift()!)
  await import('./site')
  const form = document.querySelector('form')!
  form.querySelector('input')!.value = 'Medina'

  fireEvent.submit(form)
  expect(form).toHaveTextContent('panier est vide')
  expect(fetch).toHaveBeenCalledTimes(1)
  for (const name of ['Casque audio', 'Casque audio', 'Sac à dos'])
    fireEvent.click(document.querySelector(`[aria-label$="${name}"]`)!)

  const link = document.querySelector('#accueil a')!
  link.getBoundingClientRect = () => new DOMRect(100, 200, 50, 20)
  fireEvent.click(link, { clientX: 110, clientY: 210 })
  fireEvent.click(link) // from the keyboard: at 0, 0

  fireEvent.submit(form)
  await waitFor(() => expect(form).toHaveTextContent('a échoué'))
  fireEvent.submit(form)
  await waitFor(() => expect(form).toHaveTextContent('Merci'))

  expect(fetch.mock.calls.map(([url]) => url)).toEqual([
    '/api/customers?q=Anonymous%20visitors',
    '/api/customers',
    '/api/activities',
    '/api/activities',
  ])
  const activity = JSON.parse(fetch.mock.calls[3]![1]!.body as string)
  expect(activity).toMatchObject({ customer_id: 'c1', subject: 'Shop order from facebook' })
  expect(document.querySelector('.cart')).toHaveTextContent('Panier : 0')
  const visit = read(activity.notes)
  expect(visit).toMatchObject({ campaign: 'facebook', seconds: { sport: 12 }, total: 488 })
  expect(visit.order).toEqual({ 'Casque audio': 2, 'Sac à dos': 1 })
  expect(visit.clicks).toEqual([['accueil', elements('accueil').indexOf(link), 20, 50]])

  // A visitor who looks and leaves is counted too, without a name
  const picture = document.querySelector('#sport .picture')!
  picture.getBoundingClientRect = () => new DOMRect(0, 0, 100, 100)
  fireEvent.click(picture, { clientX: 50, clientY: 50 })
  fireEvent(window, new Event('pagehide'))
  fireEvent(window, new Event('pagehide')) // nothing new: nothing sent
  expect(fetch).toHaveBeenCalledTimes(5)
  const left = JSON.parse(fetch.mock.calls[4]![1]!.body as string)
  expect(left).toMatchObject({ customer_id: 'a0', subject: 'Shop visit from facebook' })
  expect(read(left.notes)).toMatchObject({ products: { 'Ballon de football': 1 }, order: {}, total: 0 })
})
