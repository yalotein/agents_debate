// What the result page shows, built from what the service returns today (design 32 section 7.6):
// the debate, its stored events and `result.get`. An imported archive (ruling F29) has no result row:
// its verdict and the judge's text are in the `debate.imported` event. Wave 7 replaces the verdict
// part with the `debate-result/1` document; the transcript stays.
import type { Debate, DebateEvent, Result, SeatOut } from '../../api/debates'

export interface Source {
  url: string
  title: string
}

export type Entry =
  | { kind: 'speech'; seq: number; round: number | null; stage: string; seat: SeatOut | null; speaker: string; text: string; sources: Source[] }
  | { kind: 'failed'; seq: number; round: number | null; seat: SeatOut | null; speaker: string; code: string }
  | { kind: 'message'; seq: number; id: string; sender: string; messageKind: string; target: SeatOut | null; text: string }
  | { kind: 'system'; seq: number; key: string; round: number | null }

export interface Verdict {
  decided: boolean
  recommendation: string | null
  confidence: number | null
  claims: string[]
  /** The code of why there is no synthesis (`STOPPED`, `JUDGE_ABSENT`, ...), else null. */
  reason: string | null
  /** The judge's own text: `result.markdown`, or an imported archive's conclusion. */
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
}

const text = (value: unknown) => (typeof value === 'string' ? value : '')
/** The stage words the catalogue has; the engine's counter and additional stages are rebuttals. */
export const STAGES: Record<string, string> = {
  opening: 'opening', cross_exam: 'cross_examination', cross_examination: 'cross_examination', rebuttal: 'rebuttal',
  counter: 'rebuttal', additional: 'rebuttal', closing: 'closing',
}

function sources(value: unknown): Source[] {
  if (!Array.isArray(value)) return []
  return value.flatMap((item) => {
    const url = text((item as Record<string, unknown>)?.url)
    return /^https?:\/\//.test(url) ? [{ url, title: text((item as Record<string, unknown>).title) || url }] : []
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
      out.push({
        kind: 'speech', seq: event.seq, round: event.round, stage: STAGES[text(p.stage)] ?? '', seat: who,
        speaker: who?.name ?? text(p.speaker), text: text(p.text), sources: sources(p.resources),
      })
    } else if (event.type === 'speech.failed') {
      out.push({ kind: 'failed', seq: event.seq, round: event.round, seat, speaker: seat?.name ?? '', code: text(p.code) })
    } else if (event.type === 'intervention.posted') {
      const target = seats.get(text(p.targetSeatId)) ?? null
      out.push({ kind: 'message', seq: event.seq, id: text(p.interventionId), sender: text(p.sender), messageKind: text(p.kind), target, text: text(p.text) })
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
  return {
    decided,
    recommendation: decided ? text(synthesis?.recommendation) || null : null,
    confidence: decided && typeof confidence === 'number' ? confidence : null,
    claims: Array.isArray(synthesis?.decisiveClaims) ? (synthesis.decisiveClaims as unknown[]).map(text).filter(Boolean) : [],
    reason: decided ? null : text(synthesis?.reason) || (imported ? null : 'JUDGE_ABSENT'),
    text: result ? result.markdown : text(conclusion?.content),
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

/** The Markdown export: the topic, the verdict, the judge's text and every speech, in order. */
export function toMarkdown(debate: Debate, found: Verdict | null, entries: Entry[], label: (key: string) => string): string {
  const parts = [`# ${debate.topic}`, `${label('status')}: ${label(`status_${debate.status}`)}`]
  if (debate.brief) parts.push(debate.brief)
  if (found?.recommendation) parts.push(`## ${label('verdict')}`, found.recommendation)
  if (found?.text) parts.push(`## ${label('judge_text')}`, found.text)
  parts.push(`## ${label('transcript')}`)
  for (const entry of entries) {
    if (entry.kind === 'speech') {
      parts.push(`### ${entry.speaker}${entry.round ? ` (${label('round')} ${entry.round})` : ''}`, entry.text)
      parts.push(...entry.sources.map((source) => `- [${source.title}](${source.url})`))
    } else if (entry.kind === 'message') parts.push(`> ${entry.sender}: ${entry.text}`)
  }
  return `${parts.join('\n\n')}\n`
}
