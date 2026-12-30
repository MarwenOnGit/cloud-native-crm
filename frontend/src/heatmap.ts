// Heatmap of the demonstration shop, drawn on the website itself: /site.html?heatmap
import { loadVisits, type Click, type Visit } from './visits'

const RADIUS = 45

export function elements(section: string): Element[] {
  const found = document.querySelector(`section[id="${section}"]`)
  return found ? [found, ...found.querySelectorAll('*')] : []
}

function draw(canvas: HTMLCanvasElement, clicks: Click[]) {
  canvas.width = document.documentElement.clientWidth
  canvas.height = document.body.offsetHeight
  const context = canvas.getContext('2d')!
  for (const [section, index, x, y] of clicks) {
    const box = elements(section)[index]?.getBoundingClientRect()
    if (!box) continue // the website has changed since that visit
    const left = box.left + scrollX + (box.width * x) / 100
    const top = box.top + scrollY + (box.height * y) / 100
    const spot = context.createRadialGradient(left, top, 0, left, top, RADIUS)
    spot.addColorStop(0, 'rgba(0,0,0,.35)')
    spot.addColorStop(1, 'rgba(0,0,0,0)')
    context.fillStyle = spot
    context.fillRect(left - RADIUS, top - RADIUS, 2 * RADIUS, 2 * RADIUS)
  }
  // Overlapping spots add up in opacity: turn it into a colour, from blue (few) to red (many)
  const image = context.getImageData(0, 0, canvas.width, canvas.height)
  const pixels = image.data
  for (let i = 0; i < pixels.length; i += 4) {
    const heat = pixels[i + 3]! / 255
    if (!heat) continue
    pixels[i] = 255 * Math.min(1, Math.max(0, 3 * heat - 1))
    pixels[i + 1] = 255 * Math.min(1, 3 * heat, 3 - 3 * heat)
    pixels[i + 2] = 255 * Math.max(0, 1 - 3 * heat)
    pixels[i + 3] = 255 * Math.min(0.75, 2 * heat)
  }
  context.putImageData(image, 0, 0)
}

export function showHeatmap() {
  document.querySelector('form')!.inert = true
  const canvas = document.body.appendChild(document.createElement('canvas'))
  canvas.className = 'heatmap'
  const legend = document.body.appendChild(document.createElement('p'))
  legend.className = 'legend'
  let sent: Pick<Visit, 'seconds' | 'clicks'>[] = []
  let problem = ''

  function refresh() {
    // The visit under way in another tab of this browser, not sent yet
    const live: Partial<Visit> = JSON.parse(localStorage.getItem('visit') ?? '{}')
    const visits = [...sent, { seconds: live.seconds ?? {}, clicks: live.clicks ?? [] }]
    const clicks = visits.flatMap((visit) => visit.clicks)
    draw(canvas, clicks)
    for (const section of document.querySelectorAll('section'))
      section.dataset.seconds = `${visits.reduce((sum, v) => sum + (v.seconds[section.id] ?? 0), 0)} s`
    legend.textContent =
      problem || `${clicks.length} clicks: ${sent.length} recorded visits, and the one in progress`
  }
  async function load() {
    try {
      sent = await loadVisits()
      problem = ''
    } catch {
      problem = 'The CRM does not answer.'
    }
    refresh()
  }

  addEventListener('storage', refresh) // another tab has saved a click: no server needed
  addEventListener('resize', refresh)
  setInterval(load, 3000)
  return load()
}
