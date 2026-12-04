// Row K.3 (I-050, NEW-386): the states a report's link carries (design 30 line 183). `?claim=`,
// `?speech=`, `?source=` and `?question=` name a claim, a speech, a row of the evidence table and an
// open question; a link with one of them opens the report on the tab that shows it, the item in
// view; a selection writes its own key and keeps every other. The room's states are in
// roomLink.test.ts.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { i18n } from './i18n'
import Report from './pages/report/Report.vue'
import { opensOn, tabQuery } from './pages/report/reportLink'
import { FakeSource, ok, resetRoom, speech, storedEvent } from './testSupport/roomKit'
import { useSession } from './stores/session'

type Row = Record<string, unknown>
const flush = async () => {
  await flushPromises()
  await flushPromises()
}
const scrolled = () => HTMLElement.prototype.scrollIntoView as unknown as ReturnType<typeof vi.fn>
const debate: Row = {
  id: 'd1', workspace_id: 'team_1', title: 'A debate', topic: 'Should we pause rollout?', brief: '', language: 'en',
  config: { rounds: 4 }, status: 'completed', status_reason: 'max_rounds', round: 4, rounds: 4, seats_by_kind: { claude_code: 2 },
  created_by: 'u-host', created_at: '2026-11-23T00:00:00Z', started_at: '2026-11-23T00:01:00Z', ended_at: '2026-11-23T00:02:00Z',
  last_seq: 4, imported: false,
  seats: [
    { id: 's1', position: 0, status: 'active', name: 'Ana', stance: 'support', kind: 'claude_code', role: '' },
    { id: 's2', position: 1, status: 'active', name: 'Ben', stance: 'oppose', kind: 'claude_code', role: '' },
  ],
}
/** The result as the service stores it: claim A1, made by Ana in round 1; two sources; two questions. */
const result: Row = {
  schema: 'debate-result/1', debate_id: 'd1', topic: 'T', language: 'en', status: 'completed', status_reason: 'max_rounds',
  started_at: '2026-11-23T00:01:00Z', ended_at: '2026-11-23T00:02:00Z', rounds: 4,
  seats: [{ seat_id: 's1', letter: 'A', name: 'Ana', stance: 'support', kind: 'claude_code', model: null, external: false, speeches: 1, failures: 0 }],
  synthesis: { method: 'none', text: null, recommendation: null, confidence: null, decisive_claims: [], decided: false, reason: 'X' },
  positions: [], agreed: [], contested: [], unanswered_attacks: [],
  unexamined: [{ label: 'A1', seat: 'A', round: 1, text: 'Rollout can wait.', evidence: [], replies: [] }],
  conceded: [],
  open_questions: [
    { label: 'Q1', seat_id: 's2', to_seat_id: 's1', claim: 'A1', round: 2, text: 'What is the cost?', status: 'open' },
    { label: 'Q2', seat_id: null, to_seat_id: null, claim: null, round: 2, text: 'Who pays?', status: 'open' },
  ],
  blind_spots: [], dissent: [],
  evidence: [
    { id: 'S1', url: 'https://a.example/one', title: 'One', cited_by: ['A'], supports: ['A1'], against: [], reachable: true, grounded: null, contradicted: false },
    { id: 'S2', url: 'https://b.example/two', title: 'Two', cited_by: ['B'], supports: [], against: ['A1'], reachable: false, grounded: null, contradicted: false },
  ],
  method: { speech_contract: 'speech/2', stages: ['opening'], early_stop: false, web_search: true, judge: null, footers: { ok: 1 }, misses: {} },
  memory: { recalled: [], shared_with_remote: false, published: null }, events: { first_seq: 1, last_seq: 4 }, carried: [],
  markdown: '# A debate\n', created_at: '2026-11-23T00:02:05Z',
}
const of = (seq: number, round: number, seat: string, name: string, text: string) =>
  ({ ...speech(seq, round, seat, name, text, '2026-11-23T00:01:10Z'), debate_id: 'd1' })
const events: Row[] = [
  of(1, 1, 's1', 'Ana', 'Opening claim.'), // the speech that made A1
  { ...storedEvent(2, 'intervention.posted', { intervention_id: 'm1', sender: 'host', kind: 'comment', text: 'A note.', target_seat_id: null }), debate_id: 'd1' },
  of(3, 2, 's2', 'Ben', 'Rebuttal of A1.'),
]

