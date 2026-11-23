// Row J.6 (Wave 8 web half): Follow-up create flow (`?from=<debate_id>` -> `from_debate_id`) and
// lineage display on Report (with `carried[]`), Room header, and Debates list (F70, 35 B7/B8).
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { i18n, setLang } from './i18n'
import Debates from './pages/Debates.vue'
import Report from './pages/report/Report.vue'
import Room from './pages/room/Room.vue'
import Setup from './pages/setup/Setup.vue'
import { useRoom } from './stores/room'
import { useSession } from './stores/session'

const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

const PARENT_ID = '11111111-1111-4111-8111-111111111111'
const CHILD_ID = '22222222-2222-4222-8222-222222222222'

const PARENT_DEBATE = {
  id: PARENT_ID,
  workspace_id: 'team_01',
  title: 'Four-day week trial',
  topic: 'Should we run a four-day work week trial?',
  brief: 'Compare sick leave and output.',
  language: 'en',
  config: { rounds: 4, early_stop: true, web_search: true, interventions: 'all', memory: { share_with_remote: false } },
  status: 'completed',
  status_reason: 'max_rounds',
  round: 4,
  rounds: 4,
  seats_by_kind: { claude_code: 2, human: 1 },
  created_by: 'usr_host',
  created_at: '2026-11-20T09:00:00Z',
  started_at: '2026-11-20T09:01:00Z',
  ended_at: '2026-11-20T09:40:00Z',
  last_seq: 2,
  imported: false,
  from_debate_id: null,
  seats: [
    { id: 's-a', position: 0, status: 'active', name: 'Lin', stance: 'support', kind: 'claude_code', role: 'Check sick leave' },
    { id: 's-b', position: 1, status: 'active', name: 'Omar', stance: 'oppose', kind: 'human', role: 'Check output', user_id: 'usr_host' },
    { id: 's-j', position: 2, status: 'active', name: 'Judge', stance: 'judge', kind: 'claude_code', role: '' },
  ],
}

const CHILD_DEBATE = {
  ...PARENT_DEBATE,
  id: CHILD_ID,
  title: 'Shift coverage follow-up',
  topic: 'How should shift coverage work in the trial?',
  from_debate_id: PARENT_ID,
}

function makeResult(debateId: string, carried: unknown[] = []) {
  return {
    schema: 'debate-result/1',
    debate_id: debateId,
    topic: debateId === CHILD_ID ? CHILD_DEBATE.topic : PARENT_DEBATE.topic,
    language: 'en',
    status: 'completed',
    status_reason: 'max_rounds',
    started_at: '2026-11-20T09:01:00Z',
    ended_at: '2026-11-20T09:40:00Z',
    rounds: 4,
    seats: [
      { seat_id: 's-a', letter: 'A', name: 'Lin', stance: 'support', kind: 'claude_code', model: 'sonnet', external: false, speeches: 2, failures: 0 },
      { seat_id: 's-b', letter: 'B', name: 'Omar', stance: 'oppose', kind: 'human', model: null, external: false, speeches: 2, failures: 0 },
    ],
    synthesis: {
      method: 'judge_seat', text: 'Run a bounded pilot.', recommendation: 'Run a 3-month trial.',
      confidence: 0.78, decisive_claims: ['A1'], decided: true, reason: null,
    },
    positions: [],
    agreed: [],
    contested: [],
    unanswered_attacks: [],
    unexamined: [],
    conceded: [],
    open_questions: [],
    blind_spots: [],
    dissent: [],
    evidence: [],
    method: { speech_contract: 'speech/2', stages: ['opening', 'rebuttal', 'closing', 'judge'], early_stop: false, web_search: true, judge: { kind: 'claude_code', model: null }, footers: { ok: 4 }, misses: {} },
    memory: { recalled: [], shared_with_remote: false, published: null },
    events: { first_seq: 1, last_seq: 2 },
    carried,
    markdown: '# Pilot\n',
    created_at: '2026-11-20T09:41:00Z',
  }
}

