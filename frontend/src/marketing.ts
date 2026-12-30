// From clicks to decisions. The rules are simple on purpose: anyone can check them by hand.
import { PRODUCTS } from './products'
import type { Visit } from './visits'

export const MIN_CLICKS = 50 // below, any suggestion would be chance

const sum = (values: number[]) => values.reduce((a, b) => a + b, 0)

export function analyse(visits: Visit[]) {
  const products = Object.entries(PRODUCTS).flatMap(([category, list]) =>
    list.map(([name]) => ({
      name,
      category,
      clicks: sum(visits.map((v) => v.products[name] ?? 0)),
      sold: sum(visits.map((v) => v.order[name] ?? 0)),
    })),
  )
  const clicks = sum(products.map((p) => p.clicks))
  const sold = sum(products.map((p) => p.sold))

  function suggestion(product: { clicks: number; sold: number }) {
    if (clicks < MIN_CLICKS) return 'Not enough clicks yet'
    const popular = product.clicks >= clicks / products.length
    // Sales per click compared with the whole shop, without dividing by zero
    const sells = product.sold > 0 && product.sold * clicks >= sold * product.clicks
    if (popular) return sells ? 'Advertise it' : 'Review its price or description'
    return sells ? 'Make it more visible' : 'Do not promote'
  }

  const campaigns = [...new Set(visits.map((v) => v.campaign))].map((name) => {
    const own = visits.filter((v) => v.campaign === name)
    const orders = own.filter((v) => Object.keys(v.order).length > 0).length
    return { name, visits: own.length, orders, revenue: sum(own.map((v) => v.total)) }
  })
  return {
    clicks,
    products: products
      .map((p) => ({ ...p, suggestion: suggestion(p) }))
      .sort((a, b) => b.clicks - a.clicks),
    categories: Object.keys(PRODUCTS).map((name) => ({
      name,
      value: sum(products.filter((p) => p.category === name).map((p) => p.clicks)),
    })),
    campaigns: campaigns.sort((a, b) => b.revenue / b.visits - a.revenue / a.visits),
    visits: visits.length,
    orders: sum(campaigns.map((c) => c.orders)),
    revenue: sum(campaigns.map((c) => c.revenue)),
  }
}
