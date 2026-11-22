// Row J.4 / Wave 7 web half + F62 (NEW-245): Result screen rendering for debate-result/1,
// including all structured sections, A1 contested sub-labels, A12 evidence states, B8 positions
// and carried-over items, F62 agreed styling/glossary, no-synthesis fallback, and markdown copy.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { i18n, setLang } from './i18n'
import Report from './pages/report/Report.vue'
import { useSession } from './stores/session'

const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })

const DEBATE_WIRE = {
  id: 'd-res-1',
  workspace_id: 'team_01',
  title: 'Should K3 enter trial?',
  topic: 'Should Kimi K3 enter the next evaluation round?',
  brief: 'One week budget.',
  language: 'en',
  config: { rounds: 4 },
  status: 'completed',
  status_reason: 'max_rounds',
  round: 4,
  rounds: 4,
  seats_by_kind: { claude_code: 2, a2a: 1 },
  created_by: 'usr_host',
  created_at: '2026-11-22T09:00:00Z',
  started_at: '2026-11-22T09:01:00Z',
  ended_at: '2026-11-22T09:40:00Z',
  last_seq: 4,
  imported: false,
  seats: [
    { id: 's-a', position: 0, status: 'active', name: 'Agent A', stance: 'support', kind: 'claude_code', role: '' },
    { id: 's-b', position: 1, status: 'active', name: 'Dr. Lin', stance: 'oppose', kind: 'human', role: '' },
    { id: 's-c', position: 2, status: 'active', name: 'Lab C', stance: 'neutral', kind: 'a2a', role: '' },
    { id: 's-j', position: 3, status: 'active', name: 'Judge', stance: 'judge', kind: 'claude_code', role: '' },
  ],
}

const EVENTS_WIRE = {
  items: [
    {
      v: 1, debate_id: 'd-res-1', seq: 1, type: 'round.started', at: '2026-11-22T09:01:00Z',
      actor: { kind: 'runner', id: null }, round: 1, seat_id: null, payload: { stage: 'opening' },
    },
    {
      v: 1, debate_id: 'd-res-1', seq: 2, type: 'speech.accepted', at: '2026-11-22T09:02:00Z',
      actor: { kind: 'seat', id: 's-a' }, round: 1, seat_id: 's-a',
      payload: {
        stage: 'opening',
        text: 'Include K3 right now because of benchmark A1.',
        ledger_parse: 'ok',
        footer: { position: 'Include K3 immediately' },
      },
    },
    {
      v: 1, debate_id: 'd-res-1', seq: 3, type: 'speech.accepted', at: '2026-11-22T09:04:00Z',
      actor: { kind: 'seat', id: 's-b' }, round: 2, seat_id: 's-b',
      payload: {
        stage: 'rebuttal',
        text: 'Hold K3 until cost data arrives.',
        ledger_parse: 'ok',
        footer: { position: 'Hold K3 out', replies: [{ claim: 'A1' }] },
      },
    },
  ],
  last_seq: 3,
}

