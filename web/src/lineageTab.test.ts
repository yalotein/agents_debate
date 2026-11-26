// The report's Lineage tab (design 33 section 7.7; I-039), in jsdom: its route and its tab, the
// line of debates read from `debates.list` with this one marked and each row saying what its record
// holds, what was carried into a follow-up (once it has started) and what became of each item with
// the link to where it was settled, the host's way to the follow-up dialog on the tab whatever the
// list is doing (a member has none), a parent that was deleted, pages, a list that fails, and
// Chinese. The tab's pure parts are in lineage.test.ts;
// the same screens on real services are tests/web/test_followup_lineage_live.py.
import { mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { i18n, setLang } from './i18n'
import Report from './pages/report/Report.vue'
import Setup from './pages/setup/Setup.vue'
import { router as appRouter } from './router'
import { useSession } from './stores/session'
import { flush, PARENT, parent, result, type Row } from './testSupport/followUpKit'
import { failOnVueWarn } from './testSupport/vueWarn'

const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
const CHILD = 'child-1'
const GRAND = 'grand-1'
const BELOW = 'below-1'
const LIST = '/ad/v1/w/team_1/debates'
const LINE = '/w/team_1/debates/child-1/lineage'
const isList = (path: string) => path === LIST || path.startsWith(`${LIST}?`)

/** A row of the list as the server sends it: an ended debate with nothing to its record, that
 * started (it recalled one earlier debate: a row that never started has `recalled: null`). */
const listed = (over: Row): Row => ({
  title: '', language: 'en', status: 'completed', status_reason: 'max_rounds', created_by: 'u-host',
  created_at: '2026-11-20T09:00:00Z', ended_at: '2026-11-20T10:00:00Z', round: 3, rounds: 3,
  seats_by_kind: {}, imported: false, from_debate_id: null, verdict: null, claims: {}, carried: [], recalled: 1,
  ...over,
})  // fmt: skip

/** A line of four debates: the grandparent, the parent, the follow-up whose tab it is, a draft below it. */
const GRAND_ROW = listed({
  id: GRAND, topic: 'Is a four-day week worth testing?', created_at: '2026-11-18T09:00:00Z',
  ended_at: '2026-11-18T10:00:00Z', claims: { open: 2 },
})  // fmt: skip
const PARENT_ROW = listed({
  id: PARENT, topic: 'Should we run a four-day work week trial?', created_at: '2026-11-19T09:00:00Z',
  ended_at: '2026-11-19T10:00:00Z', from_debate_id: GRAND,
  verdict: { recommendation: 'Run a bounded pilot.', confidence: 0.8 }, claims: { agreed: 1, conceded: 1 },
})  // fmt: skip
const CHILD_ROW = listed({
  id: CHILD, topic: 'How should shift coverage work?', from_debate_id: PARENT,
  verdict: { recommendation: 'Cover the gap first.', confidence: 0.6 },
  claims: { contested: 1, open: 1, agreed: 2 }, carried: ['A2', 'Q1', 'C1'],
})  // fmt: skip
const BELOW_ROW = listed({
  id: BELOW, topic: 'Follow-up on Q5', status: 'draft', status_reason: null, round: 0, ended_at: null,
  created_at: '2026-11-23T09:00:00Z', from_debate_id: CHILD, recalled: null, // never started: recalled nothing
})  // fmt: skip
/** The list as the server gives it: newest first. */
const PAGES = [[BELOW_ROW, CHILD_ROW, PARENT_ROW, GRAND_ROW]]

const CHILD_DEBATE = parent({ id: CHILD, topic: 'How should shift coverage work?', from_debate_id: PARENT })
const DEBATES: Row[] = [CHILD_DEBATE, parent({ from_debate_id: GRAND }), parent({ id: GRAND })]

const event = (seq: number, type: string, payload: Row): Row => ({
  v: 1, debate_id: CHILD, seq, type, at: '2026-11-20T09:05:00Z', actor: { kind: 'seat', id: 's-a' },
  round: 1, seat_id: 's-a', payload,
})  // fmt: skip
const EVENTS = [
  event(5, 'question.added', { label: 'Q2', text: 'What about shifts?' }),
  event(8, 'speech.accepted', { seat_id: 's-b', actor: { kind: 'seat', id: 's-b' }, payload: { text: 'The rota log.' } }),
  event(9, 'question.answered', { label: 'Q2', text: 'The rota log.' }),
]
/** What the follow-up carried, as its result holds it: each item with its state in the parent, its
 * own state in this debate and the label this debate gave the claim or question of the same words. */
const CARRIED = [
  { from_debate_id: PARENT, label: 'A2', state: 'contested', text: 'Lin (support): Morale rose.', own_state: 'open', own_label: 'B1' },
  { from_debate_id: PARENT, label: 'Q1', state: 'unanswered', text: 'Omar: What about shifts?', own_state: 'answered', own_label: 'Q2' },
  { from_debate_id: PARENT, label: 'C1', state: 'contested', text: 'Hana (neutral): My team hated it.', own_state: 'not_examined', own_label: null },
]  // fmt: skip
const CHILD_RESULT = (): Row => result({
  debate_id: CHILD, carried: CARRIED,
  contested: [{ label: 'B1', seat: 'B', round: 1, text: 'Morale rose.', evidence: [], replies: [] }],
})  // fmt: skip

interface Served {
  /** The debate whose tab it is; its id is the one the address names. */
  debate?: Row
  debates?: Row[]
  result?: Row | null
  pages?: Row[][]
  /** How many list calls fail before one answers. */
  fails?: number
}

/** A signed-in host of one team, and the server: the debates, the events, the result and the pages
 * of the list. Returns what the page asked for, in order. */
function theServer(served: Served = {}) {
  const session = useSession()
  session.me = { userId: 'u-host', email: 'host@example.test', authMethod: 'session', keyKind: null }
  session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]
  const pages = served.pages ?? PAGES
  const debates = served.debates ?? DEBATES
  const asked: string[] = []
  let answered = 0 // the list calls that answered
  let failed = 0
  vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
    const path = `${url.pathname}${url.search}`
    asked.push(path)
    if (url.pathname.startsWith('/ad/v1/w/team_1/members')) return Promise.resolve(ok({ members: [], next_cursor: null }))
    if (url.pathname === LIST && (!init?.method || init.method === 'GET')) {
      if (failed < (served.fails ?? 0)) {
        failed += 1
        return Promise.resolve(ok({ error: { code: 'INTERNAL_ERROR', message: 'Something went wrong on our side.' } }, 500))
      }
      const page = pages[Math.min(answered, pages.length - 1)]
      answered += 1
      return Promise.resolve(ok({ items: page, next_cursor: answered < pages.length ? `cursor-${answered}` : null }))
    }
    if (url.pathname.endsWith('/events')) return Promise.resolve(ok({ items: EVENTS, last_seq: 9 }))
    if (url.pathname.endsWith('/result')) {
      return Promise.resolve(
        served.result === null
          ? ok({ error: { code: 'RESULT_NOT_READY', message: 'Not ready' } }, 404)
          : ok(served.result ?? CHILD_RESULT()),
      )
    }
    const one = debates.find((debate) => url.pathname === `${LIST}/${debate.id}`)
    return one ? Promise.resolve(ok(one)) : Promise.reject(new Error(`unexpected fetch ${path}`))
  })
  return asked
}

