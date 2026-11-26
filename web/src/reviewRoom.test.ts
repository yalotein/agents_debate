// Wave J review fixes in the room and the shell: the stream a server gate refuses (J.8 FRONTEND-1,
// SECURITY-3, FRONTEND-2, TRUTH-2, TRUTH-5), the catch-up card at the live end (J.8 FRONTEND-3,
// ROOM-1, RESULT-8, J.8 FRONTEND-12), the stop dialog (J.8 FRONTEND-6), the permalink (J.8
// FRONTEND-7), the text-size radio items (J.8 FRONTEND-11), the room's Memory tab (J.1 FRONTEND-4,
// ROOM-5) and the bottom tab bar in a room (ROOM-3, ROOM-7).
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import App from './App.vue'
import { ApiError } from './api/client'
import { i18n, setLang } from './i18n'
import CatchUpCard from './pages/room/CatchUpCard.vue'
import {
  dialogButtons,
  dialogText,
  drawScroller,
  FakeSource,
  mountRoom,
  NOW,
  ok,
  openOverflowMenu,
  resetRoom,
  sampleDebate,
  storedEvent,
} from './testSupport/roomKit'
import { BACKOFF, lostAccess } from './pages/room/reconnect'
import { router as appRouter } from './router'
import { useSession } from './stores/session'

type Wrapper = Awaited<ReturnType<typeof mountRoom>>['wrapper']
const barButton = (wrapper: Wrapper, label: string) =>
  wrapper.findAll('.bar-controls button').find((button) => button.text().trim() === label)
const dialogButton = (label: string) =>
  dialogButtons().find((button) => button.textContent?.trim() === label) as HTMLButtonElement | undefined
const form = () => document.body.querySelector('[data-testid="room-signin-form"]')
const chip = (wrapper: Wrapper) => wrapper.get('[data-testid="connection"]').text()
const flush = async () => {
  await flushPromises()
  await flushPromises()
}

async function signIn() {
  const input = document.body.querySelector('[data-testid="room-signin-password"]') as HTMLInputElement
  input.value = 'correct-horse-battery'
  input.dispatchEvent(new Event('input'))
  await flush()
  form()!.dispatchEvent(new Event('submit'))
  await flush()
}

beforeEach(() => {
  setActivePinia(createPinia())
  FakeSource.instances = []
  FakeSource.latest = null
  vi.stubGlobal('EventSource', FakeSource)
  vi.stubGlobal('scrollTo', vi.fn())
  Object.defineProperty(navigator, 'clipboard', { value: { writeText: vi.fn().mockResolvedValue(undefined) }, configurable: true })
})

afterEach(resetRoom)

describe('a stream the server refuses for good (design 34 section 9.6)', () => {
  const refusedGet = (answer: () => Response | null) => ({
    onFetch: (method: string, path: string) => (method === 'GET' && path.endsWith('/debates/d1') ? answer() : null),
  })
  const unauthorized = () => ok({ error: { code: 'UNAUTHORIZED', message: 'Session ended' } }, 401)

  it('the gate call is one plain read, and only a refusal of the reader is a refusal', () => {
    expect(lostAccess(new ApiError('WORKSPACE_NOT_AVAILABLE', 'Gone', 404))).toBe(true)
    expect(lostAccess(new ApiError('FORBIDDEN', 'No', 403))).toBe(true)
    expect(lostAccess(new ApiError('RATE_LIMITED', 'Wait', 429))).toBe(false)
    expect(lostAccess(new ApiError('INTERNAL_ERROR', 'Down', 503))).toBe(false)
    expect(BACKOFF.at(-1)).toBe(15)
  })

  it('a 401 opens the sign-in dialog over the room and nothing is retried behind it', async () => {
    let refused = false
    const { wrapper } = await mountRoom(refusedGet(() => (refused ? unauthorized() : null)))
    FakeSource.latest?.open()
    await flush()
    refused = true
    const streams = FakeSource.instances.length
    FakeSource.latest?.drop(true)
    await flush()
    expect(form()).not.toBeNull()
    expect(FakeSource.instances.length).toBe(streams)
    expect(chip(wrapper)).not.toBe('Connected')
    expect(barButton(wrapper, 'Pause')!.attributes('disabled')).toBeDefined()
  })

  it('a 404 (a lost membership, a deleted debate) takes the reader to the permission block', async () => {
    let refused = false
    const { router } = await mountRoom(
      refusedGet(() => (refused ? ok({ error: { code: 'WORKSPACE_NOT_AVAILABLE', message: 'Gone' } }, 404) : null)),
    )
    FakeSource.latest?.open()
    await flush()
    refused = true
    const streams = FakeSource.instances.length
    FakeSource.latest?.drop(true)
    await flush()
    await flush()
    expect(router.currentRoute.value.path).toBe('/not-found')
    expect(form()).toBeNull()
    expect(FakeSource.instances.length).toBe(streams)
  })

  it('a server that is down, restarting or limiting keeps the back-off and opens no dialog', async () => {
    let down = false
    await mountRoom(refusedGet(() => (down ? ok({ error: { code: 'INTERNAL_ERROR', message: 'Restarting' } }, 503) : null)))
    FakeSource.latest?.open()
    await flush()
    down = true
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    vi.setSystemTime(NOW)
    const streams = FakeSource.instances.length
    FakeSource.latest?.drop(true)
    await flush()
    expect(form()).toBeNull()
    expect(FakeSource.instances.length).toBe(streams) // not at once: after the first step
    vi.advanceTimersByTime(BACKOFF[0] * 1.5 * 1000)
    await flush()
    expect(FakeSource.instances.length).toBe(streams + 1)
  })
})

