// The app bar on a bare page as a signed-in member sees it: someone who is signed in already opens
// the mailed invite link (the join-row Check, at 390px). The bar then held the wordmark, both
// switches and the account button in one row, and the page scrolled sideways. Signed in, the
// switches sit in the account menu below 768px on every page; signed out, a bare page keeps them.
// Below 640px a bare page shows the wordmark once, in its card: the bar's gave way.
// The destinations stay in the bottom bar until the top bar has room for them (K:WEB-1), and the
// rules jsdom does not lay out are read from the source.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import AccountMenu from './components/AccountMenu.vue'
import AppBar from './components/AppBar.vue'
import { i18n } from './i18n'
import { useSession } from './stores/session'
import { failOnVueWarn } from './testSupport/vueWarn'

const source = (file: string) => readFileSync(join(__dirname, file), 'utf8')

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

it('keeps the destinations in the bottom bar until the top bar has room for them, with the band the page leaves it', async () => {
  // With five destinations the English top bar needs 877px, and an iPad in portrait is 768 to 834
  // wide: there the account button sat off-screen and the workspace switcher was an empty box. The
  // nav of the top bar, the bottom bar that hides from 1024px and the page's band for it move together.
  const session = useSession()
  session.me = { userId: 'u-lin', email: 'lin@example.test', authMethod: 'session', keyKind: null }
  const check = failOnVueWarn()
  const bar = mount(AppBar, { props: { bare: false }, global: await withRouter() })
  await flushPromises()
  expect(bar.get('header.bar nav').classes()).toEqual(['hidden', 'lg:flex'])
  bar.unmount()
  check()
  expect(source('components/BottomNav.vue')).toMatch(/@media \(min-width: 1024px\) \{\s*\.bottom \{\s*display: none;/)
  expect(source('App.vue')).toMatch(/'pb-24 lg:pb-8': chrome/)
})

it('makes a small button a 44px target at 768px and below, after the rule that keeps it 32px', () => {
  // K:WEB-14: `.btn-small`'s 32px came after `.btn`'s 44px rule of the same specificity, so it
  // won at every width and the catch-up card's buttons, and "Follow up on the selected", were 32px
  // on a phone.
  expect(source('styles/base.css')).toMatch(
    /\.btn-small \{ min-height: 32px;[^\n]*\}\n\/\*[^*]*\*\/\n@media \(max-width: 768px\) \{ \.btn-small \{ min-height: 44px; \} \}/,
  )
})
