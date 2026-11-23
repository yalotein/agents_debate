// Row J.9 tests: the Integrations page for the Feishu bridge (design 33 section 7.15, NEW-282). Not set up
// is NOT READY and neutral, never an error; READY when a sender is bound, whatever a server says about the
// bridge's settings, which the debate server never holds (design 50 section 3.3); an owner against a member
// (the bindings and the drawer are an owner's, and a member's badge claims no readiness); a failed status
// read; bind and unbind with their errors shown where they happened; the route, the workspace-settings link
// and the account-menu link.
import { existsSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import type { Role } from './api/identity'
import AccountMenu from './components/AccountMenu.vue'
import { i18n, setLang } from './i18n'
import Feishu from './pages/integrations/Feishu.vue'
import { GUIDE } from './pages/integrations/feishu'
import Settings from './pages/Settings.vue'
import { router as appRouter } from './router'
import { useSession } from './stores/session'
import { toasts } from './toast'
import { failOnVueWarn } from './testSupport/vueWarn'

const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
const refused = (status: number, code: string, message: string, details: object = {}) =>
  ok({ error: { code, message, details, request_id: 'req-9' } }, status)

const NAMES = ['FEISHU_APP_ID', 'FEISHU_APP_SECRET', 'FEISHU_VERIFICATION_TOKEN', 'FEISHU_ENCRYPT_KEY', 'FEISHU_GROUP_CHAT_ID']
const BINDINGS = 'GET /ad/v1/w/team_1/bridges/feishu/bindings'
const MEMBERS = 'GET /ad/v1/w/team_1/members'

/** `set`: what a server that still reported the bridge's settings said of them; this one reports none. */
const doctorWire = (set?: string[]) => ({
  ok: true,
  version: '0.9.1',
  user_id: 'u-owner',
  checks: [{ name: 'identity', ok: true, cause: null }],
  runners: { online: 0, kinds: [], last_seen_at: null, by_kind: {} },
  memory: { ok: true, cause: null, contract_tools: 7, handshake_ok: true, public_url: null },
  remote_protocol: {
    protocol: 'a2a/1.0 HTTP+JSON',
    version: '1.0',
    binding: 'HTTP+JSON',
    egress_guard: true,
    allow_loopback: false,
    credential_sealing_configured: false,
    runners_online: 0,
  },
  bridges: {
    channels: ['feishu'],
    mode: 'api_client',
    ...(set ? { settings: NAMES.map((name) => ({ name, set: set.includes(name) })) } : {}),
  },
})
const bindingWire = (over: object = {}) => ({
  channel: 'feishu',
  external_id: 'ou_ann',
  user_id: 'u-owner',
  bridge_user_id: 'u-bot',
  display_name: 'Ann',
  created_by: 'u-owner',
  created_at: '2026-11-23T09:00:00Z',
  ...over,
})
const membersWire = {
  members: [
    { user_id: 'u-owner', email: 'owner@example.test', status: 'active', role: 'owner', added_at: '2026-11-01T00:00:00Z' },
    { user_id: 'u-bot', email: 'bot@example.test', status: 'active', role: 'member', added_at: '2026-11-01T00:00:00Z' },
  ],
  next_cursor: null,
}

/** The server, by `METHOD path` (a key that ends in `/` takes every path under it); one not listed fails. */
function api(answers: Record<string, (init: RequestInit | undefined, url: URL) => Response>) {
  const calls: string[] = []
  vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
    const path = `${init?.method ?? 'GET'} ${url.pathname}`
    calls.push(path)
    const answer = answers[path] ?? answers[Object.keys(answers).filter((key) => key.endsWith('/') && path.startsWith(key)).sort().at(-1) ?? '']
    return answer
      ? Promise.resolve()
          .then(() => answer(init, url))
          .catch(() => Promise.reject(new TypeError('Failed to fetch')))
      : Promise.reject(new Error(`unexpected ${path}`))
  })
  return calls
}

