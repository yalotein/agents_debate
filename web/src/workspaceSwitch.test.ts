// Final review round 1: what a workspace switch must not leave behind. The Members page, its invites
// tab and the LIVE NOW band take the workspace from the route, and the page's own instance survives
// a switch: each reloads for the new workspace and drops an answer that was asked for the old one.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { i18n, setLang } from './i18n'
import Debates from './pages/Debates.vue'
import InvitesPanel from './pages/InvitesPanel.vue'
import Members from './pages/Members.vue'
import { useSession } from './stores/session'

const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })
const member = (email: string) => ({ user_id: `u-${email}`, email, status: 'active', role: 'member', added_at: '' })
const amInvite = (email: string) => ({
  invite_id: `inv-${email}`, user_id: `u-${email}`, email, role: 'member', invited_by: 'u-host', status: 'pending',
  created_at: '2026-11-20T09:00:00+00:00', expires_at: '2026-12-04T09:00:00+00:00',
})
const listed = (id: string, title: string) => ({
  id, workspace_id: 'team', title, topic: title, language: 'en', config: { rounds: 5 }, status: 'running',
  status_reason: null, round: 1, rounds: 5, seats_by_kind: {}, created_by: 'u-host',
  created_at: '2026-11-22T10:00:00Z', started_at: '2026-11-22T10:01:00Z', ended_at: null, last_seq: 0, imported: false,
})

type Answer = Response | Promise<Response> | undefined
/** `fetch` answered by `answer(method, url)`; what is not answered is refused, and every ask is kept. */
function server(answer: (method: string, url: URL) => Answer) {
  const calls: string[] = []
  vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
    const method = init?.method ?? 'GET'
    calls.push(`${method} ${url.pathname}${url.search}`)
    const given = answer(method, url) ?? (url.pathname === '/ad/v1/meta' ? ok({}) : undefined)
    return given === undefined ? Promise.reject(new Error(`unexpected ${method} ${url.pathname}`)) : Promise.resolve(given)
  })
  return calls
}

/** The answers every test here gives for the two teams' members and invites, with room to hold one. */
const roster: (method: string, url: URL) => Answer = (method, url) => {
  if (method !== 'GET') return undefined
  const team = url.pathname.includes('team_a') ? 'a' : 'b'
  if (url.pathname.endsWith('/members')) return ok({ members: [member(`${team}@example.test`)], next_cursor: null })
  if (url.pathname.endsWith('/invites')) return ok({ invites: [amInvite(`wants-${team}@example.test`)] })
  return undefined
}

async function openTeamPage(component: typeof Members | typeof Debates, path: string) {
  const session = useSession()
  session.me = { userId: 'u-host', email: 'diana@example.test', authMethod: 'session', keyKind: null }
  session.workspaces = [
    { workspaceId: 'team_a', name: 'Lab A', kind: 'team', role: 'owner' },
    { workspaceId: 'team_b', name: 'Lab B', kind: 'team', role: 'owner' },
  ]
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/w/:ws/members', component: Members },
      { path: '/w/:ws', component: Debates },
      { path: '/not-found', component: { template: '<div />' } },
    ],
  })
  await router.push(path)
  await router.isReady()
  // Through a RouterView, as the app shell renders a page: a switch to the same page of another
  // workspace keeps the page's own instance (what leaves an earlier ask or answer behind).
  const shell = mount({ template: '<RouterView />' }, { attachTo: document.body, global: { plugins: [i18n, router] } })
  await flushPromises()
  await flushPromises()
  return { page: shell.findComponent(component), router, shell }
}

const recipients = (page: { findAll: (s: string) => { text: () => string }[] }) =>
  page.findAll('[data-testid="invite-recipient"]').map((row) => row.text())
const addresses = (page: { findAll: (s: string) => { text: () => string }[] }) =>
  page.findAll('.rows > li > div > p > span.truncate').map((span) => span.text())
const button = (page: Awaited<ReturnType<typeof openTeamPage>>['page'], label: string) =>
  page.findAll('button').find((item) => item.text().trim() === label)!

beforeEach(() => {
  setActivePinia(createPinia())
  setLang('en')
})

afterEach(() => {
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
  setLang('en')
})

describe('the invites tab after a workspace switch (ADWEB-2)', () => {
  it('reloads for the workspace it is given, instead of keeping the earlier one', async () => {
    const calls = server(roster)
    const panel = mount(InvitesPanel, { props: { ws: 'team_a' }, global: { plugins: [i18n] } })
    await flushPromises()
    expect(recipients(panel)).toEqual(['wants-a@example.test'])

    await panel.setProps({ ws: 'team_b' })
    await flushPromises()

    expect(calls).toContain('GET /ad/v1/w/team_b/invites')
    expect(recipients(panel)).toEqual(['wants-b@example.test'])
    panel.unmount()
  })

  it('is left on a switch, so the earlier team\'s invite is not on the new team\'s page', async () => {
    server(roster)
    const { page, router, shell } = await openTeamPage(Members, '/w/team_a/members')
    const tab = (label: string) => page.findAll('[role="tab"]').find((item) => item.text() === label)!
    await tab('Invites').trigger('mousedown') // the tab reacts to the press, not to the click
    await flushPromises()
    expect(recipients(page)).toEqual(['wants-a@example.test'])

    await router.push('/w/team_b/members')
    await flushPromises()

    expect(page.text()).not.toContain('wants-a@example.test')
    expect(tab('Members').attributes('aria-selected')).toBe('true')
    expect(tab('Invites').attributes('aria-selected')).toBe('false')
    shell.unmount()
  })
})