function makeResult(synthesisOverride?: Record<string, unknown>) {
  return {
    schema: 'debate-result/1',
    debate_id: 'd-res-1',
    topic: DEBATE_WIRE.topic,
    language: 'en',
    status: 'completed',
    status_reason: 'max_rounds',
    started_at: '2026-11-22T09:01:00Z',
    ended_at: '2026-11-22T09:40:00Z',
    rounds: 4,
    seats: [
      { seat_id: 's-a', letter: 'A', name: 'Agent A', stance: 'support', kind: 'claude_code', model: 'sonnet', external: false, speeches: 2, failures: 0 },
      { seat_id: 's-b', letter: 'B', name: 'Dr. Lin', stance: 'oppose', kind: 'human', model: null, external: false, speeches: 2, failures: 0 },
      { seat_id: 's-c', letter: 'C', name: 'Lab C', stance: 'neutral', kind: 'a2a', model: null, external: true, speeches: 1, failures: 0 },
      { seat_id: 's-j', letter: null, name: 'Judge', stance: 'judge', kind: 'claude_code', model: 'haiku', external: false, speeches: 0, failures: 0 },
    ],
    synthesis: {
      method: 'judge_seat',
      text: 'Run a trial. <img src=x onerror=alert(1)>',
      recommendation: 'Run a bounded one-week trial.',
      confidence: 0.62,
      decisive_claims: ['A1', 'C1'],
      decided: true,
      reason: null,
      ...synthesisOverride,
    },
    positions: [
      { seat: 'A', stance: 'support', position: 'Include K3 after a trial', confidence: 0.7, would_change_my_mind: 'Adapter cost over budget', round: 4 },
      { seat: 'B', stance: 'oppose', position: 'Hold K3 out', confidence: 0.8, would_change_my_mind: 'Independent eval', round: 4 },
    ],
    agreed: [
      {
        label: 'C1', seat: 'C', round: 1, text: 'Separate coding and chat evals.', evidence: ['S1'],
        replies: [
          { by: 'A', round: 2, move: 'concede', text: 'Agreed on splitting.', answered_round: null },
          { by: 'B', round: 2, move: 'concede', text: 'Makes sense.', answered_round: null },
        ],
      },
    ],
    contested: [
      {
        label: 'A1', seat: 'A', round: 1, text: 'K3 leads on coding tasks.', evidence: ['S1'],
        replies: [
          { by: 'B', round: 2, move: 'rebut', text: 'Harness differs.', answered_round: 3 },
          { by: 'A', round: 3, move: 'clarify', text: 'Same public harness.', answered_round: null },
        ],
      },
      {
        label: 'B1', seat: 'B', round: 1, text: 'Serving latency is too high.', evidence: [],
        replies: [
          { by: 'C', round: 2, move: 'rebut', text: 'P95 matches baseline.', answered_round: null },
        ],
      },
    ],
    unanswered_attacks: [
      {
        label: 'B2', seat: 'B', round: 1, text: 'Memory footprint doubles.', evidence: [],
        replies: [{ by: 'A', round: 2, move: 'rebut', text: 'Quantized fits on one GPU.', answered_round: null }],
      },
    ],
    unexamined: [
      { label: 'A2', seat: 'A', round: 2, text: 'Fine-tuning docs are public.', evidence: [], replies: [] },
    ],
    conceded: [
      {
        label: 'A3', seat: 'A', round: 1, text: 'Zero setup cost.', evidence: [],
        replies: [
          { by: 'B', round: 2, move: 'rebut', text: 'Needs adapter scripts.', answered_round: null },
          { by: 'A', round: 3, move: 'concede', text: 'Fair point.', answered_round: null },
        ],
        conceded_round: 3,
        cause: { by: 'B', round: 2, text: 'Needs adapter scripts.' },
      },
    ],
    open_questions: [
      { label: 'Q1', text: 'What is the adapter training cost?', from: 'room', to: 'A', claim: 'A3', status: 'unanswered' },
    ],
    blind_spots: [
      { source: 'unanswered_attack', text: 'Memory footprint doubles.', basis: ['B2'] },
      { source: 'judge_note', text: 'Licence audit not completed.', basis: [] },
    ],
    dissent: [
      { seat: 'B', position: 'Hold K3 out until screening completes.', holds: ['B1'], rejects: ['A1'] },
    ],
    evidence: [
      { id: 'S1', url: 'https://bench.example/k3', title: 'K3 Benchmark', cited_by: ['A', 'C'], supports: ['A1', 'C1'], against: [], reachable: true, grounded: true, contradicted: true },
      { id: 'S2', url: 'https://dead.example/404', title: 'Dead Link', cited_by: ['B'], supports: [], against: ['A1'], reachable: false, grounded: false, contradicted: false },
      { id: 'S3', url: 'javascript:alert(1)', title: 'Bad Scheme', cited_by: ['C'], supports: ['C1'], against: [], reachable: null, grounded: null, contradicted: false },
    ],
    method: {
      speech_contract: 'speech/2',
      stages: ['opening', 'cross_exam', 'rebuttal', 'closing', 'judge'],
      early_stop: false,
      web_search: true,
      judge: { kind: 'claude_code', model: 'haiku' },
      footers: { ok: 4, failed: 1, absent: 0 },
      misses: {},
    },
    memory: { recalled: [], shared_with_remote: false, published: null },
    events: { first_seq: 1, last_seq: 3 },
    carried: [
      { from_debate_id: 'd-parent-0', label: 'A9', state: 'open', text: 'Carried licensing check from parent.' },
    ],
    markdown: '# Should Kimi K3 enter the next evaluation round?\n\n## Verdict\n\nRun a bounded one-week trial.\n',
    created_at: '2026-11-22T09:41:00Z',
  }
}