const dialog = () => document.body.querySelector('[role="dialog"]') as HTMLElement
const retry = (page: { findAll: (selector: string) => { text: () => string; trigger: (event: string) => Promise<void> }[] }) => {
  const button = page.findAll('[role="alert"] button').find((item) => item.text() === 'Retry')
  expect(button, 'the error block offers Retry').toBeDefined()
  return button!.trigger('click')
}
const button = (root: HTMLElement, text: string) =>
  [...root.querySelectorAll('button')].find((b) => b.textContent?.includes(text)) as HTMLButtonElement

async function signedIn(role: Role) {
  const session = useSession()
  session.me = { userId: role === 'owner' ? 'u-owner' : 'u-member', email: `${role}@example.test`, authMethod: 'session', keyKind: null }
  session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role }]
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/w/:ws/integrations/feishu', component: Feishu },
      { path: '/w/:ws/settings', component: Settings },
      { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
    ],
  })
  await router.push('/w/team_1/integrations/feishu')
  await router.isReady()
  return router
}

const mountPage = (router: Awaited<ReturnType<typeof signedIn>>) =>
  mount(Feishu, { attachTo: document.body, global: { plugins: [i18n, router] } })

beforeEach(() => {
  setActivePinia(createPinia())
  setLang('en')
})

afterEach(() => {
  vi.unstubAllGlobals()
  toasts.value = []
  setLang('en')
  document.body.innerHTML = ''
})

