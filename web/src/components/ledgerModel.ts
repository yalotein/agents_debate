// Shared pure types and helpers for debate-result/1 and the live claim ledger (design 11 sections
// 4, 6, 8; design 31 section 2.5; rulings 35 A1, A12, B8; ruling F62). Live SSE ledger reduction
// lives in ledgerLive.ts.
import type { ClaimItem, DebateEvent, Result, ResultSeat, SeatOut } from '../api/debates'
import type { Entry } from '../pages/report/record'

export type ClaimState = 'open' | 'contested' | 'conceded' | 'agreed' | 'unanswered'
export type ClaimBadgeKey = 'open' | 'attacked' | 'defended' | 'conceded' | 'agreed' | 'unanswered'

export interface SeatInfo {
  id?: string
  letter: string
  name: string
  stance: 'support' | 'oppose' | 'neutral' | 'judge'
  kind: string
  model?: string | null
  speeches?: number
  failures?: number
}

export interface ViewReply {
  by: string
  bySeat?: SeatInfo
  round: number
  move: string
  text: string
  answeredRound: number | null
  withdrawnRound?: number | null
}

export interface ViewClaim {
  label: string
  seat: string
  seatId?: string
  seatInfo?: SeatInfo
  round: number
  text: string
  state: ClaimState
  badge: ClaimBadgeKey
  evidence: string[]
  replies: ViewReply[]
  concededRound?: number | null
  cause?: { by: string; round: number; text: string } | null
}

export interface ViewSource {
  id: string
  url: string
  title: string
  citedBy: string[]
  supports: string[]
  against: string[]
  reachable: boolean | null
  grounded: boolean | null
  contradicted: boolean
}

export interface ViewQuestion {
  label: string
  text: string
  from: string
  to: string | null
  claim: string | null
  round?: number
  status: string
}

export interface Obligation {
  label: string
  by: string
}

export interface SeatObligations {
  seat: SeatInfo
  current: boolean
  items: Obligation[]
}

const text = (v: unknown) => (typeof v === 'string' ? v : '')
const STANCE_SET = new Set(['support', 'oppose', 'neutral', 'judge'])
const asStance = (v: string): SeatInfo['stance'] => (STANCE_SET.has(v) ? v : 'neutral') as SeatInfo['stance']

/** Only http and https links are rendered as anchors; everything else stays plain text. */
export function safeHref(url: string): string | null {
  const clean = url.trim()
  return /^https?:\/\//i.test(clean) ? clean : null
}

/**
 * Ruling A1 (design 31 section 2.5): attacked and defended are sub-labels of `contested`.
 * "defended" when every standing rebut by another seat has an `answeredRound`; else "attacked".
 */
export function contestedSubLabel(
  owner: string,
  replies: { by: string; round: number; move: string; answeredRound: number | null; withdrawnRound?: number | null }[],
): 'attacked' | 'defended' {
  for (let i = 0; i < replies.length; i++) {
    const r = replies[i]
    if (r.move !== 'rebut' || r.by === owner) continue
    if (r.withdrawnRound != null) continue
    const withdrawnLater =
      r.withdrawnRound === undefined &&
      replies.slice(i + 1).some((later) => later.by === r.by && later.move === 'concede')
    if (withdrawnLater) continue
    if (r.answeredRound == null) return 'attacked'
  }
  return 'defended'
}

export function claimBadge(
  state: ClaimState,
  owner: string,
  replies: { by: string; round: number; move: string; answeredRound: number | null; withdrawnRound?: number | null }[],
): ClaimBadgeKey {
  if (state === 'contested') return contestedSubLabel(owner, replies)
  return state
}

export function seatsByLetterFromResult(seats: ResultSeat[]): Map<string, SeatInfo> {
  const map = new Map<string, SeatInfo>()
  for (const s of seats) {
    if (!s.letter) continue
    map.set(s.letter, {
      id: s.seatId,
      letter: s.letter,
      name: s.name,
      stance: asStance(s.stance),
      kind: s.kind,
      model: s.model,
      speeches: s.speeches,
      failures: s.failures,
    })
  }
  return map
}

