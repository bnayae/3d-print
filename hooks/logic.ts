// Pure helpers for the print pane: no `$`, so they are easy to test.

import type { PaneFile, PrinterStatus, Slot, Stage, Todo } from '../types'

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

export function slotLabel(s: Slot): string {
  const base = `חריץ ${s.slot} · ${s.material || '?'} · ${s.colour}`
  return s.has_filament ? base : `${base} · ריק`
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

export function fixMessage(error: string): string {
  return `תקן את השגיאה ${error} (מחלונית ההדפסה).\nprint-pane: ${JSON.stringify({ action: 'fix', error })}`
}

/** Why Print can't be sent now, or undefined when it can. */
export function printBlocker(plateClear: boolean, mapping: readonly number[], slots: readonly Slot[]): string | undefined {
  if (!plateClear) return 'סמן קודם שהמשטח ריק ונקי'
  for (const n of mapping) {
    const s = slots.find(x => x.slot === n)
    if (s && !s.has_filament) return `חריץ ${n} ריק`
  }
  return undefined
}
