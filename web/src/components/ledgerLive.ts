// Live room claim ledger reduction and projections (design 11 section 4; design 32 section 7.5):
// applies SSE ledger events incrementally onto `ledger.get`, projects claims/evidence/questions
// into the shared view shapes, and builds the "Must answer" obligations list by the hub's own rule,
// the blind opening included (I-066).
import type {
  DebateEvent,
  Ledger,
  LedgerBlindSpot,
  LedgerQuestion,
  LedgerReply,
  SeatOut,
} from '../api/debates'
import type { Turn } from '../pages/room/live'
import {
  claimBadge,
  parseObligations,
  seatsByLetterFromDebate,
  type ClaimState,
  type Obligation,
  type SeatObligations,
  type ViewClaim,
  type ViewQuestion,
  type ViewReply,
  type ViewSource,
} from './ledgerModel'

const FINAL_STATES = new Set<string>(['conceded', 'agreed', 'unanswered'])
const VALID_CLAIM_STATES = new Set<ClaimState>(['open', 'contested', 'conceded', 'agreed', 'unanswered'])
const MAX_OBLIGATIONS = 8
const text = (v: unknown) => (typeof v === 'string' ? v : '')
const num = (v: unknown) => (typeof v === 'number' && Number.isFinite(v) ? v : 0)
const boolOrNull = (v: unknown) => (typeof v === 'boolean' ? v : null)

const mergeFlag = (oldVal: boolean | null, newVal: boolean | null): boolean | null =>
  oldVal === true || newVal === true ? true : oldVal === false || newVal === false ? false : null

function isContradicted(ownerId: string, replies: LedgerReply[]): boolean {
  return replies.some(
    (r) => r.seatId !== ownerId && r.move === 'rebut' && r.withdrawnRound == null && (r.evidence?.length ?? 0) > 0,
  )
}

function normalizeEvidence(value: unknown): Record<string, unknown>[] {
  if (!Array.isArray(value)) return []
  return value.filter((item): item is Record<string, unknown> => Boolean(item && typeof item === 'object'))
}

/** Pure reducer applying a live SSE ledger event to the current Ledger snapshot. */
export function applyLedgerEvent(ledger: Ledger, event: DebateEvent, seatByLetter: Map<string, string>): Ledger {
  const p = event.payload ?? {}
  if (event.type === 'claim.added') {
    const label = text(p.label)
    if (!label || ledger.claims.some((c) => c.label === label)) return ledger
    const seatId = event.seatId ?? seatByLetter.get(text(p.seat)) ?? text(p.seat)
    return {
      ...ledger,
      claims: [
        ...ledger.claims,
        {
          label,
          seatId,
          round: num(p.round ?? event.round),
          text: text(p.text),
          evidence: normalizeEvidence(p.evidence),
          status: 'open',
          replies: [],
        },
      ],
    }
  }
  if (event.type === 'reply.added') {
    const claimLabel = text(p.claim)
    const idx = ledger.claims.findIndex((c) => c.label === claimLabel)
    if (idx < 0) return ledger
    const target = ledger.claims[idx]
    const seatId = event.seatId ?? seatByLetter.get(text(p.seat)) ?? text(p.seat)
    const round = num(p.round ?? event.round)
    const move = text(p.move)
    const body = text(p.text)
    if (target.replies.some((r) => r.seatId === seatId && r.round === round && r.move === move && r.text === body)) {
      return ledger
    }
    const effect = text(p.effect)
    const updatedReplies = target.replies.map((r) => {
      if (effect === 'answers' && r.move === 'rebut' && r.seatId !== target.seatId && r.withdrawnRound == null && r.answeredRound == null) {
        return { ...r, answeredRound: round }
      }
      if (effect === 'withdraws' && r.move === 'rebut' && r.seatId === seatId && r.withdrawnRound == null) {
        return { ...r, withdrawnRound: round }
      }
      return r
    })
    updatedReplies.push({
      seatId,
      round,
      move,
      text: body,
      evidence: normalizeEvidence(p.evidence),
      answeredRound: null,
      withdrawnRound: null,
    })
    const flag = isContradicted(target.seatId, updatedReplies)
    const claims = [...ledger.claims]
    claims[idx] = {
      ...target,
      replies: updatedReplies,
      evidence: target.evidence.map((e) => ({ ...e, contradicted: flag })),
    }
    return { ...ledger, claims }
  }
  if (event.type === 'claim.status_changed') {
    const label = text(p.label)
    const status = text(p.status)
    if (!label || !status) return ledger
    const idx = ledger.claims.findIndex((c) => c.label === label)
    if (idx < 0 || ledger.claims[idx].status === status) return ledger
    const claims = [...ledger.claims]
    claims[idx] = { ...claims[idx], status }
    return { ...ledger, claims }
  }
  if (event.type === 'question.added') {
    const label = text(p.label)
    if (!label || ledger.questions.some((q) => q.label === label)) return ledger
    const from = text(p.from)
    const to = text(p.to)
    const seatId = from && from !== 'room' ? (seatByLetter.get(from) ?? event.seatId ?? null) : null
    const toSeatId = to ? (seatByLetter.get(to) ?? null) : null
    return {
      ...ledger,
      questions: [
        ...ledger.questions,
        {
          label,
          seatId,
          toSeatId,
          claim: text(p.claim) || null,
          round: num(p.round ?? event.round),
          text: text(p.text),
          status: 'open',
        },
      ],
    }
  }
  if (event.type === 'question.answered') {
    const label = text(p.label)
    const idx = ledger.questions.findIndex((q) => q.label === label)
    if (idx < 0 || ledger.questions[idx].status === 'answered') return ledger
    const questions = [...ledger.questions]
    questions[idx] = { ...questions[idx], status: 'answered' }
    return { ...ledger, questions }
  }
  if (event.type === 'blind_spot.added') {
    const source = text(p.source)
    const body = text(p.text)
    const basis = Array.isArray(p.basis) ? p.basis.map(String) : []
    const sig = `${source}\0${body}\0${basis.join(',')}`
    const exists = ledger.blindSpots.some((s) => `${s.source}\0${s.text}\0${s.basis.join(',')}` === sig)
    let questions = ledger.questions
    if (source === 'unanswered_question' && basis[0]) {
      questions = ledger.questions.map((q) => (q.label === basis[0] ? { ...q, status: 'unanswered' } : q))
    }
    return {
      ...ledger,
      questions,
      blindSpots: exists ? ledger.blindSpots : [...ledger.blindSpots, { source, text: body, basis }],
    }
  }
  return ledger
}

