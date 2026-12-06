// The print pane's drawing. Hebrew, right to left. Read-only toward the printer:
// every button sends a message to Claude or opens an app.
//
// Minimal by design (spec 2026-12-05): the printer's state and progress, an error with its fix,
// and ↗ SolidCraft, which asks Claude to open the design. Starting a print happens in the chat.

import type { ElementTable } from 'claude-code'

import type { PaneFile, PrinterStatus } from '../types'
import { STATE_LABELS, endsAt, formatMinutes, isRunning, percent } from './logic'

export type ViewModel = {
  pane: PaneFile | null
  status: PrinterStatus | null
  statusAgeS: number | null
  /** The הדפסה app's https URL, when it is published. */
  appUrl: string | null
  nowMs: number
}

export type Actions = {
  openApp: () => void
  openSolidcraft: () => void
  fix: (error: string) => void
}

const RTL = 'rtl' as const

function statusBox(el: ElementTable, m: ViewModel, act: Actions) {
  const { Box, Text, Progress, Button } = el
  const s = m.status
  if (!s) return <Text key="status" dir={RTL} dimColor>בודק את המדפסת…</Text>
  if (!s.reachable) return <Text key="status" dir={RTL} color="warning">המדפסת לא זמינה (כבויה או לא ברשת).</Text>
  const running = isRunning(s)
  return (
    <Box key="status" flexDirection="column" alignItems="flex-end">
      <Text dir={RTL} bold>מדפסת: {STATE_LABELS[s.state] ?? s.state}</Text>
      {running ? <Progress label="התקדמות" value={s.progress ?? 0} valueText={`${percent(s)}%`} /> : null}
      {running && s.layer !== undefined && s.layers !== undefined ? <Text dir={RTL}>שכבה {s.layer}/{s.layers}</Text> : null}
      {running && s.remaining_s !== undefined
        ? <Text dir={RTL}>עוד {formatMinutes(s.remaining_s)} · מסתיים ב-{endsAt(m.nowMs, s.remaining_s)}</Text>
        : null}
      {s.nozzle || s.bed
        ? <Text dir={RTL} dimColor>פיה {s.nozzle?.[0] ?? '?'}° · משטח {s.bed?.[0] ?? '?'}°</Text>
        : null}
      {s.error ? <Text dir={RTL} color="error" bold>שגיאה: {s.error}</Text> : null}
      {s.error ? <Button key="fix" label="תקן את זה" variant="primary" onPress={() => act.fix(s.error as string)} /> : null}
    </Box>
  )
}

function ageLine(el: ElementTable, m: ViewModel) {
  const { Text } = el
  if (m.statusAgeS === null) return null
  return <Text key="age" dir={RTL} dimColor>עודכן לפני {m.statusAgeS} שניות</Text>
}

/** The title row: the title on the right; together on the left ↗ SolidCraft (with a project) and ↗ the הדפסה app. */
function header(el: ElementTable, m: ViewModel, act: Actions, title: string, size?: 'heading') {
  const { Box, Text, Button } = el
  return (
    <Box key="header" flexDirection="row-reverse" justifyContent="space-between" alignItems="center" gap={1}>
      <Text dir={RTL} bold size={size}>{title}</Text>
      <Box key="buttons" flexDirection="row-reverse" gap={1}>
        {m.pane ? <Button key="open-solidcraft" label="↗ SolidCraft" onPress={act.openSolidcraft} /> : null}
        {m.appUrl ? <Button key="open-app" label="↗ אפליקציה" onPress={act.openApp} /> : null}
      </Box>
    </Box>
  )
}

export function drawPane(el: ElementTable, m: ViewModel, act: Actions) {
  const { Box, Text } = el
  if (!m.pane) {
    return (
      <Box flexDirection="column" alignItems="flex-end" gap={1}>
        {header(el, m, act, 'אין פרויקט פעיל.')}
        <Text dir={RTL} dimColor>התחל או המשך פרויקט הדפסה בצ׳אט, והחלונית תתעדכן.</Text>
        {statusBox(el, m, act)}
      </Box>
    )
  }
  return (
    <Box flexDirection="column" alignItems="flex-end" gap={1}>
      {header(el, m, act, m.pane.title, 'heading')}
      {statusBox(el, m, act)}
      {ageLine(el, m)}
    </Box>
  )
}

/** Desktop's small widget: the progress. */
export function drawWidget(el: ElementTable, m: ViewModel) {
  const { Box, Progress } = el
  const s = m.status
  return (
    <Box flexDirection="column" gap={1}>
      {s && isRunning(s) ? <Progress label="התקדמות" value={s.progress ?? 0} valueText={`${percent(s)}%`} /> : null}
    </Box>
  )
}
