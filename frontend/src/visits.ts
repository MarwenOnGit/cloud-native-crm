// A visit to the shop, stored in the CRM as the notes of an activity.
import { request, type Activity, type Page } from './api'

/** Where a click landed: section, position of the element in it (0 is the section), % across, % down. */
export type Click = [section: string, element: number, x: number, y: number]
type Counts = Record<string, number>
export interface Visit {
  campaign: string
  seconds: Counts // by section
  clicks: Click[]
  products: Counts // clicks by product
  order: Counts // quantities; empty when the visitor did not buy
  total: number // US dollars
}

const counts = (values: Counts, sign = ' ') =>
  Object.entries(values)
    .map(([name, n]) => `${name}${sign}${n}`)
    .join(', ')

export function write(visit: Visit): string {
  return [
    `Campaign: ${visit.campaign}`,
    `Read (s): ${counts(visit.seconds)}`,
    `Products: ${counts(visit.products)}`,
    `Order: ${counts(visit.order, ' ×')}`,
    `Total: ${visit.total} USD`,
    `Clicks: ${visit.clicks.map(([section, index, x, y]) => `${section}.${index} ${x} ${y}`).join(', ')}`,
  ].join(' | ')
}

export function read(notes: string): Visit {
  const fields = new Map(notes.split(' | ').map((part) => part.split(/: ?(.*)/) as [string, string]))
  const list = (name: string) => (fields.get(name) || undefined)?.split(', ') ?? []
  const numbers = (name: string) =>
    Object.fromEntries(
      list(name).flatMap((item) => {
        const [, key, n] = item.match(/^(.+) ×?(\d+)$/) ?? []
        return key ? [[key, Number(n)]] : []
      }),
    )
  return {
    campaign: fields.get('Campaign') || 'direct',
    seconds: numbers('Read (s)'),
    products: numbers('Products'),
    order: numbers('Order'),
    total: parseFloat(fields.get('Total') ?? '') || 0,
    clicks: list('Clicks').flatMap((item) => {
      const [, section, ...n] = item.match(/^(\w+)\.(\d+) (\d+) (\d+)$/) ?? []
      return section ? [[section, ...n.map(Number)] as Click] : []
    }),
  }
}

export async function loadVisits(): Promise<Visit[]> {
  // shortcut: the 200 latest notes only, read more pages when the shop has more visits
  const { items } = await request<Page<Activity>>('activities?type=note&limit=200')
  return items.filter((a) => a.subject.startsWith('Shop ')).map((a) => read(a.notes ?? ''))
}
