import type { On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'
import type { Engine } from 'claude-code/testing'

import { endsAt, formatMinutes, printMessage, stageOf } from './logic'

const STATE = '/state/3d-print/pane.json'
const VIEWS = '/p/hat/preview/pane/views.json'
const BUILD = '/p/hat/print/build.json'

const PANE = {
  plugin: '3d-print',
  component: 'Pane',
  requestId: 'print',
  props: {
    title: 'הדפסה',
    isFocused: false,
    bodyColumns: 60,
    placement: 'dock',
    scroll: { offset: 0, bodyRows: 40 },
    view: {},
  },
} as const

const SLOTS = [
  { slot: 1, colour: '#FFFFFF', material: 'PLA', has_filament: true },
  { slot: 2, colour: '#161616', material: 'PLA', has_filament: true },
  { slot: 3, colour: '#C0392B', material: 'PLA', has_filament: false },
  { slot: 4, colour: '#067749', material: 'PLA', has_filament: true },
]
const READY = { reachable: true, state: 'ready', checked_at: 'x', error: null, slots: SLOTS }
const PRINTING = {
  ...READY, state: 'printing', progress: 0.41, layer: 30, layers: 123, remaining_s: 540,
  nozzle: [218, 220], bed: [60, 60], active_slot: 1,
}

type World = {
  pane?: Record<string, unknown>
  status?: Record<string, unknown>
  views?: boolean
  build?: Record<string, unknown>
  mtimes?: Record<string, number>
}

/** Stands for the engine: files, the toolkit, the pane and the prompt. */
function world(on: On, w: World) {
  const clock = mock.clock(on, { now: new Date(2026, 11, 2, 14, 0, 0).getTime() })
  const opened: string[] = []
  const openRows: (number | undefined)[] = []
  const sent: string[] = []
  const toasts: string[] = []
  const files: Record<string, string> = {}
  if (w.pane) files[STATE] = JSON.stringify({ project: '/p/hat', title: 'כובע', views: null, updated_at: 't1', ...w.pane })
  if (w.views) {
    files[VIEWS] = JSON.stringify({ title: 'כובע', size_mm: [137.9, 66.3, 24], parts: [], views: {
      '000': 'view-000.svg', '045': 'view-045.svg', '090': 'view-090.svg', '135': 'view-135.svg',
      '180': 'view-180.svg', '225': 'view-225.svg', '270': 'view-270.svg', '315': 'view-315.svg', top: 'view-top.svg',
      bottom: 'view-bottom.svg' } })
    for (const k of ['000', '045', '090', '135', '180', '225', '270', '315', 'top', 'bottom'])
      files[`/p/hat/preview/pane/view-${k}.svg`] = `<svg xmlns="http://www.w3.org/2000/svg"><title>${k}</title></svg>`
  }
  if (w.build) files[BUILD] = JSON.stringify(w.build)
  on('fs.read', (_, e) => {
    const text = files[e.path]
    if (text === undefined) throw new Error(`no file ${e.path}`)
    return { value: text }
  })
  const runs: string[][] = []
  on('fs.stat', (_, e) => {
    const at = w.mtimes?.[e.path]
    if (at === undefined) throw new Error(`no file ${e.path}`)
    return { value: { kind: 'file', size: 1, mtimeMs: at, isLink: false } }
  })
  on('process.run', (_, e) => {
    runs.push([...e.argv])
    const args = e.argv.slice(e.argv.indexOf('3dp') + 1).join(' ')
    const outputs = args === 'pane where' ? { path: STATE } : args === 'status' ? (w.status ?? READY) : {}
    return { value: { exitCode: 0, stdout: JSON.stringify({ ok: true, outputs }), stderr: '',
                      isStdoutTruncated: false, isStderrTruncated: false } }
  })
  on('command.register', () => ({ value: { command: 'print-pane' } }))
  on('ui.open', (_, e) => { opened.push(String(e.id)); openRows.push(e.rows); return { value: { isPlaced: true } } })
  on('ui.toast', (_, e) => { toasts.push(String(e.text)); return { value: undefined } })
  on('prompt.submit', (_, e) => { sent.push(e.text); return { text: e.text } })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  return { sent, toasts, opened, openRows, files, clock, runs }
}

/** Runs /print-pane as the person would. */
function runCommand($: Engine) {
  return $.command.run({ command: 'print-pane', args: '', origin: { kind: 'composer' },
                         presentation: { isFullscreen: false, columns: 80 } } as never)
}

async function open($: Engine, surface: 'vscode' | 'desktop' = 'vscode') {
  await $.session.start({ cwd: '/', surface, isInteractive: true })
  await runCommand($)
  return $.ui.mount({ ...PANE, surface })
}

test('stage tracker highlights the stage', async ($, on) => {
  world(on, { pane: { stage: 'slice' } })
  const ui = await open($)
  expect((await ui.find({ type: 'Text', text: 'חיתוך' }))?.props.inverse).toBe(true)
  expect((await ui.find({ type: 'Text', text: 'גודל' }))?.props.inverse).not.toBe(true)
  await ui.unmount()
})

test('printing status from the printer wins', async ($, on) => {
  world(on, { pane: { stage: 'ready' }, status: PRINTING })
  const ui = await open($)
  expect((await ui.find({ type: 'Text', text: /^הדפסה$/ }))?.props.inverse).toBe(true)
  // VS Code may draw a Progress as its label and figure, so check what is drawn.
  expect(await ui.find({ type: 'Text', text: /41%/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /שכבה 30\/123/ })).toBeDefined()
  await ui.unmount()
})

test('unreachable printer', async ($, on) => {
  world(on, { pane: {}, status: { reachable: false, state: 'unknown', checked_at: 'x', reason: 'off' } })
  const ui = await open($)
  expect(await ui.find({ type: 'Text', text: /המדפסת לא זמינה/ })).toBeDefined()
  await ui.unmount()
})

test('no views', async ($, on) => {
  world(on, { pane: {} })
  const ui = await open($)
  expect(await ui.find({ type: 'Text', text: /אין עדיין תמונה של המודל/ })).toBeDefined()
  await ui.unmount()
})

test('no project', async ($, on) => {
  world(on, {})
  const ui = await open($)
  expect(await ui.find({ type: 'Text', text: /אין פרויקט פעיל/ })).toBeDefined()
  await ui.unmount()
})

test('full 3D opens the viewer in the browser, styled like the OrcaSlicer button', async ($, on) => {
  const w = world(on, { pane: { stage: 'ready', views: VIEWS, build: BUILD, viewer_url: 'https://claude.ai/artifact/abc' },
                        views: true, build: BUILD_JSON })
  const ui = await open($)
  const full = await ui.find({ type: 'Button', key: 'open-3d' })
  const orca = await ui.find({ type: 'Button', key: 'open-slicer' })
  expect(full?.text).toContain('תלת-ממד')
  expect(full?.props.variant).toBe(orca?.props.variant)
  await ui.press({ key: 'open-3d' })
  expect(w.runs).toContainEqual(['open', 'https://claude.ai/artifact/abc'])
  await ui.unmount()
})

test('rotate turns the model and stops auto-turn', async ($, on) => {
  world(on, { pane: { views: VIEWS }, views: true })
  const ui = await open($)
  // An Svg keeps no key, so find the model picture by its alt text.
  const picture = async () => (await ui.findAll({ type: 'Svg' })).find(s => String(s.props.alt).startsWith('תמונה של'))
  expect(String((await picture())?.props.source)).toContain('<title>045</title>')
  await ui.press({ key: 'rot-left' })
  expect(String((await picture())?.props.source)).toContain('<title>000</title>')
  expect(await ui.find({ type: 'Button', key: 'turn' })).toBeDefined()
  expect((await ui.find({ type: 'Button', key: 'turn' }))?.text).toContain('סובב')
  await ui.unmount()
})

test('band only while printing', async ($, on) => {
  on('ui.render', { component: 'AbovePrompt' }, ($, e) => {
    const { Text } = $.ui.resolve(e)
    return <Text>engine</Text>
  })
  world(on, { pane: {}, status: PRINTING })
  await $.session.start({ cwd: '/', surface: 'vscode', isInteractive: true })
  await runCommand($)
  const band = await $.ui.mount({ plugin: '3d-print', component: 'AbovePrompt', surface: 'vscode', props: {} } as never)
  expect(await band.find({ type: 'Text', text: /41%/ })).toBeDefined()
  await band.unmount()
})

test('toast on change only', async ($, on) => {
  const w = world(on, { pane: {}, status: READY })
  await $.session.start({ cwd: '/', surface: 'vscode', isInteractive: true })
  await runCommand($)
  expect(w.toasts).toHaveLength(0)
})

test('logic', () => {
  expect(formatMinutes(540)).toBe('9 דק׳')
  expect(formatMinutes(4200)).toBe('שעה ו-10 דק׳')
  expect(formatMinutes(7200)).toBe('שעתיים')
  const now = new Date(2026, 11, 2, 14, 0, 0).getTime()
  expect(endsAt(now, 540)).toBe('14:09')
  expect(stageOf(null, null)).toBe('idea')
  expect(printMessage('/p/hat', ['#FFFFFF', '#C0392B'], [1, 3])).toBe(
    'הדפס (מחלונית ההדפסה): צבע 1 (#FFFFFF) ← חריץ 1, צבע 2 (#C0392B) ← חריץ 3. המשטח ריק ונקי.\n' +
    'print-pane: {"action":"print","project":"/p/hat","mapping":[{"tool":0,"slot":1},{"tool":1,"slot":3}],"plate_clear":true}')
})

// ---------- talking back to Claude (Task 5) ----------

const BUILD_JSON = { seconds: 540, total_g: 38, used_g: [20.5, 17.5], project: 'print/hat.3mf', colours: ['#FFFFFF', '#161616'],
                     mapping: [{ tool: 0, slot: 1 }, { tool: 1, slot: 2 }] }
const READY_PANE = { stage: 'ready', build: BUILD }

test('ready card shows time, grams and one choice per colour', async ($, on) => {
  world(on, { pane: READY_PANE, build: BUILD_JSON })
  const ui = await open($)
  expect(await ui.find({ type: 'Text', text: /9 דק׳.*38 ג׳/ })).toBeDefined()
  expect((await ui.find({ type: 'Select', key: 'slot-0' }))?.props.value).toBe('1')
  expect((await ui.find({ type: 'Select', key: 'slot-1' }))?.props.value).toBe('2')
  await ui.unmount()
})

test('print needs the plate toggle', async ($, on) => {
  const w = world(on, { pane: READY_PANE, build: BUILD_JSON })
  const ui = await open($)
  await ui.press({ key: 'print' })
  expect(w.sent).toHaveLength(0)
  expect(w.toasts).toContain('סמן קודם שהמשטח ריק ונקי')
  await ui.unmount()
})

test('print sends once, with the chosen slots', async ($, on) => {
  const w = world(on, { pane: READY_PANE, build: BUILD_JSON })
  const ui = await open($)
  await ui.select({ key: 'slot-1', value: '4' })
  await ui.press({ key: 'plate' })
  await ui.press({ key: 'print' })
  expect(w.sent).toEqual([printMessage('/p/hat', ['#FFFFFF', '#161616'], [1, 4])])
  expect(await ui.find({ type: 'Text', text: /נשלח ל-Claude/ })).toBeDefined()
  expect(await ui.find({ type: 'Button', key: 'print' })).toBeUndefined()
  await ui.unmount()
})

test('an empty slot is refused', async ($, on) => {
  const w = world(on, { pane: READY_PANE, build: BUILD_JSON })
  const ui = await open($)
  await ui.select({ key: 'slot-0', value: '3' })
  await ui.press({ key: 'plate' })
  await ui.press({ key: 'print' })
  expect(w.sent).toHaveLength(0)
  expect(w.toasts).toContain('חריץ 3 ריק')
  await ui.unmount()
})

test('fix button sends the error to Claude', async ($, on) => {
  const w = world(on, { pane: {}, status: { ...READY, state: 'error', error: 'E0103' } })
  const ui = await open($)
  await ui.press({ key: 'fix' })
  expect(w.sent[0]).toContain('print-pane: {"action":"fix","error":"E0103"}')
  await ui.unmount()
})

test('todo reply button sends its text', async ($, on) => {
  const w = world(on, { pane: { todo: { who: 'user', text: 'הורד את ההדפסה מהמשטח', reply: 'הורדתי את ההדפסה מהמשטח' } } })
  const ui = await open($)
  await ui.press({ key: 'reply' })
  expect(w.sent).toEqual(['הורדתי את ההדפסה מהמשטח'])
  await ui.unmount()
})

// ---------- review fixes ----------

test('a broken toolkit is retried at most once a minute', async ($, on) => {
  const clock = mock.clock(on, { now: 0 })
  let whereCalls = 0
  on('process.run', () => {
    whereCalls += 1
    return { value: { exitCode: 3, stdout: '', stderr: 'uv: not found', isStdoutTruncated: false, isStderrTruncated: false } }
  })
  on('command.register', () => ({ value: { command: 'print-pane' } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  await $.session.start({ cwd: '/', surface: 'vscode', isInteractive: true })
  await clock.advance(30_000)
  expect(whereCalls).toBeLessThanOrEqual(1)
  await clock.advance(31_000)
  expect(whereCalls).toBeLessThanOrEqual(2)
})

// ---------- pops up when needed ----------

const pane = (extra: Record<string, unknown>) =>
  JSON.stringify({ project: '/p/hat', title: 'כובע', views: null, ...extra })

test('pops up when it becomes the user\'s turn', async ($, on) => {
  const w = world(on, { pane: { stage: 'slice', todo: { who: 'claude', text: 'חותך', reply: null } } })
  await $.session.start({ cwd: '/', surface: 'vscode', isInteractive: true })
  await w.clock.advance(3000)
  expect(w.opened).toHaveLength(1)
  w.files[STATE] = pane({ stage: 'slice', updated_at: 't2', todo: { who: 'claude', text: 'עדיין חותך', reply: null } })
  await w.clock.advance(3000)
  expect(w.opened).toHaveLength(1)
  w.files[STATE] = pane({ stage: 'slice', updated_at: 't3', todo: { who: 'user', text: 'בחר גודל', reply: null } })
  await w.clock.advance(3000)
  expect(w.opened).toHaveLength(2)
})

test('pops up when the printer finishes, and not on a plain refresh', async ($, on) => {
  const cfg: World = { pane: { stage: 'printing' }, status: PRINTING }
  const w = world(on, cfg)
  await $.session.start({ cwd: '/', surface: 'vscode', isInteractive: true })
  await w.clock.advance(3000)
  expect(w.opened).toHaveLength(1)
  await w.clock.advance(30_000)
  expect(w.opened).toHaveLength(1)
  cfg.status = { ...READY, state: 'completed' }
  await w.clock.advance(12_000)
  expect(w.opened).toHaveLength(2)
})

test('the pane asks for two thirds of the surface once it knows its height', async ($, on) => {
  const w = world(on, { pane: { stage: 'ready', views: VIEWS }, views: true })
  await $.session.start({ cwd: '/', surface: 'vscode', isInteractive: true })
  await runCommand($)
  expect(w.openRows.at(-1)).toBe(40)
  const ui = await $.ui.mount({ ...PANE, surface: 'vscode', viewport: { columns: 80, rows: 90 },
                                props: { ...PANE.props, placement: 'inline' } } as never)
  await ui.drawn()
  expect(w.openRows.at(-1)).toBe(60)
  const asked = w.openRows.length
  await ui.drawn()
  expect(w.openRows).toHaveLength(asked) // the same height is not asked again
  await ui.unmount()
})

test('the colour pickers show a swatch and the colour by name, once', async ($, on) => {
  world(on, { pane: { stage: 'ready', views: VIEWS, build: BUILD }, views: true, build: BUILD_JSON })
  const ui = await open($)
  const select = await ui.find({ type: 'Select', key: 'slot-0' })
  expect(select?.props.label).toBeUndefined()
  const labels = (select?.props.options as { label?: string }[]).map(o => o.label ?? '')
  expect(labels.some(l => /#[0-9A-Fa-f]{6}/.test(l))).toBe(false)
  const swatches = (await ui.findAll({ type: 'Svg' })).map(x => String(x.props.alt)).filter(a => a.startsWith('צבע '))
  expect(swatches).toHaveLength(2)
  expect(swatches[0]).toMatch(/^צבע 1: \S/)
  expect(swatches.join(' ')).not.toMatch(/#[0-9A-Fa-f]{6}/)
  await ui.unmount()
})

test('pops up on a printer error even when the pane was never opened by hand', async ($, on) => {
  const cfg: World = { pane: { stage: 'ready' }, status: READY }
  const w = world(on, cfg)
  await $.session.start({ cwd: '/', surface: 'vscode', isInteractive: true })
  await w.clock.advance(3000)
  const before = w.opened.length
  cfg.status = { ...READY, state: 'error', error: 'E0103' }
  await w.clock.advance(61_000)
  expect(w.opened.length).toBe(before + 1)
})

// ---------- collapsible model and slots ----------

type Finder = { findAll: (q: { type: string }) => Promise<{ props: Record<string, unknown> }[]> }
const svgByAlt = async (ui: Finder, start: string) =>
  (await ui.findAll({ type: 'Svg' })).find(s => String(s.props.alt).startsWith(start))
const modelPicture = async (ui: Finder) =>
  (await ui.findAll({ type: 'Svg' })).find(s => String(s.props.alt).startsWith('תמונה של'))

test('model and slots collapse and expand by hand', async ($, on) => {
  world(on, { pane: { stage: 'ready', views: VIEWS }, views: true })
  const ui = await open($)
  expect(await modelPicture(ui)).toBeDefined()
  expect(await svgByAlt(ui, 'חריצי הפילמנט')).toBeDefined()
  await ui.press({ key: 'toggle-model' })
  await ui.press({ key: 'toggle-slots' })
  expect(await modelPicture(ui)).toBeUndefined()
  expect(await svgByAlt(ui, 'חריצי הפילמנט')).toBeUndefined()
  await ui.press({ key: 'toggle-model' })
  expect(await modelPicture(ui)).toBeDefined()
  await ui.unmount()
})

test('model and slots collapse when printing starts, can be opened, and reopen when it ends', async ($, on) => {
  const cfg: World = { pane: { stage: 'ready', views: VIEWS }, views: true, status: READY }
  const w = world(on, cfg)
  const ui = await open($)
  expect(await modelPicture(ui), 'check 1').toBeDefined()
  cfg.status = PRINTING
  await w.clock.advance(61_000)
  expect(await modelPicture(ui), 'check 2').toBeUndefined()
  expect(await svgByAlt(ui, 'חריצי הפילמנט'), 'check 3').toBeUndefined()
  await ui.press({ key: 'toggle-model' })
  await w.clock.advance(11_000)
  expect(await modelPicture(ui), 'check 4').toBeDefined()
  cfg.status = { ...READY, state: 'completed' }
  // Polls run every 10 s while printing, on 3 s ticks: allow one full period plus a tick.
  await w.clock.advance(15_000)
  expect(await svgByAlt(ui, 'חריצי הפילמנט'), 'check 5').toBeDefined()
  await ui.unmount()
})

// ---------- design B: cards, views, spools, summaries, slicer ----------

test('the view chips include the view from below', async ($, on) => {
  world(on, { pane: { stage: 'ready', views: VIEWS }, views: true })
  const ui = await open($)
  await ui.press({ key: 'view-bottom' })
  expect(String((await modelPicture(ui))?.props.source)).toContain('<title>bottom</title>')
  await ui.press({ key: 'view-000' })
  expect(String((await modelPicture(ui))?.props.source)).toContain('<title>000</title>')
  await ui.unmount()
})

test('folded cards keep a summary in their header', async ($, on) => {
  world(on, { pane: { stage: 'ready', views: VIEWS, build: BUILD }, views: true, build: BUILD_JSON })
  const ui = await open($)
  await ui.press({ key: 'toggle-model' })
  await ui.press({ key: 'toggle-slots' })
  expect(await ui.find({ type: 'Text', text: /138 × 66 × 24 מ״מ/ })).toBeDefined()
  expect(await svgByAlt(ui, 'תמונה קטנה של')).toBeDefined()
  expect(String((await svgByAlt(ui, 'צבעי ההדפסה'))?.props.alt)).toContain('חריץ 1')
  await ui.unmount()
})

test('the slots say what this print uses', async ($, on) => {
  world(on, { pane: { stage: 'ready', build: BUILD }, build: BUILD_JSON })
  const ui = await open($)
  const alt = String((await svgByAlt(ui, 'חריצי הפילמנט'))?.props.alt)
  expect(alt).toContain('חריץ 1: PLA #FFFFFF, 20.5 ג׳')
  expect(alt).toContain('חריץ 2: PLA #161616, 17.5 ג׳')
  expect(alt).toContain('חריץ 4: PLA #067749, לא בשימוש')
  expect(alt).toContain('חריץ 3: PLA #C0392B, ריק')
  await ui.unmount()
})

test('open in OrcaSlicer opens the project file', async ($, on) => {
  const w = world(on, { pane: { stage: 'ready', build: BUILD, views: VIEWS }, views: true, build: BUILD_JSON })
  const ui = await open($)
  await ui.press({ key: 'open-slicer' })
  expect(w.runs).toContainEqual(['open', '-a', 'OrcaSlicer', '/p/hat/print/hat.3mf'])
  await ui.unmount()
})

// ---------- changes made in OrcaSlicer ----------

const SAVED_IN_ORCA = { '/p/hat/print/hat.3mf': 2_000_000, [BUILD]: 1_000_000 }

test('a project saved in OrcaSlicer offers to use the changes', async ($, on) => {
  const w = world(on, { pane: { stage: 'ready', build: BUILD, views: VIEWS }, views: true, build: BUILD_JSON,
                        mtimes: SAVED_IN_ORCA })
  const ui = await open($)
  await ui.press({ key: 'use-slicer' })
  expect(w.sent[0]).toContain('print-pane: {"action":"use-slicer-changes","project":"/p/hat"}')
  await ui.unmount()
})

test('print waits until the OrcaSlicer changes are sliced', async ($, on) => {
  const w = world(on, { pane: { stage: 'ready', build: BUILD }, build: BUILD_JSON, mtimes: SAVED_IN_ORCA })
  const ui = await open($)
  await ui.press({ key: 'plate' })
  await ui.press({ key: 'print' })
  expect(w.sent).toHaveLength(0)
  expect(w.toasts.join(' ')).toContain('OrcaSlicer')
  await ui.unmount()
})

test('no OrcaSlicer button when nothing changed there', async ($, on) => {
  world(on, { pane: { stage: 'ready', build: BUILD, views: VIEWS }, views: true, build: BUILD_JSON,
              mtimes: { '/p/hat/print/hat.3mf': 1_000_000, [BUILD]: 1_000_500 } })
  const ui = await open($)
  expect(await ui.find({ type: 'Button', key: 'use-slicer' })).toBeUndefined()
  await ui.unmount()
})

// ---------- Hebrew first: everything sits on the right ----------

test('cards hold their content on the right, and header rows run right to left', async ($, on) => {
  world(on, { pane: { stage: 'ready', views: VIEWS, build: BUILD, todo: { who: 'user', text: 'הורד', reply: 'הורדתי' } },
              views: true, build: BUILD_JSON })
  const ui = await open($)
  for (const key of ['todo', 'ready', 'model-body', 'slots'])
    expect((await ui.find({ type: 'Box', key }))?.props.alignItems, key).toBe('flex-end')
  // The model card stretches its rows; each row runs right to left.
  for (const key of ['model-head', 'model-tools', 'model-foot'])
    expect((await ui.find({ type: 'Box', key }))?.props.flexDirection, key).toBe('row-reverse')
  for (const key of ['model-head', 'slots-head'])
    expect((await ui.find({ type: 'Box', key }))?.props.flexDirection, key).toBe('row-reverse')
  await ui.unmount()
})

test('the folded slots header shows the grams of each used filament, with larger dots', async ($, on) => {
  world(on, { pane: { stage: 'ready', build: BUILD }, build: BUILD_JSON })
  const ui = await open($)
  await ui.press({ key: 'toggle-slots' })
  const dots = String((await svgByAlt(ui, 'צבעי ההדפסה'))?.props.source)
  expect(dots).toContain('20.5 ג׳')
  expect(dots).toContain('17.5 ג׳')
  expect(dots).toContain('r="7"')
  await ui.unmount()
})

// ---------- design A: studio, controls float over the picture ----------

test('the studio stage: views as a segmented control and turning above the picture, arrows and open buttons below', async ($, on) => {
  world(on, { pane: { stage: 'ready', views: VIEWS, build: BUILD, viewer_url: 'https://claude.ai/artifact/abc' },
              views: true, build: BUILD_JSON })
  const ui = await open($)
  type Node = { type?: string; props?: Record<string, unknown>; children?: unknown[] }
  const parentOf = (n: unknown, key: string, parent?: Node): Node | undefined => {
    if (!n || typeof n !== 'object') return undefined
    const node = n as Node
    if (node.props?.key === key) return parent
    for (const c of node.children ?? []) { const hit = parentOf(c, key, node); if (hit) return hit }
    return undefined
  }
  const tree = await ui.drawn()
  for (const button of ['view-000', 'rot-left', 'turn', 'open-3d', 'open-slicer']) {
    const box = parentOf(tree, button)
    expect(box?.props?.position, button).toBeUndefined()
    expect(box?.props?.flexDirection, button).toBe('row-reverse')
  }
  expect(parentOf(tree, 'view-000')?.props?.key).toBe('model-views')
  expect(parentOf(tree, 'turn')?.props?.key).toBe('model-tools')
  expect(parentOf(tree, 'rot-left')?.props?.key).toBe('model-arrows')
  expect(parentOf(tree, 'open-3d')?.props?.key).toBe('model-open')
  // The current view is filled; the other views and every other control are quiet (outlined).
  for (const b of ['view-000', 'view-top', 'turn', 'rot-left', 'open-3d', 'open-slicer'])
    expect((await ui.find({ type: 'Button', key: b }))?.props.dimColor, b).toBe(true)
  await ui.unmount()
})

test('inline above the prompt the picture is small and the pane says how to get the tall seat', async ($, on) => {
  world(on, { pane: { stage: 'ready', views: VIEWS }, views: true })
  await $.session.start({ cwd: '/', surface: 'vscode', isInteractive: true })
  await runCommand($)
  const inline = await $.ui.mount({ ...PANE, surface: 'vscode', props: { ...PANE.props, placement: 'inline' } } as never)
  const small = (await inline.findAll({ type: 'Svg' })).find(s => String(s.props.alt).startsWith('תמונה של'))
  expect(small?.props.width).toBe(150)
  expect(await inline.find({ type: 'Text', text: /800 פיקסלים/ })).toBeTruthy()
  await inline.unmount()
  const docked = await $.ui.mount({ ...PANE, surface: 'vscode' })
  const big = (await docked.findAll({ type: 'Svg' })).find(s => String(s.props.alt).startsWith('תמונה של'))
  expect(big?.props.width).toBeGreaterThan(300) // 60 columns of about 7.5 px, less the padding
  expect(await docked.find({ type: 'Text', text: /800 פיקסלים/ })).toBeFalsy()
  await docked.unmount()
})

test('the current view is marked, also when turning with the arrows', async ($, on) => {
  world(on, { pane: { stage: 'ready', views: VIEWS }, views: true })
  const ui = await open($)
  const marked = async () => (await ui.findAll({ type: 'Button' }))
    .filter(b => String(b.key).startsWith('view-') && !b.props.dimColor).map(b => `${b.key}:${b.text}`)
  expect(await marked()).toEqual(['view-045:זווית'])
  await ui.press({ key: 'rot-left' })
  expect(await marked()).toEqual(['view-000:חזית'])
  await ui.press({ key: 'rot-left' })
  expect(await marked()).toEqual(['view-045:זווית · 315°'])
  await ui.press({ key: 'view-bottom' })
  expect(await marked()).toEqual(['view-bottom:למטה'])
  await ui.unmount()
})
