// Row J.8 (NEW-278), the identity remainders (design 33 sections 7.11 to 7.13), and row K.7 for the
// fields agents_memory sends (I-048 b, I-055). agents_memory owns the data. Its shapes, each of the
// new fields nullable:
//   team_invites.list_team_invites: invite_id, user_id, email, role, invited_by, status, created_at, expires_at
//   team_invites.list_invites_for_user: invite_id, team_id, team_name, role, invited_by, invited_by_email, expires_at
//   keymint.list_keys: key_id, label, host, status, created_at, revoked_at, revoked_reason, expires_at,
//                      pinned_workspace_id, key_prefix, key_last4, last_used_at
// Each test feeds the shape with the field the design asks for, then without it (null, or an older
// answer that lacks the key), and checks that the page draws the field and falls back to what it
// drew before the field came.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { i18n, setLang } from './i18n'
import AcceptInvite from './pages/AcceptInvite.vue'
import InvitesPanel from './pages/InvitesPanel.vue'
import Keys from './pages/Keys.vue'
import { resetServerClock } from './serverClock'
import { failOnVueWarn } from './testSupport/vueWarn'
import { useSession } from './stores/session'

const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })
const INVITEE = '3f1c9a2e-8b7d-4c6a-9e2f-1d0a5b4c7e81' // an account id, as agents_memory issues them
const INVITER = 'b2a4c6e8-0f1e-4d3c-8a7b-9e5f1d3c0b2a'

/** `GET /am/v1/teams/{team_id}/invites` as agents_memory answers it for an account that has an address. */
const amInvite = (extra: Record<string, unknown> = {}) => ({
  invite_id: 'inv-1', user_id: INVITEE, email: 'ana@example.test', role: 'member', invited_by: INVITER, status: 'pending',
  created_at: '2026-11-20T09:00:00+00:00', expires_at: '2026-12-04T09:00:00+00:00', ...extra,
})

/** `GET /am/v1/keys` as agents_memory answers it: a key's shape and last use beside its metadata
 * (only a hash is stored). The three are null for a key minted before they were kept, and until it is used. */
const amKey = (extra: Record<string, unknown> = {}) => ({
  key_id: 'k-1', label: 'laptop cli', host: null, status: 'active', created_at: '2026-11-20T09:00:00+00:00',
  revoked_at: null, revoked_reason: null, expires_at: null, pinned_workspace_id: 'team_1',
  key_prefix: null, key_last4: null, last_used_at: null, ...extra,
})

/** `fetch` answered by `answer`: a body (200), a `Response`, or a promise of one; anything else is refused. */
const fetchStub = (calls: string[], answer: (method: string, path: string, body: Record<string, unknown>) => unknown) =>
  vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
    const method = init?.method ?? 'GET'
    const path = url.pathname
    const body = init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : {}
    calls.push(`${method} ${path}`)
    const found = answer(method, path, body)
    if (found instanceof Response || found instanceof Promise) return found
    return found === undefined ? Promise.reject(new Error(`unexpected ${method} ${path}`)) : Promise.resolve(ok(found))
  })

/** A memory router with one page of this suite at `pattern`, opened at `location`. */
const router = async (pattern: string, component: typeof AcceptInvite | typeof Keys, location = pattern) => {
  const instance = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: pattern, component },
      { path: '/w/:ws', component: { template: '<div />' } },
      { path: '/signin', component: { template: '<div />' } },
      { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
    ],
  })
  await instance.push(location)
  await instance.isReady()
  return instance
}

const signedIn = (email = 'ana@example.test') => {
  setActivePinia(createPinia())
  useSession().me = { userId: 'u-ana', email, authMethod: 'session', keyKind: null }
}

beforeEach(() => setLang('en'))
afterEach(() => {
  document.body.innerHTML = ''
  vi.unstubAllGlobals()
  setLang('en')
  vi.useRealTimers() // a case that held the browser's clock gives it back
  resetServerClock() // a measure of the server's clock that a case's answers made is not the next case's
})