const mounted: VueWrapper[] = []

/** The report of the debate `id` on its Lineage tab; nothing warns on the console while it mounts. */
async function openLineage(id = CHILD) {
  const check = failOnVueWarn()
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/w/:ws/debates/new', component: Setup },
      { path: '/w/:ws/debates/:id/setup/:step(topic|roster|protocol|review)', component: Setup },
      { path: '/w/:ws/debates/:id/:tab(report|claims|evidence|transcript|memory|lineage)?', component: Report },
      { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
    ],
  })
  await router.push(`/w/team_1/debates/${id}/lineage`)
  await router.isReady()
  const app = mount({ template: '<RouterView />' }, { attachTo: document.body, global: { plugins: [i18n, router] } })
  mounted.push(app)
  await flush()
  await flush()
  return { app, router, check }
}

const rows = (app: VueWrapper) => app.findAll('[data-testid^="lineage-debate-"]')

/** What one row of the line says, part by part: its order, date, status, topic, whether it is the
 * debate whose tab it is, its record and what it carried (null: the row does not say it). */
function said(app: VueWrapper, n: number) {
  const row = app.get(`[data-testid="lineage-debate-${n}"]`)
  const part = (selector: string) => (row.find(selector).exists() ? row.get(selector).text() : null)
  return {
    order: part('.mono'),
    date: part('.small.text-secondary'),
    status: part('.status'),
    topic: part('h3 a'),
    here: part('[data-testid="lineage-here"]'),
    record: part('[data-testid="lineage-record"]'),
    taken: part('[data-testid="lineage-taken"]'),
  }
}

