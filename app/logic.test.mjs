import assert from 'node:assert/strict'
import { test } from 'node:test'

import { HEARTBEAT_MS, STALE_MS, ageText, bridgeStep, merge, shouldWrite, statusDue, toolkitPath, viewOf } from './logic.js'

const NOW = Date.UTC(2026, 11, 3, 10, 0, 0)
const PRINTING = { reachable: true, state: 'printing', progress: 0.42, layer: 30, layers: 120, remaining_s: 3600,
  nozzle: [220, 220], bed: [55, 55], slots: [
    { slot: 1, colour: '#FFFFFF', material: 'PLA', has_filament: true },
    { slot: 2, colour: '#161616', material: 'PLA', has_filament: false },
  ], active_slot: 1 }
const DOC = { pane: { title: 'כובע', stage: 'printing', todo: { who: 'none', text: '' } }, build: null,
  status: PRINTING, status_at: NOW - 5000, bridge_at: NOW - 5000 }

test('constants', () => {
  assert.equal(STALE_MS, 120_000)
  assert.equal(HEARTBEAT_MS, 60_000)
})

test('toolkitPath picks the newest 3d-print entry', () => {
  const installed = { plugins: { '3d-print@3d-print': [
    { installPath: '/a/0.2.24', lastUpdated: '2026-12-01T00:00:00Z' },
    { installPath: '/a/0.2.25', lastUpdated: '2026-12-03T00:00:00Z' },
  ] } }
  assert.equal(toolkitPath(installed), '/a/0.2.25/toolkit')
  assert.equal(toolkitPath({ plugins: {} }), null)
  assert.equal(toolkitPath(null), null)
})

test('merge keeps the last status when the snapshot has none', () => {
  const next = merge(DOC, { pane: DOC.pane, build: null, status: null }, NOW)
  assert.deepEqual(next.status, PRINTING)
  assert.equal(next.status_at, DOC.status_at)
  assert.equal(next.bridge_at, NOW)
})

test('merge takes a new status and stamps it', () => {
  const next = merge(DOC, { pane: null, build: null, status: { reachable: false, state: 'offline' } }, NOW)
  assert.equal(next.status.reachable, false)
  assert.equal(next.status_at, NOW)
  assert.equal(next.pane, null)
})

test('shouldWrite: same content soon is skipped, heartbeat and changes are written', () => {
  const same = { ...DOC, bridge_at: DOC.bridge_at + 5000 }
  assert.equal(shouldWrite(DOC, same, DOC.bridge_at + 5000), false)
  assert.equal(shouldWrite(DOC, { ...same, bridge_at: DOC.bridge_at + 60_000 }, DOC.bridge_at + 60_000), true)
  assert.equal(shouldWrite(DOC, { ...same, status: { ...PRINTING, progress: 0.43 } }, DOC.bridge_at + 5000), true)
  assert.equal(shouldWrite(null, DOC, NOW), true)
})

test('statusDue: 10 s while printing, 60 s idle, now when never polled', () => {
  assert.equal(statusDue({ ...DOC, status_at: NOW - 9_000 }, NOW), false)
  assert.equal(statusDue({ ...DOC, status_at: NOW - 10_000 }, NOW), true)
  const idle = { ...DOC, status: { reachable: true, state: 'ready' } }
  assert.equal(statusDue({ ...idle, status_at: NOW - 30_000 }, NOW), false)
  assert.equal(statusDue({ ...idle, status_at: NOW - 60_000 }, NOW), true)
  assert.equal(statusDue(null, NOW), true)
})

test('viewOf: no doc and no project', () => {
  assert.equal(viewOf(null, NOW).empty, 'none')
  assert.equal(viewOf({ ...DOC, pane: null }, NOW).empty, 'no-project')
})

test('viewOf: a running print', () => {
  const v = viewOf(DOC, NOW)
  assert.equal(v.empty, null)
  assert.equal(v.title, 'כובע')
  assert.equal(v.stageLabel, 'הדפסה')
  assert.equal(v.stateText, 'מדפיסה')
  assert.equal(v.progress, 42)
  assert.equal(v.layerText, 'שכבה 30/120')
  assert.equal(v.remainingText, 'שעה')
  assert.equal(v.stale, false)
  assert.deepEqual(v.slots.map(s => [s.slot, s.active, s.empty]), [[1, true, false], [2, false, true]])
  assert.equal(v.todo.text, 'מדפיסה. אין מה לעשות כרגע.')
})

test('viewOf: unreachable printer', () => {
  const v = viewOf({ ...DOC, status: { reachable: false, state: 'offline' } }, NOW)
  assert.equal(v.stateText, 'המדפסת לא זמינה')
  assert.equal(v.progress, null)
})

test('viewOf: an old bridge write is stale', () => {
  const v = viewOf({ ...DOC, bridge_at: NOW - 3 * 60_000 }, NOW)
  assert.equal(v.stale, true)
  assert.match(v.ageText, /3/)
})

test('viewOf: a printer error becomes the user todo', () => {
  const v = viewOf({ ...DOC, status: { ...PRINTING, error: 'E0103' } }, NOW)
  assert.equal(v.todo.who, 'user')
  assert.match(v.todo.text, /E0103/)
  assert.equal(v.error, 'E0103')
})

test('ageText wording', () => {
  assert.equal(ageText(NOW - 4_000, NOW), 'עודכן עכשיו')
  assert.equal(ageText(NOW - 40_000, NOW), 'עודכן לפני 40 שניות')
  assert.equal(ageText(NOW - 3 * 60_000, NOW), 'עודכן לפני 3 דקות')
  assert.equal(ageText(NOW - 2 * 3_600_000, NOW), 'עודכן לפני 2 שעות')
})

test('viewOf: a stale doc never looks live', () => {
  const v = viewOf({ ...DOC, bridge_at: NOW - 3 * 3_600_000, status_at: NOW - 3 * 3_600_000 }, NOW)
  assert.equal(v.stale, true)
  assert.equal(v.remainingText, null)
  assert.equal(v.endsText, null)
  assert.equal(v.progressOld, true)
})

test('viewOf: the end time comes from when the printer was read, not from now', () => {
  const at = NOW - 60_000
  const a = viewOf({ ...DOC, status_at: at, bridge_at: NOW - 1000 }, NOW)
  const b = viewOf({ ...DOC, status_at: at, bridge_at: NOW - 1000 }, NOW + 50_000)
  assert.equal(a.endsText, b.endsText)
})

test('bridgeStep: an unchanged reading is not written, and the printer is not polled again at once', () => {
  let state = { last: null, written: null }
  let step = bridgeStep(state, { pane: DOC.pane, build: null, status: PRINTING }, NOW)
  assert.ok(step.write)
  state = step.state
  step = bridgeStep(state, { pane: DOC.pane, build: null, status: { ...PRINTING } }, NOW + 10_000)
  assert.equal(step.write, null)
  assert.equal(statusDue(step.state.last, NOW + 15_000), false)
  assert.equal(statusDue(step.state.last, NOW + 20_000), true)
})
