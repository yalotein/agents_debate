// What the room draws, worked out from the debate summary and its stored events (design 32 section
// 7.5, design 34 section 9.1), kept out of the components so it is tested on its own. Nothing here
// guesses the debate's state: the turn, the stage and the messages' states come from events; only the
// next two speakers are a forecast, from the order rule of ruling 35 A5.
import type { Debate, DebateEvent, SeatOut } from '../../api/debates'
import { parseObligations, type Obligation } from '../../components/ledgerModel'
import { serverTime } from '../../serverClock'
import { stagesFor, speechSeconds } from '../setup/plan'
import { STAGES } from '../report/record'

export interface Turn {
  turnId: string
  seat: SeatOut
  round: number
  stage: string
  /** Offered to its holder and not taken yet (a human or connected seat). */
  offered: boolean
  /** When the turn opened, server time. */
  at: string
  /** An offered seat's deadline; a local seat's limit runs from its claim. */
  deadlineAt: string | null
  /** Explicit "Must answer" obligations carried on `turn.offered`. */
  obligations: Obligation[]
}

const text = (value: unknown) => (typeof value === 'string' ? value : '')
const SPOKEN = new Set(['speech.accepted', 'speech.failed'])

/** The turn in flight: the newest offer or claim that no speech, failure or end closed. */
export function openTurn(debate: Debate, events: DebateEvent[]): Turn | null {
  const seats = new Map(debate.seats.map((seat) => [seat.id, seat]))
  let turn = null as Turn | null
  const deadlines = new Map<string, string>()
  const offeredDuties = new Map<string, Obligation[]>()
  for (const event of events) {
    const id = text(event.payload.turnId)
    if (event.type === 'turn.offered') {
      deadlines.set(id, text(event.payload.deadlineAt))
      offeredDuties.set(id, parseObligations(event.payload.obligations))
    }
    if (event.type === 'turn.offered' || event.type === 'turn.claimed') {
      const seat = event.seatId ? seats.get(event.seatId) : undefined
      if (!seat) continue
      turn = {
        turnId: id,
        seat,
        round: event.round ?? 0,
        stage: STAGES[text(event.payload.stage)] ?? '',
        offered: event.type === 'turn.offered',
        at: turn?.turnId === id ? turn.at : event.at,
        deadlineAt: deadlines.get(id) || null,
        obligations: offeredDuties.get(id) ?? (turn?.turnId === id ? turn.obligations : []),
      }
    } else if ((SPOKEN.has(event.type) && text(event.payload.turnId) === turn?.turnId) || event.type === 'debate.completed') {
      turn = null
    }
  }
  return turn
}

const debaters = (debate: Debate) =>
  debate.seats.filter((seat) => seat.stance !== 'judge').sort((a, b) => a.position - b.position)

/** The round's speaking order: the first speaker moves one seat each round (ruling 35 A5). */
export function order(debate: Debate, round: number, muted: Set<string>): SeatOut[] {
  const all = debaters(debate)
  const start = all.length ? (Math.max(round, 1) - 1) % all.length : 0
  return [...all.slice(start), ...all.slice(0, start)].filter((seat) => !muted.has(seat.id))
}

export const roundsOf = (debate: Debate) => Number((debate.config as { rounds?: number }).rounds ?? 0)

/**
 * The seats muted now: muted by `seat.muted`, and with no accepted speech of their own after it.
 * The engine lets a muted seat back in a later round (a probe that speaks closes its breaker),
 * and mutes it again when the probe fails (ADWEB-3).
 */
export function mutedSeats(events: DebateEvent[]): Set<string> {
  const muted = new Map<string, number>()
  for (const e of events) {
    if (!e.seatId) continue
    if (e.type === 'seat.muted') muted.set(e.seatId, e.seq)
    else if (e.type === 'speech.accepted' && (muted.get(e.seatId) ?? Infinity) < e.seq) muted.delete(e.seatId)
  }
  return new Set(muted.keys())
}

/**
 * Who speaks after the turn in flight: the seats of this round that have not spoken, then the next
 * rounds' order, then the judge after the last round. At most `count`.
 * shortcut: a muted seat stays out of the forecast; the engine may let it back in a later round.
 */
