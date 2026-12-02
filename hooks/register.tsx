// The 3d-print plugin's hooks module: the "הדפסה" pane beside the chat, a band above the
// prompt while printing, and toasts on state changes.
//
// It never commands the printer. It reads two things through the toolkit (`3dp pane where`,
// `3dp status`) and the files the skills write (pane.json, views.json, build.json), and it
// talks back to Claude only by submitting a chat message ($.prompt.submit), which Claude
// handles like a typed one, with its own checks.

import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Build, PaneFile, PrinterStatus, Snapshot, Views } from '../types'
import { drawPane, drawWidget } from './draw'
import type { Actions, ViewModel } from './draw'
import { bandText, fixMessage, isRunning, nextView, paneRows, printBlocker, printMessage, stageOf, toastFor, useSlicerMessage } from './logic'

type $T = EngineInterface

const PANE = 'print'
const TITLE = 'הדפסה'
const PANE_POLL_MS = 3000
const TURN_MS = 2500
const STATUS_ACTIVE_MS = 10_000
const STATUS_IDLE_MS = 60_000

const EMPTY: Snapshot = { pane: null, status: null, statusAt: 0, views: null, build: null, slicerChanged: false }
const snap = atom({ plugin: '3d-print', key: 'snap' } as const, EMPTY)
const viewKey = atom({ plugin: '3d-print', key: 'viewKey' } as const, '045')
const autoTurn = atom({ plugin: '3d-print', key: 'autoTurn' } as const, true)
const plateClear = atom({ plugin: '3d-print', key: 'plateClear' } as const, false)
const mapping = atom({ plugin: '3d-print', key: 'mapping' } as const, [] as number[])
const sentFor = atom({ plugin: '3d-print', key: 'sentFor' } as const, null as string | null)
const collapsed = atom({ plugin: '3d-print', key: 'collapsed' } as const, { model: false, slots: false })

// Per load: the state file's path, the SVG cache, and timer bookkeeping.
let statePath: string | null = null
let whereTriedAt = -Infinity
const WHERE_RETRY_MS = 60_000
let paneOpened = false
let lastStatusAt = 0
let busy = false
let lastStage: string | null = null
const svgCache = new Map<string, string>()

async function toolkit($: $T, args: string[]): Promise<Record<string, unknown> | null> {
  try {
    const r = await $.process.run(
      ['uv', 'run', '--quiet', '--project', `${$.plugin.root}/toolkit`, '3dp', ...args], { timeoutMs: 20_000 })
    const env = JSON.parse(r.stdout) as { ok?: boolean; outputs?: Record<string, unknown> }
    return env.ok ? env.outputs ?? null : null
  } catch {
    return null
  }
}

async function readJson<T>($: $T, path: string | null | undefined): Promise<T | null> {
  if (!path) return null
  try {
    return JSON.parse(await $.fs.read(path)) as T
  } catch {
    return null
  }
}

function dirOf(path: string): string {
  return path.slice(0, path.lastIndexOf('/'))
}

/** Re-reads pane.json; true when it is worth showing the pane: a new project or stage, or the user's turn. */
async function loadPane($: $T): Promise<boolean> {
  if (!statePath) {
    // A missing uv or a broken toolkit must not start a process every few seconds.
    const now = await $.clock.now()
    if (now - whereTriedAt < WHERE_RETRY_MS) return false
    whereTriedAt = now
    statePath = ((await toolkit($, ['pane', 'where']))?.path as string | undefined) ?? null
    if (!statePath) return false
  }
  const pane = await readJson<PaneFile>($, statePath)
  const prev = (await read($, snap)).pane
  if (pane?.updated_at === prev?.updated_at && pane?.project === prev?.project) return false
  svgCache.clear() // pictures are re-read for the new state; old ones are dropped
  const views = await readJson<Views>($, pane?.views)
  const build = await readJson<Build>($, pane?.build)
  await update($, snap, s => ({ ...s, pane, views, build }))
  if (build?.mapping?.length) await update($, mapping, () => build.mapping!.map(m => m.slot))
  if (pane?.project !== prev?.project) await update($, viewKey, () => '045') // the angle is the hero shot
  if (!pane) return false
  const usersTurn = pane.todo?.who === 'user'
    && (prev?.todo?.who !== 'user' || prev?.todo?.text !== pane.todo.text)
  return pane.project !== prev?.project || pane.stage !== prev?.stage || usersTurn
}

