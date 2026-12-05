import type { On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'
import type { Engine } from 'claude-code/testing'

import { endsAt, fixMessage, formatMinutes, solidcraftMessage, stageOf } from './logic'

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
  app?: Record<string, unknown>
  openAppFails?: boolean
}

/** Stands for the engine: files, the toolkit, the pane and the prompt. */
function world(on: On, w: World) {
  const clock = mock.clock(on, { now: new Date(2026, 11, 2, 14, 0, 0).getTime() })
  const opened: string[] = []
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
    if (w.openAppFails && e.argv[0] === 'open' && e.argv[1] === '-a' && e.argv[2] === 'הדפסה')
      return { value: { exitCode: 1, stdout: '', stderr: 'Unable to find application', isStdoutTruncated: false, isStderrTruncated: false } }
    const args = e.argv.slice(e.argv.indexOf('3dp') + 1).join(' ')
    const outputs = args === 'pane where' ? { path: STATE } : args === 'status' ? (w.status ?? READY)
      : args === 'app where' ? (w.app ?? { url: null, slug: null, stale: true }) : {}
    return { value: { exitCode: 0, stdout: JSON.stringify({ ok: true, outputs }), stderr: '',
                      isStdoutTruncated: false, isStderrTruncated: false } }
  })
  on('command.register', () => ({ value: { command: 'print-pane' } }))
  on('ui.open', (_, e) => { opened.push(String(e.id)); return { value: { isPlaced: true } } })
  on('ui.toast', (_, e) => { toasts.push(String(e.text)); return { value: undefined } })
  on('prompt.submit', (_, e) => { sent.push(e.text); return { text: e.text } })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  return { sent, toasts, opened, files, clock, runs }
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

test('unreachable printer', async ($, on) => {
  world(on, { pane: {}, status: { reachable: false, state: 'unknown', checked_at: 'x', reason: 'off' } })
  const ui = await open($)
  expect(await ui.find({ type: 'Text', text: /המדפסת לא זמינה/ })).toBeDefined()
  await ui.unmount()
})

test('no project', async ($, on) => {
  world(on, {})
  const ui = await open($)
  expect(await ui.find({ type: 'Text', text: /אין פרויקט פעיל/ })).toBeDefined()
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
  expect(solidcraftMessage('/p/hat')).toBe(
    'פתח את העיצוב ב-SolidCraft (מחלונית ההדפסה).\nprint-pane: {"action":"open-solidcraft","project":"/p/hat"}')
})

// ---------- talking back to Claude (Task 5) ----------

const BUILD_JSON = { seconds: 540, total_g: 38, used_g: [20.5, 17.5], project: 'print/hat.3mf', colours: ['#FFFFFF', '#161616'],
                     mapping: [{ tool: 0, slot: 1 }, { tool: 1, slot: 2 }] }

test('fix button sends the error to Claude', async ($, on) => {
  const w = world(on, { pane: {}, status: { ...READY, state: 'error', error: 'E0103' } })
  const ui = await open($)
  await ui.press({ key: 'fix' })
  expect(w.sent).toEqual([fixMessage('E0103')])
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

// ---------- cards, spools, summaries, slicer ----------

// ---------- changes made in OrcaSlicer ----------

const SAVED_IN_ORCA = { '/p/hat/print/hat.3mf': 2_000_000, [BUILD]: 1_000_000 }

// ---------- Hebrew first: everything sits on the right ----------

// ---------- the הדפסה app ----------

const APP = { url: 'https://claude.ai/artifact/app1', slug: 's1', stale: false }

test('the app button opens the installed app', async ($, on) => {
  const w = world(on, { pane: { stage: 'ready' }, app: APP })
  const ui = await open($)
  const button = await ui.find({ type: 'Button', key: 'open-app' })
  expect(button?.text).toContain('אפליקציה')
  await ui.press({ key: 'open-app' })
  expect(w.runs).toContainEqual(['open', '-a', 'הדפסה'])
  expect(w.runs).not.toContainEqual(['open', APP.url])
  await ui.unmount()
})

test('the app button falls back to the browser when the app is not installed', async ($, on) => {
  const w = world(on, { pane: { stage: 'ready' }, app: APP, openAppFails: true })
  const ui = await open($)
  await ui.press({ key: 'open-app' })
  expect(w.runs).toContainEqual(['open', APP.url])
  await ui.unmount()
})

test('the app button shows with no project too', async ($, on) => {
  world(on, { app: APP })
  const ui = await open($)
  expect(await ui.find({ type: 'Button', key: 'open-app' })).toBeDefined()
  await ui.unmount()
})

test('no app button without a published app, or with a non-https URL', async ($, on) => {
  const w = world(on, { pane: { stage: 'ready' }, app: { url: 'http://evil.example', slug: 'x', stale: false } })
  const ui = await open($)
  expect(await ui.find({ type: 'Button', key: 'open-app' })).toBeUndefined()
  expect(w.runs.some(r => r[0] === 'open')).toBe(false)
  await ui.unmount()
})

// ---------- the minimal pane: status and SolidCraft ----------

test('the SolidCraft button asks Claude to open the design', async ($, on) => {
  const w = world(on, { pane: { stage: 'model' } })
  const ui = await open($)
  expect((await ui.find({ type: 'Button', key: 'open-solidcraft' }))?.text).toContain('SolidCraft')
  await ui.press({ key: 'open-solidcraft' })
  expect(w.sent).toEqual([solidcraftMessage('/p/hat')])
  await ui.unmount()
})

test('no project: no SolidCraft button', async ($, on) => {
  world(on, {})
  const ui = await open($)
  expect(await ui.find({ key: 'open-solidcraft' })).toBeUndefined()
  await ui.unmount()
})

test('the pane is only status: no stages, slots, ready card, todo or OrcaSlicer button', async ($, on) => {
  world(on, { pane: { stage: 'ready', build: BUILD, todo: { who: 'user', text: 'הורד', reply: 'הורדתי' } },
              views: true, build: BUILD_JSON })
  const ui = await open($)
  for (const key of ['stages', 'slots', 'ready', 'print', 'plate', 'open-slicer', 'open-3d', 'todo', 'reply'])
    expect(await ui.find({ key }), key).toBeUndefined()
  await ui.unmount()
})

test('while printing: state, layer N of M, progress % and time left', async ($, on) => {
  world(on, { pane: { stage: 'printing' }, status: PRINTING })
  const ui = await open($)
  expect(await ui.find({ type: 'Text', text: /שכבה 30\/123/ })).toBeDefined()
  // VS Code may draw a Progress as its label and figure, so check what is drawn.
  expect(await ui.find({ type: 'Text', text: /41%/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /עוד 9 דק׳/ })).toBeDefined()
  await ui.unmount()
})

test('the header runs right to left and the status sits on the right', async ($, on) => {
  world(on, { pane: { stage: 'printing' }, status: PRINTING })
  const ui = await open($)
  expect((await ui.find({ type: 'Box', key: 'header' }))?.props.flexDirection).toBe('row-reverse')
  expect((await ui.find({ type: 'Box', key: 'status' }))?.props.alignItems).toBe('flex-end')
  await ui.unmount()
})

