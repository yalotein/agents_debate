// Wave J review fixes on the workspace pages: seats and round in the debate list and the live cards
// (J.1 TRUTH-1, IDENTITY-5), the archive's time column (IDENTITY-1) and its keeping to the ended
// debates (the second reader's FIXES-1), the seat drawer for an endpoint agent (J.1 FRONTEND-7), and
// the small layout rules of IDENTITY-3, IDENTITY-4, IDENTITY-6 and IDENTITY-8, which jsdom does not
// lay out and which are therefore read from the source.
import { flushPromises, mount } from '@vue/test-utils'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { absolute } from './format'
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

/** The debate list (or its archive) with the server's answers recorded. The server answers by the one
 * `status` it is asked for and by nothing else, as `debates.list` does. */
async function openList(path: string, items: Record<string, unknown>[]) {
  const session = useSession()
  session.me = { userId: 'u-host', email: 'diana@example.test', authMethod: 'session', keyKind: null }
  session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]
  const asks: string[] = []
  vi.stubGlobal('fetch', (url: URL) => {
    const path = `${url.pathname}${url.search}`
    asks.push(path)
    if (path.startsWith('/ad/v1/w/team_1/debates?')) {
      const status = url.searchParams.get('status')
      return Promise.resolve(ok({ items: status ? items.filter((item) => item.status === status) : items, next_cursor: null }))
    }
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
  vi.useRealTimers() // a case that held the browser's clock gives it back
})

