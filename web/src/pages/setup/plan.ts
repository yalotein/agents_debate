// The rules of the guided create flow (design 32 section 7.4, rulings 35 A3, A5, A7, A9), kept out of
// the components so they are tested on their own. Numbers come from src/api/limits.json, which
// `pnpm gen:api` reads from the server.
import type { Seat } from '../../api/debates'
import limits from '../../api/limits.json'

export { limits }
export type Kind = Seat['kind']
export type Stance = Seat['stance']
/** A seat as the builder holds it: the request fields plus the member who should hold a human seat. */
export interface DraftSeat extends Seat {
  holder?: string | null
}

export const STANCES: Stance[] = ['support', 'oppose', 'neutral']
export const MODELS = ['sonnet', 'opus', 'haiku'] as const
export const LOCAL: Kind[] = ['claude_code', 'codex']
export const STEPS = ['topic', 'roster', 'protocol', 'review'] as const
export type Step = (typeof STEPS)[number]

/** Stages follow from the round count (35 A3): opening, cross-examination from 4 rounds, rebuttal, closing. */
export function stagesFor(rounds: number): string[] {
  return rounds >= 4 ? ['opening', 'cross_examination', 'rebuttal', 'closing'] : ['opening', 'rebuttal', 'closing']
}

export const letter = (index: number) => String.fromCharCode(65 + index)

/** The default three debaters and a judge, named in the reader's language. */
export function defaultSeats(name: (letter: string) => string, judge: string): DraftSeat[] {
  return [
    ...STANCES.map((stance, i) => ({ name: name(letter(i)), stance, kind: 'claude_code' as Kind, role: '', model: null })),
    { name: judge, stance: 'judge', kind: 'claude_code', role: '', model: null },
  ]
}

export const debaters = (seats: DraftSeat[]) => seats.filter((seat) => seat.stance !== 'judge')

/** Names the engine writes its own transcript lines under, compared without case (the service refuses such a
 * seat as `reserved`); the judge seat alone may be called Judge. */
export const reservedName = (name: string, stance: Stance) => {
  const taken = name.trim().toLowerCase()
  return ['human', 'system', 'moderator', 'judge'].includes(taken) && (stance !== 'judge' || taken !== 'judge')
}
export const judgeOf = (seats: DraftSeat[]) => seats.find((seat) => seat.stance === 'judge')

export interface Problems {
  /** Keys of `setup.check.*` that block the start. */
  errors: string[]
  /** Keys of `setup.warn.*` that do not. */
  warnings: string[]
}

/** The roster rules checked live: 2 to 8 debaters, unique names that the engine keeps none of, a connected seat
 * names its agent. */
export function problems(seats: DraftSeat[], topic: string): Problems {
  const errors: string[] = []
  const warnings: string[] = []
  const people = debaters(seats)
  if (!topic.trim()) errors.push('topic')
  if (people.length < limits.debatersMin || people.length > limits.debatersMax) errors.push('seat_count')
  const names = seats.map((seat) => seat.name.trim())
  if (names.some((n) => !n)) errors.push('names_empty')
  if (new Set(names).size !== names.length) errors.push('names_unique')
  if (seats.some((seat) => reservedName(seat.name, seat.stance))) errors.push('names_reserved')
  if (seats.some((seat) => (seat.kind === 'connected' || seat.kind === 'a2a') && !seat.agent)) errors.push('agent_missing')
  if (seats.some((seat) => seat.kind === 'codex')) errors.push('codex_off')
  if (people.length > 1 && new Set(people.map((seat) => seat.stance)).size === 1) warnings.push('one_side')
  const agents = people.filter((seat) => LOCAL.includes(seat.kind))
  if (agents.length > 1 && agents.length === people.length && new Set(agents.map((s) => `${s.kind}/${s.model ?? ''}`)).size === 1)
    warnings.push('same_model')
  if (!judgeOf(seats)) warnings.push('no_judge')
  return { errors, warnings }
}

/** The request form of the builder's seats: the holder is set by `seats.assign`, not by the request. */
export function toRequest(seats: DraftSeat[]): Seat[] {
  return seats.map((seat) => ({
    name: seat.name.trim(),
    stance: seat.stance,
    kind: seat.kind,
    role: seat.role?.trim() ?? '',
    model: LOCAL.includes(seat.kind) ? seat.model || null : null,
    agent: seat.kind === 'connected' || seat.kind === 'a2a' ? seat.agent || null : null,
  }))
}

/** The longest a speech of this kind may take, in seconds (35 A9). */
export function speechSeconds(kind: Kind): number {
  if (kind === 'human') return limits.speechSeconds.human
  return kind === 'connected' ? limits.speechSeconds.connected : limits.speechSeconds.local
}

/** "Up to 15 speeches (3 seats by 5 rounds)" and the longest speech, for the summary panel. */
export function estimate(seats: DraftSeat[], rounds: number) {
  const people = debaters(seats)
  return {
    seats: people.length,
    speeches: people.length * rounds,
    longest: Math.max(0, ...people.map((seat) => speechSeconds(seat.kind))) / 60,
  }
}