async function mountReport(resultWire: ReturnType<typeof makeResult>) {
  const session = useSession()
  session.me = { userId: 'usr_host', email: 'host@example.test', authMethod: 'session', keyKind: null }
  session.workspaces = [{ workspaceId: 'team_01', name: 'Lab', kind: 'team', role: 'owner' }]

  vi.stubGlobal('fetch', (url: URL) => {
    const path = `${url.pathname}${url.search}`
    if (path.endsWith('/result')) return Promise.resolve(ok(resultWire))
    if (path.includes('/events')) return Promise.resolve(ok(EVENTS_WIRE))
    if (path.includes('/debates/d-res-1')) return Promise.resolve(ok(DEBATE_WIRE))
    return Promise.reject(new Error(`unexpected fetch ${path}`))
  })

  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/w/:ws/debates/:id/:tab(report|claims|evidence|transcript)?', component: Report },
      { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
    ],
  })
  await router.push('/w/team_01/debates/d-res-1/report')
  await router.isReady()
  const wrapper = mount(Report, { global: { plugins: [i18n, router] } })
  await flushPromises()
  return { wrapper, router }
}

beforeEach(() => {
  setActivePinia(createPinia())
  setLang('en')
})

afterEach(() => {
  vi.unstubAllGlobals()
  setLang('en')
})

