// Hebrew replies, right to left. The chat panels align every paragraph left whatever the
// text says, so a reply that holds Hebrew is redrawn: each Hebrew line becomes its own row
// with dir="rtl" (flush right), while code blocks, tables and English lines stay markdown.
// Inline **bold**, `code` and links are kept inside the Hebrew rows.

import type { EngineInterface } from 'claude-code'

// Hebrew letters and the Hebrew presentation forms.
const HEBREW = /[֐-׿יִ-ﭏ]/
// Invisible direction marks: the chat shows them as literal text, so drop them.
const MARKS = /[‎‏‪-‮⁦-⁩]/g
const FENCE = /^\s*```/
const TABLE_ROW = /^\s*\|/

export type Block =
  | { kind: 'md'; text: string } // left as markdown (code, tables, English)
  | { kind: 'rtl'; text: string } // one Hebrew line, drawn right to left
  | { kind: 'gap' }

export const hasHebrew = (text: string): boolean => HEBREW.test(text)

// Splits a reply into blocks: fenced code and table rows stay markdown, every other line
// that holds Hebrew becomes its own right-to-left row, the rest is grouped as markdown.
export function blocks(text: string): Block[] {
  const out: Block[] = []
  let md: string[] = []
  let fence: string[] | null = null
  const flush = () => {
    if (md.length) out.push({ kind: 'md', text: md.join('\n') })
    md = []
  }
  for (const raw of text.split('\n')) {
    const line = raw.replace(MARKS, '')
    if (fence) {
      fence.push(line)
      if (FENCE.test(line)) {
        out.push({ kind: 'md', text: fence.join('\n') })
        fence = null
      }
      continue
    }
    if (FENCE.test(line)) {
      flush()
      fence = [line]
      continue
    }
    if (line.trim() === '') {
      flush()
      if (out.length && out[out.length - 1]?.kind !== 'gap') out.push({ kind: 'gap' })
      continue
    }
    if (HEBREW.test(line) && !TABLE_ROW.test(line)) {
      flush()
      out.push({ kind: 'rtl', text: line })
    } else {
      md.push(line)
    }
  }
  if (fence) out.push({ kind: 'md', text: fence.join('\n') })
  flush()
  while (out.length && out[out.length - 1]?.kind === 'gap') out.pop()
  return out
}

export type Span = { t: 'plain' | 'bold' | 'code' | 'url'; text: string; href?: string }

// Inline markdown inside one Hebrew line: **bold**, `code`, [label](url), bare https URLs.
export function spans(line: string): Span[] {
  const re = /\*\*(.+?)\*\*|`([^`]+)`|\[([^\]]+)\]\((https?:[^)\s]+)\)|(https:\/\/[^\s)]+)/g
  const out: Span[] = []
  let at = 0
  for (const m of line.matchAll(re)) {
    if (m.index! > at) out.push({ t: 'plain', text: line.slice(at, m.index) })
    if (m[1] !== undefined) out.push({ t: 'bold', text: m[1] })
    else if (m[2] !== undefined) out.push({ t: 'code', text: m[2] })
    else if (m[3] !== undefined) out.push({ t: 'url', text: m[3], href: m[4] ?? '' })
    else out.push({ t: 'url', text: m[5] ?? '', href: m[5] ?? '' })
    at = m.index! + m[0].length
  }
  if (at < line.length) out.push({ t: 'plain', text: line.slice(at) })
  return out
}

// A Hebrew line's list, quote or heading marker, turned into what it draws as.
export function lead(line: string): { prefix: string; body: string; heading: boolean; indent: number } {
  const indent = Math.floor((line.match(/^\s*/)?.[0].length ?? 0) / 2)
  const s = line.trim()
  const h = s.match(/^#{1,6}\s+(.*)$/)
  if (h) return { prefix: '', body: h[1] ?? '', heading: true, indent: 0 }
  const b = s.match(/^[-*+]\s+(.*)$/)
  if (b) return { prefix: '• ', body: b[1] ?? '', heading: false, indent }
  const n = s.match(/^(\d+)[.)]\s+(.*)$/)
  if (n) return { prefix: `${n[1]}. `, body: n[2] ?? '', heading: false, indent }
  const q = s.match(/^>\s?(.*)$/)
  if (q) return { prefix: '│ ', body: q[1] ?? '', heading: false, indent }
  return { prefix: '', body: s, heading: false, indent }
}

type Elements = ReturnType<EngineInterface['ui']['resolve']>

// Draws a reply's text as rows: Hebrew lines right to left, the rest as markdown.
export function drawReply({ Box, Text, Link, Markdown }: Elements, text: string) {
  const rows = blocks(text).map((b, i) => {
    if (b.kind === 'gap') return <Text key={`g${i}`}> </Text>
    if (b.kind === 'md') return <Markdown key={`m${i}`} text={b.text} />
    const { prefix, body, heading, indent } = lead(b.text)
    const parts = spans(body).map((s, j) => {
      if (s.t === 'bold') return <Text key={`b${j}`} weight="bold">{s.text}</Text>
      if (s.t === 'code') return <Text key={`c${j}`} mono>{s.text}</Text>
      if (s.t === 'url') return <Link key={`l${j}`} href={s.href!}>{s.text}</Link>
      return s.text
    })
    return (
      <Text key={`r${i}`} dir="rtl" weight={heading ? 'bold' : undefined} size={heading ? 'heading' : undefined}>
        {' '.repeat(indent * 3)}
        {prefix}
        {parts}
      </Text>
    )
  })
  return <Box flexDirection="column">{rows}</Box>
}
