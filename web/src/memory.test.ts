// Row J.6 (Wave 8 web half): PublishDialog (8 content groups F7 + unchecked-by-default human_text
// A13/F71 + idempotent F72 + CONFLICT handling) and the Result page's memory status. The room's
// MemoryTab and its model are in `memoryTab.test.ts` (the file was split by job in row K.7).
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { i18n, setLang } from './i18n'
import type { Result } from './api/debates'
import { groupCount } from './pages/room/memoryModel'
import Report from './pages/report/Report.vue'
import { useRoom } from './stores/room'
import { useSession } from './stores/session'

const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

const PARENT_ID = '11111111-1111-4111-8111-111111111111'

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
  async function mountResult(
    role: 'owner' | 'member',
    userId: string,
    onPublish: (body: unknown) => Response,
    result: unknown = makeResult(null),
  ) {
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
      if (path.endsWith('/result')) return Promise.resolve(ok(result))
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

  it('counts and names with the contested group every open claim another seat replied to (R3 lenses:ADSEC-6)', async () => {
    // A ticked "contested" writes the claims in that state and the open claims another seat
    // examined (the service's publish record): the dialog's count said the first alone.
    const result: Record<string, unknown> = makeResult(null)
    const open = (label: string, by: string[]) => ({
      label, seat: 'A', round: 3, text: `${label} is still open.`, evidence: [],
      replies: by.map((seat, i) => ({ by: seat, round: 4 + i, move: 'rebut', text: 'A reply.', answered_round: null })),
    })
    result.unexamined = [open('C1', ['B']), open('C2', []), open('C3', ['A'])]
    // B1 is contested; C1 was examined by B; C2 and C3 were not examined by another seat
    expect(groupCount(result as unknown as Result, 'contested')).toBe(2)

    const { wrapper } = await mountResult('owner', 'usr_host', () => ok({}), result)
    await wrapper.get('[data-testid="publish-memory-btn"]').trigger('click')
    await flushPromises()
    const box = document.body.querySelector('[data-testid="publish-group-contested"]') as HTMLInputElement
    const row = document.body.querySelector(`label[for="${box.id}"]`) as HTMLElement
    const shown = [...row.querySelectorAll('span')].map((span) => span.textContent?.trim())
    expect(shown).toEqual(['Contested and open claims', '(2)'])
    wrapper.unmount()
  })
})
