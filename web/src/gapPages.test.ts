// Wave K, the join row's small deferred gaps (I-051, I-058, I-056): pages jsdom can drive. The live
// Check of the same screens on real services is tests/web/test_gap_pages_live.py.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import AccountMenu from './components/AccountMenu.vue'
import { i18n, setLang } from './i18n'
import { useDraft } from './pages/setup/draft'
import Setup from './pages/setup/Setup.vue'
import StepRoster from './pages/setup/StepRoster.vue'
import { useSession } from './stores/session'
import { MEMBERS, api, doctorWire, membersWire, signedIn } from './testSupport/feishuKit'
import { failOnVueWarn } from './testSupport/vueWarn'

const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

const DRAFT = {
  id: 'draft-1', workspace_id: 'team_01', title: '', topic: 'Adopt X?', brief: '', language: 'en',
  config: { rounds: 4, early_stop: true, web_search: true, interventions: 'all', limits: { max_duration_minutes: 120, max_pause_minutes: 1440 } },
  status: 'draft', status_reason: null, round: 0, rounds: 4, seats_by_kind: { claude_code: 2 },
  created_by: 'u-host', created_at: '2026-11-22T10:00:00Z', started_at: null, ended_at: null, last_seq: 0, imported: false,
  seats: [
    { id: 's1', position: 0, status: 'active', name: 'Ana', stance: 'support', kind: 'claude_code', role: '' },
    { id: 's2', position: 1, status: 'active', name: 'Bo', stance: 'oppose', kind: 'claude_code', role: '' },
  ],
}  // fmt: skip

const AGENTS = {
  items: [
    { id: 'a1', name: 'RemoteOne', kind: 'a2a', status: 'unverified', owner_user_id: 'u-host' },
    { id: 'a2', name: 'PlugTwo', kind: 'connected', status: 'ready', owner_user_id: 'u-host' },
  ],
  next_cursor: null,
}

/** A signed-in host in one team, with the server's answers to the roster's calls recorded. */
function signedInHost() {
  const session = useSession()
  session.me = { userId: 'u-host', email: 'diana@example.test', authMethod: 'session', keyKind: null }
  session.workspaces = [{ workspaceId: 'team_01', name: 'Lab', kind: 'team', role: 'owner' }]
  const asks: { path: string; body: unknown }[] = []
  vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
    const path = `${url.pathname}${url.search}`
    asks.push({ path, body: init?.body ? JSON.parse(String(init.body)) : null })
    if (url.pathname.startsWith('/ad/v1/w/team_01/members')) return Promise.resolve(ok({ members: [], next_cursor: null }))
    if (url.pathname === '/ad/v1/w/team_01/agents') return Promise.resolve(ok(AGENTS))
    if (url.pathname === '/ad/v1/w/team_01/debates/draft-1') return Promise.resolve(ok(DRAFT))
    return Promise.reject(new Error(`unexpected fetch ${path}`))
  })
  return asks
}

const router = () =>
  createRouter({ history: createMemoryHistory(), routes: [{ path: '/:pathMatch(.*)*', component: { template: '<div />' } }] })

const bodyDialog = () => document.body.querySelector('[role="dialog"]') as HTMLElement

beforeEach(() => {
  setActivePinia(createPinia())
  setLang('en')
})

afterEach(() => {
  document.body.innerHTML = ''
  vi.unstubAllGlobals()
  setLang('en')
})

describe('the roster\'s remote agent button (I-051)', () => {
  it('adds an a2a seat whose drawer lists the workspace\'s endpoint agents, and only those', async () => {
    const check = failOnVueWarn() // the seat drawer opens here: no warning on the console (I-057)
    const asks = signedInHost()
    await useDraft().load('team_01', 'draft-1')
    await flushPromises()
    const roster = mount(StepRoster, { attachTo: document.body, global: { plugins: [i18n, router()] } })

    const button = roster.findAll('button').find((found) => found.text() === 'Remote agent')
    expect(button, 'the roster has no button for a remote agent').toBeTruthy()
    await button!.trigger('click')
    await flushPromises()
    const dialog = bodyDialog()
    expect(dialog.querySelector('h2')?.textContent?.trim()).toBe('Remote agent seat')
    expect(dialog.textContent).not.toContain('Who takes this seat') // never a human holder
    const options = [...dialog.querySelectorAll('option')].map((option) => option.textContent?.trim())
    expect(options).toEqual(['Choose an agent', 'RemoteOne (unverified)']) // the endpoint agent, not the connected one

    // The dialog is drawn at the end of the page's body (a portal), so its controls are driven there.
    const select = dialog.querySelector('select')!
    select.value = 'RemoteOne'
    select.dispatchEvent(new Event('change'))
    await flushPromises()
    dialog.querySelector('form')!.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }))
    await flushPromises()
    expect(bodyDialog()).toBeNull()
    const sent = asks.find((ask) => ask.path === '/ad/v1/w/team_01/debates/draft-1' && ask.body)
    expect((sent?.body as { seats: { kind: string; agent: string }[] }).seats.map((s) => [s.kind, s.agent])).toEqual([
      ['claude_code', null], ['claude_code', null], ['a2a', 'RemoteOne'], // the seat is saved as a2a with its endpoint agent
    ])
    const row = roster.findAll('li').find((found) => found.text().includes('Agent C'))
    expect(row?.text()).toContain('Remote') // the row's kind badge
    expect(row?.text()).not.toContain('Connected')
    await flushPromises()
    check()
    roster.unmount()
  })
})