describe('the invites list (design 33 section 7.11)', () => {
  it('names a pending invite by the email agents_memory sends, and by the account id when it sends none', async () => {
    // I-048 b: `email` is the invitee's address. It is null for an account that has none, and an
    // older agents_memory sends no such key: the account id shows then, as it did before.
    const check = failOnVueWarn()
    const UNSHIPPED = '0c1d2e3f-4a5b-4c6d-8e9f-0a1b2c3d4e5f'
    fetchStub([], (method, path) =>
      method === 'GET' && path === '/ad/v1/w/team_1/invites'
        ? {
            invites: [
              amInvite(),
              amInvite({ invite_id: 'inv-2', user_id: UNSHIPPED, email: null }),
              amInvite({ invite_id: 'inv-3', user_id: UNSHIPPED, email: undefined }),
            ],
          }
        : undefined,
    )
    const panel = mount(InvitesPanel, { props: { ws: 'team_1' }, global: { plugins: [i18n] } })
    await flushPromises()
    check()
    const rows = panel.findAll('[data-testid="invite-recipient"]')
    expect(rows.map((row) => row.text())).toEqual(['ana@example.test', UNSHIPPED, UNSHIPPED])
    expect(rows[0].classes()).not.toContain('mono') // a name as text
    expect(rows[1].classes()).toContain('mono') // an id reads as code
    expect(rows[2].classes()).toContain('mono')
    expect(panel.text()).not.toContain('sent by') // the inviter is an account id: not put on screen
    panel.unmount()
  })

  it('resends to the email when there is one, and to the account id otherwise', async () => {
    const calls: string[] = []
    const bodies: Record<string, unknown>[] = []
    fetchStub(calls, (method, path, body) => {
      if (method === 'GET' && path === '/ad/v1/w/team_1/invites')
        return { invites: [amInvite({ email: null }), amInvite({ invite_id: 'inv-2', email: 'bo@example.test' })] }
      if (method === 'POST' && path === '/ad/v1/w/team_1/invites') {
        bodies.push(body)
        return { invite_id: 'inv-new', expires_at: '2026-12-10T09:00:00+00:00', mail_sent: false }
      }
      return {}
    })
    const check = failOnVueWarn()
    const panel = mount(InvitesPanel, { props: { ws: 'team_1' }, global: { plugins: [i18n] } })
    await flushPromises()
    check()
    const resend = panel.findAll('button').filter((button) => button.text() === 'Resend')
    expect(resend).toHaveLength(2)
    await resend[1].trigger('click')
    await flushPromises()
    await resend[0].trigger('click')
    await flushPromises()
    // Resend is Revoke, then Invite again (design 33 section 7.11), then the list is read once more.
    expect(calls).toEqual([
      'GET /ad/v1/w/team_1/invites',
      'DELETE /ad/v1/w/team_1/invites/inv-2', 'POST /ad/v1/w/team_1/invites', 'GET /ad/v1/w/team_1/invites',
      'DELETE /ad/v1/w/team_1/invites/inv-1', 'POST /ad/v1/w/team_1/invites', 'GET /ad/v1/w/team_1/invites',
    ])
    expect(bodies.map((body) => body.user)).toEqual(['bo@example.test', INVITEE])
    panel.unmount()
  })
})

