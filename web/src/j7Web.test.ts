// Row J.7 tests: F59 invites.mine + /workbench#/workspaces landing, F60 WorkbenchLink + CLI hint,
// F61 theme-init.js synchronous dataset.theme before paint, F63 interventions: 'all' default,
// NEW-264 Settings loading skeleton + NEW-260 doctor data on Settings.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { FakeTimersConfig } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import WorkbenchLink from './components/WorkbenchLink.vue'
import { i18n, setLang } from './i18n'
import Settings from './pages/Settings.vue'
import { useDraft } from './pages/setup/draft'
import StepProtocol from './pages/setup/StepProtocol.vue'
import Workspaces from './pages/Workspaces.vue'
import { resetServerClock } from './serverClock'
import { useSession } from './stores/session'
import { ok as serverAnswer } from './testSupport/roomKit'
import { workspacesLanding } from './router'

const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

beforeEach(() => {
  setActivePinia(createPinia())
  setLang('en')
})

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  document.documentElement.className = 'dark'
  delete document.documentElement.dataset.theme
  setLang('en')
  vi.useRealTimers() // a case that held the browser's clock gives it back
  resetServerClock() // a measure of the server's clock that a case's answers made is not the next case's
})

describe('F59 (NEW-249): invites.mine on Workspaces and /workbench#/workspaces landing', () => {
  it('lists pending invites with team name, role, expiry and accepts them cleanly', async () => {
    const workspaces: { workspace_id: string; name: string | null; kind: string; role: string }[] = [
      { workspace_id: 'u-1', name: null, kind: 'personal', role: 'owner' },
    ]
    let pending = [
      {
        invite_id: 'inv-1',
        team_id: 'team_abc',
        team_name: 'Yalotein Lab',
        role: 'member',
        invited_by: 'u-owner',
        expires_at: '2026-12-01T00:00:00Z',
      },
    ]
    const calls: string[] = []
    vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
      const path = `${init?.method ?? 'GET'} ${url.pathname}`
      calls.push(path)
      if (path === 'GET /ad/v1/workspaces') return Promise.resolve(ok({ workspaces }))
      if (path === 'GET /ad/v1/invites') return Promise.resolve(ok({ invites: pending }))
      if (path === 'POST /ad/v1/invites/inv-1/accept') {
        pending = []
        workspaces.push({ workspace_id: 'team_abc', name: 'Yalotein Lab', kind: 'team', role: 'member' })
        return Promise.resolve(ok({ team_id: 'team_abc', status: 'accepted' }))
      }
      return Promise.reject(new Error(`unexpected ${path}`))
    })

    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        {
          path: '/workbench',
          component: { template: '<div />' },
          beforeEnter: workspacesLanding,
        },
        { path: '/w', component: Workspaces },
        { path: '/w/:ws', component: { template: '<div />' } },
      ],
    })
    await router.push('/workbench#/workspaces')
    await router.isReady()
    expect(router.currentRoute.value.path).toBe('/w')

    const page = mount(Workspaces, { global: { plugins: [i18n, router] } })
    await flushPromises()

    const section = page.get('[data-testid="pending-invites"]')
    expect(section.text()).toContain('Yalotein Lab')
    expect(section.text()).toContain('Member')
    expect(section.text()).toContain('2026')

    await page.get('[data-testid="accept-invite-btn"]').trigger('click')
    await flushPromises()

    expect(calls).toContain('POST /ad/v1/invites/inv-1/accept')
    expect(page.find('[data-testid="pending-invites"]').exists()).toBe(false)
    expect(page.text()).toContain('Yalotein Lab')
    page.unmount()
  })
})