describe('the in-room sign-in dialog', () => {
  it('Cancel leaves the room locked and saying it lost the stream; the chip never reads Connected', async () => {
    const { wrapper } = await mountRoom()
    FakeSource.latest?.open()
    await flush()
    expect(chip(wrapper)).toBe('Connected')
    FakeSource.latest?.emit('reset', { reason: 'auth' })
    await flush()
    expect(chip(wrapper)).not.toBe('Connected') // the dialog opens over a room that is already locked
    dialogButton('Cancel')!.click()
    await flush()
    expect(form()).toBeNull()
    expect(chip(wrapper)).toBe('Reconnecting (0)')
    expect(wrapper.text()).toContain('Connection lost at')
    expect(barButton(wrapper, 'Pause')!.attributes('disabled')).toBeDefined()
    expect(barButton(wrapper, 'Stop')!.attributes('disabled')).toBeDefined()
    expect(wrapper.get('.dock button[type="submit"]').attributes('disabled')).toBeDefined()
  })

  it('a member removed from the workspace who signs in again reaches the permission block, not a reconnect loop', async () => {
    const { router } = await mountRoom({
      role: 'member',
      onFetch: (method, path) => {
        if (method === 'POST' && path.endsWith('/auth/session')) {
          return ok({ user_id: 'u-host', email: 'u-host@example.test', expires_at: '2026-12-01T00:00:00Z' })
        }
        if (method === 'GET' && path.endsWith('/workspaces')) return ok({ workspaces: [] })
        return null
      },
    })
    FakeSource.latest?.open()
    await flush()
    const streams = FakeSource.instances.length
    FakeSource.latest?.emit('reset', { reason: 'auth' })
    await flush()
    await signIn()
    expect(router.currentRoute.value.path).toBe('/not-found')
    expect(FakeSource.instances.length).toBe(streams)
  })
})

