// The app bar on a bare page as a signed-in member sees it: someone who is signed in already opens
// the mailed invite link (the join-row Check, at 390px). The bar then held the wordmark, both
// switches and the account button in one row, and the page scrolled sideways. Signed in, the
// switches sit in the account menu below 768px on every page; signed out, a bare page keeps them.
// Below 640px a bare page shows the wordmark once, in its card: the bar's gave way.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import AccountMenu from './components/AccountMenu.vue'
import AppBar from './components/AppBar.vue'
import { i18n } from './i18n'
import { useSession } from './stores/session'
import { failOnVueWarn } from './testSupport/vueWarn'

async function withRouter() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/:pathMatch(.*)*', component: { template: '<div />' } }],
  })
  await router.push('/invites/inv_1')
  await router.isReady()
  return { plugins: [i18n, router] }
}

/** The classes of the two switches (language, theme), in the order the bar shows them. */
const switches = (page: { findAll: (selector: string) => { classes: () => string[] }[] }) =>
  page.findAll('.segmented').map((control) => control.classes())
const inTheBar = (classes: string[][]) => classes.every((own) => !own.includes('hidden'))
const inTheMenu = (classes: string[][]) =>
  classes.every((own) => own.includes('hidden') && own.includes('md:inline-flex'))

beforeEach(() => {
  setActivePinia(createPinia())
  vi.stubGlobal('fetch', () => Promise.reject(new TypeError('Failed to fetch'))) // no workspace list here
})

it('gives the switches of a bare page to the account menu once signed in, and keeps them signed out', async () => {
  const warned = failOnVueWarn()
  const session = useSession()

  const signedOut = mount(AppBar, { props: { bare: true }, global: await withRouter() })
  expect(signedOut.findComponent(AccountMenu).exists()).toBe(false)
  expect(inTheBar(switches(signedOut))).toBe(true)
  expect(signedOut.get('a.wordmark').classes()).toContain('hidden') // the page card carries it at phone width
  signedOut.unmount()

  const lost = mount(AppBar, { props: { bare: false }, global: await withRouter() }) // not-found: no card
  expect(inTheBar(switches(lost))).toBe(true)
  expect(lost.get('a.wordmark').classes()).toContain('hidden') // with the two switches it is wider than a phone
  lost.unmount()

  session.me = { userId: 'u-lin', email: 'lin@example.test', authMethod: 'session', keyKind: null }
  const signedIn = mount(AppBar, { props: { bare: true }, global: await withRouter() })
  await flushPromises()
  expect(signedIn.get('a.wordmark').classes()).toContain('hidden') // once on the page, not twice
  expect(signedIn.find('button.avatar').exists()).toBe(true)
  expect(inTheMenu(switches(signedIn))).toBe(true)
  signedIn.unmount()

  const inside = mount(AppBar, { props: { bare: false }, global: await withRouter() }) // any other page
  expect(inside.get('a.wordmark').classes()).not.toContain('hidden')
  inside.unmount()

  const menu = mount(AccountMenu, { attachTo: document.body, global: await withRouter() })
  await menu.get('button.avatar').trigger('click')
  await flushPromises()
  const open = document.body.querySelector('[role="menu"]') as HTMLElement
  expect(open.querySelector('[class~="md:hidden"]')?.querySelectorAll('.segmented')).toHaveLength(2) // where they went
  warned()
  menu.unmount()
  document.body.innerHTML = ''
})