describe('F60 (NEW-250): WorkbenchLink uses AD_MEMORY_PUBLIC_URL or shows am CLI hint', () => {
  it('renders Workbench link when memoryPublicUrl is set and falls back to CLI hint when unset', async () => {
    vi.stubGlobal('fetch', (url: URL) => {
      if (url.pathname === '/ad/v1/meta') {
        return Promise.resolve(ok({ service: 'agents-debate', version: '1.0', min_cli: '1.0', memory_public_url: 'https://memory.example.test' }))
      }
      return Promise.reject(new Error(`unexpected ${url.pathname}`))
    })
    const withUrl = mount(WorkbenchLink, {
      props: { hash: '/w/team_1/members', cli: 'am teams members role team_1 <user> owner' },
      global: { plugins: [i18n] },
    })
    await flushPromises()
    const link = withUrl.get('[data-testid="workbench-link"]')
    expect(link.attributes('href')).toBe('https://memory.example.test/workbench#/w/team_1/members')
    expect(link.text()).toContain('Open agents_memory Workbench')
    expect(withUrl.find('[data-testid="workbench-cli-hint"]').exists()).toBe(false)
    withUrl.unmount()

    const withoutUrl = mount(WorkbenchLink, {
      props: { hash: '/keys', cli: 'am keys rotate <key-id>', url: null },
      global: { plugins: [i18n] },
    })
    expect(withoutUrl.find('[data-testid="workbench-link"]').exists()).toBe(false)
    expect(withoutUrl.get('[data-testid="workbench-cli-hint"]').text()).toContain('am keys rotate <key-id>')
    withoutUrl.unmount()
  })
})

describe('F61 (NEW-251): theme-init.js sets dataset.theme synchronously with no inline script', () => {
  const scriptSource = readFileSync(join(__dirname, '../public/theme-init.js'), 'utf8')
  const indexHtml = readFileSync(join(__dirname, '../index.html'), 'utf8')

  function runInit(prefersLight: boolean, stored: string | null) {
    if (stored === null) localStorage.removeItem('ds.theme')
    else localStorage.setItem('ds.theme', stored)
    document.documentElement.className = 'dark'
    delete document.documentElement.dataset.theme
    vi.stubGlobal('matchMedia', () => ({ matches: prefersLight }))
    new Function(scriptSource)()
  }

  it('loads /theme-init.js first in <head> without any inline script', () => {
    const head = indexHtml.match(/<head>([\s\S]*?)<\/head>/i)?.[1] ?? ''
    expect(head.trimStart().startsWith('<script src="/theme-init.js"></script>')).toBe(true)
    const scripts = [...indexHtml.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)]
    expect(scripts.length).toBeGreaterThan(0)
    for (const [, attrs, body] of scripts) {
      expect(body.trim()).toBe('')
      expect(attrs).toContain('src=')
    }
  })

  it('applies stored choice and prefers-color-scheme to dataset.theme and dark class', () => {
    runInit(false, 'light')
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(document.documentElement.classList.contains('dark')).toBe(false)

    runInit(true, 'dark')
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(document.documentElement.classList.contains('dark')).toBe(true)

    runInit(true, null)
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(document.documentElement.classList.contains('dark')).toBe(false)

    runInit(false, null)
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(document.documentElement.classList.contains('dark')).toBe(true)
  })
})

describe('F63 (NEW-243): create flow preselects interventions: all', () => {
  it('defaults draft config.interventions to all and checks the Every member radio in StepProtocol', () => {
    const draft = useDraft()
    draft.begin('team_1', 'Should we ship?', [])
    expect(draft.config.interventions).toBe('all')

    const view = mount(StepProtocol, { global: { plugins: [i18n] } })
    const allRadio = view.get('input[type="radio"][value="all"]').element as HTMLInputElement
    const hostsRadio = view.get('input[type="radio"][value="hosts"]').element as HTMLInputElement
    expect(allRadio.checked).toBe(true)
    expect(hostsRadio.checked).toBe(false)
    view.unmount()
  })
})

