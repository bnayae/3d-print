// The print pane's drawing. Hebrew, right to left. Read-only toward the printer:
// every button either changes the view or sends a message to Claude.

import type { ElementTable } from 'claude-code'

import type { Build, Collapsed, PaneFile, PrinterStatus, Views } from '../types'
import {
  STAGE_LABELS, STAGES, STATE_LABELS, endsAt, formatMinutes, isRunning, percent, slotLabel, stageOf, todoOf,
} from './logic'

export type ViewModel = {
  pane: PaneFile | null
  status: PrinterStatus | null
  statusAgeS: number | null
  views: Views | null
  build: Build | null
  svg: string | null
  viewKey: string
  autoTurn: boolean
  plateClear: boolean
  mapping: number[]
  sent: boolean
  collapsed: Collapsed
  nowMs: number
}

export type Actions = {
  rotate: (dir: 1 | -1) => void
  top: () => void
  toggleTurn: () => void
  togglePlate: () => void
  chooseSlot: (tool: number, slot: number) => void
  print: () => void
  fix: (error: string) => void
  reply: (text: string) => void
  toggleSection: (section: keyof Collapsed) => void
}

const RTL = 'rtl' as const

function todoCard(el: ElementTable, m: ViewModel, act: Actions) {
  const { Box, Text, Button } = el
  const todo = todoOf(m.pane, m.status)
  const icon = todo.who === 'user' ? '🙋 תורך: ' : todo.who === 'claude' ? '⏳ Claude: ' : '✓ '
  const text = todo.text || 'אין מה לעשות כרגע.'
  return (
    <Box key="todo" flexDirection="column" borderStyle="round" padding={1}
         borderColor={todo.who === 'user' ? 'warning' : 'subtle'}>
      <Text dir={RTL} bold>{icon}{text}</Text>
      {todo.reply ? <Button key="reply" label={todo.reply} onPress={() => act.reply(todo.reply as string)} /> : null}
      {m.status?.reachable && m.status.error
        ? <Button key="fix" label="תקן את זה" variant="primary" onPress={() => act.fix(m.status?.error as string)} />
        : null}
    </Box>
  )
}

function stages(el: ElementTable, m: ViewModel) {
  const { Box, Text } = el
  const current = stageOf(m.pane, m.status)
  return (
    <Box key="stages" flexDirection="row-reverse" flexWrap="wrap" gap={1}>
      {STAGES.map(s => <Text dir={RTL} inverse={s === current} dimColor={s !== current}>{STAGE_LABELS[s]}</Text>)}
    </Box>
  )
}

function model(el: ElementTable, m: ViewModel, act: Actions) {
  const { Box, Text, Button, Link } = el
  const Svg = 'Svg' in el ? el.Svg : undefined
  const title = m.views?.title ?? m.pane?.title ?? ''
  const header = <Button key="toggle-model" plain label={`${m.collapsed.model ? '◂' : '▾'} המודל`}
                         onPress={() => act.toggleSection('model')} />
  if (m.collapsed.model) return <Box key="model-box" flexDirection="column">{header}</Box>
  return (
    <Box key="model-box" flexDirection="column" gap={1}>
      {header}
      {m.svg && Svg
        ? <Svg key="model" source={m.svg} alt={`תמונה של ${title}`} width={280} />
        : <Text dir={RTL} dimColor>אין עדיין תמונה של המודל.</Text>}
      {m.svg
        ? <Box flexDirection="row-reverse" gap={1}>
            <Button key="rot-right" label="▶" onPress={() => act.rotate(1)} />
            <Button key="rot-left" label="◀" onPress={() => act.rotate(-1)} />
            <Button key="top" label="מלמעלה" onPress={act.top} />
            <Button key="turn" label={m.autoTurn ? '⏸ עצור סיבוב' : '↻ סובב'} onPress={act.toggleTurn} />
          </Box>
        : null}
      {m.pane?.viewer_url ? <Link href={m.pane.viewer_url} label="תלת-ממד מלא" /> : null}
    </Box>
  )
}

function swatches(slots: NonNullable<PrinterStatus['slots']>, active: number | null | undefined): string {
  const cells = slots.map((s, i) => {
    const x = 8 + (3 - i) * 56 // slot 1 on the right, for a right-to-left reader
    const fill = s.has_filament ? s.colour : 'none'
    const ring = s.slot === active ? '<circle cx="' + (x + 22) + '" cy="22" r="21" fill="none" stroke="#1E88E5" stroke-width="3"/>' : ''
    return `<rect x="${x}" y="6" width="44" height="32" rx="6" fill="${fill}" stroke="#888" stroke-width="2"`
      + (s.has_filament ? '' : ' stroke-dasharray="4 3"') + `/>${ring}`
      + `<text x="${x + 22}" y="54" font-size="13" text-anchor="middle" fill="#888">${s.slot}</text>`
  })
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 232 60" width="232" height="60">${cells.join('')}</svg>`
}

