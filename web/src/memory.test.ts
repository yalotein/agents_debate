// Row J.6 (Wave 8 web half): PublishDialog (8 content groups F7 + unchecked-by-default human_text
// A13/F71 + idempotent F72 + CONFLICT handling) and room MemoryTab with B22 trust labels & states.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import type { Debate, DebateEvent } from './api/debates'
import { i18n, setLang } from './i18n'
import Report from './pages/report/Report.vue'
import MemoryTab from './pages/room/MemoryTab.vue'
import { groupRecalledLines, parseRecalledLine } from './pages/room/memoryModel'
import { useRoom } from './stores/room'
import { useSession } from './stores/session'

const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

const PARENT_ID = '11111111-1111-4111-8111-111111111111'
const CHILD_ID = '22222222-2222-4222-8222-222222222222'

const DEBATE_WIRE = {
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
    { id: 's-a', position: 0, status: 'active', name: 'Lin', stance: 'support', kind: 'claude_code', role: '' },
    { id: 's-b', position: 1, status: 'active', name: 'Omar', stance: 'oppose', kind: 'human', role: '', user_id: 'usr_host' },
  ],
}

function makeResult(published: unknown = null) {
  return {
    schema: 'debate-result/1',
    debate_id: PARENT_ID,
    topic: DEBATE_WIRE.topic,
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
    agreed: [{ label: 'A1', seat: 'A', round: 1, text: 'Sick leave fell in UK pilot.', evidence: ['S1'], replies: [] }],
    contested: [{ label: 'B1', seat: 'B', round: 1, text: 'Shift handoffs add cost.', evidence: [], replies: [] }],
    unanswered_attacks: [],
    unexamined: [],
    conceded: [],
    open_questions: [{ label: 'Q1', text: 'What about night shifts?', from: 'room', to: 'A', claim: 'B1', status: 'unanswered' }],
    blind_spots: [{ source: 'unanswered_question', text: 'What about night shifts?', basis: ['Q1'] }],
    dissent: [],
    evidence: [{ id: 'S1', url: 'https://example.org/uk', title: 'UK Pilot', cited_by: ['A'], supports: ['A1'], against: [], reachable: true, grounded: true, contradicted: false }],
    method: { speech_contract: 'speech/2', stages: ['opening', 'rebuttal', 'closing', 'judge'], early_stop: false, web_search: true, judge: { kind: 'claude_code', model: null }, footers: { ok: 4 }, misses: {} },
    memory: { recalled: [], shared_with_remote: false, published },
    events: { first_seq: 1, last_seq: 2 },
    carried: [],
    markdown: '# Pilot\n',
    created_at: '2026-11-20T09:41:00Z',
  }
}

beforeEach(() => {
  setActivePinia(createPinia())
  setLang('en')
})

afterEach(() => {
  useRoom().leave()
  vi.unstubAllGlobals()
  setLang('en')
  document.body.innerHTML = ''
})

