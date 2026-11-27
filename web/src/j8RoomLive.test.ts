// Row J.8 (NEW-278), the room's chrome: the overflow menu (the 390 layout of design 32 section 7.5),
// the stop dialog that follows the room (design 34 section 9.4), and the sign-in dialog over the room
// instead of a redirect (design 34 section 9.6). Every room mount also fails on any "[Vue warn]".
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { prefs } from './prefs'
import { useRoom } from './stores/room'
import { failOnVueWarn } from './testSupport/vueWarn'
import {
  dialogButtons, dialogText, FakeSource, mountRoom, ok, openOverflowMenu, overflowItems, resetRoom,
  sampleDebate, storedEvent,
} from './testSupport/roomKit'

const barButton = (wrapper: Awaited<ReturnType<typeof mountRoom>>['wrapper'], label: string) =>
  wrapper.findAll('.bar-controls button').find((button) => button.text().trim() === label)
const openStop = async (wrapper: Awaited<ReturnType<typeof mountRoom>>['wrapper']) => {
  await barButton(wrapper, 'Stop')!.trigger('click')
  await flushPromises()
}
const stopButton = () => dialogButtons().find((button) => button.textContent?.trim() === 'Stop') as HTMLButtonElement
const cancelButton = () => dialogButtons().find((button) => button.textContent?.trim() === 'Cancel') as HTMLButtonElement

beforeEach(() => {
  FakeSource.instances = []
  FakeSource.latest = null
  vi.stubGlobal('EventSource', FakeSource)
  vi.stubGlobal('scrollTo', vi.fn())
  Object.defineProperty(navigator, 'clipboard', { value: { writeText: vi.fn().mockResolvedValue(undefined) }, configurable: true })
})

afterEach(resetRoom)

describe('the overflow menu (design 32 section 7.5)', () => {
  it('on a desktop leaves the host controls in the bar and holds the panels, Export so far and Text size', async () => {
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom()
    check()
    expect(wrapper.get('header.bar').classes()).not.toContain('narrow')
    expect(barButton(wrapper, 'Pause')).toBeDefined()
    expect(barButton(wrapper, 'Stop')).toBeDefined()
    expect(await overflowItems(wrapper)).toEqual([
      'menu-tab-people', 'menu-tab-questions', 'menu-tab-memory', 'menu-export',
      'menu-size-16', 'menu-size-18', 'menu-size-20',
    ])
  })

  it('at 390 wide carries Copy link and the host\'s Pause and Stop, which still asks first', async () => {
    const calls: string[] = []
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom({
      narrow: true,
      onFetch: (method, path) => {
        if (path.endsWith('/stop')) calls.push(`${method} ${path}`)
        return null
      },
    })
    FakeSource.latest?.open()
    await flushPromises()
    check()
    expect(wrapper.get('header.bar').classes()).toContain('narrow') // its own controls are hidden by this class
    const items = await openOverflowMenu(wrapper)
    expect(items.map((item) => item.dataset.testid)).toEqual([
      'menu-copy-link', 'menu-pause', 'menu-stop', 'menu-tab-people', 'menu-tab-questions', 'menu-tab-memory', 'menu-export',
      'menu-size-16', 'menu-size-18', 'menu-size-20',
    ])
    items.find((item) => item.dataset.testid === 'menu-stop')!.click()
    await flushPromises()
    expect(calls).toEqual([]) // the confirmation first
    expect(dialogText()).toContain('Stop this debate?')
    stopButton().click()
    await flushPromises()
    expect(calls).toEqual(['POST /ad/v1/w/team_1/debates/d1/stop'])
  })

  it('moves the controls in and out as the window changes width, and gives a participant none', async () => {
    const check = failOnVueWarn()
    const { wrapper, resize } = await mountRoom({ userId: 'u-lin', role: 'owner' })
    check()
    expect(await overflowItems(wrapper)).not.toContain('menu-stop')
    resize(true) // the window is now 390 wide: the menu is still open and changes under the reader
    await flushPromises()
    expect(wrapper.get('header.bar').classes()).toContain('narrow')
    expect(await overflowItems(wrapper)).toContain('menu-stop')
    wrapper.unmount()

    const member = await mountRoom({ narrow: true, userId: 'u-lin', role: 'member' })
    expect(await overflowItems(member.wrapper)).not.toContain('menu-stop')
    expect(await overflowItems(member.wrapper)).not.toContain('menu-pause')
  })

  it('sets the speech text size, and exports what was said so far as Markdown', async () => {
    const blobs: Blob[] = []
    URL.createObjectURL = vi.fn((blob: Blob) => {
      blobs.push(blob)
      return 'blob:room'
    })
    URL.revokeObjectURL = vi.fn()
    const clicked = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined)
    const { wrapper } = await mountRoom()
    ;(await openOverflowMenu(wrapper)).find((item) => item.dataset.testid === 'menu-size-20')!.click()
    await flushPromises()
    expect(prefs.speechSize).toBe(20)
    expect((wrapper.get('#seq-2').element as HTMLElement).style.fontSize).toBe('20px')
    ;(await openOverflowMenu(wrapper)).find((item) => item.dataset.testid === 'menu-export')!.click()
    await flushPromises()
    expect(clicked).toHaveBeenCalledTimes(1)
    expect((clicked.mock.instances[0] as HTMLAnchorElement).download).toBe('should-we-ship-j-8-2026-11-23.md')
    // The transcript so far, in the stream's order (design 32 section 7.5: "Export so far").
    expect(await blobs[0].text()).toBe(
      '# Should we ship J.8?\n\nStatus: Live\n\n## Transcript\n\n### Ana (round 1)\n\nOpening claim A1.\n\n> host: Please cite numbers.\n\n### Bot (round 2)\n\nRebutting A1.\n',
    )
  })
})

