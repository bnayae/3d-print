// The 3d-print plugin's hooks module: the "הדפסה" pane beside the chat, a band above the
// prompt while printing, toasts on state changes, and Hebrew replies drawn right to left.
//
// It never commands the printer. It reads two things through the toolkit (`3dp pane where`,
// `3dp status`) and the files the skills write (pane.json, build.json), and it
// talks back to Claude only by submitting a chat message ($.prompt.submit), which Claude
// handles like a typed one, with its own checks.

import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { PaneFile, PrinterStatus, Snapshot } from '../types'
import { drawPane, drawWidget } from './draw'
import type { Actions, ViewModel } from './draw'
import { drawReply, hasHebrew } from './rtl'
import { bandText, fixMessage, isRunning, solidcraftMessage, toastFor } from './logic'

type $T = EngineInterface

const PANE = 'print'
const TITLE = 'הדפסה'
const PANE_POLL_MS = 3000
const STATUS_ACTIVE_MS = 10_000
const STATUS_IDLE_MS = 60_000

const EMPTY: Snapshot = { pane: null, status: null, statusAt: 0 }
const snap = atom({ plugin: '3d-print', key: 'snap' } as const, EMPTY)

// Per load: the state file's path and timer bookkeeping.
let statePath: string | null = null
let whereTriedAt = -Infinity
const WHERE_RETRY_MS = 60_000
let paneOpened = false
let lastStatusAt = 0
let busy = false
// The הדפסה app's URL, asked once per load (it changes only when the app is published).
let appUrl: string | null = null
let appAsked = false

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

/** Re-reads pane.json; true when it is worth showing the pane: a new project or stage. */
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
  await update($, snap, s => ({ ...s, pane }))
  if (!pane) return false
  return pane.project !== prev?.project || pane.stage !== prev?.stage
}

async function loadAppUrl($: $T): Promise<void> {
  if (appAsked) return
  appAsked = true
  const url = (await toolkit($, ['app', 'where']))?.url
  appUrl = typeof url === 'string' && url.startsWith('https://') ? url : null
}

/** Opens the installed הדפסה app, or its page in the browser when it isn't installed. */
async function openApp($: $T): Promise<void> {
  if (!appUrl) return
  try {
    const app = await $.process.run(['open', '-a', 'הדפסה'], { timeoutMs: 15_000 })
    if (app.exitCode === 0) return
    const r = await $.process.run(['open', appUrl], { timeoutMs: 15_000 })
    if (r.exitCode !== 0) $.ui.toast('לא הצלחתי לפתוח את האפליקציה')
  } catch {
    $.ui.toast('לא הצלחתי לפתוח את האפליקציה')
  }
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

async function openPane($: $T): Promise<void> {
  paneOpened = true
  await loadAppUrl($)
  await $.ui.open({ id: PANE, title: TITLE })
}

async function tick($: $T): Promise<void> {
  if (busy) return
  busy = true
  try {
    if (await loadPane($)) await openPane($)
    const s = await read($, snap)
    const period = isRunning(s.status) ? STATUS_ACTIVE_MS : STATUS_IDLE_MS
    // Poll while a project is active too, so a finished print or an error pops the pane up.
    const watching = paneOpened || !!s.pane || isRunning(s.status)
    if (watching && (await $.clock.now()) - lastStatusAt >= period && (await loadStatus($))) await openPane($)
  } finally {
    busy = false
  }
}

function actions($: $T): Actions {
  return {
    openApp: () => void openApp($),
    openSolidcraft: () => void (async () => {
      const s = await read($, snap)
      if (s.pane) await $.prompt.submit({ text: solidcraftMessage(s.pane.project) })
    })(),
    fix: error => void $.prompt.submit({ text: fixMessage(error) }),
  }
}

async function model($: $T): Promise<ViewModel> {
  const s = await read($, snap)
  const now = await $.clock.now()
  return {
    pane: s.pane,
    status: s.status,
    statusAgeS: s.statusAt ? Math.max(0, Math.round((now - s.statusAt) / 1000)) : null,
    appUrl,
    nowMs: now,
  }
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'print-pane', description: 'Open the print pane (הדפסה): print status and SolidCraft' })
    $.clock.every(PANE_POLL_MS, () => void tick($))
    return next(e)
  })

  on('command.run', { command: 'print-pane' }, async $ => {
    await loadAppUrl($)
    await loadPane($)
    await openPane($)
    await loadStatus($)
    return { text: 'חלונית ההדפסה פתוחה.' }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const el = $.ui.resolve(e)
    const m = await model($)
    return e.props.placement === 'widget' ? drawWidget(el, m) : drawPane(el, m, actions($))
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const s = await read($, snap)
    const text = bandText(s.pane, s.status)
    if (!text) return next(e)
    const { Text } = $.ui.resolve(e)
    return <Text dir="rtl">{text}</Text>
  })

  // The chat aligns every paragraph left; a reply that holds Hebrew is redrawn right to left.
  on('ui.render', { component: 'AssistantMessage' }, async ($, e, next) => {
    if (!hasHebrew(e.props.text)) return next(e)
    return drawReply($.ui.resolve(e), e.props.text)
  })
}