describe('PublishDialog and Result memory status (F7, A13, F71, F72, D3)', () => {
  async function mountResult(role: 'owner' | 'member', userId: string, onPublish: (body: unknown) => Response) {
    const session = useSession()
    session.me = { userId, email: `${userId}@example.test`, authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_01', name: 'Lab', kind: 'team', role }]

    vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
      const path = `${url.pathname}${url.search}`
      if (path.endsWith('/memory-publication') && init?.method === 'POST') {
        return Promise.resolve(onPublish(init.body ? JSON.parse(String(init.body)) : {}))
      }
      if (path.includes('/members')) {
        return Promise.resolve(ok({ members: [{ user_id: 'usr_other', email: 'diana@example.test', role: 'owner' }], next_cursor: null }))
      }
      if (path.endsWith('/result')) return Promise.resolve(ok(makeResult(null)))
      if (path.includes('/events')) return Promise.resolve(ok({ items: [], last_seq: 0 }))
      if (path.includes(`/debates/${PARENT_ID}`)) return Promise.resolve(ok(DEBATE_WIRE))
      return Promise.reject(new Error(`unexpected fetch ${path}`))
    })

    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/w/:ws/debates/:id/:tab(report|claims|evidence|transcript|memory)?', component: Report },
        { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
      ],
    })
    await router.push(`/w/team_01/debates/${PARENT_ID}/report`)
    await router.isReady()
    const wrapper = mount(Report, { attachTo: document.body, global: { plugins: [i18n, router] } })
    await flushPromises()
    return { wrapper, router }
  }

  it('defaults 8 groups checked and human_text unchecked, sends selected groups, and updates Result immediately', async () => {
    const sentBodies: unknown[] = []
    const { wrapper } = await mountResult('owner', 'usr_host', (body) => {
      sentBodies.push(body)
      return ok({
        investigation_id: PARENT_ID,
        by: 'usr_host',
        at: '2026-11-22T10:00:00Z',
        include: (body as { include: string[] }).include,
        counts: { findings: 2, open: 1, ruled_out: 0, sources: 1 },
      })
    })

    expect(wrapper.get('[data-testid="memory-status-badge"]').text()).toContain('Not in memory yet')
    await wrapper.get('[data-testid="publish-memory-btn"]').trigger('click')
    await flushPromises()

    for (const g of ['agreed', 'contested', 'unanswered', 'conceded', 'open_questions', 'blind_spots', 'evidence', 'verdict']) {
      const box = document.body.querySelector(`[data-testid="publish-group-${g}"]`) as HTMLInputElement
      expect(box.checked, g).toBe(true)
    }
    const humanBox = document.body.querySelector('[data-testid="publish-human-text"]') as HTMLInputElement
    expect(humanBox.checked).toBe(false)
    expect(document.body.textContent).toContain('Unchecked by default.')

    const verdictBox = document.body.querySelector('[data-testid="publish-group-verdict"]') as HTMLInputElement
    verdictBox.click()
    humanBox.click()
    await flushPromises()

    // Cancel and Publish sit in the dialog's fixed footer, outside the scrolling body; the
    // button still submits the form it names (design 34 section 2: header and footer stay).
    const submit = document.body.querySelector('.dialog-foot [data-testid="publish-submit"]') as HTMLButtonElement | null
    expect(submit).not.toBeNull()
    expect(submit!.form).toBe(document.body.querySelector('#publish-memory-form'))
    expect(submit!.closest('.dialog-body')).toBeNull()
    ;(document.body.querySelector('[data-testid="publish-submit"]') as HTMLButtonElement).click()
    await flushPromises()

    expect(sentBodies).toEqual([
      { include: ['agreed', 'contested', 'unanswered', 'conceded', 'open_questions', 'blind_spots', 'evidence', 'human_text'] },
    ])
    expect(wrapper.get('[data-testid="memory-status-badge"]').text()).toContain('Published to memory')
    expect(wrapper.get('[data-testid="report-memory-section"]').text()).toContain('findings: 2 (1 open), ruled out: 0, sources: 1')
    wrapper.unmount()
  })

  it('blocks empty content groups, handles CONFLICT (publisher & fixed include) and idempotent F72 response', async () => {
    let attempt = 0
    const { wrapper } = await mountResult('owner', 'usr_host', () => {
      attempt++
      if (attempt === 1) {
        return ok({ error: { code: 'CONFLICT', message: 'Conflict', details: { publisher: 'usr_other' } } }, 409)
      }
      if (attempt === 2) {
        return ok({ error: { code: 'CONFLICT', message: 'Conflict', details: { include: ['agreed', 'evidence'] } } }, 409)
      }
      return ok({
        investigation_id: PARENT_ID,
        by: 'usr_other',
        at: '2026-11-22T10:05:00Z',
        include: ['agreed', 'evidence'],
        counts: { findings: 1, open: 0, ruled_out: 0, sources: 1 },
      })
    })

    await wrapper.get('[data-testid="publish-memory-btn"]').trigger('click')
    await flushPromises()

    for (const g of ['agreed', 'contested', 'unanswered', 'conceded', 'open_questions', 'blind_spots', 'evidence', 'verdict']) {
      ;(document.body.querySelector(`[data-testid="publish-group-${g}"]`) as HTMLInputElement).click()
    }
    ;(document.body.querySelector('[data-testid="publish-submit"]') as HTMLButtonElement).click()
    await flushPromises()
    expect(document.body.querySelector('[data-testid="publish-pick-error"]')?.textContent).toContain('Select at least one')
    expect(attempt).toBe(0)

    ;(document.body.querySelector('[data-testid="publish-group-agreed"]') as HTMLInputElement).click()
    ;(document.body.querySelector('[data-testid="publish-submit"]') as HTMLButtonElement).click()
    await flushPromises()
    expect(document.body.querySelector('[data-testid="publish-conflict"]')?.textContent).toContain('diana')

    ;(document.body.querySelector('[data-testid="publish-submit"]') as HTMLButtonElement).click()
    await flushPromises()
    const syncBtn = document.body.querySelector('[data-testid="publish-sync-groups"]') as HTMLButtonElement
    expect(syncBtn).not.toBeNull()
    syncBtn.click()
    await flushPromises()
    expect((document.body.querySelector('[data-testid="publish-group-evidence"]') as HTMLInputElement).checked).toBe(true)
    expect((document.body.querySelector('[data-testid="publish-group-verdict"]') as HTMLInputElement).checked).toBe(false)

    ;(document.body.querySelector('[data-testid="publish-submit"]') as HTMLButtonElement).click()
    await flushPromises()
    expect(wrapper.get('[data-testid="memory-status-badge"]').text()).toContain('Published to memory')
    expect(wrapper.get('[data-testid="report-memory-section"]').text()).toContain('diana')
    wrapper.unmount()
  })

  it('hides Publish to memory button for non-host members', async () => {
    const { wrapper } = await mountResult('member', 'usr_guest', () => ok({}))
    expect(wrapper.find('[data-testid="publish-memory-btn"]').exists()).toBe(false)
    expect(wrapper.get('[data-testid="report-memory-section"]').text()).toContain('Only the host')
    wrapper.unmount()
  })
})