describe('the stop dialog follows the room (design 34 section 9.4)', () => {
  const dynamic = () => {
    let status = 'running'
    const calls: string[] = []
    const options = {
      calls,
      set: (next: string) => {
        status = next
      },
      onFetch: (method: string, path: string) => {
        if (path.endsWith('/debates/d1')) return ok({ ...sampleDebate(), status })
        if (path.endsWith('/stop')) calls.push(`${method} ${path}`)
        return null
      },
    }
    return options
  }

  it('asks first, and posts once; the room ends when the server says so', async () => {
    const server = dynamic()
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom(server)
    FakeSource.latest?.open()
    await flushPromises()
    check()
    await openStop(wrapper)
    expect(dialogText()).toContain('Stop this debate?')
    expect(dialogText()).toContain('Finished speeches are kept and a partial report is written.')
    expect(stopButton().disabled).toBe(false)
    stopButton().click()
    await flushPromises()
    expect(server.calls).toEqual(['POST /ad/v1/w/team_1/debates/d1/stop'])
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()

    server.set('stopped')
    FakeSource.latest?.emit('control.stop_requested', storedEvent(5, 'control.stop_requested'))
    FakeSource.latest?.emit('debate.completed', storedEvent(6, 'debate.completed'))
    await flushPromises()
    expect(barButton(wrapper, 'Stop')).toBeUndefined() // the debate has ended: no controls
  })

  it('changes its text and waits when another host pauses the debate under it, or the debate ends', async () => {
    const server = dynamic()
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom(server)
    FakeSource.latest?.open()
    await flushPromises()
    check()
    await openStop(wrapper)
    server.set('paused')
    FakeSource.latest?.emit('control.paused', storedEvent(5, 'control.paused'))
    await flushPromises()
    expect(dialogText()).toContain('This debate was paused while this dialog was open. Nothing was stopped.')
    expect(stopButton().disabled).toBe(true)

    cancelButton().click()
    await openStop(wrapper) // opened on the paused debate, it is a fresh question
    expect(dialogText()).toContain('The speech in progress is cut off.')
    expect(stopButton().disabled).toBe(false)

    server.set('stopped')
    FakeSource.latest?.emit('debate.completed', storedEvent(6, 'debate.completed'))
    await flushPromises()
    expect(dialogText()).toContain('This debate has already ended. Nothing was stopped.')
    expect(stopButton().disabled).toBe(true)
    expect(server.calls).toEqual([]) // nothing was ever sent
  })

  it('waits while the reader is disconnected, and says why', async () => {
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom()
    FakeSource.latest?.open()
    await flushPromises()
    check()
    await openStop(wrapper)
    FakeSource.latest?.drop()
    await flushPromises()
    expect(dialogText()).toContain('You are disconnected. Reconnect before stopping this debate.')
    expect(stopButton().disabled).toBe(true)
    cancelButton().click()
    await flushPromises()
    expect(barButton(wrapper, 'Stop')!.attributes('disabled')).toBeDefined() // nor from the bar
  })
})

