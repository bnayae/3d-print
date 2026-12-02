// Pure helpers for the print pane: no `$`, so they are easy to test.

import type { Build, PaneFile, PrinterStatus, Slot, Stage, Todo } from '../types'

export const STAGES: readonly Stage[] = ['idea', 'model', 'size', 'slice', 'ready', 'printing', 'feedback']

export const STAGE_LABELS: Record<Stage, string> = {
  idea: 'רעיון',
  model: 'מודל',
  size: 'גודל',
  slice: 'חיתוך',
  ready: 'מוכן להדפסה',
  printing: 'הדפסה',
  feedback: 'משוב',
}

export const STATE_LABELS: Record<string, string> = {
  ready: 'מוכנה',
  printing: 'מדפיסה',
  paused: 'מושהית',
  completed: 'ההדפסה הסתיימה',
  cancelled: 'ההדפסה בוטלה',
  error: 'שגיאה',
  busy: 'עסוקה',
  unknown: 'לא ידוע',
}

/** The eight around-views, in turning order. */
export const VIEW_KEYS = ['000', '045', '090', '135', '180', '225', '270', '315'] as const

const RUNNING = new Set(['printing', 'paused'])

export function isRunning(status: PrinterStatus | null): boolean {
  return !!status?.reachable && RUNNING.has(status.state)
}

/** A running print wins over what the state file says. */
export function stageOf(pane: PaneFile | null, status: PrinterStatus | null): Stage {
  if (isRunning(status)) return 'printing'
  return pane?.stage ?? 'idea'
}

/** The next around-view; from the top view, the turn starts at the front. */
export function nextView(key: string, dir: 1 | -1): string {
  const i = (VIEW_KEYS as readonly string[]).indexOf(key)
  if (i < 0) return dir > 0 ? VIEW_KEYS[1] : VIEW_KEYS[7]
  return VIEW_KEYS[(i + dir + VIEW_KEYS.length) % VIEW_KEYS.length] as string
}

export function formatMinutes(seconds: number): string {
  const m = Math.max(1, Math.round(seconds / 60))
  if (m < 60) return `${m} דק׳`
  const h = Math.floor(m / 60)
  const rest = m % 60
  const hours = h === 1 ? 'שעה' : h === 2 ? 'שעתיים' : `${h} שעות`
  return rest ? `${hours} ו-${rest} דק׳` : hours
}

