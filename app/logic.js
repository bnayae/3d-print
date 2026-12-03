// The הדפסה app's pure logic: no DOM, no `claude`, so it is easy to test (node --test app/*.test.mjs).
// Labels and wording follow the print pane's (hooks/logic.ts).

export const STALE_MS = 120_000
export const HEARTBEAT_MS = 60_000
const STATUS_RUNNING_MS = 10_000
const STATUS_IDLE_MS = 60_000

const STAGE_LABELS = {
  idea: 'רעיון', model: 'מודל', size: 'גודל', slice: 'חיתוך', ready: 'מוכן להדפסה', printing: 'הדפסה', feedback: 'משוב',
}
export const STAGES = Object.keys(STAGE_LABELS)
const STATE_LABELS = {
  ready: 'מוכנה', printing: 'מדפיסה', paused: 'מושהית', completed: 'ההדפסה הסתיימה', cancelled: 'ההדפסה בוטלה',
  error: 'שגיאה', busy: 'עסוקה', unknown: 'לא ידוע',
}
const RUNNING = new Set(['printing', 'paused'])

const isRunning = status => !!status?.reachable && RUNNING.has(status.state)

/** The 3d-print toolkit folder from ~/.claude/plugins/installed_plugins.json: the newest install. */
export function toolkitPath(installed) {
  const entries = installed?.plugins?.['3d-print@3d-print']
  if (!Array.isArray(entries) || !entries.length) return null
  const newest = [...entries].sort((a, b) => String(b.lastUpdated ?? '').localeCompare(String(a.lastUpdated ?? '')))[0]
  return newest?.installPath ? `${newest.installPath}/toolkit` : null
}

/** The next db doc from the last one and a `3dp app snapshot`; a snapshot without status keeps the last one. */
export function merge(prevDoc, snap, nowMs) {
  const fresh = snap.status != null
  return {
    pane: snap.pane ?? null,
    build: snap.build ?? null,
    status: fresh ? snap.status : prevDoc?.status ?? null,
    status_at: fresh ? nowMs : prevDoc?.status_at ?? null,
    bridge_at: nowMs,
  }
}

const content = doc => JSON.stringify({ ...doc, bridge_at: undefined, status_at: undefined, status: doc.status && { ...doc.status, checked_at: undefined } })

/** Write when what is shown changed, or as a heartbeat so other copies know the Mac app is alive. */
export function shouldWrite(prevDoc, nextDoc, nowMs) {
  if (!prevDoc) return true
  if (content(prevDoc) !== content(nextDoc)) return true
  return nowMs - (prevDoc.bridge_at ?? 0) >= HEARTBEAT_MS
}

/** One bridge tick: the latest reading always moves on (so the printer isn't polled again at once);
 *  `write` is the doc to save, or null when it would repeat the last saved one before the heartbeat. */
export function bridgeStep(state, snap, nowMs) {
  const last = merge(state.last, snap, nowMs)
  const write = shouldWrite(state.written, last, nowMs) ? last : null
  return { state: { last, written: write ?? state.written }, write }
}

/** Poll the printer every 10 s while a print runs, every 60 s otherwise. */
export function statusDue(doc, nowMs) {
  if (!doc?.status_at) return true
  return nowMs - doc.status_at >= (isRunning(doc.status) ? STATUS_RUNNING_MS : STATUS_IDLE_MS)
}

function formatMinutes(seconds) {
  const m = Math.max(1, Math.round(seconds / 60))
  if (m < 60) return `${m} דק׳`
  const h = Math.floor(m / 60)
  const rest = m % 60
  const hours = h === 1 ? 'שעה' : h === 2 ? 'שעתיים' : `${h} שעות`
  return rest ? `${hours} ו-${rest} דק׳` : hours
}

function endsAt(nowMs, remainingS) {
  const d = new Date(nowMs + remainingS * 1000)
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

/** How old the Mac app's last update is, in words. */
export function ageText(bridgeAt, nowMs) {
  const s = Math.max(0, Math.round((nowMs - bridgeAt) / 1000))
  if (s < 10) return 'עודכן עכשיו'
  if (s < 60) return `עודכן לפני ${s} שניות`
  const m = Math.round(s / 60)
  if (m < 60) return m === 1 ? 'עודכן לפני דקה' : `עודכן לפני ${m} דקות`
  const h = Math.round(m / 60)
  return h === 1 ? 'עודכן לפני שעה' : `עודכן לפני ${h} שעות`
}

function todoOf(pane, status) {
  if (status?.reachable && status.error)
    return { who: 'user', text: `יש שגיאה במדפסת (${status.error}). אפשר לבקש מ-Claude בצ׳אט לתקן.` }
  if (status?.reachable && status.state === 'printing' && !pane?.todo?.text)
    return { who: 'none', text: 'מדפיסה. אין מה לעשות כרגע.' }
  return pane?.todo?.text ? pane.todo : null
}

function stateText(status) {
  if (!status) return 'אין עדיין מצב מדפסת'
  if (!status.reachable) return 'המדפסת לא זמינה'
  return STATE_LABELS[status.state] ?? STATE_LABELS.unknown
}

const temp = t => (Array.isArray(t) ? `${Math.round(t[0])}°${t[1] ? ` / ${Math.round(t[1])}°` : ''}` : null)

/** What the page draws from the db doc. Slots come in slot order; the page lays them out right to left. */
export function viewOf(doc, nowMs) {
  if (!doc) return { empty: 'none' }
  const { pane, status } = doc
  const running = isRunning(status)
  const reach = !!status?.reachable
  const stage = running ? 'printing' : pane?.stage ?? 'idea'
  const stale = !doc.bridge_at || nowMs - doc.bridge_at > STALE_MS
  const live = running && !stale
  const progress = reach && typeof status.progress === 'number' && (running || status.state === 'completed')
    ? Math.round(status.progress * 100) : null
  return {
    empty: pane ? null : 'no-project',
    title: pane?.title ?? '',
    stage,
    stageLabel: STAGE_LABELS[stage] ?? stage,
    todo: todoOf(pane, status),
    viewerUrl: typeof pane?.viewer_url === 'string' && pane.viewer_url.startsWith('https://') ? pane.viewer_url : null,
    stateText: stateText(status),
    running,
    progress,
    /** The progress is from the last reading before the Mac app stopped updating. */
    progressOld: stale && progress != null,
    layerText: running && status.layer != null && status.layers != null ? `שכבה ${status.layer}/${status.layers}` : null,
    remainingText: live && status.remaining_s != null ? formatMinutes(status.remaining_s) : null,
    endsText: live && status.remaining_s != null ? endsAt(doc.status_at ?? nowMs, status.remaining_s) : null,
    temps: reach ? { nozzle: temp(status.nozzle), bed: temp(status.bed) } : null,
    slots: reach ? (status.slots ?? []).map(s => ({
      slot: s.slot, colour: /^#[0-9a-fA-F]{6}$/.test(s.colour ?? '') ? s.colour : '#888888', material: s.material ?? '',
      active: s.slot === status.active_slot, empty: !s.has_filament,
    })) : [],
    error: reach && status.error ? String(status.error) : null,
    ageText: doc.bridge_at ? ageText(doc.bridge_at, nowMs) : '',
    stale,
  }
}