/** Polls the printer; true when its state changed in a way the user should see (the toast moments). */
async function loadStatus($: $T): Promise<boolean> {
  lastStatusAt = await $.clock.now()
  const status = (await toolkit($, ['status'])) as PrinterStatus | null
  if (!status) return false // keep the last values; their age shows they are stale
  const prev = (await read($, snap)).status
  const message = toastFor(prev, status)
  if (message) $.ui.toast(message)
  const at = await $.clock.now()
  await update($, snap, s => ({ ...s, status, statusAt: at }))
  return !!message
}

/** Folds the model and the slots when a print starts and unfolds them when it ends; the user can toggle in between. */
async function autoCollapse($: $T): Promise<void> {
  const s = await read($, snap)
  const stage = stageOf(s.pane, s.status)
  if (stage === lastStage) return
  if (stage === 'printing') await update($, collapsed, () => ({ model: true, slots: true }))
  else if (lastStage === 'printing') await update($, collapsed, () => ({ model: false, slots: false }))
  lastStage = stage
}

/** Rows the surface measured (from the pane's last draw) and the rows last asked for. */
let surfaceRows: number | undefined
let askedRows: number | undefined

async function openPane($: $T): Promise<void> {
  paneOpened = true
  askedRows = paneRows(surfaceRows)
  await $.ui.open({ id: PANE, title: TITLE, rows: askedRows })
}

async function tick($: $T): Promise<void> {
  if (busy) return
  busy = true
  try {
    if (await loadPane($)) await openPane($)
    await checkSlicer($)
    const s = await read($, snap)
    const period = isRunning(s.status) ? STATUS_ACTIVE_MS : STATUS_IDLE_MS
    // Poll while a project is active too, so a finished print or an error pops the pane up.
    const watching = paneOpened || !!s.pane || isRunning(s.status)
    if (watching && (await $.clock.now()) - lastStatusAt >= period && (await loadStatus($))) await openPane($)
    await autoCollapse($)
  } finally {
    busy = false
  }
}

async function svgFor($: $T, s: Snapshot, key: string): Promise<string | null> {
  const file = s.views?.views[key]
  if (!file || !s.pane?.views) return null
  const path = `${dirOf(s.pane.views)}/${file}`
  const cacheKey = `${path}@${s.pane.updated_at}`
  if (!svgCache.has(cacheKey)) {
    try {
      svgCache.set(cacheKey, await $.fs.read(path))
    } catch {
      return null
    }
  }
  return svgCache.get(cacheKey) ?? null
}

function actions($: $T): Actions {
  const stopTurn = () => update($, autoTurn, () => false)
  return {
    rotate: dir => {
      void stopTurn()
      void update($, viewKey, k => nextView(k, dir))
    },
    setView: key => {
      void stopTurn()
      void update($, viewKey, () => key)
    },
    openSlicer: () => void openSlicer($),
    open3d: () => void (async () => {
      const url = (await read($, snap)).pane?.viewer_url
      if (!url?.startsWith('https://')) return
      try {
        const r = await $.process.run(['open', url], { timeoutMs: 15_000 })
        if (r.exitCode !== 0) $.ui.toast('לא הצלחתי לפתוח את הצופה')
      } catch {
        $.ui.toast('לא הצלחתי לפתוח את הצופה')
      }
    })(),
    useSlicer: () => void (async () => {
      const s = await read($, snap)
      if (s.pane) await $.prompt.submit({ text: useSlicerMessage(s.pane.project) })
    })(),
    toggleTurn: () => void update($, autoTurn, on => !on),
    togglePlate: () => void update($, plateClear, on => !on),
    chooseSlot: (tool, slot) => void update($, mapping, m => m.map((v, i) => (i === tool ? slot : v))),
    print: () => void sendPrint($),
    fix: error => void $.prompt.submit({ text: fixMessage(error) }),
    reply: text => void $.prompt.submit({ text }),
    toggleSection: section => void update($, collapsed, c => ({ ...c, [section]: !c[section] })),
  }
}