/** Convert live Ledger rows into the same ViewClaim / ViewSource / ViewQuestion shapes as Result. */
export function viewFromLedger(
  ledger: Ledger | null,
  seats: SeatOut[],
  letters: Map<string, string>,
): { claims: ViewClaim[]; evidence: ViewSource[]; questions: ViewQuestion[]; blindSpots: LedgerBlindSpot[] } {
  if (!ledger) return { claims: [], evidence: [], questions: [], blindSpots: [] }
  const seatMap = seatsByLetterFromDebate(seats, letters)
  const who = (seatId: string | null) => (seatId ? (letters.get(seatId) ?? seatId) : 'room')
  const sources = new Map<string, ViewSource>()

  const cite = (items: Record<string, unknown>[], by: string, claim: string, side: 'supports' | 'against' | null): string[] => {
    const ids: string[] = []
    for (const item of items) {
      const url = text(item.url)
      if (!url) continue
      const key = url.replace(/\/+$/, '')
      let src = sources.get(key)
      if (!src) {
        src = {
          id: `S${sources.size + 1}`,
          url,
          title: text(item.title),
          citedBy: [],
          supports: [],
          against: [],
          reachable: boolOrNull(item.reachable),
          grounded: boolOrNull(item.grounded),
          contradicted: Boolean(item.contradicted),
        }
        sources.set(key, src)
      }
      src.title = src.title || text(item.title)
      src.reachable = mergeFlag(src.reachable, boolOrNull(item.reachable))
      src.grounded = mergeFlag(src.grounded, boolOrNull(item.grounded))
      src.contradicted = src.contradicted || Boolean(item.contradicted)
      if (by && !src.citedBy.includes(by)) src.citedBy.push(by)
      if (side && !src[side].includes(claim)) src[side].push(claim)
      ids.push(src.id)
    }
    return ids
  }

  const claims: ViewClaim[] = ledger.claims.map((c) => {
    const owner = who(c.seatId)
    const ownSources = cite(c.evidence ?? [], owner, c.label, 'supports')
    const replies: ViewReply[] = (c.replies ?? []).map((r) => {
      const by = who(r.seatId)
      const side = by === owner ? 'supports' : r.move === 'rebut' ? 'against' : null
      cite(r.evidence ?? [], by, c.label, side)
      return {
        by,
        bySeat: seatMap.get(by),
        round: r.round,
        move: r.move,
        text: r.text,
        answeredRound: r.answeredRound,
        withdrawnRound: r.withdrawnRound,
      }
    })
    const state: ClaimState = VALID_CLAIM_STATES.has(c.status as ClaimState) ? (c.status as ClaimState) : 'open'
    return {
      label: c.label,
      seat: owner,
      seatId: c.seatId,
      seatInfo: seatMap.get(owner),
      round: c.round,
      text: c.text,
      state,
      badge: claimBadge(state, owner, replies),
      evidence: ownSources,
      replies,
    }
  })

  const questions: ViewQuestion[] = ledger.questions.map((q) => ({
    label: q.label,
    text: q.text,
    from: who(q.seatId),
    to: q.toSeatId ? who(q.toSeatId) : null,
    claim: q.claim,
    round: q.round,
    status: q.status,
  }))

  return { claims, evidence: [...sources.values()], questions, blindSpots: ledger.blindSpots }
}

