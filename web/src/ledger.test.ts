// Row J.4 / Wave 7 web half + F62 (NEW-245): Room Ledger panel (Claims, Evidence, Questions,
// People, Memory slot), live SSE updates on all ledger events, all 5 claim states including agreed,
// "Must answer" obligations list, and clicking a claim to filter related speeches in the stream.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import type { DebateEvent, Ledger } from './api/debates'
import { applyLedgerEvent } from './components/ledgerLive'
import { contestedSubLabel, safeHref } from './components/ledgerModel'
import { i18n, setLang } from './i18n'
import Room from './pages/room/Room.vue'
import { useRoom } from './stores/room'
import { useSession } from './stores/session'

type Listener = (event: MessageEvent) => void

class FakeSource {
  static CLOSED = 2
  static latest: FakeSource | null = null
  readyState = 0
  listeners = new Map<string, Listener[]>()
  onopen: (() => void) | null = null
  onerror: (() => void) | null = null
  constructor() {
    FakeSource.latest = this
  }
  addEventListener(type: string, fn: Listener) {
    const list = this.listeners.get(type) ?? []
    list.push(fn)
    this.listeners.set(type, list)
  }
  emit(type: string, data: unknown) {
    const msg = { data: JSON.stringify(data) } as MessageEvent
    for (const fn of this.listeners.get(type) ?? []) fn(msg)
  }
  close() {}
}

const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })

beforeEach(() => {
  setActivePinia(createPinia())
  FakeSource.latest = null
  vi.stubGlobal('EventSource', FakeSource)
  setLang('en')
})

afterEach(() => {
  useRoom().leave()
  vi.unstubAllGlobals()
  setLang('en')
})

describe('ledgerModel pure rules', () => {
  it('computes A1 contested sub-labels and safe external hrefs', () => {
    expect(contestedSubLabel('A', [{ by: 'B', round: 2, move: 'rebut', answeredRound: null }])).toBe('attacked')
    expect(contestedSubLabel('A', [{ by: 'B', round: 2, move: 'rebut', answeredRound: 3 }])).toBe('defended')
    expect(
      contestedSubLabel('A', [
        { by: 'B', round: 2, move: 'rebut', answeredRound: null },
        { by: 'B', round: 3, move: 'concede', answeredRound: null },
      ]),
    ).toBe('defended')
    expect(safeHref('https://example.org/a')).toBe('https://example.org/a')
    expect(safeHref('http://example.org/b')).toBe('http://example.org/b')
    expect(safeHref('javascript:alert(1)')).toBeNull()
    expect(safeHref('data:text/html,hi')).toBeNull()
  })

  it('reduces all 6 ledger SSE events and recomputes contradicted sources', () => {
    const byLetter = new Map([['A', 's-a'], ['B', 's-b']])
    const ev = (seq: number, type: string, payload: Record<string, unknown>, seatId: string | null = null): DebateEvent => ({
      v: 1, debateId: 'd1', seq, type, at: '2026-11-22T10:00:00Z', actor: { kind: 'runner', id: null }, round: 1, seatId, payload,
    })
    let book: Ledger = { debateId: 'd1', claims: [], questions: [], blindSpots: [] }
    book = applyLedgerEvent(book, ev(1, 'claim.added', { label: 'A1', seat: 'A', round: 1, text: 'Fast.', evidence: [{ url: 'https://a.test', title: 'A', reachable: true, grounded: null }] }, 's-a'), byLetter)
    book = applyLedgerEvent(book, ev(2, 'reply.added', { claim: 'A1', seat: 'B', round: 2, move: 'rebut', text: 'Slow.', effect: null, evidence: [{ url: 'https://b.test', title: 'B', reachable: false, grounded: false }] }, 's-b'), byLetter)
    book = applyLedgerEvent(book, ev(3, 'claim.status_changed', { label: 'A1', status: 'contested', round: 2 }), byLetter)
    expect(book.claims[0].status).toBe('contested')
    expect(book.claims[0].evidence[0].contradicted).toBe(true)

    book = applyLedgerEvent(book, ev(4, 'question.added', { label: 'Q1', from: 'room', to: 'A', claim: 'A1', round: 2, text: 'Latency?' }), byLetter)
    expect(book.questions[0].status).toBe('open')
    book = applyLedgerEvent(book, ev(5, 'question.answered', { label: 'Q1', seat: 'A', round: 3, text: '12 ms.' }), byLetter)
    expect(book.questions[0].status).toBe('answered')
    book = applyLedgerEvent(book, ev(6, 'blind_spot.added', { source: 'room_flag', text: 'Check cost.', basis: [] }), byLetter)
    expect(book.blindSpots).toHaveLength(1)
  })
})

