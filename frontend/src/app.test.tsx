import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, expect, test, vi } from 'vitest'
import { App } from './App'

const acme = { id: 'c1', name: 'Acme', status: 'active', email: null, archived_at: null }
const deal = { id: 'd1', customer_id: 'c1', title: 'Cameras ×2', value: '1500.00', stage: 'lead' }
const dashboard = {
  customers: { total: 7, by_status: { lead: 3, active: 4, inactive: 0 } },
  deals: null,
  activities: { planned: 2, overdue: 1, done: 0 },
  recent_activities: [],
  unavailable: ['deals'],
}

type Answer = [status: number, body: unknown]

function open(path: string, answer: (url: URL, init?: RequestInit) => Answer) {
  const fetch = vi.fn(async (input: string, init?: RequestInit) => {
    const [status, body] = answer(new URL(input, 'http://test'), init)
    return new Response(status === 204 ? null : JSON.stringify(body), { status })
  })
  vi.stubGlobal('fetch', fetch)
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  const sent = (method: string) => fetch.mock.calls.filter(([, init]) => init?.method === method)
  return { sent }
}

afterEach(() => vi.unstubAllGlobals())

test('dashboard shows the available sections and names the failed one', async () => {
  open('/', () => [200, dashboard])
  expect(await screen.findByText('4 buyers')).toBeInTheDocument()
  expect(screen.getByRole('alert')).toHaveTextContent('Unavailable: deals')
  expect(screen.getByText('Open orders').parentElement).toHaveTextContent('Unavailable')
})

test('creates a customer and sends empty fields as null', async () => {
  const user = userEvent.setup()
  const { sent } = open('/customers', (_, init) =>
    init?.method === 'POST' ? [201, acme] : [200, { items: [], total: 0 }],
  )
  await user.click(await screen.findByRole('button', { name: 'New customer' }))
  await user.type(screen.getByLabelText('Name'), 'Acme')
  await user.click(screen.getByRole('button', { name: 'Save customer' }))
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  const body = JSON.parse(String(sent('POST')[0]![1]!.body))
  expect(body).toMatchObject({ name: 'Acme', status: 'lead', email: null })
})

test('editing sends only the changed field and keeps the form open on error', async () => {
  const user = userEvent.setup()
  const { sent } = open('/customers', (_, init) =>
    init?.method === 'PATCH'
      ? [422, { detail: [{ loc: ['body', 'city'], msg: 'too long' }] }]
      : [200, { items: [acme], total: 1 }],
  )
  await user.click(await screen.findByRole('button', { name: 'Edit Acme' }))
  await user.type(screen.getByLabelText('City'), 'Tunis')
  await user.click(screen.getByRole('button', { name: 'Save customer' }))
  expect(await within(screen.getByRole('dialog')).findByRole('alert')).toHaveTextContent(
    'city: too long',
  )
  expect(JSON.parse(String(sent('PATCH')[0]![1]!.body))).toEqual({ city: 'Tunis' })
})

test('moves an order to another status from the board', async () => {
  const user = userEvent.setup()
  const { sent } = open('/deals', (url, init) => {
    if (init?.method === 'PATCH') return [200, deal]
    if (url.pathname.endsWith('customers')) return [200, { items: [acme], total: 1 }]
    const found = url.searchParams.get('stage') === 'lead'
    return [200, { items: found ? [deal] : [], total: found ? 1 : 0 }]
  })
  expect(await screen.findByRole('link', { name: 'Acme' })).toBeInTheDocument()
  await user.selectOptions(screen.getByLabelText('Status of Cameras ×2'), 'won')
  expect(sent('PATCH')[0]![0]).toBe('/api/deals/d1')
  expect(JSON.parse(String(sent('PATCH')[0]![1]!.body))).toEqual({ stage: 'won' })
})

test('a failed list offers a retry', async () => {
  const user = userEvent.setup()
  let down = true
  open('/customers', () =>
    down
      ? [503, { detail: 'The customers service is unavailable' }]
      : [200, { items: [acme], total: 1 }],
  )
  expect(await screen.findByRole('alert')).toHaveTextContent('customers service is unavailable')
  down = false
  await user.click(screen.getByRole('button', { name: 'Try again' }))
  expect(await screen.findByRole('link', { name: 'Acme' })).toBeInTheDocument()
})

test('the activities page shows the heatmap of the shop', async () => {
  open('/activities', () => [200, { items: [], total: 0 }])
  expect(screen.getByTitle('Heatmap of the shop')).toHaveAttribute('src', '/site.html?heatmap')
  expect(await screen.findByText('No activities yet.')).toBeInTheDocument()
})