describe('NEW-264 & NEW-260: Settings loading skeleton and system.doctor status', () => {
  it('shows Skeleton while workspaces load and then renders live doctor runners, memory and protocol', async () => {
    let resolveWorkspaces!: (r: Response) => void
    vi.stubGlobal('fetch', (url: URL) => {
      const path = url.pathname
      if (path === '/ad/v1/workspaces') {
        return new Promise<Response>((done) => {
          resolveWorkspaces = done
        })
      }
      if (path === '/ad/v1/w/team_1/members') {
        return Promise.resolve(ok({ members: [{ user_id: 'u1', email: 'a@example.test', role: 'owner' }], next_cursor: null }))
      }
      if (path === '/ad/v1/doctor') {
        return Promise.resolve(
          ok({
            ok: true,
            version: '0.9.1',
            user_id: 'u1',
            checks: [
              { name: 'identity', ok: true, cause: null },
              { name: 'database', ok: true, cause: null },
              { name: 'schema', ok: true, cause: null },
              { name: 'rls', ok: true, cause: null },
              { name: 'memory', ok: true, cause: null },
            ],
            runners: {
              online: 2,
              kinds: ['a2a', 'claude_code'],
              last_seen_at: '2026-11-23T00:00:00Z',
              by_kind: {
                claude_code: { kind: 'claude_code', enabled: true, online: 2, last_seen_at: '2026-11-23T00:00:00Z' },
                codex: { kind: 'codex', enabled: false, online: 0, last_seen_at: null },
                a2a: { kind: 'a2a', enabled: true, online: 1, last_seen_at: '2026-11-23T00:00:00Z' },
              },
            },
            memory: { ok: true, cause: null, contract_tools: 7, handshake_ok: true, public_url: 'https://mem.example' },
            remote_protocol: {
              protocol: 'a2a/1.0 HTTP+JSON',
              version: '1.0',
              binding: 'HTTP+JSON',
              egress_guard: true,
              allow_loopback: false,
              credential_sealing_configured: true,
              runners_online: 1,
            },
            bridges: { channels: ['feishu'], mode: 'api_client' },
          }),
        )
      }
      return Promise.reject(new Error(`unexpected ${path}`))
    })

    const session = useSession()
    session.me = { userId: 'u1', email: 'a@example.test', authMethod: 'session', keyKind: null }

    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/w/:ws/settings', component: Settings },
        { path: '/account/settings', component: Settings },
        { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
      ],
    })
    await router.push('/w/team_1/settings')
    await router.isReady()

    const page = mount(Settings, { global: { plugins: [i18n, router] } })
    await flushPromises()
    // Before workspaces resolve, Settings MUST render the Skeleton loading state (NEW-264), never an empty body.
    expect(page.find('[data-testid="settings-loading"]').exists()).toBe(true)

    resolveWorkspaces(ok({ workspaces: [{ workspace_id: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }] }))
    await flushPromises()

    expect(page.find('[data-testid="settings-loading"]').exists()).toBe(false)
    expect(page.get('[data-testid="doctor-runners"]').text()).toContain('Runners online: 2 (Remote agent, Claude Code CLI)')
    expect(page.get('[data-testid="doctor-memory"]').text()).toContain('7 contract tools verified')
    expect(page.get('[data-testid="doctor-remote-protocol"]').text()).toContain('a2a/1.0 HTTP+JSON')
    expect(page.get('[data-testid="workbench-link"]').attributes('href')).toBe('https://mem.example/workbench#/w/team_1/members')
    page.unmount()
  })
})