describe('Room Ledger panel live SSE updates, 5 claim states, Must answer, and claim filtering', () => {
  it('loads ledger.get, updates live on SSE events, shows all 5 claim states + Must answer, and filters transcript on claim click', async () => {
    const session = useSession()
    session.me = { userId: 'usr_host', email: 'host@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_01', name: 'Lab', kind: 'team', role: 'owner' }]

    const initialLedger = {
      debate_id: 'd-live-1',
      claims: [
        {
          label: 'A1', seat_id: 's-a', round: 1, text: 'K3 cuts test time in half.', status: 'contested',
          evidence: [{ url: 'https://a.example/bench', title: 'Bench', reachable: true, grounded: true, contradicted: true }],
          replies: [{ seat_id: 's-b', round: 2, move: 'rebut', text: 'Only on unit tests.', evidence: [{ url: 'https://b.example/ci', title: 'CI', reachable: false, grounded: null }], answered_round: null, withdrawn_round: null }],
        },
        { label: 'A2', seat_id: 's-a', round: 1, text: 'Setup needs no new GPU.', status: 'open', evidence: [], replies: [] },
        {
          label: 'B1', seat_id: 's-b', round: 1, text: 'Separate coding from chat evals.', status: 'agreed', evidence: [],
          replies: [{ seat_id: 's-a', round: 2, move: 'concede', text: 'Agreed.', evidence: [], answered_round: null, withdrawn_round: null }],
        },
        {
          label: 'B2', seat_id: 's-b', round: 1, text: 'Migration takes two months.', status: 'conceded', evidence: [],
          replies: [{ seat_id: 's-b', round: 2, move: 'concede', text: 'Two weeks is realistic.', evidence: [], answered_round: null, withdrawn_round: null }],
        },
        {
          label: 'C1', seat_id: 's-c', round: 1, text: 'Cold starts are free.', status: 'unanswered', evidence: [],
          replies: [{ seat_id: 's-a', round: 2, move: 'rebut', text: 'They add 3 s.', evidence: [], answered_round: null, withdrawn_round: null }],
        },
      ],
      questions: [
        { label: 'Q1', seat_id: null, to_seat_id: 's-a', claim: 'A1', round: 2, text: 'What about integration tests?', status: 'open' },
      ],
      blind_spots: [
        { source: 'room_flag', text: 'No security review yet.', basis: [] },
      ],
    }

    const initialEvents = {
      items: [
        { v: 1, debate_id: 'd-live-1', seq: 1, type: 'round.started', at: '2026-11-22T10:00:00Z', actor: { kind: 'runner', id: null }, round: 1, seat_id: null, payload: { stage: 'opening' } },
        { v: 1, debate_id: 'd-live-1', seq: 2, type: 'speech.accepted', at: '2026-11-22T10:01:00Z', actor: { kind: 'seat', id: 's-a' }, round: 1, seat_id: 's-a', payload: { stage: 'opening', text: 'First speech establishing A1 and A2.' } },
        { v: 1, debate_id: 'd-live-1', seq: 3, type: 'speech.accepted', at: '2026-11-22T10:02:00Z', actor: { kind: 'seat', id: 's-b' }, round: 2, seat_id: 's-b', payload: { stage: 'rebuttal', text: 'Second speech rebutting A1.' } },
        { v: 1, debate_id: 'd-live-1', seq: 4, type: 'speech.accepted', at: '2026-11-22T10:03:00Z', actor: { kind: 'seat', id: 's-c' }, round: 1, seat_id: 's-c', payload: { stage: 'opening', text: 'Unrelated third speech about C1.' } },
        {
          v: 1, debate_id: 'd-live-1', seq: 5, type: 'turn.offered', at: '2026-11-22T10:04:00Z',
          actor: { kind: 'runner', id: null }, round: 2, seat_id: 's-a',
          payload: {
            turn_id: 't-next',
            stage: 'rebuttal',
            deadline_at: '2026-11-22T10:19:00Z',
            obligations: [{ label: 'A1', by: 'B' }, { label: 'Q1', by: 'room' }],
          },
        },
      ],
      last_seq: 5,
    }

    vi.stubGlobal('fetch', (url: URL) => {
      const path = `${url.pathname}${url.search}`
      if (path.includes('/members')) return Promise.resolve(ok({ members: [], next_cursor: null }))
      if (path.endsWith('/ledger')) return Promise.resolve(ok(initialLedger))
      if (path.includes('/events')) return Promise.resolve(ok(initialEvents))
      if (path.includes('/debates/d-live-1')) {
        return Promise.resolve(
          ok({
            id: 'd-live-1', workspace_id: 'team_01', title: 'Live Ledger', topic: 'Live Ledger Topic',
            brief: '', language: 'en', config: { rounds: 4, interventions: 'all' },
            status: 'running', status_reason: null, round: 2, rounds: 4,
            seats_by_kind: { claude_code: 3 }, created_by: 'usr_host',
            created_at: '2026-11-22T10:00:00Z', started_at: '2026-11-22T10:00:00Z', ended_at: null,
            last_seq: 5, imported: false,
            seats: [
              { id: 's-a', position: 0, status: 'active', name: 'Agent A', stance: 'support', kind: 'claude_code', role: '' },
              { id: 's-b', position: 1, status: 'active', name: 'Agent B', stance: 'oppose', kind: 'claude_code', role: '' },
              { id: 's-c', position: 2, status: 'active', name: 'Agent C', stance: 'neutral', kind: 'claude_code', role: '' },
            ],
          }),
        )
      }
      return Promise.reject(new Error(`unexpected fetch ${path}`))
    })

    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/w/:ws/debates/:id/room', component: Room },
        { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
      ],
    })
    await router.push('/w/team_01/debates/d-live-1/room')
    await router.isReady()

    const wrapper = mount(Room, { global: { plugins: [i18n, router] } })
    await flushPromises()

    // All 5 claim states rendered, including F62 agreed (check-check + .claim-agreed)
    expect(wrapper.get('[data-testid="claim-A1"]').text()).toContain('Contested: attacked')
    expect(wrapper.get('[data-testid="claim-A2"]').text()).toContain('Open')
    const agreed = wrapper.get('[data-testid="claim-B1"]')
    expect(agreed.classes()).toContain('claim-agreed')
    expect(agreed.text()).toContain('Agreed')
    expect(agreed.find('svg.lucide-check-check').exists()).toBe(true)
    expect(wrapper.get('[data-testid="claim-B2"]').text()).toContain('Conceded')
    expect(wrapper.get('[data-testid="claim-C1"]').text()).toContain('Unanswered')

    // "Must answer" obligations from turn.offered
    const duties = wrapper.get('[data-testid="must-answer"]').text()
    expect(duties).toContain('Must answer')
    expect(duties).toContain('A1')
    expect(duties).toContain('Q1')

    // Live SSE updates: claim.added, reply.added (answers A1), claim.status_changed, question.answered, blind_spot.added, speech.accepted
    FakeSource.latest?.emit('speech.accepted', {
      v: 1, debate_id: 'd-live-1', seq: 6, type: 'speech.accepted', at: '2026-11-22T10:05:00Z',
      actor: { kind: 'seat', id: 's-a' }, round: 2, seat_id: 's-a',
      payload: { turn_id: 't-next', stage: 'rebuttal', text: 'Integration tests also run twice as fast.' },
    })
    FakeSource.latest?.emit('reply.added', {
      v: 1, debate_id: 'd-live-1', seq: 7, type: 'reply.added', at: '2026-11-22T10:05:01Z',
      actor: { kind: 'runner', id: null }, round: 2, seat_id: 's-a',
      payload: { claim: 'A1', seat: 'A', round: 2, move: 'clarify', text: 'Covers integration too.', effect: 'answers', evidence: [] },
    })
    FakeSource.latest?.emit('claim.added', {
      v: 1, debate_id: 'd-live-1', seq: 8, type: 'claim.added', at: '2026-11-22T10:05:02Z',
      actor: { kind: 'runner', id: null }, round: 2, seat_id: 's-a',
      payload: { label: 'A3', seat: 'A', round: 2, text: 'Caching cuts cold starts.', evidence: [] },
    })
    FakeSource.latest?.emit('claim.status_changed', {
      v: 1, debate_id: 'd-live-1', seq: 9, type: 'claim.status_changed', at: '2026-11-22T10:05:03Z',
      actor: { kind: 'runner', id: null }, round: 2, seat_id: null,
      payload: { label: 'A2', status: 'agreed', round: 2 },
    })
    FakeSource.latest?.emit('question.answered', {
      v: 1, debate_id: 'd-live-1', seq: 10, type: 'question.answered', at: '2026-11-22T10:05:04Z',
      actor: { kind: 'runner', id: null }, round: 2, seat_id: 's-a',
      payload: { label: 'Q1', seat: 'A', round: 2, text: 'Covered in R2.' },
    })
    FakeSource.latest?.emit('blind_spot.added', {
      v: 1, debate_id: 'd-live-1', seq: 11, type: 'blind_spot.added', at: '2026-11-22T10:05:05Z',
      actor: { kind: 'runner', id: null }, round: 2, seat_id: null,
      payload: { source: 'unexamined_claim', text: 'Caching cuts cold starts.', basis: ['A3'] },
    })
    await flushPromises()

    // A1 flipped from attacked -> defended via live reply.added!
    expect(wrapper.get('[data-testid="claim-A1"]').text()).toContain('Contested: defended')
    // A3 added live and A2 flipped to agreed live!
    expect(wrapper.get('[data-testid="claim-A3"]').text()).toContain('Caching cuts cold starts.')
    expect(wrapper.get('[data-testid="claim-A2"]').text()).toContain('Agreed')

    // Clicking claim A1 filters transcript to related speeches only. The selection is written into
    // the room's link (`?claim=A1`) and read back from it (roomLink.test.ts), so it lands a tick later.
    expect(wrapper.text()).toContain('Unrelated third speech about C1.')
    await wrapper.get('[data-testid="claim-A1"] .claim-trigger').trigger('click')
    await flushPromises()
    expect(wrapper.get('[data-testid="claim-stream-filter"]').text()).toContain('A1')
    expect(wrapper.text()).toContain('First speech establishing A1 and A2.')
    expect(wrapper.text()).toContain('Second speech rebutting A1.')
    expect(wrapper.text()).not.toContain('Unrelated third speech about C1.')

    // Clearing restores all speeches
    await wrapper.get('[data-testid="claim-stream-filter"] button').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Unrelated third speech about C1.')

    // Switch to Evidence, Questions, and Memory tabs
    await wrapper.get('#ledger-tab-evidence').trigger('click')
    expect(wrapper.get('[data-testid="source-S1"]').text()).toContain('URL responded, not fact-checked')
    expect(wrapper.get('[data-testid="source-S1"]').text()).toContain('Contradicted')

    await wrapper.get('#ledger-tab-questions').trigger('click')
    expect(wrapper.get('[data-testid="question-Q1"]').text()).toContain('Answered')
    expect(wrapper.text()).toContain('No security review yet.')

    await wrapper.get('#ledger-tab-memory').trigger('click')
    expect(wrapper.get('[data-testid="memory-tab-shell"]').text()).toContain('Nothing is published until the debate ends.')

    wrapper.unmount()
  })
})