describe('MemoryTab and memoryModel (B22 trust labels, share_with_remote, empty/unavailable)', () => {
  const mkRouter = async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: '/:pathMatch(.*)*', component: { template: '<div />' } }],
    })
    await router.push('/w/team_01/debates/d1/room')
    await router.isReady()
    return router
  }

  const baseDebate = {
    id: CHILD_ID,
    workspaceId: 'team_01',
    title: 'Follow-up',
    topic: 'Topic',
    brief: '',
    language: 'en',
    config: { rounds: 4, memory: { shareWithRemote: false } },
    status: 'running',
    statusReason: null,
    round: 1,
    rounds: 4,
    seatsByKind: { claude_code: 2 },
    createdBy: 'usr_host',
    createdAt: '2026-11-22T09:00:00Z',
    startedAt: '2026-11-22T09:01:00Z',
    endedAt: null,
    lastSeq: 2,
    imported: false,
    fromDebateId: PARENT_ID,
    seats: [],
  } as unknown as Debate

  const ev = (seq: number, type: string, payload: Record<string, unknown>): DebateEvent => ({
    v: 1, debateId: CHILD_ID, seq, type, at: '2026-11-22T09:01:00Z',
    actor: { kind: 'user', id: 'usr_host' }, round: null, seatId: null, payload,
  })

  it('parses recalled lines safely including colons in seat names and Chinese trust labels', () => {
    const invs = [{ id: PARENT_ID, title: 'Four-day week trial' }]
    const agreed = parseRecalledLine(
      '[agreed earlier] "Four-day week trial" (2026-11-20): [A1 agreed] Dr: Lin (support): Sick leave fell 40%.',
      invs,
    )
    expect(agreed).toMatchObject({
      trust: 'settled', sourceDebateId: PARENT_ID, sourceDate: '2026-11-20',
      label: 'A1', status: 'agreed', speaker: 'Dr: Lin', stance: 'support', text: 'Sick leave fell 40%.',
    })

    const ruled = parseRecalledLine(
      '[早先已被放弃] "Four-day week trial" (2026-11-20): Ruled out: [B2] Omar (oppose): Output always drops.',
      invs,
    )
    expect(ruled).toMatchObject({
      trust: 'ruled_out', label: 'B2', status: 'conceded', speaker: 'Omar', stance: 'oppose', text: 'Output always drops.',
    })
    expect(groupRecalledLines([agreed.raw, ruled.raw], invs)).toHaveLength(1)
  })

  it('shows the reason of a recalled concession as the memory wrote it, in the debate language (I-067)', () => {
    // The server writes the reason in the debate's language (agents_debate/service/publish.py,
    // the catalogue's publish.reason.*, spaces around a name included); the memory platform adds
    // the "Ruled out" words before it. The room maps the trust word and shows the rest as it
    // comes: nothing here reads it.
    const invs = [{ id: PARENT_ID, title: '四周工作日试点' }]
    const zh = parseRecalledLine(
      '[早先已被放弃] "四周工作日试点" (2026-11-25): Ruled out: [A1] 林可 (support): 拆分后 CI 时间减半。 — 林可 在第 2 轮因 周宁 的反驳让步：只有单元层变快了。',
      invs,
    )
    expect(zh).toMatchObject({
      trust: 'ruled_out', sourceDebateId: PARENT_ID, label: 'A1', status: 'conceded',
      speaker: '林可', stance: 'support',
      text: '拆分后 CI 时间减半。 — 林可 在第 2 轮因 周宁 的反驳让步：只有单元层变快了。',
    })
    const en = parseRecalledLine(
      '[conceded earlier] "Four-day week trial" (2026-11-25): Ruled out: [B1] Omar (oppose): Output always falls. — conceded by Omar in round 3 after Lin: Output held.',
      invs,
    )
    expect(en.text).toBe('Output always falls. — conceded by Omar in round 3 after Lin: Output held.')
  })

  it('renders recalled claims under B22 trust-label header (en & zh), source link, speaker/stance/status, and share_with_remote', async () => {
    const router = await mkRouter()
    const events: DebateEvent[] = [
      ev(1, 'memory.recalled', {
        status: 'ok',
        method: 'title',
        investigations: [{ id: PARENT_ID, title: 'Four-day week trial' }],
        lines: [
          '[agreed earlier] "Four-day week trial" (2026-11-20): [A1 agreed] Lin (support): Sick leave fell 40%.',
          '[conceded earlier] "Four-day week trial" (2026-11-20): Ruled out: [B2] Omar (oppose): Output always drops.',
        ],
        sharedWithRemote: false,
      }),
    ]
    const wrapper = mount(MemoryTab, {
      props: { ws: 'team_01', debate: baseDebate, events, host: true, ended: false },
      global: { plugins: [i18n, router] },
    })

    expect(wrapper.get('[data-testid="memory-trust-header"]').text()).toContain('Unverified claims from earlier debates')
    expect(wrapper.get('[data-testid="memory-share-remote"]').text()).toContain('Not sent to remote agents')
    const link = wrapper.get('[data-testid="memory-recalled-list"] a')
    expect(link.attributes('href')).toContain(`/w/team_01/debates/${PARENT_ID}/report`)
    expect(link.text()).toContain('Four-day week trial')

    const items = wrapper.findAll('[data-testid="recalled-item"]')
    expect(items).toHaveLength(2)
    expect(items[0].text()).toContain('Agreed earlier')
    expect(items[0].text()).toContain('Lin')
    expect(items[0].text()).toContain('Support')
    expect(items[0].text()).toContain('Agreed')
    expect(items[0].text()).toContain('Sick leave fell 40%.')
    expect(items[1].text()).toContain('Conceded earlier')
    expect(items[1].text()).toContain('Omar')
    expect(items[1].text()).toContain('Oppose')
    expect(items[1].text()).toContain('Conceded')
    expect(wrapper.get('[data-testid="memory-published-section"]').text()).toContain('Nothing is published until the debate ends.')

    setLang('zh')
    await flushPromises()
    expect(wrapper.get('[data-testid="memory-trust-header"]').text()).toContain('早先辩论中未经核实的主张')
    expect(wrapper.get('[data-testid="memory-share-remote"]').text()).toContain('未发送给远程智能体')
    wrapper.unmount()
  })

  it("names a recalled blind spot by its source in the reader's language, never by its identifier (the join-row Check)", async () => {
    // The room's Memory tab of a follow-up showed `[blind spot: unexamined_claim]` as the line's label:
    // `unexamined_claim`, `unanswered_question` and `judge_note` as identifiers, in English and Chinese
    // alike, where the result screen names the same sources in words.
    const router = await mkRouter()
    const events: DebateEvent[] = [
      ev(1, 'memory.recalled', {
        status: 'ok',
        method: 'title',
        investigations: [{ id: PARENT_ID, title: 'Four-day week trial' }],
        lines: [
          '[not settled] "Four-day week trial" (2026-11-20): [blind spot: unexamined_claim] The flaky-test rate was never measured.',
          '[not settled] "Four-day week trial" (2026-11-20): [blind spot: judge_note] Nobody measured absences.',
        ],
        sharedWithRemote: false,
      }),
    ]
    const wrapper = mount(MemoryTab, {
      props: { ws: 'team_01', debate: baseDebate, events, host: true, ended: false },
      global: { plugins: [i18n, router] },
    })
    const items = wrapper.findAll('[data-testid="recalled-item"]')
    expect(items).toHaveLength(2)
    expect(items[0].text()).toContain('Unexamined claim')
    expect(items[0].text()).toContain('Blind spot')
    expect(items[0].text()).toContain('The flaky-test rate was never measured.')
    expect(items[1].text()).toContain('Added by the judge')
    expect(wrapper.text()).not.toContain('unexamined_claim')
    expect(wrapper.text()).not.toContain('judge_note')

    setLang('zh')
    await flushPromises()
    expect(items[0].text()).toContain('未经质询的主张')
    expect(items[1].text()).toContain('裁判补充')
    expect(wrapper.text()).not.toContain('judge_note')
    wrapper.unmount()
  })

  it('shows honest empty, unavailable, shared-with-remote ON, and memory.published event states', async () => {
    const router = await mkRouter()
    const failed = mount(MemoryTab, {
      props: {
        ws: 'team_01',
        debate: { ...baseDebate, config: { rounds: 4, memory: { shareWithRemote: true } } },
        events: [ev(1, 'memory.recalled', { status: 'failed', reason: 'MEMORY_UNAVAILABLE', method: null, investigations: [], lines: [], sharedWithRemote: false })],
        ended: true,
      },
      global: { plugins: [i18n, router] },
    })
    expect(failed.get('[data-testid="memory-unavailable"]').text()).toContain('Memory was unreachable')
    expect(failed.get('[data-testid="memory-unavailable"]').text()).toContain('MEMORY_UNAVAILABLE')
    expect(failed.get('[data-testid="memory-share-remote"]').text()).toContain('Remote agent sharing is enabled')
    failed.unmount()

    const pub = mount(MemoryTab, {
      props: {
        ws: 'team_01',
        debate: baseDebate,
        events: [
          ev(1, 'memory.recalled', { status: 'none', method: 'title', investigations: [], lines: [], sharedWithRemote: false }),
          ev(2, 'memory.published', {
            investigationId: CHILD_ID,
            by: 'usr_host',
            at: '2026-11-22T11:00:00Z',
            include: ['agreed', 'evidence'],
            counts: { findings: 3, open: 1, ruledOut: 1, sources: 2 },
          }),
        ],
        names: new Map([['usr_host', 'host']]),
        ended: true,
      },
      global: { plugins: [i18n, router] },
    })
    expect(pub.get('[data-testid="memory-empty"]').text()).toContain('No earlier debate in memory matched this topic.')
    expect(pub.get('[data-testid="memory-empty"]').text()).not.toMatch(/Matched by/) // the method is no second line
    expect(pub.get('[data-testid="memory-published-section"]').text()).toContain('Published to memory')
    expect(pub.get('[data-testid="memory-published-section"]').text()).toContain('findings: 3 (1 open), ruled out: 1, sources: 2')
    pub.unmount()
  })
})