/** The report opened on ``path``, on the debate above (``over`` changes the stored debate). */
async function open(path: string, over: Row = {}) {
  setActivePinia(createPinia())
  const session = useSession()
  session.me = { userId: 'u-host', email: 'host@example.test', authMethod: 'session', keyKind: null }
  session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]
  vi.stubGlobal('fetch', (url: URL) => {
    const where = `${url.pathname}${url.search}`
    if (where.endsWith('/result')) return Promise.resolve(ok(result))
    if (where.includes('/events')) return Promise.resolve(ok({ items: events, last_seq: 3 }))
    if (where.includes('/debates/')) return Promise.resolve(ok({ ...debate, ...over }))
    if (where === '/ad/v1/meta') return Promise.resolve(ok({ service: 'agents-debate', version: '1.0', min_cli: '1.0', memory_public_url: null }))
    return Promise.reject(new Error(`unexpected ${where}`))
  })
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/w/:ws/debates/:id/:tab(report|claims|evidence|transcript|memory)?', component: Report },
      { path: '/w/:ws/debates/:id/room', component: { template: '<div />' } },
      { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
    ],
  })
  await router.push(path)
  await router.isReady()
  const page = mount(Report, { attachTo: document.body, global: { plugins: [i18n, router] } })
  await flush()
  return { page, router }
}

beforeEach(() => {
  setActivePinia(createPinia())
  FakeSource.instances = []
  FakeSource.latest = null
  vi.stubGlobal('EventSource', FakeSource)
  Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', { value: vi.fn(), configurable: true, writable: true })
})

afterEach(resetRoom)

describe('the tab of the report a link opens', () => {
  const noTab = undefined
  it('is chosen by a link that named no tab: the transcript for a speech or a claim, the evidence table for a source', () => {
    expect(opensOn({ speech: '12' }, noTab)).toBe('transcript')
    expect(opensOn({ claim: 'A1' }, noTab)).toBe('transcript')
    expect(opensOn({ claim: 'A1', speech: '12', source: 'S3' }, noTab)).toBe('transcript') // read first
    expect(opensOn({ source: 'S3' }, noTab)).toBe('evidence')
    expect(opensOn({ source: '3', question: 'Q2' }, noTab)).toBe('evidence')
    expect(opensOn({ question: 'Q2' }, noTab)).toBeNull() // a question is on the report itself
    expect(opensOn({ view: 'memory' }, noTab)).toBeNull() // the room's panel is no tab of the report
    expect(opensOn({}, noTab)).toBeNull()
  })

  it("is kept when the link names one, but a speech is read only in the transcript", () => {
    expect(opensOn({ speech: '12' }, 'report')).toBe('transcript') // a permalink copied on the report page
    expect(opensOn({ speech: '12' }, 'claims')).toBe('transcript')
    expect(opensOn({ claim: 'A1' }, 'report')).toBeNull() // the report page shows the claim's card
    expect(opensOn({ source: 'S1' }, 'report')).toBeNull() // and its own evidence table
    expect(opensOn({ question: 'Q2' }, 'memory')).toBeNull()
  })

  it("the link from one tab to another carries what that tab shows, and no more", () => {
    const query = { speech: '1', claim: 'A1', source: 'S1', question: 'Q2', view: 'memory' }
    expect(tabQuery('transcript', query)).toEqual({ speech: '1', claim: 'A1' })
    expect(tabQuery('claims', query)).toEqual({ claim: 'A1' })
    expect(tabQuery('evidence', query)).toEqual({ source: 'S1' })
    expect(tabQuery('report', query)).toEqual({ claim: 'A1', source: 'S1', question: 'Q2' })
    expect(tabQuery('memory', query)).toEqual({})
  })
})

describe('?speech= in the report', () => {
  it('a link to the debate\'s own address that names a speech opens the transcript on it, the speech in view', async () => {
    const { page, router } = await open('/w/team_1/debates/d1?speech=3')
    expect(router.currentRoute.value.fullPath).toBe('/w/team_1/debates/d1/transcript?speech=3')
    expect(page.find('[aria-busy="true"]').exists()).toBe(false) // the page went on loading under its new address
    expect(page.get('#seq-3').classes()).toContain('speech-highlighted')
    expect(scrolled()).toHaveBeenCalledTimes(1)
    expect(scrolled().mock.instances[0]).toBe(document.getElementById('seq-3'))
    expect(scrolled()).toHaveBeenLastCalledWith({ block: 'center' })
  })

  it('a link to the transcript brings the speech into view once its events have landed', async () => {
    const { page } = await open('/w/team_1/debates/d1/transcript?speech=1')
    expect(page.get('#seq-1').classes()).toContain('speech-highlighted')
    expect(scrolled()).toHaveBeenCalledTimes(1)
    expect(scrolled().mock.instances[0]).toBe(document.getElementById('seq-1'))
  })

  it('a permalink copied on the report page, where its transcript is expanded, still opens the transcript on its speech', async () => {
    const { page, router } = await open('/w/team_1/debates/d1/report?speech=3')
    expect(router.currentRoute.value.fullPath).toBe('/w/team_1/debates/d1/transcript?speech=3')
    expect(page.get('#seq-3').classes()).toContain('speech-highlighted')
    expect(scrolled()).toHaveBeenCalledTimes(1)
    expect(scrolled().mock.instances[0]).toBe(document.getElementById('seq-3'))
  })
})

