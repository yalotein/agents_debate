// The workspace memory page (design 30 line 197, design 33 section 7.9; I-039, K:WEB-8), in jsdom:
// its route, the Memory destination after Archive in the app bar and in the bottom bar, one row per
// debate with what it was told from the past and what it added to memory and a link to its Memory
// tab, the chips that count and narrow the debates, the topic search, the host's "Publish to memory"
// on a row that waits and has a report (the report's dialog), and no action on a debate that
// failed and has none, the empty workspace, a list that fails, pages, and
// Chinese. The same screen on real services is tests/web/test_gap_pages_live.py and
// tests/web/test_followup_lineage_live.py.
import { mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import AppBar from './components/AppBar.vue'
import BottomNav from './components/BottomNav.vue'
import { i18n, setLang } from './i18n'
import { online } from './online'
import Memory from './pages/Memory.vue'
import { router as appRouter } from './router'
import { useSession } from './stores/session'
import { flush, parent, result, type Row } from './testSupport/followUpKit'
import { failOnVueWarn } from './testSupport/vueWarn'

const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
const PAGE = '/w/team_1/memory'
const LIST = '/ad/v1/w/team_1/debates'
const isList = (path: string) => path === LIST || path.startsWith(`${LIST}?`)

/** A row of the list as the server sends it: an ended debate that was told nothing and added nothing. */
const row = (over: Row): Row => ({
  title: '', language: 'en', status: 'completed', status_reason: 'max_rounds', created_by: 'u-host',
  created_at: '2026-11-20T09:00:00Z', ended_at: '2026-11-20T10:00:00Z', round: 3, rounds: 3,
  seats_by_kind: {}, imported: false, from_debate_id: null, verdict: null, claims: {}, carried: [],
  recalled: 0, published: null, ...over,
})  // fmt: skip
const PUBLISHED = row({
  id: 'parent-1', topic: 'A four-day week?', recalled: 2,
  published: {
    investigation_id: 'parent-1', by: 'u-lin', at: '2026-11-20T11:00:00Z', include: ['agreed'],
    counts: { findings: 6, open: 2, ruled_out: 2, sources: 5 },
  },
})  // fmt: skip
const FOLLOW = row({ id: 'child-1', topic: 'Should we run the pilot?', from_debate_id: 'parent-1', recalled: 1 })
const LIVE = row({ id: 'live-1', topic: 'A live one', status: 'running', status_reason: null, ended_at: null, round: 1 })
const DRAFT = row({ id: 'draft-1', topic: 'A draft', status: 'draft', status_reason: null, ended_at: null, round: 0, recalled: null })
const ARCHIVE = row({ id: 'old-1', topic: 'An old archive', imported: true, recalled: null })
const EVERY = [DRAFT, LIVE, FOLLOW, PUBLISHED, ARCHIVE]
const chips = (app: VueWrapper) => app.findAll('[data-testid^="memory-chip-"]').map((one) => one.text())
const rowsOf = (app: VueWrapper) => app.findAll('[data-testid^="memory-row-"]').map((one) => one.attributes('data-testid'))
const chip = (app: VueWrapper, name: string) => app.get(`[data-testid="memory-chip-${name}"]`)
const search = (app: VueWrapper) => app.get('[data-testid="memory-search"]')
const publishButtons = (app: VueWrapper) => app.findAll('[data-testid="memory-publish"]')
const dialog = () => document.body.querySelector('[role="dialog"]') as HTMLElement | null
const NOT_READY = { status: 409, body: { error: { code: 'RESULT_NOT_READY', message: 'The result is not written yet.' } } }

interface Served {
  pages?: Row[][]
  /** How many list calls fail before one answers. */
  fails?: number
  /** Who reads: the owner of the workspace (the host of every debate here), or a member. */
  role?: 'owner' | 'member'
  /** How `result.get` answers for a row's debate: the default is its result. */
  result?: typeof NOT_READY
}

/** A signed-in member of one team, and the server: the pages of the list, a member named Lin, and,
 * for any debate a row names, the debate, its result and `memory.publish`. Returns what the page asked for, in order. */
function theServer(served: Served = {}) {
  const session = useSession()
  const role = served.role ?? 'owner'
  session.me = { userId: 'u-host', email: 'host@example.test', authMethod: 'session', keyKind: null }
  session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role }]
  const pages = served.pages ?? [[DRAFT, LIVE, FOLLOW, PUBLISHED]]
  const asked: string[] = []
  let failed = 0
  vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
    const path = `${url.pathname}${url.search}`
    asked.push(path)
    const debate = url.pathname.slice(LIST.length + 1).split('/')[0] // the debate a row names
    if (url.pathname.endsWith('/memory-publication'))
      return Promise.resolve(ok({
        investigation_id: debate, by: 'u-host', at: '2026-11-20T12:00:00Z',
        include: JSON.parse(String(init?.body)).include, counts: { findings: 9, open: 2, ruled_out: 0, sources: 0 },
      }))
    if (url.pathname.endsWith('/result')) {
      const answered = served.result
      return Promise.resolve(answered ? ok(answered.body, answered.status) : ok(result({ debate_id: debate })))
    }
    if (url.pathname.startsWith(`${LIST}/`)) return Promise.resolve(ok(parent({ id: debate })))
    if (url.pathname.startsWith('/ad/v1/w/team_1/members'))
      return Promise.resolve(ok({ members: [{ user_id: 'u-lin', email: 'lin@example.test' }], next_cursor: null }))
    if (isList(path) && (!init?.method || init.method === 'GET')) {
      if (failed < (served.fails ?? 0)) {
        failed += 1
        return Promise.resolve(ok({ error: { code: 'INTERNAL_ERROR', message: 'Something went wrong on our side.' } }, 500))
      }
      const at = Number((url.searchParams.get('cursor') ?? 'cursor-0').slice('cursor-'.length))
      const page = pages[Math.min(at, pages.length - 1)] // the page the cursor names
      return Promise.resolve(ok({ items: page, next_cursor: at + 1 < pages.length ? `cursor-${at + 1}` : null }))
    }
    return Promise.reject(new Error(`unexpected fetch ${path}`))
  })
  return asked
}

