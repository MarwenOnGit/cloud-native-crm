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
    products: { 'Sac à dos': 2 },
    order: { 'Sac à dos': 1 },
    total: 110,
  })
  expect(read(write(full))).toEqual(full)
  expect(read(write(visit({})))).toEqual(visit({}))
  expect(read('called back, no answer')).toEqual(visit({ campaign: 'direct' }))
})

test('suggestions compare interest and sales with the rest of the shop', () => {
  const { products, campaigns } = analyse([
    visit({ products: { 'Casque audio': 30, Fauteuil: 40 }, order: { 'Casque audio': 9 }, total: 1701 }),
    visit({ campaign: 'newsletter', products: { 'Plante verte': 2 }, order: { 'Plante verte': 1 }, total: 38 }),
    visit({ campaign: 'newsletter' }),
  ])
  const said = Object.fromEntries(products.map((p) => [p.name, p.suggestion]))
  expect(said['Casque audio']).toBe('Advertise it')
  expect(said['Fauteuil']).toBe('Review its price or description')
  expect(said['Plante verte']).toBe('Make it more visible')
  expect(said['Sac à dos']).toBe('Do not promote')
  expect(campaigns).toEqual([
    { name: 'facebook', visits: 1, orders: 1, revenue: 1701 },
    { name: 'newsletter', visits: 2, orders: 1, revenue: 38 },
  ])
})

test('no suggestion from a handful of clicks', () => {
  const { products } = analyse([visit({ products: { Fauteuil: 3 } })])
  expect(new Set(products.map((p) => p.suggestion))).toEqual(new Set(['Not enough clicks yet']))
})