describe('the Feishu page: not set up, ready, and the owner-only drawer', () => {
  it('shows an integration that is not set up as NOT READY in a neutral badge, unticked checks and the steps expanded', async () => {
    const warned = failOnVueWarn()
    api({
      'GET /ad/v1/doctor': () => ok(doctorWire()),
      [BINDINGS]: () => ok({ items: [] }),
      [MEMBERS]: () => ok(membersWire),
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()

    const badge = page.get('[data-testid="feishu-badge"]')
    expect(badge.text()).toBe('Not ready')
    expect(badge.attributes('data-state')).toBe('not-ready')
    expect(badge.classes()).toContain('text-secondary') // neutral outlined: no success, no error
    for (const id of ['client', 'chat', 'token']) {
      expect(page.find(`[data-testid="feishu-check-${id}"]`).exists(), id).toBe(false) // never judged from a server that holds no setting
    }
    expect(page.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('missing')
    expect(page.get('[data-testid="feishu-check-senders"]').text()).toContain('No sender is bound')
    expect(page.get('[data-testid="feishu-scope"]').text()).toContain('The debate server holds none of the Feishu settings')
    // It is not an error: no error colour or word anywhere on the page.
    expect(page.html()).not.toMatch(/text-error|badge-link-bad|badge-warn/)
    expect(page.text()).not.toContain('Error')
    // Nothing configured: the steps are expanded, and the empty state names no sender.
    expect(page.findAll('[data-testid="feishu-step-text"]')).toHaveLength(7)
    expect(page.get('[data-testid="feishu-bindings-none"]').text()).toBe('No sender is bound yet.')
    expect(page.get('[data-testid="feishu-guide-link"]').attributes('href')).toBe('/docs/usage/feishu-bridge.md')
    warned()
    page.unmount()
  })

  it('names each server variable and what it is for, and no value, in the owners-only drawer', async () => {
    const warned = failOnVueWarn()
    api({
      'GET /ad/v1/doctor': () => ok(doctorWire()),
      [BINDINGS]: () => ok({ items: [] }),
      [MEMBERS]: () => ok(membersWire),
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()
    expect(dialog()).toBeNull()
    await page.get('[data-testid="feishu-variables-btn"]').trigger('click')
    await flushPromises()

    const names = [...dialog().querySelectorAll('[data-testid="feishu-variables"] dt')].map((dt) => dt.textContent)
    expect(names).toEqual([...NAMES, 'FEISHU_API_BASE'])
    expect(dialog().textContent).toContain('Values are never displayed')
    expect(dialog().textContent).toContain('The app\'s App Secret (a secret)')
    expect(dialog().textContent).toContain('Nothing on this page edits a secret')
    dialog().querySelector('[data-testid="feishu-variables-close"]')?.dispatchEvent(new Event('click'))
    await flushPromises()
    expect(dialog()).toBeNull()
    warned()
    page.unmount()
  })

  it('shows READY when a sender is bound, whatever a server says of settings it never holds, with the steps open', async () => {
    const warned = failOnVueWarn()
    const calls = api({
      // An older API started as documented, with no FEISHU setting in its environment, while the bridge runs
      // with them elsewhere: that is the deployment the page must call ready.
      'GET /ad/v1/doctor': () => ok(doctorWire([])),
      [BINDINGS]: () => ok({ items: [bindingWire()] }),
      [MEMBERS]: () => ok(membersWire),
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()

    expect(page.get('[data-testid="feishu-badge"]').text()).toBe('Ready')
    expect(page.get('[data-testid="feishu-badge"]').attributes('data-state')).toBe('ready')
    expect(page.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('set')
    expect(page.get('[data-testid="feishu-binding-ou_ann"]').text()).toContain('Ann')
    expect(page.get('[data-testid="feishu-binding-ou_ann"]').text()).toContain('ou_ann')
    expect(page.findAll('[data-testid="feishu-step-text"]')).toHaveLength(7) // what is configured is not this page's to know
    await page.get('[data-testid="feishu-steps-toggle"]').trigger('click')
    expect(page.find('[data-testid="feishu-step-text"]').exists()).toBe(false)
    expect(page.get('[data-testid="feishu-steps-toggle"]').attributes('aria-expanded')).toBe('false')
    // Nothing but the bindings was read: no setting, never a value.
    expect(calls.filter((path) => path.includes('bridges'))).toEqual([BINDINGS])
    expect(page.text()).toContain('Checked')
    warned()
    page.unmount()
  })

  it('reads in Chinese with the same states', async () => {
    setLang('zh')
    api({
      'GET /ad/v1/doctor': () => ok(doctorWire()),
      [BINDINGS]: () => ok({ items: [] }),
      [MEMBERS]: () => ok(membersWire),
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()
    expect(page.get('h1').text()).toBe('集成：飞书')
    expect(page.get('[data-testid="feishu-badge"]').text()).toBe('未就绪')
    expect(page.get('[data-testid="feishu-check-senders"]').text()).toContain('尚未绑定发送者')
    expect(page.get('[data-testid="feishu-bind-btn"]').text()).toContain('绑定发送者')
    page.unmount()
  })
})

describe('the Feishu page: owner against member, and a failed status read', () => {
  it('gives an owner the drawer and the bindings, and a member a badge that claims no readiness', async () => {
    const warned = failOnVueWarn()
    const calls = api({
      'GET /ad/v1/doctor': () => ok(doctorWire(NAMES)), // all "set" as an older server says: nothing a member can read
      [BINDINGS]: () => ok({ items: [bindingWire()] }),
      [MEMBERS]: () => ok(membersWire),
    })
    const member = mountPage(await signedIn('member'))
    await flushPromises()
    expect(calls).not.toContain(BINDINGS) // the list is an owner's: never asked for
    expect(member.find('[data-testid="feishu-variables-btn"]').exists()).toBe(false)
    expect(member.find('[data-testid="feishu-bind-btn"]').exists()).toBe(false)
    expect(member.find('[data-testid="feishu-bindings"]').exists()).toBe(false)
    expect(member.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('owners')
    expect(member.get('[data-testid="feishu-owners-only"]').text()).toBe('Only workspace owners can see and change the sender bindings.')
    const badge = member.get('[data-testid="feishu-badge"]')
    expect(badge.text()).toBe('Only owners can check') // neither READY nor NOT READY: nothing was checked
    expect(badge.attributes('data-state')).toBe('owners')
    expect(badge.classes()).toContain('text-secondary')
    member.unmount()
    document.body.innerHTML = ''

    calls.length = 0
    const owner = mountPage(await signedIn('owner'))
    await flushPromises()
    expect(calls).toContain(BINDINGS)
    expect(owner.get('[data-testid="feishu-variables-btn"]').text()).toBe('Show the server variables')
    expect(owner.get('[data-testid="feishu-bind-btn"]').text()).toContain('Bind a sender')
    expect(owner.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('set')
    expect(owner.find('[data-testid="feishu-owners-only"]').exists()).toBe(false)
    warned()
    owner.unmount()
  })

  it('shows the standard error when the status cannot be read, keeps the guide, and recovers on Retry', async () => {
    const warned = failOnVueWarn()
    let down = true
    let offline = false
    api({
      'GET /ad/v1/doctor': () => {
        if (offline) throw new TypeError('Failed to fetch')
        return down ? refused(500, 'INTERNAL_ERROR', 'The status could not be read.') : ok(doctorWire())
      },
      [BINDINGS]: () => ok({ items: [bindingWire()] }),
      [MEMBERS]: () => ok(membersWire),
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()
    expect(page.get('[role="alert"]').text()).toMatch(/^Error/) // the standard block: the word and the message
    expect(page.get('[role="alert"]').text()).toContain('The status could not be read.')
    expect(page.find('[data-testid="feishu-badge"]').exists()).toBe(false)
    expect(page.find('[data-testid="feishu-checks"]').exists()).toBe(false)
    expect(page.get('[data-testid="feishu-steps"]').text()).toContain('Create the app') // the help needs no server
    expect(page.get('[data-testid="feishu-guide-link"]').text()).toBe('Open the set-up guide')

    offline = true
    await retry(page) // the block's Retry button, not its Copy
    await flushPromises()
    expect(page.get('[role="alert"]').text()).toContain('Offline. Changes are disabled until the connection returns.')

    offline = false
    down = false
    await retry(page)
    await flushPromises()
    expect(page.find('[role="alert"]').exists()).toBe(false)
    expect(page.get('[data-testid="feishu-badge"]').text()).toBe('Ready')

    down = true // a failed re-check keeps the last status, with the time it was read
    await page.get('[data-testid="feishu-check-again"]').trigger('click')
    await flushPromises()
    expect(page.get('[role="alert"]').text()).toContain('The status could not be read.')
    expect(page.get('[data-testid="feishu-badge"]').text()).toBe('Ready')
    expect(page.get('[data-testid="feishu-checked-at"]').text()).toBe('Checked now')
    warned()
    page.unmount()
  })
})

describe('the Feishu page: a bindings read that fails', () => {
  it('withholds the fourth row and READY while an owner\'s bindings are unread, and recovers on Retry', async () => {
    const warned = failOnVueWarn()
    let fail = true
    api({
      'GET /ad/v1/doctor': () => ok(doctorWire()),
      [BINDINGS]: () => (fail ? refused(500, 'INTERNAL_ERROR', 'The bindings could not be read.') : ok({ items: [bindingWire()] })),
      [MEMBERS]: () => ok(membersWire),
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()
    expect(page.get('[data-testid="feishu-badge"]').text()).toBe('Not ready') // still never READY
    expect(page.find('[data-testid="feishu-check-senders"]').exists()).toBe(false) // no sentence about it is true yet
    expect(page.get('[data-testid="feishu-checks"]').text()).toBe('')
    expect(page.get('[role="alert"]').text()).toContain('The bindings could not be read.')
    expect(page.get('[data-testid="feishu-bind-btn"]').text()).toContain('Bind a sender') // binding needs no list

    fail = false
    await retry(page)
    await flushPromises()
    expect(page.find('[role="alert"]').exists()).toBe(false)
    expect(page.get('[data-testid="feishu-badge"]').text()).toBe('Ready')
    expect(page.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('set')
    warned()
    page.unmount()
  })
})

describe('the Feishu page: bind and unbind, with their errors shown', () => {
  it('binds a sender an owner picks, shows a refused bind in the dialog, then the new row and the fourth check', async () => {
    const warned = failOnVueWarn()
    let items: object[] = []
    const bodies: object[] = []
    api({
      'GET /ad/v1/doctor': () => ok(doctorWire()),
      [BINDINGS]: () => ok({ items }),
      [MEMBERS]: () => ok(membersWire),
      'PUT /ad/v1/w/team_1/bridges/feishu/bindings/': (init, url) => {
        bodies.push(JSON.parse(String(init?.body ?? '{}')))
        if (url.pathname.endsWith('/ou%20ann')) { // a space in the open_id: the server's own rule refuses it
          return refused(400, 'VALIDATION_ERROR', 'Some fields are not valid.', { fields: [{ field: 'external_id', reason: 'invalid' }] })
        }
        items = [bindingWire({ display_name: 'Ann' })]
        return ok(bindingWire({ display_name: 'Ann' }))
      },
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()
    expect(page.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('missing')

    await page.get('[data-testid="feishu-bind-btn"]').trigger('click')
    await flushPromises()
    const bind = () => dialog()
    const fill = (id: string, value: string, event = 'input') => {
      const field = bind().querySelector(`[data-testid="${id}"]`) as HTMLInputElement
      field.value = value
      field.dispatchEvent(new Event(event))
    }
    fill('feishu-bind-open-id', 'ou ann')
    fill('feishu-bind-account', 'u-owner', 'change')
    fill('feishu-bind-bridge-account', 'u-bot', 'change')
    fill('feishu-bind-name', 'Ann')
    await flushPromises()
    expect([...bind().querySelectorAll('[data-testid="feishu-bind-account"] option')].map((o) => o.textContent)).toEqual([
      'Choose an account',
      'bot', // ruling F40: the email part before @
      'owner',
    ])

    ;(bind().querySelector('[data-testid="feishu-bind-submit"]') as HTMLButtonElement).click()
    await flushPromises()
    // The server refused: the reason stays in the dialog, which stays open, and nothing changed.
    expect(bodies).toEqual([{ user_id: 'u-owner', bridge_user_id: 'u-bot', name: 'Ann' }])
    expect(bind().querySelector('[role="alert"]')?.textContent).toContain('Some fields are not valid.')
    expect(bind().querySelector('[data-testid="feishu-bind-open-id"]')).not.toBeNull()
    expect(page.find('[data-testid="feishu-binding-ou_ann"]').exists()).toBe(false)

    fill('feishu-bind-open-id', 'ou_ann')
    await flushPromises()
    ;(bind().querySelector('[data-testid="feishu-bind-submit"]') as HTMLButtonElement).click()
    await flushPromises()
    expect(bodies.at(-1)).toEqual({ user_id: 'u-owner', bridge_user_id: 'u-bot', name: 'Ann' })
    expect(dialog()).toBeNull()
    const row = page.get('[data-testid="feishu-binding-ou_ann"]')
    expect(row.text()).toContain('Ann')
    expect(row.text()).toContain('Speaks as owner')
    expect(row.text()).toContain('through bridge account bot')
    expect(row.text()).toMatch(/bound .+ by owner/) // the time it was bound, and by whom
    expect(page.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('set')
    expect(page.get('[data-testid="feishu-badge"]').text()).toBe('Ready')
    expect(toasts.value.map((toast) => toast.text)).toEqual(['Ann can now speak from the Feishu group as owner.'])
    warned()
    page.unmount()
  })

  it('asks before an unbind, shows a refused unbind in the dialog, then removes the row', async () => {
    const warned = failOnVueWarn()
    let items: object[] = [bindingWire()]
    const calls = api({
      'GET /ad/v1/doctor': () => ok(doctorWire()),
      [BINDINGS]: () => ok({ items }),
      [MEMBERS]: () => ok(membersWire),
      'DELETE /ad/v1/w/team_1/bridges/feishu/bindings/ou_ann': () => {
        if (items.length) return refused(404, 'NOT_FOUND', 'Nothing answers to this request.')
        return new Response(null, { status: 204 })
      },
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()
    expect(page.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('set')

    await page.get('[data-testid="feishu-unbind-ou_ann"]').trigger('click')
    await flushPromises()
    expect(dialog().textContent).toContain('Unbind Ann?')
    expect(dialog().textContent).toContain('Their messages are refused in the group until an owner binds them again.')
    expect(calls.filter((path) => path.startsWith('DELETE'))).toEqual([]) // nothing before the confirm
    button(dialog(), 'Cancel').click() // Cancel has the first focus and changes nothing
    await flushPromises()
    expect(dialog()).toBeNull()
    expect(page.get('[data-testid="feishu-binding-ou_ann"]').text()).toContain('Ann')

    await page.get('[data-testid="feishu-unbind-ou_ann"]').trigger('click')
    await flushPromises()
    button(dialog(), 'Unbind').click() // refused by the server: shown in the dialog, which stays open
    await flushPromises()
    expect(dialog().querySelector('[role="alert"]')?.textContent).toContain('Nothing answers to this request.')
    expect(page.get('[data-testid="feishu-binding-ou_ann"]').text()).toContain('Ann')

    items = [] // unbound elsewhere meanwhile; the second try succeeds
    button(dialog(), 'Unbind').click()
    await flushPromises()
    expect(dialog()).toBeNull()
    expect(page.find('[data-testid="feishu-binding-ou_ann"]').exists()).toBe(false)
    expect(page.get('[data-testid="feishu-bindings-none"]').text()).toBe('No sender is bound yet.')
    expect(page.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('missing')
    expect(page.get('[data-testid="feishu-badge"]').text()).toBe('Not ready')
    expect(toasts.value.map((toast) => toast.text)).toEqual(['Ann was unbound.'])
    warned()
    page.unmount()
  })
})

describe('the route and the two links to the page', () => {
  it("routes /w/:ws/integrations/feishu to the Feishu page", () => {
    const resolved = appRouter.resolve('/w/team_1/integrations/feishu')
    expect(resolved.matched.map((record) => record.path)).toEqual(['/w/:ws/integrations/feishu'])
    expect(String(resolved.matched[0].components?.default)).toContain('integrations/Feishu.vue')
  })

  it('takes the guide into the build at the path the page links', () => {
    const path = 'docs/usage/feishu-bridge.md'
    const web = join(__dirname, '..')
    expect(GUIDE).toBe(`/${path}`)
    expect(existsSync(join(web, '..', path))).toBe(true) // one copy in git: the repository's guide
    const config = readFileSync(join(web, 'vite.config.ts'), 'utf8') // the build copies it, same path
    expect(config).toContain(path)
    // The exact destination: a copy to another folder would leave the page's link at 404.
    expect(config).toMatch(/copyFileSync\(guide, `\$\{here\}dist\/\$\{GUIDE\}`\)/)
  })

  it('links the page from the workspace settings and from the account menu', async () => {
    const warned = failOnVueWarn()
    api({
      'GET /ad/v1/doctor': () => ok(doctorWire()),
      [MEMBERS]: () => ok(membersWire),
      'GET /ad/v1/meta': () => ok({ service: 'agents-debate', version: '1.0', min_cli: '1.0', memory_public_url: null }),
    })
    const router = await signedIn('member')
    await router.push('/w/team_1/settings')
    const settings = mount(Settings, { attachTo: document.body, global: { plugins: [i18n, router] } })
    await flushPromises()
    expect(settings.get('[data-testid="settings-feishu-link"]').attributes('href')).toBe('/w/team_1/integrations/feishu')
    expect(settings.get('[data-testid="settings-feishu-link"]').text()).toBe('Feishu bridge')
    settings.unmount()
    document.body.innerHTML = ''

    const menu = mount(AccountMenu, { attachTo: document.body, global: { plugins: [i18n, router] } })
    await menu.get('button.avatar').trigger('click')
    await flushPromises()
    const item = document.body.querySelector('[role="menu"] [data-testid="menu-integrations"]') as HTMLElement
    expect(item.textContent).toContain('Integrations')
    item.click()
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/w/team_1/integrations/feishu')
    warned()
    menu.unmount()
  })
})