export function endsAt(nowMs: number, remainingS: number): string {
  const d = new Date(nowMs + remainingS * 1000)
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

export function percent(status: PrinterStatus): number {
  return Math.round((status.progress ?? 0) * 100)
}

/** The line above the prompt while a print runs; undefined otherwise. */
export function bandText(pane: PaneFile | null, status: PrinterStatus | null): string | undefined {
  if (!status || !isRunning(status)) return undefined
  const parts = [`🖨️ ${pane?.title ?? 'הדפסה'}`, `${percent(status)}%`]
  if (status.layer !== undefined && status.layers !== undefined) parts.push(`שכבה ${status.layer}/${status.layers}`)
  if (status.remaining_s !== undefined) parts.push(`עוד ~${formatMinutes(status.remaining_s)}`)
  if (status.state === 'paused') parts.push('מושהית')
  return parts.join(' · ')
}

/** A toast only when the state changes; none on the first reading. */
export function toastFor(prev: PrinterStatus | null, next: PrinterStatus): string | undefined {
  if (!prev || !next.reachable) return undefined
  if (next.error && next.error !== prev.error) return `שגיאה במדפסת: ${next.error}`
  if (next.state === prev.state) return undefined
  if (next.state === 'printing' && prev.state !== 'paused') return 'ההדפסה התחילה'
  if (next.state === 'printing') return 'ההדפסה ממשיכה'
  if (next.state === 'paused') return 'ההדפסה הושהתה'
  if (next.state === 'completed') return 'ההדפסה הסתיימה! אפשר להוריד אותה מהמשטח'
  if (next.state === 'cancelled') return 'ההדפסה בוטלה'
  return undefined
}

/** What the user needs to do now; an error on the printer comes first. */
export function todoOf(pane: PaneFile | null, status: PrinterStatus | null): Todo {
  if (status?.reachable && status.error)
    return { who: 'user', text: `יש שגיאה במדפסת (${status.error}). לחץ "תקן את זה" ו-Claude ידריך אותך.`, reply: null }
  if (status?.reachable && status.state === 'printing' && !pane?.todo?.text)
    return { who: 'none', text: 'מדפיסה. אין מה לעשות כרגע.', reply: null }
  return pane?.todo ?? { who: 'none', text: '', reply: null }
}

/** Named colours a filament spool usually comes in, for words in place of a hex code. */
const COLOUR_NAMES: readonly (readonly [string, readonly [number, number, number]])[] = [
  ['לבן', [255, 255, 255]], ['שחור', [0, 0, 0]], ['אפור', [128, 128, 128]], ['כסוף', [192, 192, 192]],
  ['אדום', [200, 30, 40]], ['כתום', [240, 130, 20]], ['צהוב', [245, 215, 30]], ['ירוק', [20, 140, 70]],
  ['ירוק בהיר', [130, 210, 90]], ['תכלת', [80, 190, 230]], ['כחול', [30, 80, 200]], ['סגול', [130, 60, 170]],
  ['ורוד', [240, 120, 170]], ['חום', [120, 70, 35]], ['בז׳', [225, 200, 160]], ['זהב', [200, 160, 50]],
]

function rgb(hex: string): [number, number, number] | undefined {
  const m = /^#?([0-9a-fA-F]{6})$/.exec(hex)
  if (!m) return undefined
  const n = parseInt(m[1]!, 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

/** "ירוק" for #067749: the nearest named colour, or the code itself when it is no colour. */
export function colourName(hex: string): string {
  const c = rgb(hex)
  if (!c) return hex
  let best = COLOUR_NAMES[0]!, bestD = Infinity
  for (const entry of COLOUR_NAMES) {
    const [r, g, b] = entry[1]
    const d = 2 * (c[0] - r) ** 2 + 4 * (c[1] - g) ** 2 + 3 * (c[2] - b) ** 2
    if (d < bestD) { bestD = d; best = entry }
  }
  return best[0]
}

/** A slot in words, for a picker: "חריץ 2 · PLA · ירוק". */
export function slotLabel(s: Slot): string {
  const base = `חריץ ${s.slot} · ${s.material || '?'}`
  return s.has_filament ? `${base} · ${colourName(s.colour)}` : `${base} · ריק`
}

export function printMessage(project: string, colours: readonly string[], mapping: readonly number[]): string {
  const pairs = colours.map((c, i) => `צבע ${i + 1} (${c}) ← חריץ ${mapping[i]}`).join(', ')
  const data = {
    action: 'print',
    project,
    mapping: colours.map((_, i) => ({ tool: i, slot: mapping[i] })),
    plate_clear: true,
  }
  return `הדפס (מחלונית ההדפסה): ${pairs}. המשטח ריק ונקי.\nprint-pane: ${JSON.stringify(data)}`
}

export function useSlicerMessage(project: string): string {
  return `השתמש בשינויים מ-OrcaSlicer (מחלונית ההדפסה).\nprint-pane: ${JSON.stringify({ action: 'use-slicer-changes', project })}`
}

export function fixMessage(error: string): string {
  return `תקן את השגיאה ${error} (מחלונית ההדפסה).\nprint-pane: ${JSON.stringify({ action: 'fix', error })}`
}

/** Why Print can't be sent now, or undefined when it can. */
export function printBlocker(plateClear: boolean, mapping: readonly number[], slots: readonly Slot[],
                             slicerChanged = false): string | undefined {
  if (slicerChanged) return 'השינויים מ-OrcaSlicer עוד לא בקובץ: לחץ קודם "השתמש בשינויים מ-OrcaSlicer"'
  if (!plateClear) return 'סמן קודם שהמשטח ריק ונקי'
  for (const n of mapping) {
    const s = slots.find(x => x.slot === n)
    if (s && !s.has_filament) return `חריץ ${n} ריק`
  }
  return undefined
}

/** The view buttons under the model picture, in the order drawn. */
export const VIEW_CHIPS: readonly (readonly [string, string])[] = [
  ['000', 'חזית'], ['045', 'זווית'], ['top', 'למעלה'], ['bottom', 'למטה'],
]

/** "138 × 66 × 24 מ״מ" from the model's size. */
export function sizeLabel(size: readonly number[] | undefined): string {
  return size && size.length === 3 ? `${size.map(n => Math.round(n)).join(' × ')} מ״מ` : ''
}

/** Grams this print needs from each slot: tool i goes to chosen[i] (else the build's slot). */
export function slotUse(build: Build | null, chosen: readonly number[]): Map<number, number> {
  const use = new Map<number, number>()
  build?.colours?.forEach((_, i) => {
    const slot = chosen[i] ?? build.mapping?.[i]?.slot
    if (slot) use.set(slot, (use.get(slot) ?? 0) + (build.used_g?.[i] ?? 0))
  })
  return use
}

const esc = (s: string) => s.replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`)
const colourOf = (s: Slot) => (/^#[0-9a-fA-F]{6}$/.test(s.colour) ? s.colour : '#888888')

/** One line per slot, for the picture's alt text and for screen readers. */
export function slotsAlt(slots: readonly Slot[], use: Map<number, number>, active?: number | null): string {
  const parts = slots.map(s => {
    const what = !s.has_filament ? 'ריק'
      : use.size ? (use.has(s.slot) ? `${Math.round((use.get(s.slot) ?? 0) * 10) / 10} ג׳` : 'לא בשימוש') : 'טעון'
    return `חריץ ${s.slot}: ${s.material || '?'} ${s.colour}, ${what}${s.slot === active ? ', פעיל' : ''}`
  })
  return `חריצי הפילמנט: ${parts.join('; ')}`
}

/** Four spools in a row, slot 1 on the right; the ones this print uses are lit, the rest quiet. */
export function spoolsSvg(slots: readonly Slot[], use: Map<number, number>, active?: number | null): string {
  const W = 300, col = W / 4
  const cells = slots.map((s, i) => {
    const cx = W - col * (i + 0.5)
    const used = !use.size || use.has(s.slot)
    const op = s.has_filament && used ? 1 : 0.35
    const fill = s.has_filament ? colourOf(s) : 'none'
    const ring = s.slot === active ? `<circle cx="${cx}" cy="30" r="25" fill="none" stroke="#1E88E5" stroke-width="3"/>` : ''
    const note = !s.has_filament ? 'ריק' : use.size ? (use.has(s.slot) ? `${Math.round((use.get(s.slot) ?? 0) * 10) / 10} ג׳` : 'לא בשימוש') : esc(s.material || '')
    return `<g opacity="${op}">${ring}<circle cx="${cx}" cy="30" r="21" fill="${fill}" stroke="#8a8a8a" stroke-width="1.5"`
      + `${s.has_filament ? '' : ' stroke-dasharray="4 3"'}/><circle cx="${cx}" cy="30" r="7" fill="#f4f4f4" stroke="#8a8a8a" stroke-width="1.5"/>`
      + `<text x="${cx}" y="68" font-size="13" font-weight="600" text-anchor="middle" fill="#7a7a7a">חריץ ${s.slot}</text>`
      + `<text x="${cx}" y="85" font-size="12" text-anchor="middle" fill="#7a7a7a">${note}</text></g>`
  })
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} 92" width="${W}" height="92" font-family="Heebo,Arial,sans-serif">${cells.join('')}</svg>`
}

/** The folded header's summary, slot 1 on the right: a dot per slot, the used ones ringed and followed by
 *  the grams this print needs from them. Returns the drawing and its size. */
export function dotsSvg(slots: readonly Slot[], use: Map<number, number>): { source: string; width: number; height: number } {
  const H = 22, dotCell = 22, gramsCell = 48
  const cells = slots.map(s => ({ s, used: use.has(s.slot), width: use.has(s.slot) ? dotCell + gramsCell : dotCell }))
  const W = Math.max(cells.reduce((sum, c) => sum + c.width, 0), dotCell)
  let right = W // cells run from the right edge
  const body = cells.map(({ s, used, width }) => {
    const cx = right - dotCell / 2
    const ring = used ? `<circle cx="${cx}" cy="${H / 2}" r="10" fill="none" stroke="#1E88E5" stroke-width="2"/>` : ''
    const dot = `<circle cx="${cx}" cy="${H / 2}" r="7" fill="${s.has_filament ? colourOf(s) : 'none'}" stroke="#8a8a8a" stroke-width="1"`
      + `${s.has_filament ? '' : ' stroke-dasharray="3 2"'}/>`
    const grams = used
      ? `<text x="${right - width + 2}" y="${H / 2 + 4}" font-size="12" fill="#7a7a7a">${Math.round((use.get(s.slot) ?? 0) * 10) / 10} ג׳</text>`
      : ''
    right -= width
    return ring + dot + grams
  }).join('')
  const source = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" font-family="Heebo,Arial,sans-serif">${body}</svg>`
  return { source, width: W, height: H }
}

/** Which view button shows the current view, and its label: any turn around the model other than the
 *  front marks "זווית", with the degrees when it is not the 45° default. */
export function chipFor(viewKey: string): { key: string; label: string } {
  if (viewKey === 'top' || viewKey === 'bottom' || viewKey === '000') {
    const chip = VIEW_CHIPS.find(([k]) => k === viewKey)!
    return { key: chip[0], label: chip[1] }
  }
  return { key: '045', label: viewKey === '045' ? 'זווית' : `זווית · ${Number(viewKey)}°` }
}

/** The colour picked for one of the print's colours, as a swatch: the filament in the chosen slot, or a
 *  dashed ring when that slot is empty or unknown. */
export function swatchSvg(colour: string | undefined): { source: string; size: number } {
  const size = 22, r = 9
  const ok = !!colour && !!rgb(colour)
  const fill = ok ? colour! : 'none'
  const dash = ok ? '' : ' stroke-dasharray="3 2"'
  return {
    source: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size} ${size}" width="${size}" height="${size}">`
      + `<circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="${fill}" stroke="#8a8a8a" stroke-width="1.5"${dash}/></svg>`,
    size,
  }
}

/** Body rows asked for while the pane sits above the prompt: two thirds of the surface, so the picture and
 *  the next card show without scrolling; before the first draw, a fixed guess. A height the person dragged wins. */
export function paneRows(rows: number | undefined): number {
  return rows ? Math.max(20, Math.floor((rows * 2) / 3)) : 40
}