describe('access keys (design 33 section 7.13)', () => {
  const mountKeys = async (keys: unknown[]) => {
    signedIn()
    fetchStub([], (_method, path) => {
      if (path === '/ad/v1/workspaces') return { workspaces: [{ workspace_id: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }] }
      if (path === '/ad/v1/meta') return { service: 'agents-debate', version: '1.0', min_cli: '1.0', memory_public_url: null }
      if (path === '/ad/v1/keys') return { keys, next_cursor: null }
      return {}
    })
    const instance = await router('/account/keys', Keys)
    const page = mount(Keys, { global: { plugins: [i18n, instance] } })
    await flushPromises()
    return page
  }
  const lastUsed = (page: Awaited<ReturnType<typeof mountKeys>>) =>
    page.findAll('[data-testid="key-last-used"]').map((node) => node.text())

  it('draws no masked key for a key without a shape, and says nothing of when it was last used', async () => {
    // I-055: `key_prefix`, `key_last4` and `last_used_at` are null for a key minted before
    // agents_memory kept them, and an older one sends no such keys. A null date on a key without
    // a shape means none recorded (the key may have served for months before the upgrade), so it
    // is never read as "never used"; the page draws what it drew before the fields existed.
    for (const key of [amKey(), { ...amKey(), key_prefix: undefined, key_last4: undefined, last_used_at: undefined }]) {
      const check = failOnVueWarn()
      const page = await mountKeys([key])
      check()
      expect(page.text()).toContain('laptop cli')
      expect(page.find('[data-testid="key-masked"]').exists()).toBe(false)
      expect(lastUsed(page)).toEqual([])
      expect(page.text()).not.toContain('never used')
      // Nothing said of the last use, so nothing stands between its neighbours either: the line
      // is a separator between each two things it says, never two together (ADFIX-6).
      expect(page.get('li.row p.small').text().replace(/\s+/g, ' ')).toMatch(/^[^·]+ · Created [^·]+ · [^·]+$/)
      page.unmount()
    }
  })

  it('says a key agents_memory minted with a shape was never used while it has no date of use', async () => {
    // Only a key made since agents_memory kept shapes gets its date of first use from a mint.
    for (const extra of [{ key_last4: '0b22' }, { key_prefix: 'sk_am_cd34' }, { key_prefix: 'sk_am_ab12', key_last4: '9f2c' }]) {
      const page = await mountKeys([amKey(extra)])
      expect(lastUsed(page)).toEqual(['never used'])
      page.unmount()
    }
  })

  it('shows exactly the masked key and the last use agents_memory sends, key by key, inventing nothing', async () => {
    const page = await mountKeys([
      amKey({ key_id: 'a', key_prefix: 'sk_am_ab12', key_last4: '9f2c', last_used_at: '2026-11-23T07:00:00Z' }),
      amKey({ key_id: 'b', key_last4: '0b22' }),
      amKey({ key_id: 'c', key_prefix: 'sk_am_cd34' }),
      amKey({ key_id: 'd' }),
    ])
    expect(page.findAll('[data-testid="key-masked"]').map((node) => node.text())).toEqual(['sk_am_ab12...9f2c', '...0b22', 'sk_am_cd34...'])
    const used = lastUsed(page)
    expect(used).toHaveLength(3) // a key with a shape: when it was last used, or that it never was
    expect(used[0]).toContain('last used')
    expect(used.slice(1)).toEqual(['never used', 'never used']) // the fourth key has no shape: nothing
    expect(page.findAll('[data-testid="key-last-used"]')[0].attributes('datetime')).toBe('2026-11-23T07:00:00Z')
    setLang('zh')
    await flushPromises()
    expect(lastUsed(page)[1]).toBe('从未使用')
    page.unmount()
  })

  it('draws a key\'s Created and Last used lines again as the clock turns, and stops its clock when the page goes (I-101)', async () => {
    const NOW = Date.parse('2026-11-23T08:03:00Z') // the browser's clock
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval'] })
    vi.setSystemTime(NOW)
    const page = await mountKeys([
      amKey({ key_id: 'a', created_at: '2026-11-23T07:58:00Z', key_prefix: 'sk_am_ab12', key_last4: '9f2c', last_used_at: '2026-11-23T08:02:40Z' }),
    ])
    const times = () => page.findAll('li.row time').map((node) => node.text())
    expect(times()).toEqual(['Created 5 minutes ago', 'last used 20 seconds ago'])
    /** The browser's clock stands `ms` past its start, and the page's own clock has turned once. */
    const turned = async (ms: number) => {
      vi.setSystemTime(NOW + ms)
      await vi.advanceTimersByTimeAsync(1000)
    }
    await turned(50_000)
    expect(times()).toEqual(['Created 6 minutes ago', 'last used 1 minute ago'])
    await turned(110_000)
    expect(times()).toEqual(['Created 7 minutes ago', 'last used 2 minutes ago'])
    page.unmount()
    expect(vi.getTimerCount()).toBe(0) // the page's clock is cleared with it
  })
})

