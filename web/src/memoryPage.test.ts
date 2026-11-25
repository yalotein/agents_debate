// The workspace memory page (design 30 line 197, design 33 section 7.9; I-039), in jsdom: its route,
// the Memory destination after Archive in the app bar and in the bottom bar, one row per debate
// with what it was told from the past and what it added to memory and a link to its Memory tab,
// the empty workspace, a list that fails, pages, and Chinese. The same screen on real services is
// tests/web/test_followup_lineage_live.py.
import { mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import AppBar from './components/AppBar.vue'
import BottomNav from './components/BottomNav.vue'
import { i18n, setLang } from './i18n'
import Memory from './pages/Memory.vue'
import { router as appRouter } from './router'
import { useSession } from './stores/session'
import { flush, type Row } from './testSupport/followUpKit'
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

interface Served {
  pages?: Row[][]
  /** How many list calls fail before one answers. */
  fails?: number
}

/** A signed-in host of one team, and the server: the pages of the list, and a member named Lin. Returns what the page asked for, in order. */
function theServer(served: Served = {}) {
  const session = useSession()
  session.me = { userId: 'u-host', email: 'host@example.test', authMethod: 'session', keyKind: null }
  session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]
  const pages = served.pages ?? [[DRAFT, LIVE, FOLLOW, PUBLISHED]]
  const asked: string[] = []
  let failed = 0
  vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
    const path = `${url.pathname}${url.search}`
    asked.push(path)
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

  it('reads the list a page at a time, back and forth', async () => {
    const asked = theServer({ pages: [[DRAFT, LIVE], [FOLLOW, PUBLISHED]] })
    const { app, check } = await openMemory()
    expect(app.findAll('[data-testid^="memory-row-"]').map((r) => r.attributes('data-testid'))).toEqual(['memory-row-draft-1', 'memory-row-live-1'])
    await app.findAll('button').find((b) => b.text() === 'Next')!.trigger('click')
    await flush()
    expect(app.findAll('[data-testid^="memory-row-"]').map((r) => r.attributes('data-testid'))).toEqual(['memory-row-child-1', 'memory-row-parent-1'])
    await app.findAll('button').find((b) => b.text() === 'Previous')!.trigger('click')
    await flush()
    expect(app.findAll('[data-testid^="memory-row-"]').map((r) => r.attributes('data-testid'))).toEqual(['memory-row-draft-1', 'memory-row-live-1'])
    expect(asked.filter(isList)).toHaveLength(3)
    check()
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
    check()
  })
})
