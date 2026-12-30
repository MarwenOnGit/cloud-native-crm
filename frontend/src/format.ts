const money = new Intl.NumberFormat('en', {
  style: 'currency',
  currency: 'TND',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
  trailingZeroDisplay: 'stripIfInteger',
})
const compact = new Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 1 })
const day = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium' })
const moment = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short' })

export const formatMoney = (value: string | number) => money.format(Number(value))
export const formatCompact = (value: string | number) => compact.format(Number(value))
export const formatDay = (value: string) => day.format(new Date(`${value}T00:00:00`))
export const formatMoment = (value: string) => moment.format(new Date(value))
// The API keeps the general words of a CRM. The screens use those of the shop.
const WORDS: Record<string, string> = {
  active: 'Buyer',
  lead: 'New',
  qualified: 'Confirmed',
  proposal: 'Preparing',
  negotiation: 'Shipped',
  won: 'Delivered',
  lost: 'Cancelled',
}
export const label = (value: string) => WORDS[value] ?? value.charAt(0).toUpperCase() + value.slice(1)

/** ISO timestamp to the local time an <input type="datetime-local"> expects. */
export function toLocalInput(iso: string) {
  const date = new Date(iso)
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16)
}