function slotsBox(el: ElementTable, m: ViewModel, act: Actions) {
  const { Box, Text, Button } = el
  const Svg = 'Svg' in el ? el.Svg : undefined
  const slots = m.status?.slots ?? []
  if (!slots.length) return null
  const header = <Button key="toggle-slots" plain label={`${m.collapsed.slots ? '◂' : '▾'} חריצי פילמנט`}
                         onPress={() => act.toggleSection('slots')} />
  if (m.collapsed.slots) return <Box key="slots" flexDirection="column">{header}</Box>
  return (
    <Box key="slots" flexDirection="column">
      {header}
      {Svg ? <Svg key="swatches" source={swatches(slots, m.status?.active_slot)} alt="ארבעת חריצי הפילמנט" /> : null}
      {slots.map(s => (
        <Text dir={RTL} dimColor={!s.has_filament}>
          {slotLabel(s)}{s.slot === m.status?.active_slot ? ' · פעיל' : ''}
        </Text>
      ))}
    </Box>
  )
}

function readyCard(el: ElementTable, m: ViewModel, act: Actions) {
  const { Box, Text, Button, Select } = el
  if (stageOf(m.pane, m.status) !== 'ready' || !m.build?.colours?.length) return null
  const b = m.build
  const colours = b.colours ?? []
  const slots = m.status?.slots ?? []
  const grams = b.total_g !== undefined ? ` · ${Math.round(b.total_g)} ג׳` : ''
  const time = b.seconds !== undefined ? `${formatMinutes(b.seconds)} · מסתיים ב-${endsAt(m.nowMs, b.seconds)}` : ''
  const options = slots.length
    ? slots.map(s => ({ value: String(s.slot), label: slotLabel(s) }))
    : [1, 2, 3, 4].map(n => ({ value: String(n), label: `חריץ ${n}` }))
  return (
    <Box key="ready" flexDirection="column" borderStyle="round" padding={1} gap={1}>
      <Text dir={RTL} bold>מוכן להדפסה</Text>
      <Text dir={RTL}>{time}{grams}</Text>
      {colours.map((c, i) => (
        <Select key={`slot-${i}`} label={`צבע ${i + 1} (${c})`} options={options}
                value={String(m.mapping[i] ?? i + 1)} onSelect={v => act.chooseSlot(i, Number(v))} />
      ))}
      <Button key="plate" label={`${m.plateClear ? '☑' : '☐'} המשטח ריק ונקי`} onPress={act.togglePlate} />
      {m.sent
        ? <Text dir={RTL} bold>נשלח ל-Claude. ההדפסה תתחיל בקרוב.</Text>
        : <Button key="print" label="הדפס" variant="primary" dimColor={!m.plateClear} onPress={act.print} />}
    </Box>
  )
}

function statusBox(el: ElementTable, m: ViewModel) {
  const { Box, Text, Progress } = el
  const s = m.status
  if (!s) return <Text key="status" dir={RTL} dimColor>בודק את המדפסת…</Text>
  if (!s.reachable) return <Text key="status" dir={RTL} color="warning">המדפסת לא זמינה (כבויה או לא ברשת).</Text>
  const running = isRunning(s)
  return (
    <Box key="status" flexDirection="column">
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
    </Box>
  )
}

function ageLine(el: ElementTable, m: ViewModel) {
  const { Text } = el
  if (m.statusAgeS === null) return null
  return <Text key="age" dir={RTL} dimColor>עודכן לפני {m.statusAgeS} שניות</Text>
}

export function drawPane(el: ElementTable, m: ViewModel, act: Actions) {
  const { Box, Text } = el
  if (!m.pane) {
    return (
      <Box flexDirection="column" gap={1}>
        <Text dir={RTL} bold>אין פרויקט פעיל.</Text>
        <Text dir={RTL} dimColor>התחל או המשך פרויקט הדפסה בצ׳אט, והחלונית תתעדכן.</Text>
        {statusBox(el, m)}
      </Box>
    )
  }
  return (
    <Box flexDirection="column" gap={1}>
      <Text dir={RTL} bold size="heading">{m.pane.title}</Text>
      {todoCard(el, m, act)}
      {stages(el, m)}
      {readyCard(el, m, act)}
      {model(el, m, act)}
      {slotsBox(el, m, act)}
      {statusBox(el, m)}
      {ageLine(el, m)}
    </Box>
  )
}

/** Desktop's small widget: whose turn it is, and the progress. */
export function drawWidget(el: ElementTable, m: ViewModel, act: Actions) {
  const { Box, Progress } = el
  const s = m.status
  return (
    <Box flexDirection="column" gap={1}>
      {todoCard(el, m, act)}
      {s && isRunning(s) ? <Progress label="התקדמות" value={s.progress ?? 0} valueText={`${percent(s)}%`} /> : null}
    </Box>
  )
}
