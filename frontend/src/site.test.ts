import { fireEvent, waitFor } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { elements } from './heatmap'
import { PRODUCTS } from './products'
import { read } from './visits'
import html from '../site.html?raw'

test('every product on the page is in the catalogue, at the price shown', () => {
  document.body.innerHTML = html.match(/<body[\s\S]*<\/body>/)![0]
  const prices = new Map(Object.values(PRODUCTS).flat())
  const cards = [...document.querySelectorAll<HTMLElement>('[data-product]')]
  for (const card of cards) {
    const price = prices.get(card.dataset.product!)
    expect(price, card.dataset.product).toBeDefined()
    if (!card.closest('#deals')) expect(card.textContent).toMatch(new RegExp(`TND ${price}0*(\\.00)?\\b`))
  }
  expect(new Set(cards.map((c) => c.dataset.product))).toEqual(new Set(prices.keys()))
})

test('an order sends the cart, the campaign and the reading time, and a retry adds no second customer or order', async () => {
  document.body.innerHTML = html.match(/<body[\s\S]*<\/body>/)![0]
  history.replaceState(null, '', '/site.html?utm_campaign=facebook')
  localStorage.setItem('visit', '{"campaign":"old","seconds":{"home":12}}')
  const answers = [
    Response.json({ items: [{ id: 'a0', name: 'Anonymous visitors' }], total: 1 }),
    Response.json({ id: 'c1' }, { status: 201 }),
    Response.json({ id: 'd1' }, { status: 201 }),
    Response.json({ detail: 'unavailable' }, { status: 503 }),
    Response.json({ id: 'd1' }),
    Response.json({ id: 'a1' }, { status: 201 }),
    Response.json({ id: 'a2' }, { status: 201 }),
  ]
  const fetch = vi.spyOn(globalThis, 'fetch').mockImplementation(async () => answers.shift()!)
  navigator.sendBeacon = vi.fn(() => true)
  await import('./site')
  expect(navigator.sendBeacon).toHaveBeenCalledWith('/api/presence')
  const form = document.querySelector('form')!
  form.querySelector('input')!.value = 'Medina'

  fireEvent.submit(form)
  expect(form).toHaveTextContent('cart is empty')
  expect(fetch).toHaveBeenCalledTimes(1)
  for (const name of ['Cameras', 'Cameras', 'Jeans shorts'])
    fireEvent.click(document.querySelector(`[aria-label$="${name}"]`)!)

  const link = document.querySelector('#welcome button')!
  link.getBoundingClientRect = () => new DOMRect(100, 200, 50, 20)
  fireEvent.click(link, { clientX: 110, clientY: 210 })
  fireEvent.click(link) // from the keyboard: at 0, 0

  fireEvent.submit(form)
  await waitFor(() => expect(form).toHaveTextContent('failed'))
  fireEvent.submit(form)
  await waitFor(() => expect(form).toHaveTextContent('Thank you'))

  expect(fetch.mock.calls.map(([url]) => url)).toEqual([
    '/api/customers?q=Anonymous%20visitors',
    '/api/customers',
    '/api/deals',
    '/api/activities',
    '/api/deals/d1',
    '/api/activities',
  ])
  const sent = (call: number) => JSON.parse(fetch.mock.calls[call]![1]!.body as string)
  expect(sent(1)).toMatchObject({ name: 'Medina', status: 'active', industry: 'Electronics' })
  expect(sent(2)).toEqual({ customer_id: 'c1', title: 'Cameras ×2, Jeans shorts ×1', value: '187.99' })
  const activity = sent(5)
  expect(activity).toMatchObject({ customer_id: 'c1', subject: 'Shop order from facebook' })
  expect(document.querySelector('#cart')).toHaveTextContent('My cart: 0')
  const visit = read(activity.notes)
  expect(visit).toMatchObject({ campaign: 'facebook', seconds: { home: 12 }, total: 187.99 })
  expect(visit.order).toEqual({ Cameras: 2, 'Jeans shorts': 1 })
  expect(visit.clicks).toEqual([['welcome', elements('welcome').indexOf(link), 20, 50]])

  // A visitor who looks and leaves is counted too, without a name
  const picture = document.querySelector('#home [data-product] img')!
  picture.getBoundingClientRect = () => new DOMRect(0, 0, 100, 100)
  fireEvent.click(picture, { clientX: 50, clientY: 50 })
  fireEvent(window, new Event('pagehide'))
  fireEvent(window, new Event('pagehide')) // nothing new: nothing sent
  expect(fetch).toHaveBeenCalledTimes(7)
  const left = sent(6)
  expect(left).toMatchObject({ customer_id: 'a0', subject: 'Shop visit from facebook' })
  expect(read(left.notes)).toMatchObject({ products: { 'Soft chairs': 1 }, order: {}, total: 0 })
})
