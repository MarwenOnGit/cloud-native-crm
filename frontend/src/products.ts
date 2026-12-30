/** Fictional products of the demonstration shop, by category. Prices in US dollars, as shown in site.html. */
export const PRODUCTS: Record<string, [name: string, price: number][]> = {
  Electronics: [
    ['Smart watches', 19],
    ['Cameras', 89],
    ['Headphones', 10],
    ['Electric kettle', 90],
    ['Gaming set', 35],
    ['Laptops & PC', 340],
    ['Tablets', 19],
    ['Smartphones', 240],
  ],
  'Home and outdoor': [
    ['Soft chairs', 19],
    ['Table lamps', 19],
    ['Air beds', 19],
    ['Clay pots', 19],
    ['Kitchen mixer', 19],
    ['Coffee maker', 19],
    ['Magazine racks', 19],
    ['Plants', 19],
  ],
  'Clothes and wear': [
    ['T-shirts', 10.3],
    ['Winter coat', 12.5],
    ['Blue suit', 12.5],
    ['Leather wallet', 34],
    ['Jeans bag', 99],
    ['Jeans shorts', 9.99],
  ],
}
