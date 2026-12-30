import { fireEvent, waitFor } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { elements, parse } from './heatmap'
import html from '../site.html?raw'

test('the form sends the campaign and the reading time, and a retry adds no second customer', async () => {
  document.body.innerHTML = html.match(/<body>[\s\S]*<\/body>/)![0]
  history.replaceState(null, '', '/site.html?utm_campaign=facebook')
  localStorage.setItem('visit', '{"campaign":"old","seconds":{"formation":12}}')
  const answers = [
    Response.json({ id: 'c1' }, { status: 201 }),
    Response.json({ detail: 'unavailable' }, { status: 503 }),
    Response.json({ id: 'a1' }, { status: 201 }),
  ]
  const fetch = vi.spyOn(globalThis, 'fetch').mockImplementation(async () => answers.shift()!)
  await import('./site')
  const form = document.querySelector('form')!
  form.querySelector('input')!.value = 'Medina'

  const link = document.querySelector('#accueil a')!
  link.getBoundingClientRect = () => new DOMRect(100, 200, 50, 20)
  fireEvent.click(link, { clientX: 110, clientY: 210 })
  fireEvent.click(link) // from the keyboard: at 0, 0

  fireEvent.submit(form)
  await waitFor(() => expect(form).toHaveTextContent('a échoué'))
  fireEvent.submit(form)
  await waitFor(() => expect(form).toHaveTextContent('Merci'))

  expect(fetch.mock.calls.map(([url]) => url)).toEqual([
    '/api/customers',
    '/api/activities',
    '/api/activities',
  ])
  const activity = JSON.parse(fetch.mock.calls[2]![1]!.body as string)
  expect(activity).toMatchObject({ customer_id: 'c1', subject: 'Website lead from facebook' })
  expect(activity.notes).toContain('formation 12 s')
  // What the heatmap reads back
  const visit = parse(activity.notes)
  expect(visit.seconds).toEqual({ formation: 12 })
  expect(visit.clicks).toEqual([['accueil', elements('accueil').indexOf(link), 20, 50]])
})