class FakeSource {
  static CLOSED = 2
  readyState = 0
  addEventListener() {}
  close() {}
}

beforeEach(() => {
  setActivePinia(createPinia())
  setLang('en')
  vi.stubGlobal('EventSource', FakeSource)
})

afterEach(() => {
  useRoom().leave()
  vi.unstubAllGlobals()
  setLang('en')
})

describe('Follow-up create flow (from_debate_id) and lineage (F70, 35 B7/B8)', () => {
  it('navigates from Result to /new?from=<id>, prefills parent debate, and sends from_debate_id on create', async () => {
    const session = useSession()
    session.me = { userId: 'usr_host', email: 'host@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_01', name: 'Lab', kind: 'team', role: 'owner' }]

    const createdPayloads: Record<string, unknown>[] = []
    vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
      const path = `${url.pathname}${url.search}`
      if (path.includes('/members')) return Promise.resolve(ok({ members: [], next_cursor: null }))
      if (path.endsWith('/debates') && init?.method === 'POST') {
        const body = JSON.parse(String(init.body)) as Record<string, unknown>
        createdPayloads.push(body)
        return Promise.resolve(ok({ ...CHILD_DEBATE, status: 'draft', topic: String(body.topic ?? '') }, 201))
      }
      if (path.endsWith('/result')) return Promise.resolve(ok(makeResult(PARENT_ID)))
      if (path.includes('/events')) return Promise.resolve(ok({ items: [], last_seq: 0 }))
      if (path.includes(`/debates/${PARENT_ID}`)) return Promise.resolve(ok(PARENT_DEBATE))
      if (path.includes(`/debates/${CHILD_ID}`)) return Promise.resolve(ok({ ...CHILD_DEBATE, status: 'draft' }))
      return Promise.reject(new Error(`unexpected fetch ${path}`))
    })

    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/w/:ws/debates/new', component: Setup },
        { path: '/w/:ws/debates/:id/setup/:step(topic|roster|protocol|review)', component: Setup },
        { path: '/w/:ws/debates/:id/:tab(report|claims|evidence|transcript|memory)?', component: Report },
        { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
      ],
    })
    await router.push(`/w/team_01/debates/${PARENT_ID}/report`)
    await router.isReady()

    // 1. Mount real RouterView at Result screen and click "Start follow-up debate"
    const app = mount({ template: '<RouterView />' }, { global: { plugins: [i18n, router] } })
    await flushPromises()
    await app.get('[data-testid="start-followup-btn"]').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.fullPath).toBe(`/w/team_01/debates/new?from=${PARENT_ID}`)

    // 2. Setup loads parent debate, shows banner, prefills editable topic/brief/seats
    const banner = app.get('[data-testid="followup-banner"]')
    expect(banner.text()).toContain('Follow-up to:')
    expect(banner.text()).toContain('Four-day week trial')
    expect(banner.find('a').attributes('href')).toContain(`/w/team_01/debates/${PARENT_ID}/report`)

    const topicInput = app.get('textarea')
    expect((topicInput.element as HTMLTextAreaElement).value).toBe(PARENT_DEBATE.topic)
    await topicInput.setValue('How should night shifts work under a four-day week?')

    // Advance to step 2 -> triggers debates.create with from_debate_id
    await app.get('button.btn-primary').trigger('click')
    await flushPromises()
    expect(createdPayloads).toHaveLength(1)
    const sent = createdPayloads[0]
    expect(sent.from_debate_id).toBe(PARENT_ID)
    expect(sent.topic).toBe('How should night shifts work under a four-day week?')
    expect((sent.seats as { name: string }[]).map((s) => s.name)).toEqual(['Lin', 'Omar', 'Judge'])
    app.unmount()
  })

  it('shows lineage link and carried items on Result, lineage in Room header, and follow-up badge in Debates list', async () => {
    const session = useSession()
    session.me = { userId: 'usr_host', email: 'host@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_01', name: 'Lab', kind: 'team', role: 'owner' }]

    const carried = [{ from_debate_id: PARENT_ID, label: 'B1', state: 'contested', text: 'Shift handoffs add cost.' }]
    vi.stubGlobal('fetch', (url: URL) => {
      const path = `${url.pathname}${url.search}`
      if (path.includes('/members')) return Promise.resolve(ok({ members: [], next_cursor: null }))
      if (path.endsWith('/ledger')) return Promise.resolve(ok({ debate_id: CHILD_ID, claims: [], questions: [], blind_spots: [] }))
      if (path.endsWith('/result')) return Promise.resolve(ok(makeResult(CHILD_ID, carried)))
      if (path.includes('/events')) return Promise.resolve(ok({ items: [], last_seq: 0 }))
      if (path.includes(`/debates/${CHILD_ID}`)) return Promise.resolve(ok(CHILD_DEBATE))
      if (path.includes(`/debates/${PARENT_ID}`)) return Promise.resolve(ok(PARENT_DEBATE))
      if (path.includes('/debates')) {
        return Promise.resolve(ok({ items: [CHILD_DEBATE, PARENT_DEBATE], next_cursor: null }))
      }
      return Promise.reject(new Error(`unexpected fetch ${path}`))
    })

    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/w/:ws', component: Debates },
        { path: '/w/:ws/debates/:id/room', component: Room },
        { path: '/w/:ws/debates/:id/:tab(report|claims|evidence|transcript|memory)?', component: Report },
        { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
      ],
    })

    // Result lineage + carried[]
    await router.push(`/w/team_01/debates/${CHILD_ID}/report`)
    await router.isReady()
    const reportWrapper = mount(Report, { global: { plugins: [i18n, router] } })
    await flushPromises()
    const lineage = reportWrapper.get('[data-testid="lineage-line"]')
    expect(lineage.text()).toContain('Follow-up to')
    expect(lineage.text()).toContain('Four-day week trial')
    expect(lineage.find('a').attributes('href')).toContain(`/w/team_01/debates/${PARENT_ID}/report`)
    const carriedEl = reportWrapper.get('[data-testid="carried-section"]')
    expect(carriedEl.text()).toContain('B1')
    expect(carriedEl.text()).toContain('In parent: Contested')
    expect(carriedEl.text()).toContain('Shift handoffs add cost.')
    reportWrapper.unmount()

    // Debates list follow-up indicator
    await router.push('/w/team_01')
    await flushPromises()
    const listWrapper = mount(Debates, { global: { plugins: [i18n, router] } })
    await flushPromises()
    const badges = listWrapper.findAll('[data-testid="followup-badge"]')
    expect(badges).toHaveLength(1)
    expect(badges[0].text()).toContain('Follow-up')
    listWrapper.unmount()

    // Room header lineage line (running follow-up debate)
    vi.stubGlobal('fetch', (url: URL) => {
      const path = `${url.pathname}${url.search}`
      if (path.includes('/members')) return Promise.resolve(ok({ members: [], next_cursor: null }))
      if (path.endsWith('/ledger')) return Promise.resolve(ok({ debate_id: CHILD_ID, claims: [], questions: [], blind_spots: [] }))
      if (path.includes('/events')) return Promise.resolve(ok({ items: [], last_seq: 0 }))
      if (path.includes(`/debates/${CHILD_ID}`)) return Promise.resolve(ok({ ...CHILD_DEBATE, status: 'running' }))
      if (path.includes(`/debates/${PARENT_ID}`)) return Promise.resolve(ok(PARENT_DEBATE))
      return Promise.reject(new Error(`unexpected fetch ${path}`))
    })
    await router.push(`/w/team_01/debates/${CHILD_ID}/room`)
    await flushPromises()
    const roomWrapper = mount(Room, { global: { plugins: [i18n, router] } })
    await flushPromises()
    const roomLineage = roomWrapper.get('[data-testid="room-lineage"]')
    expect(roomLineage.text()).toContain('Four-day week trial')
    expect(roomLineage.find('a').attributes('href')).toContain(`/w/team_01/debates/${PARENT_ID}/report`)
    roomWrapper.unmount()
  })
})
