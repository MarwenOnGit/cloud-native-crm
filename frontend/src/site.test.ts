import { fireEvent, waitFor } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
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
})
