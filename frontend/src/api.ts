import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

export interface Entity {
  id: string
  created_at: string
  updated_at: string
}
export interface Customer extends Entity {
  name: string
  email: string | null
  phone: string | null
  industry: string | null
  address: string | null
  city: string | null
  country: string | null
  notes: string | null
  status: string
  archived_at: string | null
}
export interface Contact extends Entity {
  customer_id: string
  first_name: string
  last_name: string
  email: string | null
  phone: string | null
  job_title: string | null
}
export interface Deal extends Entity {
  customer_id: string
  title: string
  value: string
  stage: string
  expected_close_date: string | null
}
export interface Activity extends Entity {
  customer_id: string
  type: string
  subject: string
  notes: string | null
  status: string
  due_at: string
}
export interface Page<T> {
  items: T[]
  total: number
}
export interface Dashboard {
  customers: { total: number; by_status: Record<string, number> } | null
  deals: {
    active: number
    pipeline_value: string
    won_value: string
    win_rate: number | null
    by_stage: { stage: string; count: number; value: string }[]
  } | null
  activities: { planned: number; overdue: number; done: number } | null
  recent_activities: Activity[] | null
  unavailable: string[]
}
export type Resource = 'customers' | 'contacts' | 'deals' | 'activities'
export type Values = Record<string, string | null>
type Params = Record<string, string | number | boolean | string[] | undefined>

function errorMessage(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail))
    return detail.map((e) => `${e.loc?.at(-1) ?? 'input'}: ${e.msg}`).join('. ')
  return `The server answered with an error (${status})`
}

export async function request<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api/${path}`, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new Error('Cannot reach the server')
  }
  if (response.status === 204) return undefined as T
  const data = await response.json().catch(() => null)
  if (!response.ok) throw new Error(errorMessage(response.status, data))
  return data as T
}

export function useList<T>(resource: Resource, params: Params = {}, enabled = true) {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params))
    for (const item of Array.isArray(value) ? value : [value])
      if (item !== undefined && item !== '') search.append(key, String(item))
  const query = search.toString()
  return useQuery({
    queryKey: [resource, query],
    queryFn: () => request<Page<T>>(query ? `${resource}?${query}` : resource),
    enabled,
    placeholderData: (previous) => previous,
  })
}

/** Names for a page of records, in one request. Archived customers are included. */
export function useCustomerNames(records: { customer_id: string }[] = []) {
  const ids = [...new Set(records.map((r) => r.customer_id))].sort()
  const { data } = useList<Customer>(
    'customers',
    { id: ids, include_archived: true, limit: 200 },
    ids.length > 0,
  )
  return new Map(data?.items.map((c) => [c.id, c.name]))
}

export function useSave(resource: Resource) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ id, values }: { id?: string; values: Values }) =>
      id
        ? request<Entity>(`${resource}/${id}`, 'PATCH', values)
        : request<Entity>(resource, 'POST', values),
    // Totals, names and the dashboard all depend on each other
    onSuccess: () => client.invalidateQueries(),
  })
}

export function useRemove(resource: Resource) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => request<void>(`${resource}/${id}`, 'DELETE'),
    onSuccess: () => client.invalidateQueries(),
  })
}
