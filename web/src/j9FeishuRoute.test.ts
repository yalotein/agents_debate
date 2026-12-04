// Row J.9 tests: the route of the Feishu integration page (design 33 section 7.15, NEW-282), the guide the
// page links, taken into the build at the path it links, and the two links to the page: the workspace
// settings and the account menu. The page itself is in j9Feishu.test.ts.
import { existsSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import AccountMenu from './components/AccountMenu.vue'
import { i18n } from './i18n'
import { GUIDE } from './pages/integrations/feishu'
import Settings from './pages/Settings.vue'
import { router as appRouter } from './router'
import {
  afterFeishu, api, beforeFeishu, doctorWire, MEMBERS, membersWire, ok, signedIn,
} from './testSupport/feishuKit'
import { failOnVueWarn } from './testSupport/vueWarn'

beforeEach(beforeFeishu)
afterEach(afterFeishu)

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
