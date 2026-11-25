// The Lineage tab's own logic (I-039): the line of a debate from the rows of `debates.list`, and
// where each carried item was settled: in this debate's claim or question of the same words, which
// the service found and named (`ownLabel`; K:WEB-4, K:SVC-2), never in this debate's item of the
// carried label. The tab on the report is in lineageTab.test.ts.
import { describe, expect, it } from 'vitest'
import type { Carried, DebateEvent, ListedDebate, Result } from './api/debates'
import { CLAIM_STATES, counted, lineOf, settled } from './pages/report/lineage'

const WS = 'team 1'
const CHILD = '/w/team%201/debates/child-1'
const PARENT = '/w/team%201/debates/parent-1'

const listed = (id: string, over: Partial<ListedDebate> = {}): ListedDebate =>
  ({
    id,
    title: '',
    topic: `Topic ${id}`,
    language: 'en',
    status: 'completed',
    statusReason: null,
    createdBy: 'u-host',
    createdAt: '2026-11-20T09:00:00Z',
    endedAt: null,
    round: 3,
    rounds: 3,
    seatsByKind: {},
    imported: false,
    fromDebateId: null,
    verdict: null,
    claims: {},
    carried: [],
    ...over,
  }) as ListedDebate

const item = (over: Partial<Carried> = {}): Carried => ({
  fromDebateId: 'parent-1',
  label: 'A2',
  state: 'contested',
  text: 'Lin (support): Morale rose.',
  ownState: 'open',
  ownLabel: 'B1', // this debate's claim of the same words, under its own label
  ...over,
})

const claim = { label: 'B1', seat: 'B', round: 1, text: 'Morale rose.', evidence: [], replies: [] }
const result = (over: Partial<Result> = {}) =>
  ({
    debateId: 'child-1',
    agreed: [],
    contested: [claim],
    unansweredAttacks: [],
    unexamined: [],
    conceded: [],
    openQuestions: [],
    ...over,
  }) as unknown as Result

const event = (type: string, payload: Record<string, unknown>, seq: number): DebateEvent =>
  ({ type, payload, seq }) as unknown as DebateEvent

const ASKED = event('question.added', { label: 'Q2', text: 'What about shifts?' }, 5)
const SPEECH = event('speech.accepted', { seat_id: 's-b', payload: { text: 'The rota log.' } }, 8)
const ANSWERED = event('question.answered', { label: 'Q2', text: 'The rota log.' }, 9)
const question = (over: Partial<Carried> = {}) =>
  item({ label: 'Q1', state: 'unanswered', text: 'Omar: What about shifts?', ownLabel: 'Q2', ...over })

describe('the line of a debate', () => {
  const a = listed('a')
  const b = listed('b', { fromDebateId: 'a', createdAt: '2026-11-21T09:00:00Z' })
  const c = listed('c', { fromDebateId: 'b', createdAt: '2026-11-22T09:00:00Z' })
  const e = listed('e', { fromDebateId: 'c', createdAt: '2026-11-23T09:00:00Z' })
  const d = listed('d', { fromDebateId: 'c', createdAt: '2026-11-24T09:00:00Z', status: 'draft' })
  const f = listed('f', { fromDebateId: 'e', createdAt: '2026-11-25T09:00:00Z' })
  const items = [listed('x'), f, d, e, c, b, a] // newest first, as the list gives them
  const shape = (rows: { debate: ListedDebate; depth: number }[]) => rows.map(({ debate, depth }) => [debate.id, depth])

  it('is its ancestors from the earliest, itself, then the follow-ups that continue it and theirs', () => {
    expect(shape(lineOf(items, 'c'))).toEqual([['a', -2], ['b', -1], ['c', 0], ['e', 1], ['f', 2], ['d', 1]])
    expect(shape(lineOf(items, 'a'))).toEqual([['a', 0], ['b', 1], ['c', 2], ['e', 3], ['f', 4], ['d', 3]])
    expect(shape(lineOf(items, 'x'))).toEqual([['x', 0]]) // neither parent nor follow-up
  })

  it('leaves out a debate that is gone, and ends a line that loops', () => {
    expect(shape(lineOf([a, c, d], 'c'))).toEqual([['c', 0], ['d', 1]]) // its parent b is gone
    expect(shape(lineOf([b, c, d], 'c'))).toEqual([['b', -1], ['c', 0], ['d', 1]]) // and b's parent a
    const loop = [listed('p', { fromDebateId: 'q' }), listed('q', { fromDebateId: 'p' })]
    expect(shape(lineOf(loop, 'p'))).toEqual([['q', -1], ['p', 0]])
    expect(lineOf([], 'c')).toEqual([])
  })
})