describe('the sign-in dialog over the room (design 34 section 9.6)', () => {
  const form = () => document.body.querySelector('[data-testid="room-signin-form"]')
  async function signIn(password = 'correct-horse-battery') {
    const input = document.body.querySelector('[data-testid="room-signin-password"]') as HTMLInputElement
    input.value = password
    input.dispatchEvent(new Event('input'))
    await flushPromises()
    form()!.dispatchEvent(new Event('submit'))
    await flushPromises()
  }

  it('a reset for auth opens it over the room, not a redirect; signing in reconnects where the reader is', async () => {
    let logins = 0
    const check = failOnVueWarn()
    const { wrapper, router } = await mountRoom({
      onFetch: (method, path) => {
        if (method === 'POST' && path.endsWith('/auth/session')) {
          logins += 1
          return ok({ user_id: 'u-host', email: 'u-host@example.test', expires_at: '2026-12-01T00:00:00Z' })
        }
        return null
      },
    })
    FakeSource.latest?.open()
    await flushPromises()
    const streams = FakeSource.instances.length
    check()

    FakeSource.latest?.emit('reset', { reason: 'auth' })
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/w/team_1/debates/d1/room')
    expect(FakeSource.latest?.closed).toBe(true) // a stream the server refused is not left to retry
    expect(form()).not.toBeNull()

    await signIn()
    expect(logins).toBe(1)
    expect(form()).toBeNull()
    expect(FakeSource.instances.length).toBe(streams + 1)
    FakeSource.latest?.open()
    await flushPromises()
    expect(wrapper.get('[data-testid="restored-notice"]').text()).toBe('You were disconnected for 00:00:00. Events restored: 0')
    expect(wrapper.get('[data-testid="connection"]').text()).toBe('Connected')
  })

  it('a refused sign-in stays over the room with the error, and a 401 on a room write opens it and keeps the draft', async () => {
    let refuse = true
    const { } = await mountRoom({
      onFetch: (method, path) => {
        if (method === 'POST' && path.endsWith('/auth/session')) return refuse ? ok({ error: { code: 'INVALID_CREDENTIALS', message: 'No' } }, 401) : null
        if (method === 'POST' && path.endsWith('/interventions')) return ok({ error: { code: 'UNAUTHORIZED', message: 'Expired' } }, 401)
        return null
      },
    })
    FakeSource.latest?.open()
    await flushPromises()
    FakeSource.latest?.emit('reset', { reason: 'auth' })
    await flushPromises()
    await signIn('wrong-password')
    expect(form()).not.toBeNull()
    expect(document.body.querySelector('[role="alert"]')).not.toBeNull()

    refuse = false
    await signIn()
    FakeSource.latest?.open()
    await flushPromises()
    await useRoom().send({ key: 'k-1', body: { kind: 'comment', text: 'Keep my draft', targetSeat: null }, seq: null, error: null })
    await flushPromises()
    expect(useRoom().signedOut).toBe(true)
    expect(useRoom().pending).toHaveLength(1)
    expect(useRoom().pending[0].body.text).toBe('Keep my draft')
    expect(form()).not.toBeNull()
    expect(FakeSource.latest?.closed).toBe(true) // nothing is sent while the reader is signed out
  })

  it('lets a workspace owner who signs in again keep the host controls', async () => {
    const { wrapper } = await mountRoom({ userId: 'u-lin', role: 'owner' }) // not the creator: a host by role
    FakeSource.latest?.open()
    await flushPromises()
    expect(barButton(wrapper, 'Stop')).toBeDefined()
    FakeSource.latest?.emit('reset', { reason: 'auth' })
    await flushPromises()
    await signIn()
    FakeSource.latest?.open()
    await flushPromises()
    expect(barButton(wrapper, 'Stop')).toBeDefined()
  })
})