const mounted: VueWrapper[] = []

/** The memory page of team_1, with the router where it is; nothing warns on the console while it mounts. */
async function openMemory() {
  const check = failOnVueWarn()
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/w/:ws/memory', component: Memory },
      { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
    ],
  })
  await router.push(PAGE)
  await router.isReady()
  const app = mount({ template: '<RouterView />' }, { attachTo: document.body, global: { plugins: [i18n, router] } })
  mounted.push(app)
  await flush()
  await flush()
  return { app, router, check }
}

/** What one row says, cell by cell: its topic and link, when it ended, what it was told and what it added, and its link. */
function said(app: VueWrapper, id: string) {
  const row = app.get(`[data-testid="memory-row-${id}"]`)
  const cells = row.findAll('td')
  const published = cells[2].findAll(':scope > *').map((part) => part.text()) // each line of its own
  const open = row.find('[data-testid="memory-open"]')
  return {
    topic: row.get('th a').text(),
    debate: row.get('th a').attributes('href'),
    ended: cells[0].text(),
    recalled: cells[1].text(),
    published: published.length ? published : [cells[2].text()],
    link: open.exists() ? open.attributes('href') : null,
  }
}

beforeEach(() => {
  setActivePinia(createPinia())
  setLang('en')
})

afterEach(() => {
  for (const app of mounted.splice(0)) app.unmount()
  document.body.innerHTML = ''
  vi.unstubAllGlobals()
  setLang('en')
})

