// What the result page shows, built from the debate, its stored events and `result.get`
// (`debate-result/1`, design 11 section 8, design 32 section 7.6). An imported archive (ruling F29)
// has no result row: its verdict and the judge's text live in its `debate.imported` event.
import type { Debate, DebateEvent, Result, SeatOut } from '../../api/debates'
import { parseObligations, type Obligation } from '../../components/ledgerModel'

export interface Source {
  url: string
  title: string
}

export type Entry =
  | {
      kind: 'speech'
      seq: number
      round: number | null
      stage: string
      seat: SeatOut | null
      speaker: string
      text: string
      sources: Source[]
      ledgerParse: string
      claimLabels: string[]
      replyClaims: string[]
      obligations: Obligation[]
    }
  | { kind: 'failed'; seq: number; round: number | null; seat: SeatOut | null; speaker: string; code: string }
  | { kind: 'message'; seq: number; id: string; sender: string; messageKind: string; target: SeatOut | null; text: string }
  | { kind: 'system'; seq: number; key: string; round: number | null; count?: number }

export interface Verdict {
  decided: boolean
  recommendation: string | null
  confidence: number | null
  claims: string[]
  /** The code of why there is no synthesis (`STOPPED`, `JUDGE_ABSENT`, ...), else null. */
  reason: string | null
  /** The judge's own prose (`synthesis.text`), or an imported archive's conclusion. */
  text: string
  blindSpots: string[]
}

/** System lines of the transcript: one per event type, by its catalogue key `report.event.*`. */
const SYSTEM: Record<string, string> = {
  'debate.queued': 'queued',
  'debate.started': 'started',
  'debate.resumed': 'resumed',
  'round.started': 'round',
  'control.paused': 'paused',
  'control.resumed': 'resumed_by_host',
  'control.stop_requested': 'stop_requested',
  'debate.completed': 'completed',
  'memory.recalled': 'memory_recalled',
  'memory.published': 'memory_published',
}

const text = (value: unknown) => (typeof value === 'string' ? value : '')
/** A source's title as the text of a Markdown link: one line, its backslashes and brackets written
 * escaped, so a title a seat wrote cannot close the link and open one of its own with another
 * address (ADSEC-2; the server's export does the same, agents_debate/faces/export.py). */
export const linkText = (value: string) => value.replace(/\s+/g, ' ').replace(/([[\]\\])/g, '\\$1')
/** An address a seat wrote, as Markdown text: one line, and the characters that could end its link
 * or start one of its own percent-encoded, so it is read as the address and nothing more (ADFIX-1;
 * the server's writers do the same, agents_debate/protocol/result.py). */
export const urlText = (url: string) =>
  url.replace(/\s+/g, ' ').replace(/[ ()[\]\\|]/g, (c) => `%${c.charCodeAt(0).toString(16).toUpperCase()}`)
/** The stage words the catalogue has; the engine's counter and additional stages are rebuttals. */
export const STAGES: Record<string, string> = {
  opening: 'opening',
  cross_exam: 'cross_examination',
  cross_examination: 'cross_examination',
  rebuttal: 'rebuttal',
  counter: 'rebuttal',
  additional: 'rebuttal',
  closing: 'closing',
}

function sources(value: unknown): Source[] {
  if (!Array.isArray(value)) return []
  return value.flatMap((item) => {
    const url = text((item as Record<string, unknown>)?.url)
    return /^https?:\/\//i.test(url) ? [{ url, title: text((item as Record<string, unknown>).title) || url }] : []
  })
}

