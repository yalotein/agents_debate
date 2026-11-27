// Wave K, the join row's small deferred gaps (I-051, I-058, I-056) and the accept-card dialog of
// the agents row (I-041): pages jsdom can drive. The live Check of the same screens on real
// services is tests/web/test_gap_pages_live.py.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import AccountMenu from './components/AccountMenu.vue'
import { i18n, setLang } from './i18n'
import type { Seat } from './api/debates'
import AgentPage from './pages/agents/Agent.vue'
import { useDraft } from './pages/setup/draft'
import { problems, reservedName, type Defaults } from './pages/setup/plan'
import Setup from './pages/setup/Setup.vue'
import StepRoster from './pages/setup/StepRoster.vue'
import { useSession } from './stores/session'
import { MEMBERS, api, doctorWire, membersWire, signedIn } from './testSupport/feishuKit'
import { failOnVueWarn } from './testSupport/vueWarn'

const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

/** The catalogue's default names, as the setup page hands them to the store. */
const NAMES: Defaults = { seats: [], debater: (letter) => `Agent ${letter}`, judge: 'Judge' }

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
    // Below 768px each seat line has its row to itself and the two buttons sit under it (K:WEB-3):
    // beside two buttons named after the seat the line was squeezed into some 45px and the name
    // broke in the middle of the word. (A real browser lays it out; here are the classes.)
    const line = roster.get('li.row .seat')
    expect(line.classes()).toEqual(expect.arrayContaining(['w-full', 'md:w-auto', 'md:min-w-0', 'md:flex-1']))
    expect(line.element.parentElement!.lastElementChild!.className).toContain('w-full')
    expect(line.element.parentElement!.lastElementChild!.className).toMatch(/\bw-full\b.*\bjustify-end\b.*\bmd:w-auto\b/)

    const button = roster.findAll('button').find((found) => found.text() === 'Remote agent')
    expect(button, 'the roster has no button for a remote agent').toBeTruthy()
    await button!.trigger('click')
    await flushPromises()
    const dialog = bodyDialog()
    expect(dialog.querySelector('h2')?.textContent?.trim()).toBe('Remote agent seat')
    expect(dialog.textContent).not.toContain('Who takes this seat') // never a human holder
    const options = [...dialog.querySelectorAll('option')].map((option) => option.textContent?.trim())
    // The endpoint agent, not the connected one, with its state in the catalogue's word (K:WEB-6).
    expect(options).toEqual(['Choose an agent', 'RemoteOne (Not verified)'])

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

  /** The host signed in, the server answering the members list, the parent (with ``seats``) and
   * the follow-up's create, refused as the service refuses it. Returns what each create sent. */
  function theServer(holder: string, seats: Record<string, unknown>[] = parent(holder).seats) {
    const created: Record<string, unknown>[] = []
    // The follow-up as the service stores what was sent: a new human seat is held by whoever
    // creates the debate.
    let child: Record<string, unknown> = {}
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
      if (url.pathname === `/ad/v1/w/team_01/debates/${PARENT}`) return Promise.resolve(ok({ ...parent(holder), seats }))
      if (url.pathname === '/ad/v1/w/team_01/debates/child-1') return Promise.resolve(ok(child))
      if (url.pathname === '/ad/v1/w/team_01/debates' && init?.method === 'POST') {
        const body = JSON.parse(String(init.body))
        created.push(body)
        // As the service does: a seat named as the engine names its own lines, a Codex seat, and
        // a connected or a2a seat that names no agent, are refused before anything is written.
        type Sent = { name: string; kind: string; stance: Seat['stance']; role: string; model: string | null; agent: string | null }
        const taken = body.seats.find((s: Sent) => reservedName(s.name, s.stance))
        if (taken)
          return Promise.resolve(
            ok({ error: { code: 'VALIDATION_ERROR', message: 'Some input is invalid.', message_zh: '部分输入无效。', request_id: 'req_1', details: { fields: [{ field: `seats.${body.seats.indexOf(taken)}.name`, reason: 'reserved' }] } } }, 400),
          )
        if (body.seats.some((s: Sent) => s.kind === 'codex'))
          return Promise.resolve(
            ok({ error: { code: 'NO_RUNNER_FOR_KIND', message: 'No runner offers this kind.', message_zh: '没有运行器提供这种席位。', request_id: 'req_1', details: { kind: 'codex' } } }, 503),
          )
        const nameless = body.seats.find((s: Sent) => (s.kind === 'connected' || s.kind === 'a2a') && !s.agent)
        if (nameless)
          return Promise.resolve(
            ok({ error: { code: 'VALIDATION_ERROR', message: 'Some input is invalid.', message_zh: '部分输入无效。', request_id: 'req_1', details: { fields: [{ field: `seats.${body.seats.indexOf(nameless)}.agent`, reason: 'invalid' }] } } }, 400),
          )
        child = {
          ...parent('u-host'), id: 'child-1', status: 'draft', from_debate_id: PARENT,
          seats: body.seats.map((s: Sent, position: number) => ({
            id: `c-${position}`, position, status: 'active', name: s.name, stance: s.stance, kind: s.kind,
            role: s.role, model: s.model, user_id: s.kind === 'human' ? 'u-host' : undefined,
          })),
        }
        return Promise.resolve(ok(child, 201))
      }
      return Promise.reject(new Error(`unexpected fetch ${path}`))
    })
    return created
  }

  it('are the starter\'s from the first step, never the parent\'s holder, and the banner says so', async () => {
    const check = failOnVueWarn()
    theServer('u-guest') // in the parent, another member holds the human seat
    const draft = useDraft()
    await draft.beginFromParent('team_01', PARENT, NAMES)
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

  it('put right, before the first create, the seats the service now refuses (ADWEB-20)', async () => {
    const check = failOnVueWarn()
    // A parent made before the refusals: a human seat named Human, and a Codex seat on a Codex
    // model. As the seats were copied, Next was refused before any draft existed, and the roster
    // step that would show the reason stayed disabled.
    const created = theServer('u-guest', [
      { id: 's-a', position: 0, status: 'active', name: 'Human', stance: 'support', kind: 'human', role: '', user_id: 'u-guest' },
      { id: 's-b', position: 1, status: 'active', name: 'Agent A', stance: 'oppose', kind: 'claude_code', role: '', model: 'opus' },
      { id: 's-c', position: 2, status: 'active', name: 'Ada', stance: 'neutral', kind: 'codex', role: '', model: 'gpt-5' },
    ])
    const draft = useDraft()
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
    expect(draft.seats.map((seat) => [seat.name, seat.kind, seat.model])).toEqual([
      ['Agent A 2', 'human', null], // its letter's default name, taken by the next seat already
      ['Agent A', 'claude_code', 'opus'],
      ['Ada', 'claude_code', null], // a Codex seat: Claude Code now, on the CLI's default model
    ])
    expect(problems(draft.seats, draft.topic).errors).toEqual([])

    await app.get('button.btn-primary').trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.path).toBe('/w/team_01/debates/child-1/setup/roster') // past the topic step
    expect(created).toHaveLength(1)
    expect(created[0].seats).toEqual([
      { name: 'Agent A 2', stance: 'support', kind: 'human', role: '', model: null, agent: null },
      { name: 'Agent A', stance: 'oppose', kind: 'claude_code', role: '', model: 'opus', agent: null },
      { name: 'Ada', stance: 'neutral', kind: 'claude_code', role: '', model: null, agent: null },
    ])
    expect(app.findAll('li.row').find((found) => found.text().includes('Agent A 2'))).toBeDefined() // shown there, to rename
    check()
    app.unmount()
  })

  it('puts right, before the first create, a connected seat whose agent is gone (ADWEB-30)', async () => {
    const check = failOnVueWarn()
    // The parent ended and its agents were removed afterwards: it answers its connected and a2a
    // seats with no agent. As the seats were copied, the first create was refused (such a seat
    // names its agent) and the roster step that would show the seat stayed shut.
    const created = theServer('u-guest', [
      { id: 's-a', position: 0, status: 'active', name: 'Lin', stance: 'support', kind: 'claude_code', role: '', model: null },
      { id: 's-b', position: 1, status: 'active', name: 'Ben', stance: 'oppose', kind: 'connected', role: '', agent: null },
      { id: 's-c', position: 2, status: 'active', name: 'Cy', stance: 'neutral', kind: 'a2a', role: '', agent: null },
    ])
    const draft = useDraft()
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
    expect(draft.seats.map((seat) => [seat.name, seat.kind, seat.model, seat.agent])).toEqual([
      ['Lin', 'claude_code', null, null],
      ['Ben', 'claude_code', null, null], // Claude Code now: the roster shows it, to point at an agent again
      ['Cy', 'claude_code', null, null],
    ])
    expect(problems(draft.seats, draft.topic).errors).toEqual([])

    await app.get('button.btn-primary').trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.path).toBe('/w/team_01/debates/child-1/setup/roster') // past the topic step
    expect(created).toHaveLength(1)
    expect((created[0].seats as { kind: string; agent: string | null }[]).map((s) => [s.kind, s.agent])).toEqual([
      ['claude_code', null], ['claude_code', null], ['claude_code', null],
    ])
    expect(app.findAll('li.row').find((found) => found.text().includes('Ben'))).toBeDefined()
    check()
    app.unmount()
  })
})

