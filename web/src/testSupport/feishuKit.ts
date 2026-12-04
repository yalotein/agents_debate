// The server as the Feishu page's tests show it (design 33 section 7.15, NEW-282), shared by
// `j9Feishu.test.ts` (the page) and `j9FeishuRoute.test.ts` (the route, the guide and the links).
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { expect, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import type { Role } from '../api/identity'
import { i18n, setLang } from '../i18n'
import Feishu from '../pages/integrations/Feishu.vue'
import Settings from '../pages/Settings.vue'
import { resetServerClock } from '../serverClock'
import { useSession } from '../stores/session'
import { toasts } from '../toast'
import { ok } from './roomKit'

export { ok }

export const refused = (status: number, code: string, message: string, details: object = {}) =>
  ok({ error: { code, message, details, request_id: 'req-9' } }, status)

export const NAMES = ['FEISHU_APP_ID', 'FEISHU_APP_SECRET', 'FEISHU_VERIFICATION_TOKEN', 'FEISHU_ENCRYPT_KEY', 'FEISHU_GROUP_CHAT_ID']
export const BINDINGS = 'GET /ad/v1/w/team_1/bridges/feishu/bindings'
export const MEMBERS = 'GET /ad/v1/w/team_1/members'

/** `set`: what a server that still reported the bridge's settings said of them; this one reports none. */
export const doctorWire = (set?: string[]) => ({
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
export const bindingWire = (over: object = {}) => ({
  channel: 'feishu',
  external_id: 'ou_ann',
  user_id: 'u-owner',
  bridge_user_id: 'u-bot',
  display_name: 'Ann',
  created_by: 'u-owner',
  created_at: '2026-11-23T09:00:00Z',
  ...over,
})
export const membersWire = {
  members: [
    { user_id: 'u-owner', email: 'owner@example.test', status: 'active', role: 'owner', added_at: '2026-11-01T00:00:00Z' },
    { user_id: 'u-bot', email: 'bot@example.test', status: 'active', role: 'member', added_at: '2026-11-01T00:00:00Z' },
  ],
  next_cursor: null,
}

/** The server, by `METHOD path` (a key that ends in `/` takes every path under it); one not listed fails. */
export function api(answers: Record<string, (init: RequestInit | undefined, url: URL) => Response>) {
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

export const dialog = () => document.body.querySelector('[role="dialog"]') as HTMLElement
export const retry = (page: { findAll: (selector: string) => { text: () => string; trigger: (event: string) => Promise<void> }[] }) => {
  const button = page.findAll('[role="alert"] button').find((item) => item.text() === 'Retry')
  expect(button, 'the error block offers Retry').toBeDefined()
  return button!.trigger('click')
}
export const button = (root: HTMLElement, text: string) =>
  [...root.querySelectorAll('button')].find((b) => b.textContent?.includes(text)) as HTMLButtonElement

/** A fresh session store and the English catalogue, as every case starts. */
export function beforeFeishu(): void {
  setActivePinia(createPinia())
  setLang('en')
}

/** What a case leaves behind is dropped: the stubbed server, toasts, the language, the page's dialogs, and the clocks a case held (the browser's clock, and the measure of the server's its answers made). */
export function afterFeishu(): void {
  vi.unstubAllGlobals()
  toasts.value = []
  setLang('en')
  document.body.innerHTML = ''
  vi.useRealTimers()
  resetServerClock() // a measure of the server's clock that a case's answers made is not the next case's
}

/** `role` signed in, on the Feishu page's route, with the settings route beside it. */
export async function signedIn(role: Role) {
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

export const mountPage = (router: Awaited<ReturnType<typeof signedIn>>) =>
  mount(Feishu, { attachTo: document.body, global: { plugins: [i18n, router] } })