describe('Result screen for debate-result/1 (J.4 / NEW-245)', () => {
  it('renders verdict, positions, carried, all 5 claim states + A1 sub-labels, A12 evidence, findings, collapsible transcript, and copy markdown', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true })

    const { wrapper } = await mountReport(makeResult())

    // Verdict & confidence + SafeText escaping (no raw img tag, no JSON dump)
    const verdictEl = wrapper.get('[data-testid="verdict-section"]')
    expect(verdictEl.text()).toContain('Run a bounded one-week trial.')
    expect(verdictEl.text()).toContain('Medium')
    expect(verdictEl.text()).toContain('A1 C1')
    expect(verdictEl.find('img').exists()).toBe(false)
    expect(verdictEl.text()).toContain('<img src=x onerror=alert(1)>')
    expect(wrapper.text()).not.toContain('"debate-result/1"')

    // Positions: opening vs final + Moved/Held
    const posA = wrapper.get('[data-testid="position-A"]').text()
    expect(posA).toContain('Include K3 immediately')
    expect(posA).toContain('Include K3 after a trial')
    expect(posA).toContain('Moved')
    expect(posA).toContain('Adapter cost over budget')
    const posB = wrapper.get('[data-testid="position-B"]').text()
    expect(posB).toContain('Held')

    // Carried over
    const carried = wrapper.get('[data-testid="carried-section"]')
    expect(carried.text()).toContain('A9')
    expect(carried.text()).toContain('Carried licensing check from parent.')

    // Claim Map: all 5 states + A1 defended/attacked + F62 agreed check-check icon & class
    const agreed = wrapper.get('[data-testid="claim-C1"]')
    expect(agreed.classes()).toContain('claim-agreed')
    expect(agreed.text()).toContain('Agreed')
    expect(agreed.find('svg.lucide-check-check').exists()).toBe(true)

    expect(wrapper.get('[data-testid="claim-A1"]').text()).toContain('Contested: defended')
    expect(wrapper.get('[data-testid="claim-B1"]').text()).toContain('Contested: attacked')
    expect(wrapper.get('[data-testid="claim-B2"]').text()).toContain('Unanswered')
    expect(wrapper.get('[data-testid="claim-A2"]').text()).toContain('Open')
    expect(wrapper.get('[data-testid="claim-A3"]').text()).toContain('Conceded')

    // Evidence Table: A12 states & safe links only
    const s1 = wrapper.get('[data-testid="source-S1"]')
    expect(s1.find('a').attributes()).toMatchObject({
      href: 'https://bench.example/k3',
      target: '_blank',
      rel: 'noopener noreferrer nofollow',
    })
    expect(s1.text()).toContain('URL responded, not fact-checked')
    expect(s1.text()).toContain("From the agent's own search")
    expect(s1.text()).toContain('Contradicted')

    const s2 = wrapper.get('[data-testid="source-S2"]')
    expect(s2.text()).toContain('URL did not respond')
    expect(s2.text()).toContain('Not seen in its search results')

    const s3 = wrapper.get('[data-testid="source-S3"]')
    expect(s3.find('a').exists()).toBe(false) // javascript: URL is never linked
    expect(s3.text()).toContain('Not checked')
    expect(s3.text()).toContain('Search not checked')

    // Concessions, Unanswered Attacks, Open Questions, Blind Spots, Dissent
    expect(wrapper.get('[data-testid="concessions-section"]').text()).toContain('Needs adapter scripts.')
    expect(wrapper.get('[data-testid="unanswered-section"]').text()).toContain('B2')
    expect(wrapper.get('[data-testid="questions-section"]').text()).toContain('What is the adapter training cost?')
    const spots = wrapper.get('[data-testid="blind-spots-section"]').text()
    expect(spots).toContain('Unanswered attack')
    expect(spots).toContain('Added by the judge')
    const dissent = wrapper.get('[data-testid="dissent-section"]').text()
    expect(dissent).toContain('Hold K3 out until screening completes.')
    expect(dissent).toContain('B1')
    expect(dissent).toContain('A1')

    // Collapsible inline transcript toggle
    expect(wrapper.text()).not.toContain('Include K3 right now because of benchmark A1.')
    await wrapper.get('[data-testid="toggle-transcript"]').trigger('click')
    expect(wrapper.text()).toContain('Include K3 right now because of benchmark A1.')

    // Copy Markdown reuses structured result markdown
    await wrapper.get('[data-testid="copy-markdown"]').trigger('click')
    expect(writeText).toHaveBeenCalledWith(expect.stringContaining('## Verdict'))

    // Chinese glossary F62 check: Agreed -> 一致认可
    setLang('zh')
    await flushPromises()
    expect(wrapper.get('[data-testid="claim-C1"]').text()).toContain('一致认可')
    wrapper.unmount()
  })

  it('shows honest no-synthesis notice with reason code while still rendering all structured tables', async () => {
    const noSynth = makeResult({
      method: 'none',
      text: null,
      recommendation: null,
      confidence: null,
      decisive_claims: [],
      decided: false,
      reason: 'JUDGE_FAILED',
    })
    const { wrapper } = await mountReport(noSynth)

    const notice = wrapper.get('[data-testid="no-synthesis-notice"]')
    expect(notice.text()).toContain('No synthesis was written.')
    expect(notice.text()).toContain('The judge did not answer.')

    // All structured tables below are still rendered!
    expect(wrapper.get('[data-testid="position-A"]').text()).toContain('Include K3 after a trial')
    expect(wrapper.get('[data-testid="claim-C1"]').text()).toContain('Agreed')
    expect(wrapper.get('[data-testid="source-S1"]').text()).toContain('K3 Benchmark')
    expect(wrapper.get('[data-testid="concessions-section"]').text()).toContain('A3')
    expect(wrapper.get('[data-testid="questions-section"]').text()).toContain('Q1')
    expect(wrapper.get('[data-testid="blind-spots-section"]').text()).toContain('Licence audit not completed.')
    expect(wrapper.get('[data-testid="dissent-section"]').text()).toContain('Hold K3 out until screening completes.')
    wrapper.unmount()
  })
})