describe("the agent page's accept-card dialog (I-041)", () => {
  const PINNED = {
    name: 'RemoteOne', description: 'Argues one side.', url: 'https://remote.example',
    skills: [{ id: 'debate', name: 'debate', description: 'Argues one side' }], capabilities: [],
  }
  /** The refusal of a check that found `served` where `PINNED` was pinned. */
  const changed = (served: object, differs: string[]) =>
    ok({ error: { code: 'AGENT_NOT_VERIFIED', message: 'Card changed.', details: { reason: 'card_changed', pinned: PINNED, changed: served, differs } } }, 409)
  const failed = (code: string, message: string, status: number) =>
    ok({ error: { code, message, details: { reason: 'refused' } } }, status)

  /** The host on the page of an endpoint agent; each check is answered by `answer`, and a
   * refusal marks the agent card-changed as the service does. */
  async function onTheAgentPage(answer: (body: Record<string, unknown>) => Response, role: 'owner' | 'member' = 'owner') {
    const session = useSession()
    session.me = { userId: 'u-host', email: 'host@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_01', name: 'Lab', kind: 'team', role }]
    let agent = {
      id: 'a1', name: 'RemoteOne', kind: 'a2a', owner_user_id: 'u-owner', status: 'healthy',
      last_seen_at: null, created_at: '2026-11-22T10:00:00Z', last_error_code: null as string | null,
      card_url: 'https://remote.example/.well-known/agent-card.json', interface_url: PINNED.url,
      card_sha256: 'b'.repeat(64),
    }
    const checks: Record<string, unknown>[] = []
    vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
      const path = `${init?.method ?? 'GET'} ${url.pathname}`
      if (path === 'GET /ad/v1/w/team_01/members') return Promise.resolve(ok({ members: [], next_cursor: null }))
      if (path === 'GET /ad/v1/w/team_01/agents/a1') return Promise.resolve(ok(agent))
      if (path === 'POST /ad/v1/w/team_01/agents/a1/check') {
        const body = JSON.parse(String(init?.body ?? '{}'))
        checks.push(body)
        const reply = answer(body)
        if (reply.status === 409) agent = { ...agent, status: 'unverified', last_error_code: 'AGENT_NOT_VERIFIED' }
        return Promise.resolve(reply)
      }
      return Promise.reject(new Error(`unexpected fetch ${path}`))
    })
    const router = createRouter({ history: createMemoryHistory(), routes: [
      { path: '/w/:ws/agents/:agentId', component: AgentPage },
      { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
    ] })
    await router.push('/w/team_01/agents/a1')
    await router.isReady()
    const page = mount(AgentPage, { attachTo: document.body, global: { plugins: [i18n, router] } })
    await flushPromises()
    return { page, checks }
  }

  const inDialog = (testId: string) => document.body.querySelector(`[data-testid="${testId}"]`)?.textContent?.trim()
  const differing = () => [...document.body.querySelectorAll('tr[data-differs="true"]')].map((row) => row.getAttribute('data-testid'))
  const press = (label: string) =>
    ([...document.body.querySelectorAll('[role="dialog"] button')].find((b) => b.textContent?.trim() === label) as HTMLButtonElement).click()
  const check = async (page: Awaited<ReturnType<typeof onTheAgentPage>>['page']) => {
    await page.get('[data-testid="check-agent-btn"]').trigger('click')
    await flushPromises()
    await page.get('[data-testid="accept-card-btn"]').trigger('click')
    await flushPromises()
  }

  it('lists the cards as they are when the owner clicks, never those of an older check, and accepts nothing by itself', async () => {
    let served: object = { ...PINNED, description: 'A first change.' }
    let differs = ['description']
    const { page, checks } = await onTheAgentPage(() => changed(served, differs))
    await page.get('[data-testid="check-agent-btn"]').trigger('click')
    await flushPromises()
    served = { ...PINNED, description: 'A second change.', url: 'https://remote.example/v2' } // again
    differs = ['description', 'url']
    await page.get('[data-testid="accept-card-btn"]').trigger('click') // one more check, never an accept
    await flushPromises()
    expect(checks).toEqual([{}, {}])
    expect([inDialog('card-pinned-description'), inDialog('card-changed-description'), inDialog('card-changed-url')]).toEqual([
      'Argues one side.', 'A second change.', 'https://remote.example/v2',
    ])
    expect(differing()).toEqual(['card-row-description', 'card-row-url'])
    const box = document.body.querySelector('[data-testid="card-change"]')  // what scrolls is focusable
    expect([box?.getAttribute('tabindex'), box?.getAttribute('role'), box?.getAttribute('aria-label')]).toEqual([
      '0', 'region', 'The pinned card and the changed card, field by field',
    ])
    page.unmount()
  })

  it('says so when the card changed outside the five fields it lists', async () => {
    const { page } = await onTheAgentPage(() => changed(PINNED, []))
    await check(page)
    expect(differing()).toEqual([])
    expect(inDialog('card-differs-none')).toBe('None of these fields differ. Another part of the card changed, which this list does not show.')
    page.unmount()
  })

  it('keeps a refused confirm in the dialog with its reason, and the page keeps that reason after Cancel', async () => {
    const { page, checks } = await onTheAgentPage((body) =>
      body.accept_card ? failed('AGENT_UNREACHABLE', 'The agent could not be reached.', 502) : changed({ ...PINNED, description: 'Another agent now.' }, ['description']))
    await check(page)
    press('Accept changed card')
    await flushPromises()
    expect(checks).toEqual([{}, {}, { accept_card: true }])
    expect(document.body.querySelector('[role="dialog"] .error-block')?.textContent).toContain('The agent could not be reached.')
    press('Cancel')
    await flushPromises()
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
    expect(page.get('.error-block').text()).toContain('The agent could not be reached.')
    expect(page.find('[data-testid="card-changed-warning"]').exists()).toBe(false)
    expect(checks).toHaveLength(3) // Cancel sent nothing
    page.unmount()
  })

  it('shows a check that failed another way as that failure, not as the warning the agent was marked with', async () => {
    let made = 0
    const { page } = await onTheAgentPage(() => (++made === 1 ? changed({ ...PINNED, description: 'x' }, ['description']) : failed('AGENT_UNREACHABLE', 'The agent could not be reached.', 502)))
    await page.get('[data-testid="check-agent-btn"]').trigger('click')
    await flushPromises()
    expect(page.find('[data-testid="card-changed-warning"]').exists()).toBe(true)
    await page.get('[data-testid="check-agent-btn"]').trigger('click')
    await flushPromises()
    expect(page.find('[data-testid="card-changed-warning"]').exists()).toBe(false)
    expect(page.find('[data-testid="accept-card-btn"]').exists()).toBe(false)
    expect(page.get('.error-block').text()).toContain('The agent could not be reached.')
    page.unmount()
  })

  it('gives a member no way to accept: the warning says an owner must', async () => {
    const { page, checks } = await onTheAgentPage(() => changed({ ...PINNED, description: 'x' }, ['description']), 'member')
    await page.get('[data-testid="check-agent-btn"]').trigger('click')
    await flushPromises()
    expect(page.get('[data-testid="card-changed-warning"]').text()).toContain('Only a workspace owner can accept a changed Agent Card.')
    expect(page.find('[data-testid="accept-card-btn"]').exists()).toBe(false)
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
    expect(checks).toEqual([{}])
    page.unmount()
  })
})
