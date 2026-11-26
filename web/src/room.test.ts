// Row 6.3's own logic: what the room works out from the debate and its events.
import { describe, expect, it } from 'vitest'
import type { Debate, DebateEvent } from './api/debates'
import { duration, messageStates, mutedSeats, nextSpeakers, openTurn, runSeconds, stageRail, timeMark, turnClock } from './pages/room/live'

const seat = (id: string, position: number, stance = 'support', kind = 'claude_code') =>
  ({ id, name: id.toUpperCase(), stance, kind, role: '', position, status: 'active' }) as Debate['seats'][number]
const debate = {
  status: 'running', round: 1, config: { rounds: 4 }, startedAt: '2026-11-22T10:00:00Z', endedAt: null,
  seats: [seat('a', 0), seat('b', 1, 'oppose', 'human'), seat('c', 2, 'neutral'), seat('j', 3, 'judge')],
} as unknown as Debate
let seq = 0
const event = (type: string, payload: Record<string, unknown> = {}, seatId: string | null = null, round = 1, at = '2026-11-22T10:00:00Z') =>
  ({ seq: ++seq, type, payload, seatId, round, at, actor: { kind: 'runner', id: null }, v: 1, debateId: 'd' }) as DebateEvent
const ids = (seats: { id: string }[]) => seats.map((s) => s.id)

describe('the turn in flight', () => {
  it('is the newest offer or claim that no speech or end closed', () => {
    const events = [
      event('round.started', { stage: 'opening' }),
      event('turn.claimed', { turnId: 't1', stage: 'opening' }, 'a'),
      event('speech.accepted', { turnId: 't1' }, 'a'),
      event('turn.offered', { turnId: 't2', stage: 'opening', deadlineAt: '2026-11-22T10:15:00Z' }, 'b'),
    ]
    expect(openTurn(debate, events)).toMatchObject({ turnId: 't2', offered: true, deadlineAt: '2026-11-22T10:15:00Z', stage: 'opening' })
    const claimed = [...events, event('turn.claimed', { turnId: 't2' }, 'b')]
    expect(openTurn(debate, claimed)).toMatchObject({ turnId: 't2', offered: false, deadlineAt: '2026-11-22T10:15:00Z' })
    expect(openTurn(debate, [...claimed, event('speech.failed', { turnId: 't2' }, 'b')])).toBeNull()
    expect(openTurn(debate, [...claimed, event('debate.completed', { status: 'stopped' })])).toBeNull()
  })
})

describe('the next two speakers', () => {
  it('follow this round, then the next round from the next first seat, then the judge', () => {
    const r1 = [event('turn.claimed', { turnId: 't1' }, 'a', 1)]
    expect(ids(nextSpeakers(debate, r1, openTurn(debate, r1)))).toEqual(['b', 'c'])
    const late = [event('speech.accepted', {}, 'a', 1), event('speech.accepted', {}, 'b', 1), event('turn.claimed', { turnId: 't3' }, 'c', 1)]
    expect(ids(nextSpeakers(debate, late, openTurn(debate, late)))).toEqual(['b', 'c']) // round 2 opens with B (35 A5)
    const last = { ...debate, round: 4 } as Debate
    const opening = [event('turn.claimed', { turnId: 't9' }, 'a', 4)] // round 4 opens with A again
    expect(ids(nextSpeakers(last, opening, openTurn(last, opening)))).toEqual(['b', 'c'])
    const closing = [event('speech.accepted', {}, 'a', 4), event('speech.accepted', {}, 'b', 4), event('turn.claimed', { turnId: 'tz' }, 'c', 4)]
    expect(ids(nextSpeakers(last, closing, openTurn(last, closing)))).toEqual(['j'])
  })

  it('leave a muted seat out', () => {
    const events = [event('seat.muted', {}, 'b'), event('turn.claimed', { turnId: 't1' }, 'a', 1)]
    expect(ids(nextSpeakers(debate, events, openTurn(debate, events)))).toEqual(['c', 'c']) // C ends round 1 and opens round 2
  })

  it('count a muted seat as back once a speech of its own is accepted after the mute (ADWEB-3)', () => {
    // The engine lets a muted seat back in a later round; a probe that speaks closes its breaker.
    expect([...mutedSeats([event('seat.muted', {}, 'b'), event('speech.accepted', {}, 'a', 2)])]).toEqual(['b'])
    expect([...mutedSeats([event('seat.muted', {}, 'b'), event('speech.accepted', {}, 'b', 2)])]).toEqual([])
    expect([...mutedSeats([event('seat.muted', {}, 'b'), event('speech.accepted', {}, 'b', 2), event('seat.muted', {}, 'b', 3)])]).toEqual(['b']) // and muted again
    const back = [event('seat.muted', {}, 'b'), event('speech.accepted', {}, 'b', 2), event('turn.claimed', { turnId: 't1' }, 'a', 3)]
    expect(ids(nextSpeakers(debate, back, openTurn(debate, back)))).toEqual(['c', 'b']) // round 3 opens with C, then B
  })
})

describe('the stage rail and the clocks', () => {
  it('marks seen stages done, the newest current, and the judge last', () => {
    const events = [event('round.started', { stage: 'opening' }), event('round.started', { stage: 'cross_exam' }, null, 2)]
    expect(stageRail(debate, events, false).map((s) => `${s.stage}:${s.state}`)).toEqual([
      'opening:done', 'cross_examination:current', 'rebuttal:later', 'closing:later', 'judge:later',
    ])
    expect(stageRail(debate, events, true).at(-1)).toEqual({ stage: 'judge', state: 'current' })
  })

  it('give each message its state', () => {
    const states = messageStates([
      event('intervention.posted', { interventionId: 'm1' }), event('intervention.posted', { interventionId: 'm2' }),
      event('intervention.delivered', { interventionId: 'm1' }), event('intervention.dropped', { interventionId: 'm2' }),
      event('intervention.posted', { interventionId: 'm3' }),
    ])
    expect(Object.fromEntries(states)).toEqual({ m1: 'delivered', m2: 'dropped', m3: 'queued' })
  })

  it('count the run without its pauses and a turn against its limit', () => {
    const at = (s: number) => new Date(Date.parse('2026-11-22T10:00:00Z') + s * 1000).toISOString()
    const events = [event('control.paused', {}, null, 1, at(60)), event('control.resumed', {}, null, 1, at(100))]
    expect(runSeconds(debate, events, Date.parse(at(130)))).toBe(90)
    const paused = { ...debate, status: 'paused' } as Debate
    expect(runSeconds(paused, events.slice(0, 1), Date.parse(at(500)))).toBe(60)
    const human = openTurn(debate, [event('turn.offered', { turnId: 't', deadlineAt: at(900) }, 'b', 1, at(0))])!
    expect(turnClock(human, null, Date.parse(at(120)))).toEqual({ used: 120, limit: 900 })
    const local = openTurn(debate, [event('turn.claimed', { turnId: 'l' }, 'a', 1, at(0))])!
    expect(turnClock(local, { turnId: 'l', phase: 'writing', elapsedS: 40, received: 1000 }, 3000)).toEqual({ used: 42, limit: 180 })
    expect(duration(4000, true)).toBe('01:06:40')
    expect(duration(75)).toBe('01:15')
    // The timer's marks (design 34, its Timer row; ADWEB-10): a minute left, then ten seconds.
    expect([61, 60, 31, 30, 11, 10, 0].map(timeMark)).toEqual([null, 60, 60, 60, 60, 10, 10])
    expect(timeMark(null)).toBeNull()
  })
})