describe('?claim= in the report', () => {
  it('a claim\'s label on the Claims tab opens the transcript narrowed to the claim and writes the key; "Show all" takes it out', async () => {
    const { page, router } = await open('/w/team_1/debates/d1/claims')
    scrolled().mockClear()
    await page.get('[data-testid="claim-A1"] .claim-trigger').trigger('click')
    await flush()
    expect(router.currentRoute.value.fullPath).toBe('/w/team_1/debates/d1/transcript?claim=A1')
    expect(page.get('[data-testid="claim-stream-filter"]').text()).toContain('Showing speeches for A1')
    expect(page.get('#seq-1').classes()).toContain('speech-highlighted')
    expect(page.get('#seq-3').classes()).toContain('speech-highlighted')
    expect(scrolled()).toHaveBeenCalledTimes(1)
    expect(scrolled().mock.instances[0]).toBe(document.getElementById('seq-1')) // the speech that made the claim

    await page.get('[data-testid="claim-stream-filter"] button').trigger('click') // "Show all"
    await flush()
    expect(router.currentRoute.value.fullPath).toBe('/w/team_1/debates/d1/transcript')
    expect(page.find('[data-testid="claim-stream-filter"]').exists()).toBe(false)
  })

  it('a link with a claim opens the transcript on the speech that made it, from the debate\'s own address or from the transcript', async () => {
    for (const path of ['/w/team_1/debates/d1?claim=A1', '/w/team_1/debates/d1/transcript?claim=A1']) {
      scrolled().mockClear()
      const { page, router } = await open(path)
      expect(router.currentRoute.value.path).toBe('/w/team_1/debates/d1/transcript')
      expect(router.currentRoute.value.query).toEqual({ claim: 'A1' })
      expect(page.get('[data-testid="claim-stream-filter"]').text()).toContain('Showing speeches for A1')
      expect(scrolled()).toHaveBeenCalledTimes(1)
      expect(scrolled().mock.instances[0]).toBe(document.getElementById('seq-1'))
      page.unmount()
    }
  })

  it('names a speech too: both are shown, and the page ends on that speech', async () => {
    const { page } = await open('/w/team_1/debates/d1/transcript?claim=A1&speech=3')
    expect(page.get('[data-testid="claim-stream-filter"]').text()).toContain('Showing speeches for A1')
    expect(page.get('#seq-1').classes()).toContain('speech-highlighted')
    expect(scrolled()).toHaveBeenCalledTimes(1) // the speech the link names, not the claim's own
    expect(scrolled().mock.instances[0]).toBe(document.getElementById('seq-3'))
  })

  it('a link to the Claims tab with a claim shows the claim selected and brings its card into view; the same again takes it out', async () => {
    const { page, router } = await open('/w/team_1/debates/d1/claims?claim=A1')
    expect(router.currentRoute.value.path).toBe('/w/team_1/debates/d1/claims') // the tab the link names is kept
    const card = page.get('[data-testid="claim-A1"]')
    expect(card.classes()).toContain('claim-selected')
    expect(card.get('.claim-trigger').attributes('aria-pressed')).toBe('true')
    expect(scrolled()).toHaveBeenCalledTimes(1)
    expect(scrolled().mock.instances[0]).toBe(card.element)
    await card.get('.claim-trigger').trigger('click')
    await flush()
    expect(router.currentRoute.value.fullPath).toBe('/w/team_1/debates/d1/transcript')
    expect(page.find('[data-testid="claim-stream-filter"]').exists()).toBe(false)
  })

  it('a link to the report page with a claim keeps that page: the claim is selected in its claim map, its card in view', async () => {
    const { page, router } = await open('/w/team_1/debates/d1/report?claim=A1')
    expect(router.currentRoute.value.fullPath).toBe('/w/team_1/debates/d1/report?claim=A1')
    const card = page.get('[data-testid="claim-map-section"] [data-testid="claim-A1"]')
    expect(card.classes()).toContain('claim-selected')
    expect(card.get('.claim-trigger').attributes('aria-pressed')).toBe('true')
    expect(scrolled()).toHaveBeenCalledTimes(1)
    expect(scrolled().mock.instances[0]).toBe(card.element)
    page.unmount()
  })

  it('of several items one page shows, the first on the page is brought into view and the others are outlined', async () => {
    const { page } = await open('/w/team_1/debates/d1/report?question=Q2&source=S1&claim=A1')
    expect(page.get('[data-testid="claim-A1"] .claim-trigger').attributes('aria-pressed')).toBe('true')
    expect(page.get('[data-testid="evidence-section"] [data-testid="source-S1"]').classes()).toContain('picked')
    expect(page.get('[data-testid="questions-section"] [data-testid="question-Q2"]').classes()).toContain('picked')
    expect(scrolled()).toHaveBeenCalledTimes(1)
    expect(scrolled().mock.instances[0]).toBe(page.get('[data-testid="claim-A1"]').element)
  })

  it('names no claim of this debate: the report opens as it is and nothing is selected', async () => {
    const { page, router } = await open('/w/team_1/debates/d1/transcript?claim=Z9')
    expect(router.currentRoute.value.query).toEqual({ claim: 'Z9' })
    expect(page.find('[data-testid="claim-stream-filter"]').exists()).toBe(false)
    expect(scrolled()).not.toHaveBeenCalled()
  })
})