export function transcript(debate: Debate, events: DebateEvent[]): Entry[] {
  const seats = new Map(debate.seats.map((seat) => [seat.id, seat]))
  const byName = new Map(debate.seats.map((seat) => [seat.name, seat]))
  const out: Entry[] = []
  for (const event of events) {
    const p = event.payload
    const seat = (event.seatId && seats.get(event.seatId)) || null
    if (event.type === 'speech.accepted' || event.type === 'speech.imported') {
      const who = seat ?? byName.get(text(p.speaker)) ?? null
      const footer = p.footer as Record<string, unknown> | undefined
      const ledgerMeta = p.ledger as Record<string, unknown> | undefined
      const replyClaims = Array.isArray(footer?.replies)
        ? (footer.replies as Record<string, unknown>[]).map((r) => text(r?.claim)).filter(Boolean)
        : []
      const src = sources(p.evidence ?? p.resources)
      out.push({
        kind: 'speech',
        seq: event.seq,
        round: event.round,
        stage: STAGES[text(p.stage)] ?? '',
        seat: who,
        speaker: who?.name ?? text(p.speaker),
        text: text(p.text),
        sources: src,
        ledgerParse: text(p.ledgerParse),
        claimLabels: [],
        replyClaims,
        obligations: parseObligations(ledgerMeta?.obligations),
      })
    } else if (event.type === 'claim.added') {
      const label = text(p.label)
      const prev = [...out].reverse().find((e) => e.kind === 'speech')
      if (label && prev && prev.kind === 'speech' && !prev.claimLabels.includes(label)) {
        prev.claimLabels.push(label)
      }
    } else if (event.type === 'reply.added') {
      const label = text(p.claim)
      const prev = [...out].reverse().find((e) => e.kind === 'speech')
      if (label && prev && prev.kind === 'speech' && !prev.replyClaims.includes(label)) {
        prev.replyClaims.push(label)
      }
    } else if (event.type === 'speech.failed') {
      out.push({ kind: 'failed', seq: event.seq, round: event.round, seat, speaker: seat?.name ?? '', code: text(p.code) })
    } else if (event.type === 'intervention.posted') {
      const target = seats.get(text(p.targetSeatId)) ?? null
      out.push({
        kind: 'message',
        seq: event.seq,
        id: text(p.interventionId),
        sender: text(p.sender),
        messageKind: text(p.kind),
        target,
        text: text(p.text),
      })
    } else if (event.type === 'memory.recalled') {
      // What memory did is the event's own status: a recall that matched nothing, or failed, must not
      // read as one that gave the debaters earlier findings.
      const p = (event.payload ?? {}) as Record<string, unknown>
      const status = p.status === 'ok' || p.status === 'failed' ? p.status : 'none'
      const count = Array.isArray(p.lines) ? p.lines.length : 0
      const key =
        status === 'none' ? 'memory_recalled_none' : status === 'failed' ? 'memory_recalled_failed' : count ? 'memory_recalled_count' : 'memory_recalled'
      out.push({ kind: 'system', seq: event.seq, key, round: event.round, ...(count ? { count } : {}) })
    } else if (SYSTEM[event.type]) {
      out.push({ kind: 'system', seq: event.seq, key: SYSTEM[event.type], round: event.round })
    }
  }
  return out
}

function spots(value: unknown): string[] {
  if (!Array.isArray(value)) return []
  return value.map((spot) => (typeof spot === 'string' ? spot : text((spot as Record<string, unknown>)?.text))).filter(Boolean)
}

/** The verdict of a debate: from `result.get`, or from an imported archive's first event. */
export function verdict(result: Result | null, events: DebateEvent[]): Verdict | null {
  const imported = events.find((event) => event.type === 'debate.imported')?.payload
  const synthesis = (result?.synthesis ?? imported?.synthesis ?? null) as Record<string, unknown> | null
  if (!result && !imported) return null
  const decided = synthesis?.decided === true && Boolean(text(synthesis.recommendation)) // a verdict states something
  const conclusion = imported?.conclusion as Record<string, unknown> | null | undefined
  const confidence = synthesis?.confidence
  const synText = text(synthesis?.text)
  const bodyText = result
    ? synText || (result.schema === 'debate-result/1' ? '' : text(result.markdown))
    : text(conclusion?.content)
  return {
    decided,
    recommendation: decided ? text(synthesis?.recommendation) || null : null,
    confidence: decided && typeof confidence === 'number' ? confidence : null,
    claims: Array.isArray(synthesis?.decisiveClaims) ? (synthesis.decisiveClaims as unknown[]).map(text).filter(Boolean) : [],
    reason: decided ? null : text(synthesis?.reason) || (imported ? null : 'JUDGE_ABSENT'),
    text: bodyText,
    blindSpots: spots(imported?.blindSpots),
  }
}

/** Low, medium or high: under 0.4, 0.4 to under 0.75, 0.75 and over (design 32 section 7.6). */
export function confidenceLevel(value: number): 'low' | 'medium' | 'high' {
  return value >= 0.75 ? 'high' : value >= 0.4 ? 'medium' : 'low'
}

/** `<topic-slug>-<date>.<ext>`: Latin letters, digits and Han characters, joined by dashes. */
export function fileName(topic: string, when: string, ext: string): string {
  const slug = topic.toLowerCase().replace(/[^a-z0-9一-鿿]+/g, '-').replace(/^-|-$/g, '').slice(0, 60) || 'debate'
  return `${slug}-${when.slice(0, 10)}.${ext}`
}

