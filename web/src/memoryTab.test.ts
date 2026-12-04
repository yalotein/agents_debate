// Row J.6 (Wave 8 web half): the room's MemoryTab with B22 trust labels & states, and its model.
// Row K.7: why a still-open line is open is worded from the gap code the event holds beside the
// line (I-048 a, I18N-10). Split by job from `memory.test.ts`, which keeps PublishDialog and the
// Result page's memory status.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import type { Debate, DebateEvent } from './api/debates'
import { i18n, setLang } from './i18n'
import MemoryTab from './pages/room/MemoryTab.vue'
import { extractMemoryRecalled, groupRecalledLines, parseRecalledLine } from './pages/room/memoryModel'
import { useRoom } from './stores/room'

const PARENT_ID = '11111111-1111-4111-8111-111111111111'
const CHILD_ID = '22222222-2222-4222-8222-222222222222'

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

  it("words a still-open line's gap in the reader's language, never as English glued to the line (I-048 a, I18N-10)", async () => {
    // The room's Memory tab of a Chinese page showed "(no provenance recorded yet)" on a recalled
    // line: agents_memory glued its English note onto the summary. The line now comes bare and the
    // event holds `gaps`, one code a line; the tab words the code from its own catalogue.
    const router = await mkRouter()
    const events: DebateEvent[] = [
      ev(1, 'memory.recalled', {
        status: 'ok',
        method: 'title',
        investigations: [{ id: PARENT_ID, title: '四周工作日试点' }],
        lines: [
          '[早先已达成一致] "四周工作日试点" (2026-11-20): [A1 agreed] 林可 (support): 病假减少了。',
          '[未有定论] "四周工作日试点" (2026-11-20): [Q1 unanswered question] 周宁: 轮班岗位怎么办？',
          '[未有定论] "四周工作日试点" (2026-11-20): [A2 contested] 林可 (support): 士气提高了。',
        ],
        gaps: [null, 'no_provenance', 'weak_evidence'],
        sharedWithRemote: false,
      }),
    ]
    const wrapper = mount(MemoryTab, {
      props: { ws: 'team_01', debate: baseDebate, events, host: true, ended: false },
      global: { plugins: [i18n, router] },
    })
    const items = wrapper.findAll('[data-testid="recalled-item"]')
    const gaps = () => wrapper.findAll('[data-testid="recalled-gap"]').map((node) => node.text())
    expect(gaps()).toEqual(['No source recorded yet', 'Only uncertain or contradicting sources'])
    expect(items[1].text()).toContain('轮班岗位怎么办？')
    expect(items[0].find('[data-testid="recalled-gap"]').exists()).toBe(false) // a settled line
    expect(wrapper.text()).not.toMatch(/provenance recorded|uncertain\/contradicting/) // the prompt's words

    setLang('zh')
    await flushPromises()
    expect(gaps()).toEqual(['尚未记录来源', '仅有不确定或相反的来源'])
    expect(items[1].text()).toContain('未有定论')
    expect(items[1].text()).toContain('轮班岗位怎么办？')
    expect(wrapper.text()).not.toContain('No source recorded yet')
    expect(items[1].text()).not.toMatch(/[a-z]{4,}/) // no English left on the Chinese line but the label
    wrapper.unmount()
  })

  it('reads a gap code only where it is one: an unknown code, a shorter list or no list gives none', () => {
    const invs = [{ id: PARENT_ID, title: 'Four-day week trial' }]
    const lines = [
      '[not settled] "Four-day week trial" (2026-11-20): [Q1 unanswered question] Omar: What about night shifts?',
      '[not settled] "Four-day week trial" (2026-11-20): [A2 contested] Lin (support): Morale rose.',
    ]
    const parsed = groupRecalledLines(lines, invs, ['no_provenance', 'weak_evidence'])
    expect(parsed[0].items.map((item) => item.gap)).toEqual(['no_provenance', 'weak_evidence'])
    // An event stored before the codes existed, and a list of codes cut short.
    expect(groupRecalledLines(lines, invs)[0].items.map((item) => item.gap)).toEqual([null, null])
    expect(groupRecalledLines(lines, invs, [null])[0].items.map((item) => item.gap)).toEqual([null, null])
    expect(parseRecalledLine(lines[0], invs, 'weak_evidence').gap).toBe('weak_evidence')
    expect(parseRecalledLine(lines[0], invs).gap).toBeNull()
    // The event is the server's: a code the tab does not know is no code (never a key on screen),
    // and there is one a line.
    const state = (gaps: unknown) =>
      extractMemoryRecalled([ev(1, 'memory.recalled', { status: 'ok', method: 'title', investigations: invs, lines, gaps })])?.gaps
    expect(state(['weak_evidence', 7, 'no_provenance'])).toEqual(['weak_evidence', null])
    expect(state(['another_code', 'source_lost'])).toEqual([null, null])
    expect(state('no_provenance')).toEqual([null, null]) // no codes: one empty place a line
    expect(state(undefined)).toEqual([null, null])
    // A line that is not a string takes no place: its code goes with it, and no code moves a line.
    const odd = extractMemoryRecalled([
      ev(1, 'memory.recalled', { status: 'ok', method: 'title', investigations: invs, lines: [lines[0], 5, lines[1]], gaps: ['no_provenance', 'weak_evidence', 'weak_evidence'] }),
    ])
    expect(odd).toMatchObject({ lines: [lines[0], lines[1]], gaps: ['no_provenance', 'weak_evidence'] })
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