/** What one carried item's row says: its label, its state in the parent, its text, its own state,
 * this debate's text under the label, and its link. */
function became(app: VueWrapper, label: string) {
  const row = app.get(`[data-testid="lineage-item-${label}"]`)
  return {
    label: row.get('.mono').text(),
    before: row.get('.badge').text(),
    text: row.get('p.prose').text(),
    own: row.get('[data-testid="lineage-own-state"]').text(),
    ownText: row.find('[data-testid="lineage-own-text"]').exists() ? row.get('[data-testid="lineage-own-text"]').text() : null,
    link: row.get('a').attributes('href'),
    word: row.get('a').text(),
  }
}

beforeEach(() => {
  setActivePinia(createPinia())
  setLang('en')
})

afterEach(() => {
  for (const app of mounted.splice(0)) app.unmount()
  document.body.innerHTML = '' // a dialog the test opened is drawn at the end of the body
  vi.unstubAllGlobals()
  setLang('en')
})

describe('the Lineage tab', () => {
  it('is a tab of the report, at /lineage, and it opens there', async () => {
    const resolved = appRouter.resolve(LINE)
    expect(resolved.params.tab).toBe('lineage')
    expect(String(resolved.matched[0].components?.default)).toContain('pages/report/Report.vue')
    theServer()
    const { app, router, check } = await openLineage()
    expect(router.currentRoute.value.fullPath).toBe(LINE)
    const tab = app.get('nav.tabs a[aria-current="page"]')
    expect(tab.text()).toBe('Lineage')
    expect(tab.attributes('href')).toBe(LINE)
    expect(app.findAll('nav.tabs a').map((link) => link.text())).toEqual([
      'Report', 'Claims (3)', 'Evidence (0)', 'Transcript (1)', 'Memory', 'Lineage',
    ])  // fmt: skip
    check()
  })

  it('lays the line of debates, this one marked: each with its date, topic, status, verdict, claims and what it carried', async () => {
    const asked = theServer()
    const { app, check } = await openLineage()
    expect(asked.filter(isList)).toEqual([`${LIST}?limit=200`])
    expect(rows(app).map((row) => row.get('h3 a').attributes('href'))).toEqual(
      [GRAND, PARENT, CHILD, BELOW].map((id) => `/w/team_1/debates/${id}`),
    )
    // The ancestors from the earliest: the first has no verdict and two open claims; the second a
    // verdict with its confidence word, and a follow-up itself that carried nothing.
    expect(said(app, 1)).toEqual({
      order: '1', date: '18 Nov 2026', status: 'Finished', topic: 'Is a four-day week worth testing?',
      here: null, record: 'No verdict · Claims: 2 (2 open)', taken: null,
    })
    expect(said(app, 2)).toEqual({
      order: '2', date: '19 Nov 2026', status: 'Finished', topic: 'Should we run a four-day work week trial?',
      here: null, record: 'Run a bounded pilot. (High) · Claims: 2 (1 agreed, 1 conceded)', taken: 'Carried nothing from its parent',
    })
    expect(said(app, 3)).toEqual({
      order: '3', date: '20 Nov 2026', status: 'Finished', topic: 'How should shift coverage work?', here: 'This debate',
      record: 'Cover the gap first. (Medium) · Claims: 4 (2 agreed, 1 contested, 1 open)', taken: 'Carried from its parent: A2, Q1, C1',
    })
    // A draft below has no record yet; it has not started, so it has recalled nothing and its row
    // says nothing of what it carried (K:WEB-9): its brief may already hold the ticked items.
    expect(said(app, 4)).toEqual({
      order: '4', date: '23 Nov 2026', status: 'Draft', topic: 'Follow-up on Q5', here: null, record: null,
      taken: null,
    })
    expect(app.get('[data-testid="lineage-debate-3"]').classes()).toContain('here')
    expect(app.findAll('[data-testid="lineage-here"]')).toHaveLength(1)
    check()
  })

  it('shows each carried item with its text, its state in the parent and in this debate, and where it was settled', async () => {
    theServer()
    const { app, check } = await openLineage()
    expect(app.get('[data-testid="lineage-settled"] h2').text()).toBe('What was carried into this debate, and what happened to it')
    // K:WEB-10: the follow-up dialog calls its ticked items carried into the brief too. The tab says
    // which of the two it lists: what memory recalled from the parent's published result.
    expect(app.get('[data-testid="lineage-carried-note"]').text()).toBe(
      "What this list holds is what memory recalled from the parent's published result when the debate started. What was ticked in the follow-up dialog went into the debate's brief; the two can differ.",
    )
    // A claim contested in the parent is open here: this debate took the statement up as its own
    // B1 (K:WEB-4), and the text and the link are B1's, never this debate's A2's.
    expect(became(app, 'A2')).toEqual({
      label: 'A2', before: 'In parent: Contested', text: 'Lin (support): Morale rose.', own: 'In this debate: Open',
      ownText: "This debate's B1: Morale rose.", link: `/w/team_1/debates/${CHILD}/transcript?claim=B1`,
      word: 'Show in this debate',
    })
    // A question left unanswered there and asked and answered here as Q2: the link is the speech
    // that answered it.
    expect(became(app, 'Q1')).toEqual({
      label: 'Q1', before: 'In parent: Unanswered', text: 'Omar: What about shifts?', own: 'In this debate: Answered',
      ownText: "This debate's Q2: What about shifts?",
      link: `/w/team_1/debates/${CHILD}/transcript?speech=8`,
      word: 'Show in this debate',
    })
    // An item this debate never touched: said so, with no text of its own, and the link is where
    // the parent left it.
    expect(became(app, 'C1')).toEqual({
      label: 'C1', before: 'In parent: Contested', text: 'Hana (neutral): My team hated it.', own: 'Not examined in this debate',
      ownText: null, link: `/w/team_1/debates/${PARENT}/report?claim=C1`, word: 'Open parent report',
    })
    check()
  })

  it('gives the host the follow-up dialog while the list fails, and after the retry (K:WEB-11)', async () => {
    theServer({ fails: 1 })
    const { app, check } = await openLineage()
    expect(app.get('[role="alert"]').text()).toContain('Something went wrong on our side.')
    expect(app.find('[data-testid="lineage-debates"]').exists()).toBe(false)
    expect(app.findAll('[data-testid="lineage-followup"]')).toHaveLength(1) // once, in the line's heading
    await app.get('[data-testid="lineage-followup"]').trigger('click')
    await flush()
    expect(document.body.querySelector('[role="dialog"] h2')?.textContent?.trim()).toBe('Start follow-up debate')
    ;(document.body.querySelector('[data-testid="followup-cancel"]') as HTMLElement).click()
    await flush()
    await app.get('[role="alert"] button').trigger('click')
    await flush()
    await flush()
    expect(app.findAll('[data-testid="lineage-followup"]')).toHaveLength(1)
    check()
  })

  it('says a follow-up whose parent was deleted has one that is gone, not that it has no parent (K:TRUTH-11)', async () => {
    theServer({
      debates: [CHILD_DEBATE],
      pages: [[listed({ ...CHILD_ROW, from_debate_id: 'deleted-1', recalled: 1 })]],
    })
    const { app, check } = await openLineage()
    expect(app.find('[data-testid="lineage-debates"]').exists()).toBe(false)
    const empty = app.get('[data-testid="lineage-empty"]').text()
    expect(empty).toContain("This debate's parent was deleted.")
    expect(empty).toContain('A deleted debate leaves no record in the line.')
    expect(empty).not.toContain('no parent and no follow-up')
    expect(app.findAll('[data-testid^="lineage-item-"]')).toHaveLength(3) // what it carried is still listed
    check()
  })

  it("gives the host the follow-up dialog on the tab, once, and gives a member none", async () => {
    theServer()
    const { app, check } = await openLineage()
    expect(app.find('[data-testid="start-followup-btn"]').exists()).toBe(false) // the page header leaves its own out here
    await app.get('[data-testid="lineage-followup"]').trigger('click')
    await flush()
    expect(document.body.querySelector('[role="dialog"] h2')?.textContent?.trim()).toBe('Start follow-up debate')
    ;(document.body.querySelector('[data-testid="followup-cancel"]') as HTMLElement).click()
    await flush()
    check()

    useSession().me = { userId: 'u-guest', email: 'guest@example.test', authMethod: 'session', keyKind: null }
    useSession().workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'member' }]
    const member = await openLineage()
    expect(rows(member.app)).toHaveLength(4) // the member reads the line
    expect(member.app.find('[data-testid="lineage-followup"]').exists()).toBe(false)
    member.check()
  })

  it('says when a debate has no parent and no follow-up yet, with the host’s way to the dialog', async () => {
    const lone = parent({ topic: 'A lone debate?' })
    theServer({
      debates: [lone],
      result: result({ carried: [] }),
      pages: [[parent({ id: 'another-1', topic: 'Another debate' }), lone]],
    })
    const { app, check } = await openLineage(PARENT)
    expect(app.find('[data-testid="lineage-debates"]').exists()).toBe(false)
    expect(app.find('[data-testid="lineage-settled"]').exists()).toBe(false) // nothing was carried into it
    expect(app.get('[data-testid="lineage-empty"]').text()).toContain('This debate has no parent and no follow-up yet.')
    await app.get('[data-testid="lineage-followup"]').trigger('click')
    await flush()
    expect(document.body.querySelector('[role="dialog"] h2')?.textContent?.trim()).toBe('Start follow-up debate')
    check()
  })

  it('reads the list page by page as the cursor leads', async () => {
    const asked = theServer({ pages: [[BELOW_ROW, CHILD_ROW], [PARENT_ROW], [GRAND_ROW]] })
    const { app, check } = await openLineage()
    expect(asked.filter(isList)).toEqual([
      `${LIST}?limit=200`, `${LIST}?limit=200&cursor=cursor-1`, `${LIST}?limit=200&cursor=cursor-2`,
    ])  // fmt: skip
    expect(rows(app)).toHaveLength(4)
    check()
  })

  it('shows a list that fails with a retry, and takes the line once the retry answers', async () => {
    theServer({ fails: 1 })
    const { app, check } = await openLineage()
    expect(app.get('[role="alert"]').text()).toContain('Something went wrong on our side.')
    expect(app.find('[data-testid="lineage-debates"]').exists()).toBe(false)
    await app.get('[role="alert"] button').trigger('click')
    await flush()
    await flush()
    expect(rows(app)).toHaveLength(4)
    check()
  })

  it('is in the reader’s language', async () => {
    setLang('zh')
    theServer()
    const { app, check } = await openLineage()
    expect(app.get('nav.tabs a[aria-current="page"]').text()).toBe('脉络')
    expect(said(app, 3)).toEqual({
      order: '3', date: '2026年11月20日', status: '已结束', topic: 'How should shift coverage work?', here: '本场辩论',
      record: 'Cover the gap first. (中) · 4 项主张：2 项一致认可，1 项有争议，1 项未经质询', taken: '承接自上一场：A2，Q1，C1',
    })
    expect(became(app, 'C1')).toMatchObject({
      before: '上一场终态：有争议', own: '本场未涉及', ownText: null, word: '打开上一场报告',
    })
    expect(became(app, 'Q1')).toMatchObject({ before: '上一场终态：未回答', own: '本场终态：已回答', word: '在本场辩论中查看' })
    expect(became(app, 'A2')).toMatchObject({ before: '上一场终态：有争议', own: '本场终态：未经质询', ownText: '本场辩论的 B1：Morale rose.' })
    expect(app.find('[data-testid="lineage-empty"]').exists()).toBe(false)
    expect(app.get('[data-testid="lineage-settled"] h2').text()).toBe('承接进本场辩论的内容，以及它们在本场的结局')
    expect(app.get('[data-testid="lineage-carried-note"]').text()).toBe(
      '这里列出的是本场辩论开始时记忆从上一场已发布的结果中回溯的内容。后续辩论对话框里勾选的项目写进了本场辩论的说明；两者可能不同。',
    )
    check()
  })
})