describe('?source= in the report', () => {
  it('a row\'s label on the Evidence tab writes the key, the others kept, and replaces the row named before; the same again takes it out', async () => {
    const { page, router } = await open('/w/team_1/debates/d1/evidence?claim=A1&source=S1')
    const query = () => router.currentRoute.value.query
    await page.get('[data-testid="source-S2"] .pick').trigger('click')
    await flush()
    expect(query()).toEqual({ claim: 'A1', source: 'S2' })
    expect(router.currentRoute.value.path).toBe('/w/team_1/debates/d1/evidence') // no tab change
    expect(page.get('[data-testid="source-S2"]').classes()).toContain('picked')
    expect(page.get('[data-testid="source-S2"] .pick').attributes('aria-label')).toBe('Select source S2')
    await page.get('[data-testid="source-S1"] .pick').trigger('click') // another row replaces it
    await flush()
    expect(query()).toEqual({ claim: 'A1', source: 'S1' })
    expect(page.get('[data-testid="source-S2"]').classes()).not.toContain('picked')
    await page.get('[data-testid="source-S1"] .pick').trigger('click') // the same again: out
    await flush()
    expect(query()).toEqual({ claim: 'A1' })
    expect(page.get('[data-testid="source-S1"]').classes()).not.toContain('picked')
  })

  it('a link with a source opens the Evidence tab on the row, by its label or by its number, the row in view', async () => {
    for (const [path, value] of [['/w/team_1/debates/d1?source=S2', 'S2'], ['/w/team_1/debates/d1/evidence?source=2', '2']] as const) {
      scrolled().mockClear()
      const { page, router } = await open(path)
      expect(router.currentRoute.value.path).toBe('/w/team_1/debates/d1/evidence')
      expect(router.currentRoute.value.query).toEqual({ source: value })
      expect(page.get('[data-testid="source-S2"]').classes()).toContain('picked')
      expect(page.get('[data-testid="source-S1"]').classes()).not.toContain('picked')
      expect(scrolled()).toHaveBeenCalledTimes(1)
      expect(scrolled().mock.instances[0]).toBe(document.getElementById('source-S2'))
      page.unmount()
    }
  })

  it('the evidence table of the report page names a source the same way, and a link to the report page brings the row into view', async () => {
    const { page, router } = await open('/w/team_1/debates/d1/report?source=S1')
    const table = page.get('[data-testid="evidence-section"]')
    expect(table.get('[data-testid="source-S1"]').classes()).toContain('picked')
    expect(scrolled()).toHaveBeenCalledTimes(1)
    expect(scrolled().mock.instances[0]).toBe(document.getElementById('source-S1'))
    await table.get('[data-testid="source-S2"] .pick').trigger('click')
    await flush()
    expect(router.currentRoute.value.fullPath).toBe('/w/team_1/debates/d1/report?source=S2')
  })
})