describe('the members list while an earlier ask is still in flight (ADWEB-4)', () => {
  it('keeps the new workspace\'s members when the earlier workspace\'s list answers late', async () => {
    let release = () => undefined as void
    const held = new Promise<void>((done) => { release = done })
    server((method, url) => {
      if (url.pathname === '/ad/v1/w/team_a/members' && !url.searchParams.get('cursor')) {
        return held.then(() => ok({ members: [member('late-a@example.test')], next_cursor: null }))
      }
      return roster(method, url)
    })
    const { page, router, shell } = await openTeamPage(Members, '/w/team_a/members')
    expect(addresses(page)).toEqual([]) // team A's list has not answered

    await router.push('/w/team_b/members')
    await flushPromises()
    expect(addresses(page)).toEqual(['b@example.test'])

    release()
    await flushPromises()
    expect(addresses(page)).toEqual(['b@example.test']) // not team A's, answered last
    shell.unmount()
  })

  it('drops a later page that was asked for the earlier workspace', async () => {
    let release = () => undefined as void
    const held = new Promise<void>((done) => { release = done })
    server((method, url) => {
      if (url.pathname === '/ad/v1/w/team_a/members') {
        const more = url.searchParams.get('cursor')
        if (more) return held.then(() => ok({ members: [member('late-a@example.test')], next_cursor: null }))
        return ok({ members: [member('a@example.test')], next_cursor: 'page-2' })
      }
      return roster(method, url)
    })
    const { page, router, shell } = await openTeamPage(Members, '/w/team_a/members')
    expect(addresses(page)).toEqual(['a@example.test'])
    await button(page, 'Show more').trigger('click') // team A's second page is in flight

    await router.push('/w/team_b/members')
    await flushPromises()
    expect(addresses(page)).toEqual(['b@example.test'])

    release()
    await flushPromises()
    expect(addresses(page)).toEqual(['b@example.test']) // the late page is not appended to team B
    shell.unmount()
  })
})

describe('the LIVE NOW band while an earlier ask is still in flight (ADWEB-8)', () => {
  it('keeps the new workspace\'s live debates when the earlier workspace\'s band answers late', async () => {
    let release = () => undefined as void
    const held = new Promise<void>((done) => { release = done })
    server((method, url) => {
      if (method !== 'GET' || !url.pathname.endsWith('/debates')) return undefined
      const team = url.pathname.includes('team_a') ? 'a' : 'b'
      const status = url.searchParams.get('status')
      if (team === 'a' && status === 'running') return held.then(() => ok({ items: [listed('d-a', 'Debate a-live')], next_cursor: null }))
      return ok({ items: status === 'running' && team === 'b' ? [listed('d-b', 'Debate b-live')] : [], next_cursor: null })
    })
    const { page, router, shell } = await openTeamPage(Debates, '/w/team_a')
    expect(page.text()).not.toContain('a-live') // team A's band has not answered

    await router.push('/w/team_b')
    await flushPromises()
    expect(page.text()).toContain('Debate b-live')

    release()
    await flushPromises()
    expect(page.text()).toContain('Debate b-live')
    expect(page.text()).not.toContain('a-live') // answered last, and dropped
    expect(page.findAll('[data-testid="live-round"]')).toHaveLength(1)
    shell.unmount()
  })
})

describe('the LIVE NOW band after a workspace switch (ADWEB-22)', () => {
  /** Team A has a live debate; team B's running list fails. */
  const lists = (method: string, url: URL): Answer => {
    if (method !== 'GET' || !url.pathname.endsWith('/debates')) return undefined
    const team = url.pathname.includes('team_a') ? 'a' : 'b'
    const status = url.searchParams.get('status')
    if (team === 'b' && status === 'running') return Promise.reject(new Error("team B's list is down"))
    return ok({ items: status === 'running' && team === 'a' ? [listed('d-a', 'Debate a-live')] : [], next_cursor: null })
  }

  it('leaves the earlier workspace\'s debates at once, with their Open links, even while the new list fails', async () => {
    server(lists)
    const { page, router, shell } = await openTeamPage(Debates, '/w/team_a')
    expect(page.text()).toContain('Debate a-live') // team A's band has answered

    await router.push('/w/team_b')
    await flushPromises()

    expect(page.text()).not.toContain('Debate a-live') // gone before anything of team B answers
    expect(page.findAll('a').filter((link) => link.attributes('href')?.includes('/d-a'))).toHaveLength(0)
    expect(page.findAll('[data-testid="live-round"]')).toHaveLength(0) // and it stays gone: B's list failed
    shell.unmount()
  })

  it('shows the new workspace\'s debates once its list answers', async () => {
    let release = () => undefined as void
    const held = new Promise<void>((done) => { release = done })
    const slow = (method: string, url: URL): Answer => {
      if (method !== 'GET' || !url.pathname.endsWith('/debates')) return undefined
      const team = url.pathname.includes('team_a') ? 'a' : 'b'
      const status = url.searchParams.get('status')
      if (team === 'b' && status === 'running') return held.then(() => ok({ items: [listed('d-b', 'Debate b-live')], next_cursor: null }))
      return ok({ items: status === 'running' && team === 'a' ? [listed('d-a', 'Debate a-live')] : [], next_cursor: null })
    }
    server(slow)
    const { page, router, shell } = await openTeamPage(Debates, '/w/team_a')
    expect(page.text()).toContain('Debate a-live')

    await router.push('/w/team_b')
    await flushPromises()
    expect(page.text()).not.toContain('a-live')

    release()
    await flushPromises()
    expect(page.text()).toContain('Debate b-live')
    expect(page.text()).not.toContain('a-live')
    shell.unmount()
  })
})