describe("the account menu's Workspace settings (I-058)", () => {
  it('opens the settings page of the workspace in the address, and of the last one from a page outside every workspace', async () => {
    const check = failOnVueWarn()
    api({
      'GET /ad/v1/doctor': () => ok(doctorWire()),
      [MEMBERS]: () => ok(membersWire),
      'GET /ad/v1/meta': () => ok({ service: 'agents-debate', version: '1.0', min_cli: '1.0', memory_public_url: null }),
    })
    const router = await signedIn('member')
    const menu = mount(AccountMenu, { attachTo: document.body, global: { plugins: [i18n, router] } })
    const item = () =>
      document.body.querySelector('[role="menu"] [data-testid="menu-workspace-settings"]') as HTMLElement | null

    // Inside the workspace (its Feishu page, as any workspace page): its own settings.
    await router.push('/w/team_1/integrations/feishu')
    await menu.get('button.avatar').trigger('click')
    await flushPromises()
    expect(item(), 'the account menu has no Workspace settings item').not.toBeNull()
    expect(item()?.textContent).toContain('Workspace settings')
    item()!.click()
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/w/team_1/settings')

    // Outside every workspace (the access keys): the last workspace this browser opened.
    useSession().remember('team_1')
    await router.push('/account/keys')
    await menu.get('button.avatar').trigger('click')
    await flushPromises()
    item()!.click()
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/w/team_1/settings')
    check()
    menu.unmount()
  })
})

describe("a follow-up's human seats (I-056)", () => {
  const PARENT = 'parent-1'
  const parent = (holder: string) => ({
    id: PARENT, workspace_id: 'team_01', title: 'Four-day week trial', topic: 'Should we run a four-day work week trial?',
    brief: 'Compare sick leave and output.', language: 'en',
    config: { rounds: 4, early_stop: true, web_search: true, interventions: 'all', limits: { max_duration_minutes: 120, max_pause_minutes: 1440 } },
    status: 'completed', status_reason: 'max_rounds', round: 4, rounds: 4, seats_by_kind: { claude_code: 1, human: 1 },
    created_by: 'u-host', created_at: '2026-11-20T09:00:00Z', started_at: '2026-11-20T09:01:00Z', ended_at: '2026-11-20T09:40:00Z',
    last_seq: 2, imported: false, from_debate_id: null,
    seats: [
      { id: 's-a', position: 0, status: 'active', name: 'Lin', stance: 'support', kind: 'claude_code', role: '' },
      { id: 's-b', position: 1, status: 'active', name: 'Omar', stance: 'oppose', kind: 'human', role: '', user_id: holder },
    ],
  })  // fmt: skip

  /** The host signed in, the server answering the members list, the parent and the created follow-up. */
  function theServer(holder: string) {
    const session = useSession()
    session.me = { userId: 'u-host', email: 'host@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_01', name: 'Lab', kind: 'team', role: 'owner' }]
    vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
      const path = `${url.pathname}${url.search}`
      if (url.pathname.startsWith('/ad/v1/w/team_01/members'))
        return Promise.resolve(
          ok({
            members: [
              { user_id: 'u-host', email: 'host@example.test', status: 'active', role: 'owner', added_at: '' },
              { user_id: holder, email: 'lin.chen@example.test', status: 'active', role: 'member', added_at: '' },
            ],
            next_cursor: null,
          }),
        )
      if (url.pathname === `/ad/v1/w/team_01/debates/${PARENT}`) return Promise.resolve(ok(parent(holder)))
      // As the service does: a new human seat is held by whoever creates the debate.
      const child = { ...parent('u-host'), id: 'child-1', status: 'draft', from_debate_id: PARENT }
      if (url.pathname === '/ad/v1/w/team_01/debates/child-1') return Promise.resolve(ok(child))
      if (url.pathname === '/ad/v1/w/team_01/debates' && init?.method === 'POST')
        return Promise.resolve(ok(child, 201))
      return Promise.reject(new Error(`unexpected fetch ${path}`))
    })
  }

  it('are the starter\'s from the first step, never the parent\'s holder, and the banner says so', async () => {
    const check = failOnVueWarn()
    theServer('u-guest') // in the parent, another member holds the human seat
    const draft = useDraft()
    await draft.beginFromParent('team_01', PARENT, [])
    await flushPromises()
    const held = Object.fromEntries(draft.seats.filter((seat) => seat.kind === 'human').map((seat) => [seat.name, draft.nameOf(seat.holder)]))
    expect(held, 'the roster would show the parent\'s holder').toEqual({ Omar: 'host' })

    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/w/:ws/debates/new', component: Setup },
        { path: '/w/:ws/debates/:id/setup/:step(topic|roster|protocol|review)', component: Setup },
        { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
      ],
    })
    await router.push(`/w/team_01/debates/new?from=${PARENT}`)
    await router.isReady()
    const app = mount({ template: '<RouterView />' }, { attachTo: document.body, global: { plugins: [i18n, router] } })
    await flushPromises()
    const banner = app.get('[data-testid="followup-banner"]').text()
    expect(banner).toContain('Human seats are yours unless you change who takes them.')
    expect(banner).not.toContain('copied from the parent debate and can be edited. When') // the old sentence, which said nothing of the seats' holders

    // On to the roster: the step shows the starter under the human seat, by name.
    await app.get('button.btn-primary').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/w/team_01/debates/child-1/setup/roster')
    const row = app.findAll('li.row').find((found) => found.text().includes('Omar'))
    expect(row?.text()).toContain('host')
    expect(row?.text()).not.toContain('lin.chen')
    check()
    app.unmount()
  })
})