/** Markdown exports write an image and every tag as text, never as something a viewer would load
 * (design 12 section 5): speech, message and result text are untrusted, and a viewer of the file
 * must fetch nothing from them. The `!` gets one backslash; an `![` the server already wrote this
 * way is left as it is, since a second backslash would make the image live again. Every tag-shaped
 * `<` (a letter, `/` or `!` after it) is text, as the server's `no_images` writes it: there is no
 * list of image tags, because `<video>`, `<svg>`, `<iframe>` and a `style` attribute fetch as
 * `<img>` does (I-054), and harmless markup then shows as typed in the file. */
export const noImages = (value: string) => {
  let out = ''
  let last = 0
  for (let at = value.indexOf('![', last); at >= 0; at = value.indexOf('![', at + 2)) {
    let run = at
    while (run > last && value[run - 1] === '\\') run--
    if ((at - run) % 2) continue // one backslash turns the `!` into a character: not an image
    out += `${value.slice(last, at)}\\`
    last = at
  }
  return `${out}${value.slice(last)}`.replace(/<(?=[a-z/!])/gi, '&lt;')
}

/** The Markdown export for imported archives or debates without `debate-result/1` markdown. */
export function toMarkdown(debate: Debate, found: Verdict | null, entries: Entry[], label: (key: string) => string): string {
  const parts = [`# ${debate.topic}`, `${label('status')}: ${label(`status_${debate.status}`)}`]
  if (debate.brief) parts.push(debate.brief)
  if (found?.recommendation) parts.push(`## ${label('verdict')}`, found.recommendation)
  if (found?.text) parts.push(`## ${label('judge_text')}`, found.text)
  parts.push(`## ${label('transcript')}`)
  for (const entry of entries) {
    if (entry.kind === 'speech') {
      parts.push(`### ${entry.speaker}${entry.round ? ` (${label('round')} ${entry.round})` : ''}`, entry.text)
      parts.push(...entry.sources.map((source) => `- [${linkText(source.title)}](${urlText(source.url)})`))
    } else if (entry.kind === 'message') parts.push(`> ${entry.sender}: ${entry.text}`)
  }
  return `${noImages(parts.join('\n\n'))}\n`
}

/** Markdown export reusing `debate-result/1`'s canonical markdown or structured fields. */
export function resultMarkdown(
  debate: Debate,
  result: Result | null,
  found: Verdict | null,
  entries: Entry[],
  label: (key: string) => string,
): string {
  if (result?.markdown?.trim()) return noImages(result.markdown)
  if (!result) return toMarkdown(debate, found, entries, label)
  const parts = [`# ${result.topic || debate.topic}`, `${label('status')}: ${label(`status_${debate.status}`)}`]
  if (found?.recommendation) parts.push(`## ${label('verdict')}`, found.recommendation)
  if (found?.text) parts.push(`## ${label('judge_text')}`, found.text)
  if (result.positions?.length) {
    parts.push(
      `## ${label('positions')}`,
      result.positions.map((p) => `- ${p.seat} (${p.stance}): ${p.position}`).join('\n'),
    )
  }
  const allClaims = [
    ...(result.agreed ?? []).map((c) => `- [agreed] ${c.label} (${c.seat}): ${c.text}`),
    ...(result.contested ?? []).map((c) => `- [contested] ${c.label} (${c.seat}): ${c.text}`),
    ...(result.unansweredAttacks ?? []).map((c) => `- [unanswered] ${c.label} (${c.seat}): ${c.text}`),
    ...(result.unexamined ?? []).map((c) => `- [open] ${c.label} (${c.seat}): ${c.text}`),
    ...(result.conceded ?? []).map((c) => `- [conceded] ${c.label} (${c.seat}): ${c.text}`),
  ]
  if (allClaims.length) parts.push(`## ${label('claims')}`, allClaims.join('\n'))
  if (result.evidence?.length) {
    parts.push(
      `## ${label('evidence')}`,
      result.evidence
        .map((s) => `- ${s.id}: ${s.title ? linkText(s.title) : urlText(s.url)} (${urlText(s.url)})`)
        .join('\n'),
    )
  }
  if (result.openQuestions?.length) {
    parts.push(
      `## ${label('open_questions')}`,
      result.openQuestions.map((q) => `- ${q.label} (${q.status}): ${q.text}`).join('\n'),
    )
  }
  if (result.blindSpots?.length) {
    parts.push(
      `## ${label('blind_spots')}`,
      result.blindSpots.map((b) => `- [${b.source}] ${b.text}`).join('\n'),
    )
  }
  if (result.dissent?.length) {
    parts.push(
      `## ${label('dissent')}`,
      result.dissent.map((d) => `- ${d.seat}: ${d.position ?? ''}`).join('\n'),
    )
  }
  return `${noImages(parts.join('\n\n'))}\n`
}