function projectPath(s: Snapshot): string | null {
  const project = s.build?.project
  if (!project || !s.pane) return null
  return project.startsWith('/') ? project : `${s.pane.project}/${project}`
}

async function mtime($: $T, path: string): Promise<number | null> {
  try {
    return (await $.fs.stat(path)).mtimeMs
  } catch {
    return null
  }
}

/** Notices a project saved in OrcaSlicer after the build (the same rule as the toolkit's build guard). */
async function checkSlicer($: $T): Promise<void> {
  const s = await read($, snap)
  const path = projectPath(s)
  let changed = false
  if (path && s.pane?.build) {
    const [project, build] = await Promise.all([mtime($, path), mtime($, s.pane.build)])
    changed = project !== null && build !== null && project > build + 1000
  }
  if (changed !== s.slicerChanged) await update($, snap, x => ({ ...x, slicerChanged: changed }))
}

/** Opens the build's OrcaSlicer project on this computer, for the user to adjust by hand. */
async function openSlicer($: $T): Promise<void> {
  const path = projectPath(await read($, snap))
  if (!path) return
  try {
    const r = await $.process.run(['open', '-a', 'OrcaSlicer', path], { timeoutMs: 15_000 })
    if (r.exitCode !== 0) $.ui.toast('לא הצלחתי לפתוח את OrcaSlicer')
  } catch {
    $.ui.toast('לא הצלחתי לפתוח את OrcaSlicer')
  }
}

async function sendPrint($: $T): Promise<void> {
  const s = await read($, snap)
  const pane = s.pane
  if (!pane || !s.build?.colours?.length) return
  if ((await read($, sentFor)) === pane.updated_at) return
  const chosen = await read($, mapping)
  const blocker = printBlocker(await read($, plateClear), chosen, s.status?.slots ?? [], s.slicerChanged)
  if (blocker) {
    $.ui.toast(blocker)
    return
  }
  await update($, sentFor, () => pane.updated_at)
  await $.prompt.submit({ text: printMessage(pane.project, s.build.colours, chosen) })
}

async function model($: $T): Promise<ViewModel> {
  const s = await read($, snap)
  const key = await read($, viewKey)
  const now = await $.clock.now()
  return {
    pane: s.pane,
    status: s.status,
    statusAgeS: s.statusAt ? Math.max(0, Math.round((now - s.statusAt) / 1000)) : null,
    views: s.views,
    build: s.build,
    svg: await svgFor($, s, key),
    viewKey: key,
    autoTurn: await read($, autoTurn),
    plateClear: await read($, plateClear),
    mapping: await read($, mapping),
    sent: !!s.pane && (await read($, sentFor)) === s.pane.updated_at,
    collapsed: await read($, collapsed),
    slicerChanged: s.slicerChanged,
    nowMs: now,
  }
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'print-pane', description: 'Open the print pane (הדפסה): status, model and Print' })
    $.clock.every(PANE_POLL_MS, () => void tick($))
    $.clock.every(TURN_MS, () => {
      void (async () => {
        const s = await read($, snap)
        if (paneOpened && s.views && (await read($, autoTurn)) && !(await read($, collapsed)).model)
          await update($, viewKey, k => nextView(k, 1))
      })()
    })
    return next(e)
  })

  on('command.run', { command: 'print-pane' }, async $ => {
    await loadPane($)
    await checkSlicer($)
    await openPane($)
    await loadStatus($)
    await autoCollapse($)
    return { text: 'חלונית ההדפסה פתוחה.' }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    // Once the surface says how tall it is, ask again for two thirds of it (an open of an open pane resizes it).
    if (e.viewport?.rows) {
      surfaceRows = e.viewport.rows
      if (paneRows(surfaceRows) !== askedRows) void openPane($)
    }
    const el = $.ui.resolve(e)
    const m = { ...(await model($)), compact: e.props.placement === 'inline', bodyColumns: e.props.bodyColumns }
    return e.props.placement === 'widget' ? drawWidget(el, m, actions($)) : drawPane(el, m, actions($))
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const s = await read($, snap)
    const text = bandText(s.pane, s.status)
    if (!text) return next(e)
    const { Text } = $.ui.resolve(e)
    return <Text dir="rtl">{text}</Text>
  })
}