describe('the workspace memory page', () => {
  it('is a page of its own, and Memory is a destination after Archive in the app bar and in the bottom bar', async () => {
    const resolved = appRouter.resolve(PAGE)
    expect(String(resolved.matched[0].components?.default)).toContain('pages/Memory.vue')
    theServer()
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/w/:ws/memory', component: { template: '<div />' } },
        { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
      ],
    })
    await router.push(PAGE)
    await router.isReady()
    const bar = mount(AppBar, { props: { bare: false }, global: { plugins: [i18n, router] } })
    mounted.push(bar)
    const names = (wrapper: VueWrapper, selector: string) => wrapper.findAll(selector).map((link) => link.text())
    expect(names(bar, 'nav a')).toEqual(['Debates', 'Archive', 'Memory', 'Agents', 'Members'])
    const here = bar.findAll('nav a')[2]
    expect(here.attributes('href')).toBe(PAGE)
    expect(here.attributes('aria-current')).toBe('page') // the page is where the reader is
    const bottom = mount(BottomNav, { global: { plugins: [i18n, router] } })
    mounted.push(bottom)
    expect(names(bottom, 'nav.bottom a')).toEqual(['Debates', 'Archive', 'Memory', 'Agents', 'Members', 'Access keys'])
    expect(bottom.findAll('nav.bottom a')[2].attributes('href')).toBe(PAGE)
  })

  it('lists each debate with what it was told from the past, what it added to memory, and a link to its Memory tab', async () => {
    const asked = theServer()
    const { app, check } = await openMemory()
    expect(app.get('h1').text()).toBe('Memory')
    expect(app.get('[data-testid="memory-table"]').attributes('aria-label')).toBe('Memory')
    // Published: the counts, then by whom and when (the member is named, not their id).
    expect(said(app, 'parent-1')).toEqual({
      topic: 'A four-day week?', debate: '/w/team_1/debates/parent-1', ended: '20 Nov 2026', recalled: '2',
      published: ['findings: 6 (2 open), ruled out: 2, sources: 5', 'Published by lin on 20 Nov 2026.'],
      link: '/w/team_1/debates/parent-1/memory',
    })
    expect(app.get('[data-testid="memory-row-parent-1"] [data-testid="memory-recalled"] span').attributes('title')).toBe('Recalled from 2 earlier debates.')
    // A follow-up that recalled its parent and has not been published: the link is its own Memory tab.
    expect(said(app, 'child-1')).toEqual({
      topic: 'Should we run the pilot?', debate: '/w/team_1/debates/child-1', ended: '20 Nov 2026', recalled: '1',
      published: ['Not in memory yet'], link: '/w/team_1/debates/child-1/memory',
    })
    // Live: nothing recalled, nothing published before the end; the link is the room's Memory panel.
    expect(said(app, 'live-1')).toEqual({
      topic: 'A live one', debate: '/w/team_1/debates/live-1', ended: '-', recalled: 'Nothing',
      published: ['Nothing is published until the debate ends.'], link: '/w/team_1/debates/live-1/room?view=memory',
    })
    // A draft never started: nothing to say of either, and no Memory tab to open.
    expect(said(app, 'draft-1')).toEqual({
      topic: 'A draft', debate: '/w/team_1/debates/draft-1', ended: '-', recalled: '-',
      published: ['Nothing is published until the debate ends.'], link: null,
    })
    expect(asked.filter((path) => path.includes('/members'))).toHaveLength(1) // who published, read once
    expect(app.find('[data-testid="workbench-link"]').exists()).toBe(false) // no Workbench is configured here
    check()
  })

  it('says when the workspace has no debates yet', async () => {
    theServer({ pages: [[]] })
    const { app, check } = await openMemory()
    expect(app.find('[data-testid="memory-table"]').exists()).toBe(false)
    expect(app.get('[data-testid="memory-empty"] h3').text()).toBe('No debates yet')
    expect(app.get('[data-testid="memory-empty"] p').text()).toBe('A finished debate can be published to memory, and later debates recall it.')
    check()
  })

  it('shows a list that fails with a retry, and takes the rows once the retry answers', async () => {
    theServer({ fails: 1 })
    const { app, check } = await openMemory()
    expect(app.find('[data-testid="memory-table"]').exists()).toBe(false)
    expect(app.get('[role="alert"]').text()).toContain('Something went wrong on our side.')
    await app.get('[role="alert"] button').trigger('click')
    await flush()
    expect(app.findAll('[data-testid^="memory-row-"]')).toHaveLength(4)
    check()
  })

  it('reads the whole list as its cursor leads, and shows its rows 25 at a time, back and forth', async () => {
    // The chips count every debate, so the list is read whole (200 rows a call) and the rows are
    // paged here: the list is asked for each of its pages once, whatever page of rows is shown.
    const many = Array.from({ length: 27 }, (_, n) => row({ id: `debate-${n}`, topic: `Debate ${n}` }))
    const asked = theServer({ pages: [many.slice(0, 20), many.slice(20)] })
    const { app, check } = await openMemory()
    expect(rowsOf(app)).toHaveLength(25)
    expect(rowsOf(app)[0]).toBe('memory-row-debate-0')
    expect(app.get('[data-testid="memory-previous"]').attributes('disabled')).toBeDefined()
    await app.get('[data-testid="memory-next"]').trigger('click')
    expect(rowsOf(app)).toEqual(['memory-row-debate-25', 'memory-row-debate-26'])
    expect(app.get('[data-testid="memory-next"]').attributes('disabled')).toBeDefined()
    await app.get('[data-testid="memory-previous"]').trigger('click')
    expect(rowsOf(app)).toHaveLength(25)
    expect(asked.filter(isList)).toHaveLength(2)
    check()
  })

  it('counts every debate on its chips, and lists what the chosen one names', async () => {
    const asked = theServer({ pages: [EVERY] })
    const { app, check } = await openMemory()
    // Not published is a debate that has ended and is not in memory yet: a live debate and a draft
    // are under All alone.
    expect(chips(app)).toEqual(['All 5', 'Published 1', 'Not published 2'])
    expect(rowsOf(app)).toHaveLength(5)
    for (const [name, left] of [
      ['published', ['memory-row-parent-1']],
      ['unpublished', ['memory-row-child-1', 'memory-row-old-1']],
    ] as const) {
      await chip(app, name).trigger('click')
      await flush()
      expect(rowsOf(app)).toEqual(left)
      expect(chip(app, name).attributes('aria-pressed')).toBe('true')
      expect(chip(app, 'all').attributes('aria-pressed')).toBe('false')
    }
    // The counts are of the workspace: the chip and the search narrow the rows and move them not.
    await search(app).setValue('old')
    expect(rowsOf(app)).toEqual(['memory-row-old-1'])
    expect(chips(app)).toEqual(['All 5', 'Published 1', 'Not published 2'])
    expect(asked.filter(isList)).toHaveLength(1)
    check()
  })

  it('says when a chip or the search leaves no debate, and clears both', async () => {
    theServer({ pages: [[DRAFT, LIVE, FOLLOW, ARCHIVE]] })
    const { app, check } = await openMemory()
    expect(chips(app)).toEqual(['All 4', 'Published 0', 'Not published 2'])
    await chip(app, 'published').trigger('click')
    expect(rowsOf(app)).toEqual([])
    expect(app.get('[data-testid="memory-no-match"] h3').text()).toBe('No debates match these filters')
    expect(app.get('[data-testid="memory-no-match"] p').text()).toBe('Change or clear the filters.')
    await app.get('[data-testid="memory-no-match"] button').trigger('click')
    expect(rowsOf(app)).toHaveLength(4) // every debate again
    expect(chip(app, 'all').attributes('aria-pressed')).toBe('true')
    await chip(app, 'unpublished').trigger('click')
    await search(app).setValue('week')
    expect(rowsOf(app)).toEqual([])
    expect(app.get('[data-testid="memory-no-match"] p').text()).toBe("No debate has 'week' in its topic.")
    await app.get('[data-testid="memory-no-match"] button').trigger('click')
    expect(rowsOf(app)).toHaveLength(4)
    expect((search(app).element as HTMLInputElement).value).toBe('')
    check()
  })

  it('searches the topic as the reader types', async () => {
    theServer()
    const { app, check } = await openMemory()
    expect(search(app).attributes('type')).toBe('search')
    expect(search(app).attributes('placeholder')).toBe('Search the topic')
    await search(app).setValue('  RUN the pilot ') // any case, the ends aside
    expect(rowsOf(app)).toEqual(['memory-row-child-1'])
    await search(app).setValue('week')
    expect(rowsOf(app)).toEqual(['memory-row-parent-1'])
    await search(app).setValue('')
    expect(rowsOf(app)).toHaveLength(4)
    check()
  })

  it('gives the host "Publish to memory" on a row that waits, and the report’s dialog on that debate', async () => {
    const asked = theServer({ pages: [EVERY] })
    const { app, check } = await openMemory()
    // Only a debate that has ended and is not in memory yet can be published from here. A published
    // debate, a live one and a draft have no action; an imported archive none either: it has no
    // result to publish, as on its report.
    expect(publishButtons(app)).toHaveLength(1)
    expect(app.get('[data-testid="memory-row-child-1"] [data-testid="memory-publish"]').text()).toBe('Publish to memory')
    expect(asked.filter((path) => path.endsWith('/result'))).toEqual([]) // the table reads no result
    await chip(app, 'unpublished').trigger('click')
    await flush()
    await app.get('[data-testid="memory-row-child-1"] [data-testid="memory-publish"]').trigger('click')
    await flush()
    // The debate and its result are read for the dialog, as its report reads them.
    expect(asked.filter((path) => path.startsWith(`${LIST}/child-1`))).toEqual([`${LIST}/child-1`, `${LIST}/child-1/result`])
    expect(dialog()).not.toBeNull()
    for (const group of ['agreed', 'contested', 'unanswered', 'conceded', 'open_questions', 'blind_spots', 'evidence', 'verdict'])
      expect((document.body.querySelector(`[data-testid="publish-group-${group}"]`) as HTMLInputElement).checked, group).toBe(true)
    expect(dialog()!.textContent).toContain('(2)') // this debate's own counts: its two contested claims
    ;(document.body.querySelector('[data-testid="publish-submit"]') as HTMLButtonElement).click()
    await flush()
    expect(asked.filter((path) => path.endsWith('/memory-publication'))).toHaveLength(1)
    // The row says what the server stored as soon as the dialog does: under the chip it has left,
    // and with its action gone.
    expect(rowsOf(app)).toEqual(['memory-row-old-1'])
    expect(chips(app)).toEqual(['All 5', 'Published 2', 'Not published 1'])
    await chip(app, 'all').trigger('click')
    await flush()
    expect(said(app, 'child-1').published).toEqual(['findings: 9 (2 open), ruled out: 0, sources: 0', 'Published by host on 20 Nov 2026.'])
    expect(publishButtons(app)).toEqual([])
    check()
  })

  it('says why the dialog could not be opened, keeps the list, and lets the host try again', async () => {
    theServer({ pages: [EVERY], result: NOT_READY })
    const { app, check } = await openMemory()
    await app.get('[data-testid="memory-row-child-1"] [data-testid="memory-publish"]').trigger('click')
    await flush()
    expect(dialog()).toBeNull()
    expect(app.get('[data-testid="memory-publish-error"]').text()).toContain('The result is not written yet.')
    expect(rowsOf(app)).toHaveLength(5)
    expect(app.get('[data-testid="memory-row-child-1"] [data-testid="memory-publish"]').attributes('disabled')).toBeUndefined()
    check()
  })

  it('gives a debate that failed, which has no report, no action, and its row says that none was written', async () => {
    // The server writes the result only with a debate that completed or was stopped, so a debate
    // that failed has nothing to publish: its report offers no action and says no report was
    // written. The row says the same and has no action. The list already says it by the status, so
    // the table reads no result to know it.
    const lost = row({ id: 'lost-1', topic: 'A runner never came back', status: 'failed', status_reason: 'reclaim_limit', round: 1 })
    const asked = theServer({ pages: [[lost, FOLLOW, PUBLISHED]] })
    const { app, check } = await openMemory()
    expect(app.find('[data-testid="memory-row-lost-1"] [data-testid="memory-publish"]').exists()).toBe(false)
    expect(said(app, 'lost-1').published).toEqual(['No report was written for this debate.'])
    expect(said(app, 'lost-1').link).toBe('/w/team_1/debates/lost-1/memory') // its report's Memory tab
    // It has ended and is not in memory, so it stays under the chip that waits; a debate that has
    // its report keeps its action.
    expect(chips(app)).toEqual(['All 3', 'Published 1', 'Not published 2'])
    expect(app.get('[data-testid="memory-row-child-1"] [data-testid="memory-publish"]').text()).toBe('Publish to memory')
    expect(asked.filter((path) => path.endsWith('/result'))).toEqual([])
    check()
  })

  it('shows the last page that has a row when the rows grow shorter under the page shown', async () => {
    // Under the chip that waits, 26 rows: its second page holds one. Publishing it from its row
    // takes it out of the chip's list: the page shown is then the last that has a row, never an
    // empty one.
    const many = Array.from({ length: 26 }, (_, n) => row({ id: `debate-${n}`, topic: `Debate ${n}` }))
    const asked = theServer({ pages: [many] })
    const { app, check } = await openMemory()
    await chip(app, 'unpublished').trigger('click')
    expect(publishButtons(app)).toHaveLength(25) // the first page's rows
    await app.get('[data-testid="memory-next"]').trigger('click')
    expect(rowsOf(app)).toEqual(['memory-row-debate-25'])
    await app.get('[data-testid="memory-row-debate-25"] [data-testid="memory-publish"]').trigger('click')
    await flush()
    expect(asked.filter((path) => path === `${LIST}/debate-25/result`)).toHaveLength(1)
    ;(document.body.querySelector('[data-testid="publish-submit"]') as HTMLButtonElement).click()
    await flush()
    expect(rowsOf(app)).toHaveLength(25)
    expect(rowsOf(app).at(-1)).toBe('memory-row-debate-24')
    expect(app.find('[data-testid="memory-next"]').exists()).toBe(false) // one page of rows: no pager
    check()
  })

  it('gives a member who is not the host no way to publish, and holds the host’s while offline', async () => {
    // Debates another member started: a member who is not their host, and not an owner, has no
    // action; a workspace owner is their host.
    const others = EVERY.map((one) => ({ ...one, created_by: 'u-other' }))
    const asked = theServer({ pages: [others], role: 'member' })
    const member = await openMemory()
    expect(publishButtons(member.app)).toEqual([])
    expect(asked.filter((path) => path.endsWith('/result'))).toEqual([])
    member.check()
    theServer({ pages: [others] })
    online.value = false
    const host = await openMemory()
    expect(host.app.get('[data-testid="memory-row-child-1"] [data-testid="memory-publish"]').attributes('disabled')).toBeDefined()
    online.value = true
    await flush()
    expect(host.app.get('[data-testid="memory-row-child-1"] [data-testid="memory-publish"]').attributes('disabled')).toBeUndefined()
    host.check()
  })

  it('is in the reader’s language', async () => {
    theServer()
    setLang('zh')
    const { app, check } = await openMemory()
    expect(app.get('h1').text()).toBe('记忆')
    expect(said(app, 'parent-1')).toEqual({
      topic: 'A four-day week?', debate: '/w/team_1/debates/parent-1', ended: '2026年11月20日', recalled: '2',
      published: ['6 条发现（2 条待解），2 条已排除，5 条来源', '由 lin 于 2026年11月20日 发布。'],
      link: '/w/team_1/debates/parent-1/memory',
    })
    expect(said(app, 'child-1').published).toEqual(['尚未发布到记忆'])
    expect(said(app, 'live-1').recalled).toBe('无')
    expect(said(app, 'live-1').published).toEqual(['辩论结束前不会发布任何内容。'])
    expect(app.findAll('thead th').map((th) => th.text())).toEqual(['辩论', '结束', '回溯', '发布', '操作'])
    expect(chips(app)).toEqual(['全部 4', '已发布 1', '未发布 1'])
    expect(search(app).attributes('placeholder')).toBe('搜索辩题')
    expect(publishButtons(app).map((one) => one.text())).toEqual(['发布到记忆'])
    await chip(app, 'unpublished').trigger('click')
    expect(rowsOf(app)).toEqual(['memory-row-child-1'])
    check()
  })
})
