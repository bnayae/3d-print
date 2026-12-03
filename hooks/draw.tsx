// The print pane's drawing. Hebrew, right to left. Read-only toward the printer:
// every button either changes the view or sends a message to Claude.

import type { ElementTable } from 'claude-code'

import type { Build, Collapsed, PaneFile, PrinterStatus } from '../types'
import {
  STAGE_LABELS, STAGES, STATE_LABELS, dotsSvg, endsAt, formatMinutes, isRunning, percent,
  colourName, slotLabel, slotUse, slotsAlt, spoolsSvg, stageOf, swatchSvg, todoOf,
} from './logic'

export type ViewModel = {
  pane: PaneFile | null
  status: PrinterStatus | null
  statusAgeS: number | null
  build: Build | null
  plateClear: boolean
  mapping: number[]
  sent: boolean
  collapsed: Collapsed
  slicerChanged: boolean
  /** The הדפסה app's https URL, when it is published. */
  appUrl: string | null
  nowMs: number
}

export type Actions = {
  openSlicer: () => void
  open3d: () => void
  openApp: () => void
  useSlicer: () => void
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
    <Box key="todo" flexDirection="column" alignItems="flex-end" borderStyle="round" padding={1}
         borderColor={todo.who === 'user' ? 'warning' : 'subtle'}>
      <Text dir={RTL} bold>{icon}{text}</Text>
      {todo.reply ? <Button key="reply" label={todo.reply} onPress={() => act.reply(todo.reply as string)} /> : null}
      {m.status?.reachable && m.status.error
        ? <Button key="fix" label="תקן את זה" variant="primary" onPress={() => act.fix(m.status?.error as string)} />
        : null}
    </Box>
  )
}

function slicerNotice(el: ElementTable, m: ViewModel, act: Actions) {
  const { Box, Text, Button } = el
  if (!m.slicerChanged) return null
  return (
    <Box key="slicer-notice" flexDirection="column" alignItems="flex-end" gap={1} borderStyle="round" borderColor="warning" padding={1}>
      <Text dir={RTL}>שמרת שינויים ב-OrcaSlicer. קובץ ההדפסה עוד לא כולל אותם.</Text>
      <Button key="use-slicer" label="השתמש בשינויים מ-OrcaSlicer" variant="primary" onPress={act.useSlicer} />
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

/** The model's two ways out: the full 3D viewer in the browser and the project in OrcaSlicer. The pane draws
 *  no picture of its own (the editor's pane could not show one well). */
function openLinks(el: ElementTable, m: ViewModel, act: Actions) {
  const { Box, Button } = el
  const viewer = !!m.pane?.viewer_url
  const slicer = !!m.build?.project
  if (!viewer && !slicer) return null
  return (
    <Box key="model-open" flexDirection="row-reverse" gap={1}>
      {viewer ? <Button key="open-3d" label="⤢ תלת-ממד" onPress={act.open3d} /> : null}
      {slicer ? <Button key="open-slicer" label="↗ OrcaSlicer" onPress={act.openSlicer} /> : null}
    </Box>
  )
}

function slotsBox(el: ElementTable, m: ViewModel, act: Actions) {
  const { Box, Text, Button } = el
  const Svg = 'Svg' in el ? el.Svg : undefined
  const slots = m.status?.slots ?? []
  if (!slots.length) return null
  const use = slotUse(m.build, m.mapping)
  const folded = m.collapsed.slots
  const alt = slotsAlt(slots, use, m.status?.active_slot)
  return (
    <Box key="slots" flexDirection="column" alignItems="flex-end" gap={1} borderStyle="round" padding={1}>
      <Box key="slots-head" flexDirection="row-reverse" justifyContent="space-between" alignItems="center" gap={1}>
        <Button key="toggle-slots" plain dimColor label={`${folded ? '◂' : '▾'} חריצי פילמנט`} onPress={() => act.toggleSection('slots')} />
        {folded && Svg ? (() => {
          const d = dotsSvg(slots, use)
          return <Svg key="slot-dots" source={d.source} alt={`צבעי ההדפסה: ${alt}`} width={d.width} height={d.height} />
        })() : null}
      </Box>
      {folded ? null
        : Svg ? <Svg key="spools" source={spoolsSvg(slots, use, m.status?.active_slot)} alt={alt} width={300} height={92} />
        : <Text dir={RTL}>{alt}</Text>}
    </Box>
  )
}

/** "reel-test-b" from ".../print/test/reel-test-b.gcode.3mf": the file that will print, by name. */
function fileName(path: string | undefined): string {
  return path ? (path.split('/').pop() ?? '').replace(/\.gcode\.3mf$/, '') : ''
}

function readyCard(el: ElementTable, m: ViewModel, act: Actions) {
  const { Box, Text, Button, Select } = el
  const Svg = 'Svg' in el ? el.Svg : undefined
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
    <Box key="ready" flexDirection="column" alignItems="flex-end" borderStyle="round" padding={1} gap={1}>
      <Text dir={RTL} bold>מוכן להדפסה</Text>
      {fileName(b.package) ? <Text key="ready-file" dir={RTL}>מדפיס: {fileName(b.package)}</Text> : null}
      <Text dir={RTL}>{time}{grams}</Text>
      {colours.map((c, i) => {
        const chosen = m.mapping[i] ?? i + 1
        const slot = slots.find(s => s.slot === chosen)
        const shown = slot ? (slot.has_filament ? slot.colour : undefined) : c
        const swatch = swatchSvg(shown)
        return (
          <Box key={`map-${i}`} flexDirection="row-reverse" alignItems="center" gap={1}>
            {Svg ? <Svg source={swatch.source} width={swatch.size} height={swatch.size}
                        alt={`צבע ${i + 1}: ${shown ? colourName(shown) : 'ריק'}`} /> : null}
            <Select key={`slot-${i}`} options={options} value={String(chosen)} onSelect={v => act.chooseSlot(i, Number(v))} />
          </Box>
        )
      })}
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

/** The title row: the title on the right, the ↗ button to the הדפסה app (phone, second screen) on the left. */
function header(el: ElementTable, m: ViewModel, act: Actions, title: string, size?: 'heading') {
  const { Box, Text, Button } = el
  return (
    <Box key="header" flexDirection="row-reverse" justifyContent="space-between" alignItems="center" gap={1}>
      <Text dir={RTL} bold size={size}>{title}</Text>
      {m.appUrl ? <Button key="open-app" label="↗ אפליקציה" onPress={act.openApp} /> : null}
    </Box>
  )
}

export function drawPane(el: ElementTable, m: ViewModel, act: Actions) {
  const { Box, Text } = el
  if (!m.pane) {
    return (
      <Box flexDirection="column" gap={1}>
        {header(el, m, act, 'אין פרויקט פעיל.')}
        <Text dir={RTL} dimColor>התחל או המשך פרויקט הדפסה בצ׳אט, והחלונית תתעדכן.</Text>
        {statusBox(el, m)}
      </Box>
    )
  }
  return (
    <Box flexDirection="column" gap={1}>
      {header(el, m, act, m.pane.title, 'heading')}
      {todoCard(el, m, act)}
      {slicerNotice(el, m, act)}
      {stages(el, m)}
      {readyCard(el, m, act)}
      {openLinks(el, m, act)}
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
