// J.8 FRONTEND-9 and FRONTEND-10, the Bind a sender dialog: a sender bound without a typed name is
// sent under the member's own name (never a raw account id), and a failed member read is shown with a
// Retry instead of a one-account list (the owner, who is also a host).
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { i18n, setLang } from './i18n'
import BindSender from './pages/integrations/BindSender.vue'
import { useSession } from './stores/session'

const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status: status === 204 ? 200 : status })
const members = {
  members: [
    { user_id: 'u-owner', email: 'owner@example.test', status: 'active', role: 'owner', added_at: '' },
    { user_id: 'u-diana', email: 'diana@example.test', status: 'active', role: 'member', added_at: '' },
    { user_id: 'u-bot', email: 'bot@example.test', status: 'active', role: 'member', added_at: '' },
  ],
  next_cursor: null,
}
const dialog = () => document.body.querySelector('[role="dialog"]') as HTMLElement
const fill = (testid: string, value: string) => {
  const field = dialog().querySelector(`[data-testid="${testid}"]`) as HTMLInputElement | HTMLSelectElement
  field.value = value
  field.dispatchEvent(new Event(field.tagName === 'SELECT' ? 'change' : 'input'))
}

async function openDialog(answerMembers: () => Response) {
  setActivePinia(createPinia())
  const session = useSession()
  session.me = { userId: 'u-owner', email: 'owner@example.test', authMethod: 'session', keyKind: null }
  session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]
  const bodies: Record<string, unknown>[] = []
  vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
    if (url.pathname === '/ad/v1/w/team_1/members') return Promise.resolve(answerMembers())
    if (init?.method === 'PUT' && url.pathname.startsWith('/ad/v1/w/team_1/bridges/feishu/bindings/')) {
      bodies.push(JSON.parse(String(init?.body)))
      return Promise.resolve(ok({ external_id: 'ou_x', user_id: 'u-diana', bridge_user_id: 'u-bot', name: 'diana', bound_at: '2026-11-23T00:00:00Z', bound_by: 'u-owner' }))
    }
    return Promise.reject(new Error(`unexpected ${url.pathname}`))
  })
  const wrapper = mount(BindSender, { attachTo: document.body, props: { ws: 'team_1', open: false }, global: { plugins: [i18n] } })
  await wrapper.setProps({ open: true }) // the page opens it with v-model: the accounts are read then
  await flushPromises()
  await flushPromises()
  return { wrapper, bodies }
}

beforeEach(() => setLang('en'))
afterEach(() => {
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
  setLang('en')
})

it('sends the member\'s own name when the owner leaves the name empty', async () => {
  const { wrapper, bodies } = await openDialog(() => ok(members))
  fill('feishu-bind-open-id', 'ou_x')
  fill('feishu-bind-account', 'u-diana')
  fill('feishu-bind-bridge-account', 'u-bot')
  await flushPromises() // the form enables Submit on its next render
  ;(dialog().querySelector('[data-testid="feishu-bind-submit"]') as HTMLButtonElement).click()
  await flushPromises()
  expect(bodies).toHaveLength(1)
  expect(bodies[0]).toEqual({ user_id: 'u-diana', bridge_user_id: 'u-bot', name: 'diana' }) // never the account id
  wrapper.unmount()
})

it('shows a failed member read with a Retry, and offers nobody until it succeeds', async () => {
  let failing = true
  const { wrapper } = await openDialog(() => (failing ? ok({ error: { code: 'IDENTITY_UNAVAILABLE', message: 'Memory of who is a member is unreachable' } }, 503) : ok(members)))
  expect(dialog().querySelector('[role="alert"]')?.textContent).toContain('unreachable')
  const options = () => [...dialog().querySelectorAll<HTMLOptionElement>('[data-testid="feishu-bind-account"] option')].map((option) => option.value)
  expect(options()).toEqual(['']) // not the owner alone

  failing = false
  ;([...dialog().querySelectorAll('[role="alert"] button')].find((button) => button.textContent?.trim() === 'Retry') as HTMLButtonElement).click()
  await flushPromises()
  expect(dialog().querySelector('[role="alert"]')).toBeNull()
  expect(options()).toEqual(['', 'u-bot', 'u-diana', 'u-owner']) // every member, by name
  wrapper.unmount()
})