export function seatsByLetterFromDebate(seats: SeatOut[], letters: Map<string, string>): Map<string, SeatInfo> {
  const map = new Map<string, SeatInfo>()
  for (const s of seats) {
    const l = letters.get(s.id)
    if (!l) continue
    map.set(l, { id: s.id, letter: l, name: s.name, stance: s.stance, kind: s.kind, model: s.model })
  }
  return map
}

/** Flatten debate-result/1's five claim-map lists into unified ViewClaim items with A1 sub-labels. */
export function claimsFromResult(result: Result, seatMap: Map<string, SeatInfo>): ViewClaim[] {
  const buckets: [ClaimState, ClaimItem[]][] = [
    ['agreed', result.agreed ?? []],
    ['contested', result.contested ?? []],
    ['unanswered', result.unansweredAttacks ?? []],
    ['open', result.unexamined ?? []],
    ['conceded', result.conceded ?? []],
  ]
  const out: ViewClaim[] = []
  for (const [state, list] of buckets) {
    for (const c of list) {
      const replies: ViewReply[] = (c.replies ?? []).map((r) => ({
        by: r.by,
        bySeat: seatMap.get(r.by),
        round: r.round,
        move: r.move,
        text: r.text,
        answeredRound: r.answeredRound,
      }))
      const info = seatMap.get(c.seat)
      out.push({
        label: c.label,
        seat: c.seat,
        seatId: info?.id,
        seatInfo: info,
        round: c.round,
        text: c.text,
        state,
        badge: claimBadge(state, c.seat, replies),
        evidence: c.evidence ?? [],
        replies,
        concededRound: c.concededRound ?? null,
        cause: c.cause ?? null,
      })
    }
  }
  return out
}

export function parseObligations(raw: unknown): Obligation[] {
  if (!Array.isArray(raw)) return []
  return raw.flatMap((item) => {
    if (!item || typeof item !== 'object') return []
    const label = text((item as Record<string, unknown>).label)
    const by = text((item as Record<string, unknown>).by)
    return label ? [{ label, by: by || 'room' }] : []
  })
}

/** Each seat's earliest parsed footer position from `speech.accepted`, keyed by seat letter. */
export function openingPositions(events: DebateEvent[], letters: Map<string, string>): Map<string, string> {
  const first = new Map<string, string>()
  for (const event of events) {
    if (event.type !== 'speech.accepted' || !event.seatId) continue
    const l = letters.get(event.seatId)
    if (!l || first.has(l)) continue
    const footer = event.payload.footer as Record<string, unknown> | undefined
    const pos = text(footer?.position)
    if (pos) first.set(l, pos)
  }
  return first
}

/** Speech seqs in the transcript related to a claim (author round, reply rounds, or mention). */
export function speechesForClaim(entries: Entry[], claim: ViewClaim, seatIdByLetter: Map<string, string>): Set<number> {
  const seqs = new Set<number>()
  const ownerId = claim.seatId ?? seatIdByLetter.get(claim.seat)
  const replyKeys = new Set(claim.replies.map((r) => `${seatIdByLetter.get(r.by) ?? r.by}@${r.round}`))
  const token = new RegExp(`\\b${claim.label.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`)
  for (const entry of entries) {
    if (entry.kind !== 'speech') continue
    const sid = entry.seat?.id ?? ''
    if (ownerId && sid === ownerId && entry.round === claim.round) seqs.add(entry.seq)
    else if (entry.round != null && replyKeys.has(`${sid}@${entry.round}`)) seqs.add(entry.seq)
    else if (entry.claimLabels.includes(claim.label) || entry.replyClaims.includes(claim.label)) seqs.add(entry.seq)
    else if (token.test(entry.text)) seqs.add(entry.seq)
  }
  return seqs
}

/** The first of a claim's speeches in the stream: the speech that made it. */
export const firstSpeech = (seqs: Set<number>): number | null =>
  seqs.size ? [...seqs].reduce((first, seq) => Math.min(first, seq)) : null