describe('the room as a late joiner and a reader opens it', () => {
  for (const layout of ['desk', 'phone'] as const) {
    it(`the catch-up card is pinned with the turn strip, where the room (${layout}) opens at the live end`, async () => {
      const scroll = drawScroller(layout, { extent: 1400, view: 400 })
      const { wrapper } = await mountRoom({ narrow: layout === 'phone' })
      FakeSource.latest?.open()
      await flush()
      // Opened at the live end (design 34 section 9.3.2): in the column layout the band is scrolled
      // and the window is not; below that the window is scrolled and the band is no scroller.
      expect(scroll.top).toBe(layout === 'desk' ? 1000 : 1400 - window.innerHeight)
      expect(vi.mocked(window.scrollTo).mock.calls.length > 0).toBe(layout === 'phone')
      expect(wrapper.find('.sticky-strip [data-testid="catchup-card"]').exists()).toBe(true)
      // Below the column layout the strip is sticky over the page; in it the strip is a band of the
      // column (its rules are in the stylesheet the page imports), and the band under it is what
      // scrolls.
      const style = readFileSync(join(__dirname, 'pages/room/Room.vue'), 'utf8')
      expect(style).toMatch(/\.sticky-strip \{ position: sticky/)
      expect(readFileSync(join(__dirname, 'pages/room/columnLayout.css'), 'utf8')).toMatch(/\.room\.in-column \.band \{[^}]*overflow-y: auto/)
      expect(wrapper.get('.room').classes().includes('in-column')).toBe(layout === 'desk')
    })
  }

  it('the card carries its counts with the catalogue\'s own punctuation', () => {
    const summary = { rounds: 2, speeches: 5, claims: 3, open: 1, contested: 2, unanswered: 1, messages: 1 }
    const english = mount(CatchUpCard, { props: { elapsed: 600, summary }, global: { plugins: [i18n] } })
    expect(english.get('[data-testid="catchup-counts"]').text().replace(/\s+/g, ' ')).toBe(
      'Rounds: 2 · Speeches: 5 · Claims: 3 (Open 1 · Contested 2 · Unanswered 1) · Messages: 1',
    )
    setLang('zh')
    const chinese = mount(CatchUpCard, { props: { elapsed: 600, summary }, global: { plugins: [i18n] } })
    expect(chinese.get('[data-testid="catchup-counts"]').text().replace(/\s+/g, ' ')).toBe(
      '轮次：2 · 发言 5 次 · 主张：3（未经质询 1 · 有争议 2 · 未答辩 1） · 插话：1',
    )
    const template = readFileSync(join(__dirname, 'pages/room/CatchUpCard.vue'), 'utf8').split('<template>')[1]
    expect(template).not.toMatch(/>\s*\(/) // no punctuation typed around the catalogue's words
    expect(template).not.toMatch(/\)\s*</)
  })

  it('a speech link to a room whose debate has ended opens the transcript on that speech', async () => {
    const { router } = await mountRoom({
      query: { speech: '3' },
      onFetch: (method, path) => (method === 'GET' && path.endsWith('/debates/d1') ? ok({ ...sampleDebate(), status: 'completed' }) : null),
    })
    await flush()
    expect(router.currentRoute.value.path).toBe('/w/team_1/debates/d1/transcript')
    expect(router.currentRoute.value.query).toEqual({ speech: '3' })
  })
})

describe('the stop dialog', () => {
  it('asks its plain question again when the debate is resumed under it', async () => {
    let status = 'paused'
    const { wrapper } = await mountRoom({
      onFetch: (method, path) => (method === 'GET' && path.endsWith('/debates/d1') ? ok({ ...sampleDebate(), status }) : null),
    })
    FakeSource.latest?.open()
    await flush()
    await barButton(wrapper, 'Stop')!.trigger('click')
    await flush()
    expect(dialogText()).toContain('The speech in progress is cut off.')

    status = 'running' // another host resumes while the question is open
    FakeSource.latest?.emit('control.resumed', storedEvent(5, 'control.resumed'))
    await flush()
    expect(dialogText()).not.toContain('This debate was paused while this dialog was open.')
    expect(dialogText()).toContain('The speech in progress is cut off.')
    expect(dialogButton('Stop')!.disabled).toBe(false)
  })
})

describe('the room\'s panels and menu', () => {
  it('where one column is shown at a time, the composer goes with the stream and a ledger tab has the screen', async () => {
    const { wrapper } = await mountRoom()
    FakeSource.latest?.open()
    await flush()
    const dock = wrapper.get('.dock')
    const stream = wrapper.get('.stream-col')
    expect(dock.classes()).not.toContain('hidden_small')
    expect(stream.classes()).not.toContain('hidden_small')
    await wrapper.get('.switch button:nth-child(2)').trigger('click') // the ledger
    await flush()
    expect(stream.classes()).toContain('hidden_small')
    expect(dock.classes()).toContain('hidden_small') // not pinned over the tab's list (design 32 line 324)
    await wrapper.get('.switch button:nth-child(1)').trigger('click') // back to the stream
    await flush()
    expect(dock.classes()).not.toContain('hidden_small')
    expect(dock.find('form').exists()).toBe(true) // the same composer: nothing typed is lost
  })

  it('the text sizes are radio items that say which one is set', async () => {
    const { wrapper } = await mountRoom()
    const sizes = (await openOverflowMenu(wrapper)).filter((item) => item.dataset.testid?.startsWith('menu-size-'))
    expect(sizes).toHaveLength(3)
    expect(sizes.map((item) => item.getAttribute('role'))).toEqual(['menuitemradio', 'menuitemradio', 'menuitemradio'])
    expect(sizes.map((item) => item.getAttribute('aria-checked'))).toEqual(['true', 'false', 'false'])
  })

  it('the Memory tab of the room offers no publish button, and names the command without an alternative', async () => {
    const { wrapper } = await mountRoom()
    FakeSource.latest?.open()
    await flush()
    await wrapper.get('.switch button:nth-child(2)').trigger('click')
    await flush()
    await wrapper.findAll('[role="tab"]').find((tab) => tab.text() === 'Memory')!.trigger('click')
    await flush()
    const panel = wrapper.get('[data-testid="memory-tab-shell"]')
    expect(panel.text()).toContain('Nothing is published until the debate ends.')
    expect(panel.findAll('button').filter((button) => /Publish/.test(button.text()))).toHaveLength(0)
    expect(panel.get('[data-testid="workbench-cli-hint"]').text()).toMatch(/^Command: am /)
    expect(panel.text()).not.toContain('Or run:')
  })
})

describe('the shell in a room', () => {
  it('the room route is marked, and the shell draws its bottom tab bar on every page but a room', async () => {
    expect(appRouter.getRoutes().find((record) => record.path === '/w/:ws/debates/:id/room')?.meta.room).toBe(true)
    const session = useSession()
    session.me = { userId: 'u-host', email: 'u-host@example.test', authMethod: 'session', keyKind: null }
    vi.stubGlobal('fetch', () => Promise.reject(new TypeError('Failed to fetch')))
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/room', component: { template: '<div />' }, meta: { room: true } },
        { path: '/w', component: { template: '<div />' } },
        { path: '/account/keys', component: { template: '<div />' } },
        { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
      ],
    })
    const shell = mount(App, { global: { plugins: [i18n, router] } })
    await router.push('/w')
    await flush()
    expect(shell.find('nav.bottom').exists()).toBe(true)
    await router.push('/room')
    await flush()
    expect(shell.find('nav.bottom').exists()).toBe(false)
    shell.unmount()
  })
})
