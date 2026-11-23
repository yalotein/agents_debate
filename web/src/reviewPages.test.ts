// Wave J review fixes on the workspace pages: seats and round in the debate list and the live cards
// (J.1 TRUTH-1, IDENTITY-5), the archive's default filter and time column (IDENTITY-1), the seat
// drawer for an endpoint agent (J.1 FRONTEND-7), and the small layout rules of IDENTITY-3, IDENTITY-4,
// IDENTITY-6 and IDENTITY-8, which jsdom does not lay out and which are therefore read from the source.
import { flushPromises, mount } from '@vue/test-utils'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { i18n, setLang } from './i18n'
import Debates from './pages/Debates.vue'
import SeatDrawer from './pages/setup/SeatDrawer.vue'
import { useDraft } from './pages/setup/draft'
import { useSession } from './stores/session'

const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })
const source = (path: string) => readFileSync(join(__dirname, path), 'utf8')

const row = (over: Record<string, unknown>) => ({
  id: 'd1',
  workspace_id: 'team_1',
  title: '',
  topic: 'Four-day week trial',
  language: 'en',
  config: { rounds: 5 },
  status: 'running',
  status_reason: null,
  round: 2,
  rounds: 5,
  seats_by_kind: { claude_code: 1, a2a: 1, human: 1, connected: 0, codex: 0 }, // as the server words the keys
  created_by: 'u-host',
  created_at: '2026-11-22T10:00:00Z',
  started_at: '2026-11-22T10:01:00Z',
  ended_at: null,
  last_seq: 9,
  imported: false,
  ...over,
})

/** The debate list (or its archive) with the server's answers recorded. */
async function openList(path: string, items: Record<string, unknown>[]) {
  const session = useSession()
  session.me = { userId: 'u-host', email: 'diana@example.test', authMethod: 'session', keyKind: null }
  session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]
  const asks: string[] = []
  vi.stubGlobal('fetch', (url: URL) => {
    const path = `${url.pathname}${url.search}`
    asks.push(path)
    if (path.startsWith('/ad/v1/w/team_1/debates?')) return Promise.resolve(ok({ items, next_cursor: null }))
    return Promise.reject(new Error(`unexpected ${path}`))
  })
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/w/:ws', component: Debates },
      { path: '/w/:ws/archive', component: Debates, meta: { archive: true } },
    ],
  })
  await router.push(path)
  await router.isReady()
  const page = mount(Debates, { global: { plugins: [i18n, router] } })
  await flushPromises()
  await flushPromises()
  return { page, asks }
}

beforeEach(() => {
  setActivePinia(createPinia())
  setLang('en')
})

afterEach(() => {
  vi.unstubAllGlobals()
  setLang('en')
})

describe('the debate list', () => {
  it('shows each debate\'s seats by kind and its round, and names the time column for what it prints', async () => {
    const { page } = await openList('/w/team_1', [
      row({ id: 'd1', status: 'running' }),
      row({ id: 'd2', status: 'draft', round: 0, seats_by_kind: {} }),
    ])
    const headers = page.findAll('thead th').map((cell) => cell.text())
    expect(headers).toEqual(['Status', 'Topic', 'Seats', 'Round', 'Language', 'Created', 'Actions'])
    const seats = page.findAll('[data-testid="seats"]').map((cell) => cell.text())
    expect(seats).toEqual(['1 LOCAL 1 REMOTE 1 HUMAN', '-']) // the judge, which the count includes, is left out
    expect(page.findAll('[data-testid="round"]').map((cell) => cell.text())).toEqual(['Round 2/5', '-'])
    expect(page.get('[data-testid="live-round"]').text()).toBe('Round 2/5') // the live card carries its round too
    setLang('zh')
    await flushPromises()
    expect(page.findAll('[data-testid="seats"]')[0].text()).toBe('1 本地 1 远程 1 真人')
    page.unmount()
  })

  it('opens the archive on every ended debate, stopped ones included, with the chips as filters', async () => {
    const { page, asks } = await openList('/w/team_1/archive', [row({ id: 's1', status: 'stopped', ended_at: '2026-11-22T10:30:00Z' })])
    const list = asks.filter((path) => path.startsWith('/ad/v1/w/team_1/debates?'))
    expect(list).toHaveLength(1)
    expect(list[0]).not.toContain('status=') // every ended debate, no status sent
    expect(page.text()).not.toContain('No ended debates yet.')
    expect(page.text()).toContain('Four-day week trial')
    expect(page.findAll('thead th').map((cell) => cell.text())).toContain('Ended')
    expect(page.get('.chosen').text()).toBe('All') // pressed by default, not Finished
    page.unmount()
  })
})

describe('the seat drawer', () => {
  it('gives an endpoint-agent seat its own title and a picker of endpoint agents, never a human holder', async () => {
    const session = useSession()
    session.me = { userId: 'u-host', email: 'diana@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]
    useDraft().ws = 'team_1'
    vi.stubGlobal('fetch', (url: URL) => {
      if (url.pathname === '/ad/v1/w/team_1/agents')
        return Promise.resolve(
          ok({
            items: [
              { id: 'a1', name: 'RemoteOne', kind: 'a2a', status: 'ready', owner_user_id: 'u-host' },
              { id: 'a2', name: 'PlugTwo', kind: 'connected', status: 'ready', owner_user_id: 'u-host' },
            ],
            next_cursor: null,
          }),
        )
      return Promise.reject(new Error(`unexpected ${url.pathname}`))
    })
    const drawer = mount(SeatDrawer, {
      attachTo: document.body,
      props: { seat: { name: 'Remote debater', stance: 'support', kind: 'a2a', role: '', model: null, agent: null, holder: null }, taken: [] },
      global: { plugins: [i18n] },
    })
    await flushPromises()
    const dialog = document.body.querySelector('[role="dialog"]') as HTMLElement
    expect(dialog.querySelector('h2')?.textContent?.trim()).toBe('Remote agent seat') // not the raw key
    expect(dialog.textContent).not.toContain('Holder') // a remote agent has no human holder
    const options = [...dialog.querySelectorAll('option')].map((option) => option.textContent?.trim())
    expect(options).toEqual(['Choose an agent', 'RemoteOne (ready)'])
    drawer.unmount()
  })
})

describe('layout rules jsdom does not lay out', () => {
  it('keep a tab from looking like a link, a seat badge on one line, and a phone\'s switcher label whole', () => {
    expect(source('styles/base.css')).toMatch(/\.tab \{[^}]*text-decoration: none/s)
    expect(source('components/SeatLine.vue')).toMatch(/\.kind \{ flex: none; white-space: nowrap; \}/)
    // Only the address truncates; the reader's own marker is a span of its own that never shrinks.
    expect(source('pages/Members.vue')).toMatch(/<span class="truncate">\{\{ member\.email \?\? member\.userId \}\}<\/span>\s*<span v-if="member\.userId === me\?\.userId" class="shrink-0 text-secondary"/)
    expect(source('pages/setup/StepReview.vue')).toMatch(/grid-template-columns: minmax\(180px, 240px\) 1fr auto/)
    expect(JSON.parse(source('locales/en.json'))['nav.choose_workspace']).toBe('Workspace')
  })
})