describe('?question= in the report', () => {
  it('a question\'s label on the report page writes the key and replaces the question named before; the same again takes it out', async () => {
    const { page, router } = await open('/w/team_1/debates/d1/report?source=S1')
    const query = () => router.currentRoute.value.query
    const section = page.get('[data-testid="questions-section"]')
    await section.get('[data-testid="question-Q2"] .pick').trigger('click')
    await flush()
    expect(query()).toEqual({ source: 'S1', question: 'Q2' }) // the source is kept
    const row = section.get('[data-testid="question-Q2"]')
    expect(row.classes()).toContain('picked')
    expect(row.get('.pick').attributes('aria-pressed')).toBe('true')
    expect(row.get('.pick').attributes('aria-label')).toBe('Select question Q2')
    await section.get('[data-testid="question-Q1"] .pick').trigger('click') // another question replaces it
    await flush()
    expect(query()).toEqual({ source: 'S1', question: 'Q1' })
    expect(section.get('[data-testid="question-Q2"]').classes()).not.toContain('picked')
    await section.get('[data-testid="question-Q1"] .pick').trigger('click') // the same again: out
    await flush()
    expect(query()).toEqual({ source: 'S1' })
    expect(section.get('[data-testid="question-Q1"]').classes()).not.toContain('picked')
  })

  it('a link with a question opens the report on it, by its label or by its number, the question in view', async () => {
    for (const [path, value, opened] of [
      ['/w/team_1/debates/d1?question=Q2', 'Q2', '/w/team_1/debates/d1'],
      ['/w/team_1/debates/d1/report?question=2', '2', '/w/team_1/debates/d1/report'],
    ] as const) {
      scrolled().mockClear()
      const { page, router } = await open(path)
      expect(router.currentRoute.value.path).toBe(opened) // a question is on the report itself
      expect(router.currentRoute.value.query).toEqual({ question: value })
      expect(page.get('[data-testid="questions-section"] [data-testid="question-Q2"]').classes()).toContain('picked')
      expect(scrolled()).toHaveBeenCalledTimes(1)
      expect(scrolled().mock.instances[0]).toBe(document.getElementById('question-Q2'))
      page.unmount()
    }
  })
})

describe('the tabs of the report', () => {
  const tab = (page: Awaited<ReturnType<typeof open>>['page'], label: string) =>
    page.findAll('nav.tabs a').find((link) => link.text().startsWith(label))!

  it('each keeps what it shows of what the link names: a claim stays selected between the transcript and the Claims tab', async () => {
    const { page, router } = await open('/w/team_1/debates/d1/transcript?claim=A1&speech=1')
    await tab(page, 'Claims').trigger('click')
    await flush()
    expect(router.currentRoute.value.fullPath).toBe('/w/team_1/debates/d1/claims?claim=A1') // a speech is the transcript\'s alone
    expect(page.get('[data-testid="claim-A1"] .claim-trigger').attributes('aria-pressed')).toBe('true')
    await tab(page, 'Transcript').trigger('click')
    await flush()
    expect(router.currentRoute.value.fullPath).toBe('/w/team_1/debates/d1/transcript?claim=A1')
    expect(page.get('[data-testid="claim-stream-filter"]').text()).toContain('Showing speeches for A1')
  })

  it('a source picked on the report page stays picked on the Evidence tab, and the Memory tab carries none of it', async () => {
    const { page, router } = await open('/w/team_1/debates/d1/report?source=S1&question=Q2')
    await tab(page, 'Evidence').trigger('click')
    await flush()
    expect(router.currentRoute.value.fullPath).toBe('/w/team_1/debates/d1/evidence?source=S1')
    expect(page.get('[data-testid="source-S1"]').classes()).toContain('picked')
    await tab(page, 'Memory').trigger('click')
    await flush()
    expect(router.currentRoute.value.fullPath).toBe('/w/team_1/debates/d1/memory')
  })

  it('the count strip opens a tab with what that tab shows', async () => {
    const { page, router } = await open('/w/team_1/debates/d1/report?source=S1&question=Q2')
    await page.get('[data-testid="count-strip"] button:nth-child(2)').trigger('click') // "Evidence (n)"
    await flush()
    expect(router.currentRoute.value.fullPath).toBe('/w/team_1/debates/d1/evidence?source=S1')
    expect(page.get('[data-testid="source-S1"]').classes()).toContain('picked')
  })
})

describe('a link to the report of a debate that is not over', () => {
  it('opens the room with what the link names', async () => {
    const { router } = await open('/w/team_1/debates/d1/transcript?claim=A1&speech=1', { status: 'running', status_reason: null })
    expect(router.currentRoute.value.fullPath).toBe('/w/team_1/debates/d1/room?claim=A1&speech=1')
  })
})