describe('a control the server refused, or that no event confirmed (ADWEB-1)', () => {
  const refused = (message: string) =>
    ok({ error: { code: 'DEBATE_STATE_CONFLICT', message, message_zh: message, request_id: 'req_1', details: {} } }, 409)

  it('shows a refused Pause and gives the host the controls back', async () => {
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom({
      onFetch: (method, path) => (method === 'POST' && path.endsWith('/pause') ? refused('Another host paused it first.') : null),
    })
    FakeSource.latest?.open()
    await flushPromises()
    await barButton(wrapper, 'Pause')!.trigger('click')
    await flushPromises()
    check()
    const alerts = wrapper.findAll('[role="alert"]').map((alert) => alert.text())
    expect(alerts).toEqual([expect.stringContaining('Another host paused it first.')])
    expect(barButton(wrapper, 'Pause')!.element).toHaveProperty('disabled', false)
    expect(barButton(wrapper, 'Stop')!.element).toHaveProperty('disabled', false)
  })

  it('says so when an accepted Pause is confirmed by no event in 10 seconds', async () => {
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom({
      onFetch: (method, path) => (method === 'POST' && path.endsWith('/pause') ? ok({}) : null), // accepted
    })
    FakeSource.latest?.open()
    await flushPromises()
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] }) // after the mount, which sets the clock back
    await barButton(wrapper, 'Pause')!.trigger('click')
    await vi.advanceTimersByTimeAsync(9_999)
    check()
    expect(wrapper.text()).not.toContain('No confirmation.')
    await vi.advanceTimersByTimeAsync(1)
    expect(wrapper.text()).toContain("No confirmation. The debate's state is unchanged.")
    expect(barButton(wrapper, 'Pause')!.element).toHaveProperty('disabled', false)
  })

  it('says so when the send itself is never answered: the 10 seconds start with the press (ADWEB-23)', async () => {
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom()
    FakeSource.latest?.open()
    await flushPromises()
    const settled = globalThis.fetch
    vi.stubGlobal('fetch', (url: URL, init?: RequestInit) =>
      init?.method === 'POST' && url.pathname.endsWith('/pause')
        ? new Promise<Response>(() => {}) // the send that is never answered
        : settled(url, init),
    )
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    await barButton(wrapper, 'Pause')!.trigger('click')
    await vi.advanceTimersByTimeAsync(9_999)
    check()
    expect(wrapper.text()).not.toContain('No confirmation.')
    expect(barButton(wrapper, 'Pausing')).toBeDefined() // the press is still in progress
    expect(barButton(wrapper, 'Stop')!.element).toHaveProperty('disabled', true)
    await vi.advanceTimersByTimeAsync(1)
    expect(wrapper.text()).toContain("No confirmation. The debate's state is unchanged.")
    expect(barButton(wrapper, 'Pause')!.element).toHaveProperty('disabled', false) // the controls are the host's again
    expect(barButton(wrapper, 'Stop')!.element).toHaveProperty('disabled', false)
  })
})
