import { expect, test } from 'claude-code/testing'

import { blocks, lead, spans } from './rtl'

const REPLY = {
  plugin: '3d-print',
  component: 'AssistantMessage',
} as const

test('Hebrew lines become RTL rows; code, English and tables stay markdown', () => {
  const b = blocks('שלום **עולם**\n\nEnglish line\n```\ncode שלום\n```\n- ‏פריט\n| עמודה | ערך |\n|---|---|')
  expect(b.map(x => x.kind)).toEqual(['rtl', 'gap', 'md', 'md', 'rtl', 'md'])
  expect((b[4] as { text: string }).text).toBe('- פריט')
  expect((b[5] as { text: string }).text).toBe('| עמודה | ערך |\n|---|---|')
})

test('inline spans and list markers', () => {
  expect(spans('זמן **5:31** קובץ `a.gcode`').map(s => s.t)).toEqual(['plain', 'bold', 'plain', 'code'])
  expect(lead('- **חומר:** 244 גרם').prefix).toBe('• ')
  expect(lead('2. שלב').prefix).toBe('2. ')
  expect(lead('## כותרת').heading).toBe(true)
})

test('a Hebrew reply is drawn right to left, an English one is left alone', async $ => {
  for (const surface of ['vscode', 'desktop', 'terminal'] as const) {
    const he = await $.ui.mount({ ...REPLY, surface, props: { text: 'ההדפסה מוכנה.\n\n- נשאר: 5:31 שעות' } as never })
    const row = await he.find({ type: 'Text', text: /ההדפסה מוכנה/ })
    expect(row?.props.dir).toBe('rtl')
    await he.unmount()
  }
  const en = await $.ui.mount({ ...REPLY, surface: 'vscode', props: { text: 'All done.' } as never })
  expect(await en.find({ type: 'Text', text: /All done/ })).toBeUndefined()
  await en.unmount()
})