describe('accepting an invite (design 33 section 7.12)', () => {
  /** `GET /am/v1/invites` as agents_memory answers it: beside the inviter's account id, their address. */
  const mine = (extra: Record<string, unknown> = {}) => ({
    invite_id: 'inv-42', team_id: 'team_lab', team_name: 'Yalotein Lab', role: 'member', invited_by: INVITER,
    invited_by_email: 'diana@example.test', expires_at: '2026-12-01T09:00:00+00:00', ...extra,
  })
  /** A signed-in reader on the accept page; `answer` hands the test the reply to `invites.mine`. */
  const open = async (calls: string[]) => {
    let resolve!: (value: Response) => void
    fetchStub(calls, (method, path) => {
      if (method === 'GET' && path === '/ad/v1/invites') return new Promise<Response>((done) => {
        resolve = done
      })
      if (method === 'POST' && path === '/ad/v1/invites/inv-42/accept') return { team_id: 'team_lab', status: 'accepted' }
      if (method === 'GET' && path === '/ad/v1/workspaces') return { workspaces: [{ workspace_id: 'team_lab', name: 'Yalotein Lab', kind: 'team', role: 'member' }] }
      return {}
    })
    const instance = await router('/invites/:inviteId', AcceptInvite, '/invites/inv-42')
    const page = mount(AcceptInvite, { global: { plugins: [i18n, instance] } })
    await flushPromises()
    return { page, router: instance, answer: (value: unknown) => resolve(ok(value)) }
  }

  it('signed out, keeps the invite private and asks for a sign-in', async () => {
    setActivePinia(createPinia())
    const calls: string[] = []
    const { page } = await open(calls)
    expect(calls).toEqual([]) // no read of the caller's invites before there is a caller
    expect(page.text()).toContain('Sign in to accept')
    expect(page.find('[data-testid="invite-details"]').exists()).toBe(false)
    page.unmount()
  })

  it("signed in, shows the workspace, the role and the expiry, and never the inviter's account id", async () => {
    // I-048 b: the inviter is named by `invited_by_email`. It is null for an account with no address,
    // and an older agents_memory sends no such key: the role is named alone then, as it was before.
    for (const without of [mine({ invited_by_email: null }), mine({ invited_by_email: undefined })]) {
      signedIn()
      const check = failOnVueWarn()
      const calls: string[] = []
      const { page, answer } = await open(calls)
      expect(page.find('[data-testid="invite-loading"]').exists()).toBe(true)
      expect(calls).toEqual(['GET /ad/v1/invites'])
      answer({ invites: [without] })
      await flushPromises()
      await flushPromises() // the reply's body is read on a later tick
      check()
      expect(page.find('[data-testid="invite-loading"]').exists()).toBe(false)
      expect(page.text()).toContain('Join Yalotein Lab')
      const details = page.get('[data-testid="invite-details"]').text()
      expect(details).toContain('You are invited as Member.')
      expect(details).toContain('Expires 1 Dec 2026')
      expect(page.text()).not.toContain(INVITER)
      page.unmount()
    }
  })

  it('signed in, names the inviter by the email agents_memory sends, in both languages, then accepts', async () => {
    signedIn()
    const calls: string[] = []
    const { page, router: instance, answer } = await open(calls)
    answer({ invites: [mine()] })
    await flushPromises()
    await flushPromises()
    expect(page.get('[data-testid="invite-details"]').text()).toContain('Invited by diana as Member.')
    expect(page.text()).not.toContain(INVITER)
    setLang('zh')
    await flushPromises()
    expect(page.text()).toContain('加入 Yalotein Lab')
    expect(page.get('[data-testid="invite-details"]').text()).toContain('由 diana 邀请，角色为成员。')
    await page.get('button.btn-primary').trigger('click')
    await flushPromises()
    expect(calls).toContain('POST /ad/v1/invites/inv-42/accept')
    expect(instance.currentRoute.value.path).toBe('/w/team_lab')
    page.unmount()
  })
})