describe('what a line row says of its claims', () => {
  it('counts them by final state in the order the report counts them, leaving out an empty state', () => {
    expect(CLAIM_STATES).toEqual(['agreed', 'contested', 'conceded', 'unanswered', 'open'])
    expect(counted({ agreed: 1, contested: 2, unanswered: 0, open: 3, conceded: 0 })).toEqual([
      ['agreed', 1],
      ['contested', 2],
      ['open', 3],
    ])
    expect(counted({})).toEqual([])
  })
})

describe('where a carried item was settled', () => {
  it("is this debate's claim of the same words, under its own label, with its text: the claim's speeches", () => {
    // The carried A2 was taken up here as B1: the link and the text are B1's, never this debate's A2's.
    expect(settled(item(), result(), [], WS)).toEqual({
      item: item(),
      ownText: 'Morale rose.',
      ownLabel: 'B1',
      inParent: false,
      link: { path: `${CHILD}/transcript`, query: { claim: 'B1' } },
    })
    // a claim the result does not hold under that label: no text, and still where this debate shows it
    expect(settled(item({ ownLabel: 'B4' }), result(), [], WS).ownText).toBeNull()
    // a result of a server that named no label: this debate's item of the carried label, as before
    expect(settled(item({ ownLabel: undefined }), result(), [], WS).ownLabel).toBe('A2')
  })

  it('is the speech that answered a question: the one stored before the ledger marked it answered', () => {
    const done = question({ ownState: 'answered' })
    expect(settled(done, result(), [ASKED, SPEECH, ANSWERED], WS)).toEqual({
      item: done,
      ownText: 'What about shifts?',
      ownLabel: 'Q2',
      inParent: false,
      link: { path: `${CHILD}/transcript`, query: { speech: '8' } },
    })
    // no speech before the entry (a record that should not exist): the question's row is still where it is shown
    expect(settled(done, result(), [ASKED, ANSWERED], WS).link).toEqual({ path: `${CHILD}/report`, query: { question: 'Q2' } })
  })

  it("is the question's row on the report page while it is left open or unanswered", () => {
    for (const ownState of ['open', 'unanswered']) {
      expect(settled(question({ ownState }), result(), [ASKED], WS)).toEqual({
        item: question({ ownState }),
        ownText: 'What about shifts?',
        ownLabel: 'Q2',
        inParent: false,
        link: { path: `${CHILD}/report`, query: { question: 'Q2' } },
      })
    }
  })

  it("is on the parent's report page when this debate never took the statement up", () => {
    const left = item({ label: 'A9', ownState: 'not_examined', ownLabel: null })
    expect(settled(left, result(), [], WS)).toEqual({
      item: left,
      ownText: null,
      ownLabel: null,
      inParent: true,
      link: { path: `${PARENT}/report`, query: { claim: 'A9' } },
    })
    const unasked = question({ label: 'Q3', ownState: 'not_examined', ownLabel: null })
    expect(settled(unasked, result(), [], WS).link).toEqual({ path: `${PARENT}/report`, query: { question: 'Q3' } })
  })
})
