// Pure helpers for the print pane: no `$`, so they are easy to test.

import type { PaneFile, PrinterStatus, Stage } from '../types'

export const STAGES: readonly Stage[] = ['idea', 'model', 'size', 'slice', 'ready', 'printing', 'feedback']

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

const RUNNING = new Set(['printing', 'paused'])

export function isRunning(status: PrinterStatus | null): boolean {
  return !!status?.reachable && RUNNING.has(status.state)
}

/** A running print wins over what the state file says. */
export function stageOf(pane: PaneFile | null, status: PrinterStatus | null): Stage {
  if (isRunning(status)) return 'printing'
  return pane?.stage ?? 'idea'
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

export function solidcraftMessage(project: string): string {
  return `פתח את העיצוב ב-SolidCraft (מחלונית ההדפסה).\nprint-pane: ${JSON.stringify({ action: 'open-solidcraft', project })}`
}

export function fixMessage(error: string): string {
  return `תקן את השגיאה ${error} (מחלונית ההדפסה).\nprint-pane: ${JSON.stringify({ action: 'fix', error })}`
}