/**
 * The hub's blind-opening rule (agents_debate/protocol/ledger.py: `blind`, and the drop reason
 * `hidden_in_opening`; stored once in tests/golden/blind-opening.json): in the opening a seat is
 * shown no entry of another seat's, only its own and the room's. A question another opener put to
 * the seat is no duty of its opening turn, and the hub drops an answer to it; from the next stage
 * on it is a duty. The browser lists a turn's duties from its own ledger when the server sends
 * none, so it keeps the rule too: it lists no duty the hub would drop (I-066).
 */
export function hiddenInOpening(question: LedgerQuestion, seatId: string, stage = ''): boolean {
  return stage === 'opening' && question.seatId !== null && question.seatId !== seatId
}

/**
 * Pending obligations for one seat, matching protocol/ledger.py:obligations (at most 8). `stage`
 * is the stage of the turn they would be duties of: in the opening the hub's blind rule holds.
 */
export function obligationsForSeat(
  ledger: Ledger | null,
  seatId: string,
  letters: Map<string, string>,
  stage = '',
): Obligation[] {
  if (!ledger) return []
  const items: Obligation[] = []
  for (const c of ledger.claims) {
    if (c.seatId !== seatId || FINAL_STATES.has(c.status)) continue
    const attack = c.replies.find(
      (r) => r.move === 'rebut' && r.seatId !== seatId && r.withdrawnRound == null && r.answeredRound == null,
    )
    if (attack) items.push({ label: c.label, by: letters.get(attack.seatId) ?? attack.seatId })
  }
  for (const q of ledger.questions) {
    if (q.status === 'open' && q.toSeatId === seatId && !hiddenInOpening(q, seatId, stage)) {
      items.push({ label: q.label, by: q.seatId ? (letters.get(q.seatId) ?? q.seatId) : 'room' })
    }
  }
  return items.slice(0, MAX_OBLIGATIONS)
}

const SPOKEN = new Set(['speech.accepted', 'speech.failed'])

/**
 * Current and next seats' "Must answer" lists: prefers explicit obligations from `turn.offered`
 * for the active turn, fills remaining seats from the live ledger, and falls back to the latest
 * `speech.accepted` obligations when the ledger snapshot has no entries yet. The list is read with
 * the stage of each seat's turn: for the seat that holds it, the turn's; for a next seat, the
 * opening while that round runs and the seat has not spoken in it (nothing is hidden later on).
 */
export function roomObligations(
  turn: Turn | null,
  next: SeatOut[],
  ledger: Ledger | null,
  events: DebateEvent[],
  letters: Map<string, string>,
): SeatObligations[] {
  const seatMap = seatsByLetterFromDebate([...(turn ? [turn.seat] : []), ...next], letters)
  const seen = new Set<string>()
  const targets: { seat: SeatOut; current: boolean }[] = []
  if (turn && turn.seat.stance !== 'judge') {
    seen.add(turn.seat.id)
    targets.push({ seat: turn.seat, current: true })
  }
  for (const s of next) {
    if (s.stance === 'judge' || seen.has(s.id)) continue
    seen.add(s.id)
    targets.push({ seat: s, current: false })
  }

  const started = [...events].reverse().find((e) => e.type === 'round.started')
  const opening =
    (turn?.stage ?? started?.payload.stage) === 'opening' ? (turn?.round ?? started?.round ?? 0) : 0
  const stageOf = ({ id }: SeatOut, current: boolean): string =>
    current && turn
      ? turn.stage
      : opening && !events.some((e) => SPOKEN.has(e.type) && e.round === opening && e.seatId === id)
        ? 'opening'
        : ''

  const out: SeatObligations[] = []
  for (const { seat, current } of targets) {
    const l = letters.get(seat.id) ?? ''
    const info = seatMap.get(l) ?? { id: seat.id, letter: l, name: seat.name, stance: seat.stance, kind: seat.kind }
    let items = current && turn?.obligations?.length ? turn.obligations : obligationsForSeat(ledger, seat.id, letters, stageOf(seat, current))
    if (!items.length && !ledger?.claims.length && !ledger?.questions.length) {
      const latest = [...events]
        .reverse()
        .find((e) => (e.type === 'turn.offered' || e.type === 'speech.accepted') && e.seatId === seat.id)
      if (latest) {
        const raw =
          latest.type === 'turn.offered'
            ? latest.payload.obligations
            : (latest.payload.ledger as Record<string, unknown> | undefined)?.obligations
        items = parseObligations(raw)
      }
    }
    if (items.length) out.push({ seat: info, current, items })
  }
  return out
}
