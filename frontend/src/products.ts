/** Fictional products of the demonstration shop, by category. Prices in dinars. */
export const PRODUCTS: Record<string, [name: string, picture: string, price: number][]> = {
  electronique: [
    ['Casque audio', '🎧', 189],
    ['Montre connectée', '⌚', 349],
    ['Clavier sans fil', '⌨️', 95],
    ['Appareil photo', '📷', 1290],
  ],
  maison: [
    ['Lampe de bureau', '💡', 65],
    ['Plante verte', '🪴', 38],
    ['Service à thé', '🫖', 79],
    ['Fauteuil', '🪑', 420],
  ],
  sport: [
    ['Ballon de football', '⚽', 55],
    ['Raquette de tennis', '🎾', 160],
    ['Vélo de ville', '🚲', 890],
    ['Sac à dos', '🎒', 110],
  ],
}
