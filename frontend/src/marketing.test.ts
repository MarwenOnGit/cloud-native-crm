import { expect, test } from 'vitest'
import { analyse } from './marketing'
import { read, write, type Visit } from './visits'

const visit = (fields: Partial<Visit>): Visit => ({
  campaign: 'facebook', seconds: {}, clicks: [], products: {}, order: {}, total: 0, ...fields,
})

test('a visit is read back as it was written, and unknown notes are harmless', () => {
  const full = visit({
    seconds: { sport: 12 },
    clicks: [['sport', 3, 40, 50]],
    products: { 'Jeans bag': 2 },
    order: { 'Jeans bag': 1 },
    total: 110,
  })
  expect(read(write(full))).toEqual(full)
  expect(read(write(visit({})))).toEqual(visit({}))
  expect(read('called back, no answer')).toEqual(visit({ campaign: 'direct' }))
})

test('suggestions compare interest and sales with the rest of the shop', () => {
  const { products, campaigns } = analyse([
    visit({ products: { 'Cameras': 30, Tablets: 40 }, order: { 'Cameras': 9 }, total: 1701 }),
    visit({ campaign: 'newsletter', products: { 'Plants': 2 }, order: { 'Plants': 1 }, total: 38 }),
    visit({ campaign: 'newsletter' }),
  ])
  const said = Object.fromEntries(products.map((p) => [p.name, p.suggestion]))
  expect(said['Cameras']).toBe('Advertise it')
  expect(said['Tablets']).toBe('Review its price or description')
  expect(said['Plants']).toBe('Make it more visible')
  expect(said['Jeans bag']).toBe('Do not promote')
  expect(campaigns).toEqual([
    { name: 'facebook', visits: 1, orders: 1, revenue: 1701 },
    { name: 'newsletter', visits: 2, orders: 1, revenue: 38 },
  ])
})

test('no suggestion from a handful of clicks', () => {
  const { products } = analyse([visit({ products: { Tablets: 3 } })])
  expect(new Set(products.map((p) => p.suggestion))).toEqual(new Set(['Not enough clicks yet']))
})