export function nextSpeakers(debate: Debate, events: DebateEvent[], turn: Turn | null, count = 2): SeatOut[] {
  const muted = mutedSeats(events)
  const rounds = roundsOf(debate)
  let round = turn?.round || debate.round || 1
  const spoken = new Set(events.filter((e) => SPOKEN.has(e.type) && e.round === round).map((e) => e.seatId))
  const out = order(debate, round, muted).filter((seat) => !spoken.has(seat.id) && seat.id !== turn?.seat.id)
  while (out.length < count && round < rounds && order(debate, round + 1, muted).length) {
    round += 1
    out.push(...order(debate, round, muted))
  }
  const judge = debate.seats.find((seat) => seat.stance === 'judge')
  if (out.length < count && judge) out.push(judge)
  return out.slice(0, count)
}

export type StepState = 'done' | 'current' | 'later'

/** The stage rail: the stages the round count gives (35 A3), then the judge; seen stages are done. */
export function stageRail(debate: Debate, events: DebateEvent[], judging: boolean): { stage: string; state: StepState }[] {
  const seen = events.filter((e) => e.type === 'round.started').map((e) => STAGES[text(e.payload.stage)] ?? '')
  const current = judging ? 'judge' : (seen.at(-1) ?? '')
  return [...stagesFor(roundsOf(debate)), 'judge'].map((stage) => ({
    stage,
    state: stage === current ? 'current' : seen.includes(stage) || (judging && stage !== 'judge') ? 'done' : 'later',
  }))
}

export type MessageState = 'queued' | 'delivered' | 'dropped'

/** Each message's state by its intervention id: QUEUED, then DELIVERED or NOT DELIVERED. */
export function messageStates(events: DebateEvent[]): Map<string, MessageState> {
  const states = new Map<string, MessageState>()
  for (const event of events) {
    const id = text(event.payload.interventionId)
    if (event.type === 'intervention.posted') states.set(id, 'queued')
    else if (event.type === 'intervention.delivered') states.set(id, 'delivered')
    else if (event.type === 'intervention.dropped') states.set(id, 'dropped')
  }
  return states
}

/** Seconds the debate has run: from its start, without the time it spent paused. `now` is the
 * browser's clock; the start, the end and the events' times are the server's, read against the
 * server's clock, which stands measured from the browser's (`serverClock.ts`; I-080). */
export function runSeconds(debate: Debate, events: DebateEvent[], now: number): number {
  if (!debate.startedAt) return 0
  const end = debate.endedAt ? Date.parse(debate.endedAt) : serverTime(now)
  let paused = 0
  let since: number | null = null
  for (const event of events) {
    const at = Date.parse(event.at)
    if (event.type === 'control.paused' && since === null) since = at
    else if ((event.type === 'control.resumed' || event.type === 'debate.completed') && since !== null) {
      paused += at - since
      since = null
    }
  }
  if (since !== null) paused += end - since
  return Math.max(0, Math.floor((end - Date.parse(debate.startedAt) - paused) / 1000))
}

export interface Progress {
  turnId: string
  phase: string
  elapsedS: number
  /** Client time the frame arrived, on the clock the room ticks by (`steadyNow`, `serverClock.ts`), as `now` is. */
  received: number
}

/** Time used of the turn's limit, in seconds: an offered seat's from its deadline, a local one's from the server's count. `now` and `progress.received` are the room's clock (`steadyNow`), whose difference is a plain duration no step of the browser's own moves; a deadline and the turn's `at` are the server's time, read on the server's clock as measured from the browser's (`serverClock.ts`; I-080). */
export function turnClock(turn: Turn, progress: Progress | null, now: number): { used: number; limit: number } {
  const limit = speechSeconds(turn.seat.kind)
  const at = serverTime(now)
  let used: number
  if (turn.deadlineAt) used = limit - (Date.parse(turn.deadlineAt) - at) / 1000
  else if (progress?.turnId === turn.turnId) used = progress.elapsedS + (now - progress.received) / 1000
  else used = (at - Date.parse(turn.at)) / 1000
  return { used: Math.min(limit, Math.max(0, Math.floor(used))), limit }
}

/** The mark the timer warns at, from the seconds left of the turn's limit (design 34, its Timer
 * row): 60 from a minute left, then 10; null before the first. */
export function timeMark(left: number | null): 60 | 10 | null {
  if (left === null || left > 60) return null
  return left > 10 ? 60 : 10
}

/** `hh:mm:ss` from an hour on, else `mm:ss`. */
export function duration(seconds: number, hours = false): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  return `${hours || h ? `${pad(h)}:` : ''}${pad(m)}:${pad(seconds % 60)}`
}