describe('the debate list', () => {
  it('draws the LIVE NOW card\'s time as a time element with the absolute time in its tooltip (I-101; design 31 section 4.14 rule 14)', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(Date.parse('2026-11-22T10:20:00Z')) // the card's debate began twenty minutes ago
    const { page } = await openList('/w/team_1', [row({ id: 'd1', status: 'running' })])
    const time = page.get('article time') // the card's time, as the thirteen time elements of the other pages
    expect(time.attributes('datetime')).toBe('2026-11-22T10:00:00Z')
    // The tooltip is the formatted absolute time, not the server's raw string.
    expect(time.attributes('title')).toBe(absolute('2026-11-22T10:00:00Z'))
    expect(time.attributes('title')).toMatch(/^\d{1,2} [A-Z][a-z]{2} \d{4}, \d{2}:\d{2}$/)
    expect(time.text()).toBe('20 minutes ago')
    page.unmount()
  })

  it('draws the list\'s own time cell as a time element with the absolute time in its tooltip: the created time, and the archive\'s ended time (I-111; design 31 section 4.14 rule 14)', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(Date.parse('2026-11-22T10:20:00Z')) // the debate began twenty minutes ago
    const home = await openList('/w/team_1', [row({ id: 'd1', status: 'draft', round: 0 })])
    const time = home.page.get('tbody time') // the cell's own time, not the live card's
    expect(time.attributes('datetime')).toBe('2026-11-22T10:00:00Z')
    // The tooltip is the formatted absolute time, not the server's raw string.
    expect(time.attributes('title')).toBe(absolute('2026-11-22T10:00:00Z'))
    expect(time.attributes('title')).toMatch(/^\d{1,2} [A-Z][a-z]{2} \d{4}, \d{2}:\d{2}$/)
    expect(time.text()).toBe('20 minutes ago')
    home.page.unmount()

    // The archive's column is the time it prints, the ended one: the same cell, that time.
    const archive = await openList('/w/team_1/archive', [row({ id: 'd2', status: 'completed', ended_at: '2026-11-22T10:05:00Z' })])
    const ended = archive.page.get('tbody time')
    expect(ended.attributes('datetime')).toBe('2026-11-22T10:05:00Z')
    expect(ended.attributes('title')).toBe(absolute('2026-11-22T10:05:00Z'))
    expect(ended.text()).toBe('15 minutes ago')
    archive.page.unmount()
  })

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

  it('keeps the archive to the ended debates: one status at a time, finished first (design 33 section 7.8)', async () => {
    const { page, asks } = await openList('/w/team_1/archive', [
      row({ id: 'd-draft', status: 'draft', round: 0, topic: 'Draft question' }),
      row({ id: 'd-live', status: 'running', topic: 'Live question' }),
      row({ id: 'd-done', status: 'completed', ended_at: '2026-11-22T10:30:00Z', topic: 'Finished question' }),
      row({ id: 'd-stopped', status: 'stopped', ended_at: '2026-11-22T10:31:00Z', topic: 'Stopped question' }),
    ])
    const lists = () => asks.filter((path) => path.startsWith('/ad/v1/w/team_1/debates?'))
    const chips = () => page.findAll('[aria-label="Status"] button')
    expect(chips().map((chip) => chip.text())).toEqual(['Finished', 'Stopped, partial record', 'Failed, partial record'])
    expect(lists()).toEqual(['/ad/v1/w/team_1/debates?status=completed&limit=25']) // never the whole list
    expect(chips()[0].attributes('aria-pressed')).toBe('true')
    expect(page.text()).toContain('Finished question')
    for (const other of ['Draft question', 'Live question', 'Stopped question']) expect(page.text(), other).not.toContain(other)
    expect(page.findAll('thead th').map((cell) => cell.text())).toContain('Ended')

    await chips()[1].trigger('click') // Stopped: its own list
    await flushPromises()
    await flushPromises()
    expect(lists().at(-1)).toBe('/ad/v1/w/team_1/debates?status=stopped&limit=25')
    expect(page.text()).toContain('Stopped question')
    expect(page.text()).not.toContain('Finished question')

    await chips()[2].trigger('click') // Failed: nothing has failed, and the page says so in this chip's words
    await flushPromises()
    await flushPromises()
    expect(lists().at(-1)).toBe('/ad/v1/w/team_1/debates?status=failed&limit=25')
    expect(page.text()).toContain('No failed debates yet.')
    expect(page.text()).not.toMatch(/No ended debate|Finished question|Stopped question/)
    page.unmount()
  })

  it('tells the truth under Finished when only a stopped debate exists, and asks for no status but the ended ones', async () => {
    const { page, asks } = await openList('/w/team_1/archive?status=draft', [
      row({ id: 'd-stopped', status: 'stopped', ended_at: '2026-11-22T10:31:00Z', topic: 'Stopped question' }),
    ])
    expect(asks.filter((path) => path.startsWith('/ad/v1/w/team_1/debates?'))).toEqual([
      '/ad/v1/w/team_1/debates?status=completed&limit=25', // the address asked for drafts: the archive lists none
    ])
    expect(page.text()).toContain('No finished debates yet.')
    expect(page.text()).toContain('stopped or failed are under their own status chips')
    expect(page.text()).not.toContain('Stopped question')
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
              { id: 'a1', name: 'RemoteOne', kind: 'a2a', status: 'healthy', owner_user_id: 'u-host' },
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
    expect(options).toEqual(['Choose an agent', 'RemoteOne (Ready)']) // the catalogue's word, as the Agents page has it
    drawer.unmount()
  })

  it('says when the members could not be read for a human seat, and reads them again on Retry (ADWEB-13)', async () => {
    const session = useSession()
    session.me = { userId: 'u-host', email: 'diana@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]
    useDraft().ws = 'team_1'
    let down = true
    vi.stubGlobal('fetch', (url: URL) => {
      if (url.pathname === '/ad/v1/w/team_1/members')
        return down
          ? Promise.resolve(new Response(JSON.stringify({ error: { code: 'STORE_UNAVAILABLE', message: 'The store is away.', message_zh: '存储暂不可用。', request_id: 'req_1', details: {} } }), { status: 503 }))
          : Promise.resolve(ok({ members: [{ user_id: 'u-lin', email: 'lin@example.test', status: 'active', role: 'member', added_at: '' }], next_cursor: null }))
      return Promise.reject(new Error(`unexpected ${url.pathname}`))
    })
    const drawer = mount(SeatDrawer, {
      attachTo: document.body,
      props: { seat: { name: 'Lin', stance: 'neutral', kind: 'human', role: '', model: null, agent: null, holder: null }, taken: [] },
      global: { plugins: [i18n] },
    })
    await flushPromises()
    const dialog = () => document.body.querySelector('[role="dialog"]') as HTMLElement
    const holders = () => [...dialog().querySelectorAll('option')].map((option) => option.textContent?.trim())
    expect(dialog().querySelector('[role="alert"]')?.textContent ?? '').toContain('The store is away.') // not a quiet list of one
    expect(holders()).toEqual(['diana@example.test (you)'])

    down = false
    ;([...dialog().querySelectorAll('button')].find((button) => button.textContent?.trim() === 'Retry') as HTMLButtonElement).click()
    await flushPromises()
    expect(dialog().querySelector('[role="alert"]')).toBeNull()
    expect(holders()).toEqual(['diana@example.test (you)', 'lin@example.test'])
    drawer.unmount()
  })

  it('refuses a name the engine writes its own lines under, and keeps the judge seat named Judge (ADFIX-5)', async () => {
    const session = useSession()
    session.me = { userId: 'u-host', email: 'diana@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]
    useDraft().ws = 'team_1'
    const open = async (name: string, stance: 'support' | 'judge') => {
      const drawer = mount(SeatDrawer, {
        attachTo: document.body,
        props: { seat: { name, stance, kind: 'claude_code', role: '', model: null, agent: null, holder: null }, taken: [] },
        global: { plugins: [i18n] },
      })
      await flushPromises()
      return drawer
    }
    const dialog = () => document.body.querySelector('[role="dialog"]') as HTMLElement
    const help = () => dialog().querySelector('#seat-name-help')?.textContent?.trim() ?? ''
    const save = () => [...dialog().querySelectorAll('button')].find((button) => button.textContent?.trim() === 'Save the seat') as HTMLButtonElement
    /** The dialog is teleported to the body: the name is typed into the page's own input. */
    const rename = async (text: string) => {
      const input = dialog().querySelector('input') as HTMLInputElement
      input.value = text
      input.dispatchEvent(new Event('input'))
      await flushPromises()
    }

    const drawer = await open('System', 'support')
    expect(help()).toBe('The engine writes its own lines under this name. Choose another.')
    expect(save().disabled).toBe(true)
    await rename('Judge') // the verdict's name on a debater
    expect(help()).not.toBe('') // still refused
    await rename('Lin')
    expect(help()).toBe('')
    expect(save().disabled).toBe(false)
    drawer.unmount()

    const judge = await open('Judge', 'judge') // the name the form gives the judge seat
    expect(help()).toBe('')
    expect(save().disabled).toBe(false)
    judge.unmount()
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