describe("I-095 (NEW-714): a relative time outside the room reads the server's clock", () => {
  const NOW = Date.parse('2026-11-23T08:03:00Z') // the browser's clock
  const AHEAD = 90_000 // how far every answer's `Date` header says the server's clock stands ahead of it
  /** `system.doctor` with two runners whose last poll is `lastSeenAt`, or with none online and no last poll. */
  const doctor = (lastSeenAt: string | null) => ({
    ok: true,
    version: '0.9.1',
    user_id: 'u1',
    checks: [],
    runners:
      lastSeenAt === null
        ? { online: 0, kinds: [], last_seen_at: null, by_kind: {} }
        : { online: 2, kinds: ['claude_code'], last_seen_at: lastSeenAt, by_kind: { claude_code: { kind: 'claude_code', enabled: true, online: 2, last_seen_at: lastSeenAt } } },
    memory: { ok: true, cause: null, contract_tools: 7, handshake_ok: true, public_url: null },
    bridges: { channels: ['feishu'], mode: 'api_client' },
  })
  /** A workspace's Settings on a server whose clock stands `AHEAD` ahead of the browser's, its doctor read.
   * `toFake` says which of the browser's timers a case holds. */
  const opened = async (lastSeenAt: string | null, toFake: FakeTimersConfig['toFake'] = ['Date']) => {
    vi.useFakeTimers({ toFake })
    vi.setSystemTime(NOW)
    vi.stubGlobal('fetch', (url: URL) => {
      const path = url.pathname
      if (path === '/ad/v1/workspaces') return Promise.resolve(serverAnswer({ workspaces: [{ workspace_id: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }] }, 200, AHEAD))
      if (path === '/ad/v1/w/team_1/members') return Promise.resolve(serverAnswer({ members: [], next_cursor: null }, 200, AHEAD))
      if (path === '/ad/v1/doctor') return Promise.resolve(serverAnswer(doctor(lastSeenAt), 200, AHEAD))
      return Promise.reject(new Error(`unexpected ${path}`))
    })
    useSession().me = { userId: 'u1', email: 'a@example.test', authMethod: 'session', keyKind: null }
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/w/:ws/settings', component: Settings },
        { path: '/account/settings', component: Settings },
        { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
      ],
    })
    await router.push('/w/team_1/settings')
    const page = mount(Settings, { global: { plugins: [i18n, router] } })
    await flushPromises()
    return page
  }

  it("dates the runners' last seen on the server's clock, with the browser's standing 90 seconds behind", async () => {
    // The runners last polled at 08:04:10 by the server's clock, which stands on 08:04:30: twenty
    // seconds ago. The browser's own stands on 08:03:00, where that moment is a minute ahead still.
    const page = await opened('2026-11-23T08:04:10Z')
    expect(page.get('[data-testid="doctor-runners"]').text()).toContain('Seen 20 seconds ago')
    page.unmount()
  })

  it('draws no last-seen time for a server that sends none, on a skewed clock as on a right one', async () => {
    const page = await opened(null)
    const runners = page.get('[data-testid="doctor-runners"]')
    expect(runners.text()).toContain('No runners online')
    expect(runners.text()).not.toContain('Seen')
    expect(runners.find('time').exists()).toBe(false)
    page.unmount()
  })

  it("draws the runners' last seen again as the clock turns, and stops its clock when the page goes (I-101)", async () => {
    // The browser's monotonic clock is held too: the page's clock is carried on it between two
    // answers (`serverClock.ts`), so time passing must move both clocks, as a step of the browser's
    // own alone is what moves nothing (WS-2).
    const page = await opened('2026-11-23T08:04:10Z', ['Date', 'setInterval', 'clearInterval', 'performance'])
    const seen = () => page.get('[data-testid="doctor-runners"] time').text()
    expect(seen()).toBe('Seen 20 seconds ago')
    /** `ms` of time passes: on the browser's clock and on its monotonic one, the page's turning with them. */
    const turned = async (ms: number) => {
      await vi.advanceTimersByTimeAsync(ms)
    }
    await turned(50_000) // a minute and ten seconds after the last poll, by the server's clock
    expect(seen()).toBe('Seen 1 minute ago')
    await turned(60_000) // two minutes and ten
    expect(seen()).toBe('Seen 2 minutes ago')
    page.unmount()
    expect(vi.getTimerCount()).toBe(0) // the page's clock is cleared with it
  })
})
