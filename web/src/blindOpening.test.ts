// The blind opening on both sides (I-066). In the opening the hub shows a seat no entry of another
// seat's: it offers the seat none of that round's questions and drops an answer to one
// (agents_debate/protocol/ledger.py, `blind` and the drop reason `hidden_in_opening`). The browser
// lists a turn's duties from its own ledger when the server sends none, so it keeps the same rule
// here: it lists no duty the hub would drop. The rule is stored once, in
// tests/golden/blind-opening.json: tests/protocol/test_stages.py holds the hub to that file, and
// this file holds the browser's own list to it.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'
import type { Debate, DebateEvent, Ledger, SeatOut } from './api/debates'
import { applyLedgerEvent, obligationsForSeat, roomObligations } from './components/ledgerLive'
import { useRoom } from './stores/room'

interface Entry {
  type: string
  label: string
  from?: string | null
  to?: string | null
  seat?: string
  round: number
  text?: string
}
/** The hub's rule as the hub wrote it (see tests/protocol/test_stages.py). */
const stored = JSON.parse(
  readFileSync(join(__dirname, '../../tests/golden/blind-opening.json'), 'utf8'),
) as { seat: string; log: Entry[]; told: Record<'opening' | 'later', { label: string; by: string }[]> }

const A = 'seat-a'
const B = 'seat-b'
const seat = (id: string, position: number): SeatOut => ({
  id, position, status: 'active', name: id.toUpperCase(), stance: 'neutral', kind: 'human', role: '', model: null,
  agent: null, userId: null, external: null, importedProvider: null,
}) as SeatOut // fmt: skip
const letters = new Map<string, string>([[A, 'A'], [B, 'B']]) // a seat's id -> its letter
const ids = new Map<string, string>([['A', A], ['B', B]]) // a letter -> the seat's id; the room has none
const empty: Ledger = { debateId: 'd1', claims: [], questions: [], blindSpots: [] }

/** The hub's ledger entry as the stream carries it to the browser. */
function carried(entry: Entry, seq: number): DebateEvent {
  const who = entry.from ?? entry.seat ?? null
  return {
    v: 1, seq, type: entry.type, round: entry.round, at: '2026-11-25T00:00:00Z',
    seatId: who && who !== 'room' ? ids.get(who) ?? null : null,
    actor: { kind: who && who !== 'room' ? 'seat' : 'user', id: who ?? 'room' },
    payload: { ...entry },
  } as unknown as DebateEvent // fmt: skip
}

function ledgerOf(entries: Entry[]): Ledger {
  return entries.reduce((ledger, entry, n) => applyLedgerEvent(ledger, carried(entry, n + 1), ids), empty)
}

const roomQuestion: Entry = {
  type: 'question.added', label: 'Q2', from: 'room', to: 'B', round: 1, text: 'What about shifts?',
}
const round = (n: number, stage: string, seq: number): DebateEvent =>
  ({ v: 1, seq, type: 'round.started', round: n, at: '', actor: { kind: 'user', id: 'room' }, payload: { stage } }) as unknown as DebateEvent // fmt: skip
const offered = (who: string, n: number, stage: string, seq: number): DebateEvent =>
  ({ v: 1, seq, type: 'turn.offered', round: n, at: '', seatId: who, actor: { kind: 'seat', id: who },
    payload: { turnId: `t${seq}`, stage, deadlineAt: null, obligations: [] } }) as unknown as DebateEvent // fmt: skip
const speech = (who: string, n: number, seq: number): DebateEvent =>
  ({ v: 1, seq, type: 'speech.accepted', round: n, at: '', seatId: who, actor: { kind: 'seat', id: who },
    payload: { turnId: `t${seq}` } }) as unknown as DebateEvent // fmt: skip

beforeEach(() => {
  setActivePinia(createPinia())
})

describe('the blind opening (I-066)', () => {
  it("keeps the hub's rule for the seat's duties: none in the opening, the question after it", () => {
    const ledger = ledgerOf(stored.log)
    expect(ledger.questions.map((q) => [q.label, q.seatId, q.toSeatId])).toEqual([['Q1', A, B]])
    // the hub: obligations(log, "B") lists Q1, and obligations(blind(log, "B"), "B") is empty
    expect(obligationsForSeat(ledger, B, letters)).toEqual(stored.told.later)
    expect(obligationsForSeat(ledger, B, letters, 'opening')).toEqual(stored.told.opening)
    expect(obligationsForSeat(ledger, B, letters, 'cross_examination')).toEqual(stored.told.later)
  })

  it("keeps the room's question as a duty in the opening, and the seat's own claim under attack", () => {
    const ledger = ledgerOf([...stored.log, roomQuestion])
    expect(obligationsForSeat(ledger, B, letters, 'opening')).toEqual([{ label: 'Q2', by: 'room' }])
    expect(obligationsForSeat(ledger, A, letters, 'opening')).toEqual([]) // Q1 is A's own question
  })

  it("lists the duty for neither the seat whose turn it is nor the next seat while the opening runs", () => {
    const ledger = ledgerOf(stored.log)
    // A has opened and put Q1 to B; B's turn is open in the opening; A speaks again in round 2.
    const events = [round(1, 'opening', 1), speech(A, 1, 2), carried(stored.log[1], 3), offered(B, 1, 'opening', 4)]
    const turn = {
      turnId: 't4', seat: seat(B, 1), round: 1, stage: 'opening', offered: true, at: '', deadlineAt: null, obligations: [],
    } // fmt: skip
    expect(roomObligations(turn, [seat(A, 0)], ledger, events, letters)).toEqual([])
    // Between two turns of the opening the next opener is shown nothing either.
    expect(roomObligations(null, [seat(B, 1)], ledger, [round(1, 'opening', 1), speech(A, 1, 2)], letters)).toEqual([])
    // The opening over, the question is what B owes.
    const later = [...events, speech(B, 1, 5), round(2, 'cross_exam', 6), offered(A, 2, 'cross_exam', 7)]
    const [owed] = roomObligations({ ...turn, turnId: 't7', seat: seat(A, 0), round: 2, stage: 'cross_examination' }, [seat(B, 1)], ledger, later, letters)
    expect(owed).toMatchObject({ current: false, seat: { id: B }, items: [{ label: 'Q1', by: 'A' }] })
  })

  it("gives the turn form the duties of the open turn's stage", () => {
    const room = useRoom()
    room.ledger = ledgerOf(stored.log)
    room.debate = { id: 'd', seats: [seat(A, 0), seat(B, 1)], status: 'running', round: 1, config: {} } as unknown as Debate
    const opening = [round(1, 'opening', 1), offered(B, 1, 'opening', 2)]
    room.events = opening
    expect(room.openDuties).toEqual([]) // the server sent none: the browser's own ledger, the opening's rule
    room.events = [...opening, speech(B, 1, 3), round(2, 'cross_exam', 4), offered(B, 2, 'cross_exam', 5)]
    expect(room.openDuties).toEqual([{ label: 'Q1', by: 'A' }])
  })
})
