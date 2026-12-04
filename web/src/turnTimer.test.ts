// The turn strip's timer (R1 lenses:ADWEB-10; design 34, its Timer row): in the last minute it
// shows the time left, and it says of itself to a screen reader once at a minute left and once at
// ten seconds. The timer is no live region: between those two it keeps quiet, second by second.
// At the end of the turn it says so once, and from then on it reads "Time" (I-085).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { call } from './api/client'
import type { Debate, DebateEvent } from './api/debates'
import { i18n } from './i18n'
import { openTurn, type Turn } from './pages/room/live'
import { steadyNow } from './serverClock'
import TurnStrip from './pages/room/TurnStrip.vue'
import { resetRoom, NOW, sampleDebate, sampleEvents } from './testSupport/roomKit'
import { failOnVueWarn } from './testSupport/vueWarn'
import { useRoom } from './stores/room'

const SECOND = 1000
const debate = sampleDebate() as unknown as Debate
/** A human seat's turn offered now, with `limit` seconds to its deadline. */
const offered = (limit: number, id = 't1'): Turn =>
  openTurn(debate, [
    ...(sampleEvents().slice(0, 1) as unknown as DebateEvent[]),
    {
      seq: 2, type: 'turn.offered', round: 1, seatId: 's3', at: NOW.toISOString(),
      actor: { kind: 'runner', id: null }, v: 1, debateId: 'd1',
      payload: { turnId: id, stage: 'opening', deadlineAt: new Date(NOW.getTime() + limit * SECOND).toISOString() },
    } as DebateEvent,
  ])!

// Mounted with a memory router, as web/src/roomWaiting.test.ts mounts it: the strip resolves
// RouterLink on every render (its end branch renders one), and without a router each warns.
const strip = (turn: Turn | null, now: number) =>
  mount(TurnStrip, {
    props: { turn, next: [], judging: false, letters: new Map(), now, pausedBy: '' },
    global: {
      plugins: [i18n, createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: { template: '<div />' } }] })],
    },
  })
const at = (seconds: number) => NOW.getTime() + seconds * SECOND
/** The server answers with its clock `serverNow` (its `Date` header); one answer is awaited, as the room awaits one at connect. */
const answered = async (serverNow: number) => {
  vi.stubGlobal('fetch', () => Promise.resolve(new Response('{}', { headers: { Date: new Date(serverNow).toUTCString() } })))
  await call('GET', '/ad/v1/meta')
}

// Every mount of this file is held to a console Vue never warned on (I-097, NEW-718): a warning
// printed on each render would hide the next real one.
let unwarned: () => void
beforeEach(() => {
  unwarned = failOnVueWarn()
})
afterEach(() => {
  unwarned()
  resetRoom()
})

describe("the turn strip's timer", () => {
  it('shows the time left from a minute, in the warning colour from ten seconds, and "Ending" from thirty', async () => {
    setActivePinia(createPinia())
    useRoom().debate = debate
    const view = strip(offered(900), at(0))
    const text = () => (view.element.textContent ?? '').replace(/\s+/g, ' ').trim()

    expect(text()).toContain('00:00 / 15:00')
    expect(text()).not.toContain('left')

    await view.setProps({ now: at(840) }) // a minute left
    expect(text()).toContain('01:00 left')
    expect(view.get('.timer .label:not(.inline-flex)').classes()).not.toContain('soon')

    await view.setProps({ now: at(870) }) // thirty seconds left
    expect(text()).toContain('00:30 left')
    expect(text()).toContain('Ending')

    await view.setProps({ now: at(890) }) // ten seconds left
    expect(text()).toContain('00:10 left')
    expect(view.get('.timer .label:not(.inline-flex)').classes()).toContain('soon')
  })

  it('says a minute left and ten seconds left once each, and nothing else', async () => {
    setActivePinia(createPinia())
    useRoom().debate = debate
    const view = strip(offered(900), at(0))
    const said = () => view.get('[data-testid="timer-said"]').text()

    expect(said()).toBe('') // a turn that opens with its time ahead of it says nothing
    await view.setProps({ now: at(840) })
    expect(said()).toBe('One minute left in this turn.')
    for (const seconds of [841, 850, 870, 880, 889]) {
      await view.setProps({ now: at(seconds) })
      expect(said()).toBe('One minute left in this turn.') // the same words: nothing new to read
    }
    await view.setProps({ now: at(890) })
    expect(said()).toBe('Ten seconds left in this turn.')
    await view.setProps({ now: at(899) })
    expect(said()).toBe('Ten seconds left in this turn.')
  })

  it('says nothing when the timer is not shown, and starts again with the next turn', async () => {
    setActivePinia(createPinia())
    useRoom().debate = debate
    const view = strip(null, at(0))
    expect(view.find('[aria-live="polite"][data-testid="timer-said"]').exists()).toBe(true)
    expect(view.get('[data-testid="timer-said"]').text()).toBe('')

    await view.setProps({ turn: offered(900), now: at(840) })
    // A turn first shown with a minute left: the strip saw no mark crossed (ADFIX-2-3).
    expect(view.get('[data-testid="timer-said"]').text()).toBe('')
    await view.setProps({ now: at(890) })
    expect(view.get('[data-testid="timer-said"]').text()).toBe('Ten seconds left in this turn.') // a mark crossed on screen is said

    await view.setProps({ turn: offered(900, 't2'), now: at(0) }) // another turn, its time ahead of it
    expect(view.get('[data-testid="timer-said"]').text()).toBe('')
    await view.setProps({ now: at(840) })
    expect(view.get('[data-testid="timer-said"]').text()).toBe('One minute left in this turn.')
  })

  it('says nothing of a turn that comes to a mounted strip inside its last minute, and the marks it then crosses', async () => {
    setActivePinia(createPinia())
    useRoom().debate = debate
    // A stream back after a drop, or a catch-up after a gap: the strip had a turn with two minutes
    // left, and the next turn it is shown already has 45 seconds left.
    const view = strip(offered(300), at(180))
    const said = () => view.get('[data-testid="timer-said"]').text()
    await view.setProps({ turn: offered(900, 't2'), now: at(855) })
    expect(said()).toBe('')
    await view.setProps({ now: at(856) })
    expect(said()).toBe('')
    await view.setProps({ now: at(890) })
    expect(said()).toBe('Ten seconds left in this turn.')

    // A turn that comes to the strip with time ahead of it says the minute when it reaches it, even
    // when it is first shown with exactly the time the last turn had left.
    await view.setProps({ turn: offered(300, 't3'), now: at(180) })
    expect(said()).toBe('')
    await view.setProps({ turn: offered(300, 't4'), now: at(239) }) // as t3 has here: 61 seconds
    expect(said()).toBe('')
    await view.setProps({ now: at(240) })
    expect(said()).toBe('One minute left in this turn.')
  })

  it('says nothing at its first tick when the page opens inside the last minute, and the marks it then crosses', async () => {
    setActivePinia(createPinia())
    useRoom().debate = debate
    // Opened with 45 seconds of the turn left: the minute mark was crossed before this strip
    // showed the timer, so its first tick is no news.
    const opened = strip(offered(900), at(855))
    const said = () => opened.get('[data-testid="timer-said"]').text()
    expect(said()).toBe('')
    await opened.setProps({ now: at(856) })
    expect(said()).toBe('') // not "One minute left": 44 seconds are
    await opened.setProps({ now: at(875) })
    expect(said()).toBe('')
    await opened.setProps({ now: at(890) })
    expect(said()).toBe('Ten seconds left in this turn.') // a mark crossed on screen is said

    // Opened with a minute and a half left: the minute is crossed on screen, and said.
    const earlier = strip(offered(900), at(750))
    await earlier.setProps({ now: at(839) })
    expect(earlier.get('[data-testid="timer-said"]').text()).toBe('')
    await earlier.setProps({ now: at(840) })
    expect(earlier.get('[data-testid="timer-said"]').text()).toBe('One minute left in this turn.')
  })
})

// The end of the turn (I-085; design 34, its Timer row: announced at 60 seconds, at 10 seconds and
// at the end, and "TIME" over the limit). The strip said the two marks and then nothing, and showed
// no "Time": a screen-reader user was left with ten seconds and no end.
describe('the end of the turn', () => {
  /** Every text the live region was written to: one write is one announcement. */
  const heard = (view: ReturnType<typeof strip>) => {
    const texts: string[] = []
    const region = view.get('[data-testid="timer-said"]').element
    new MutationObserver(() => { texts.push(region.textContent ?? '') }).observe(region, { characterData: true, childList: true, subtree: true })
    return texts
  }
  const ONCE = ['One minute left in this turn.', 'Ten seconds left in this turn.', 'Time is up for this turn.']

  it('says the end of the turn once, and nothing twice over a whole turn', async () => {
    setActivePinia(createPinia())
    useRoom().debate = debate
    const view = strip(offered(900), at(0))
    const said = () => view.get('[data-testid="timer-said"]').text()
    const texts = heard(view)

    for (let seconds = 1; seconds <= 930; seconds++) await view.setProps({ now: at(seconds) }) // the limit is at 900
    expect(texts).toEqual(ONCE)
    expect(said()).toBe('Time is up for this turn.')

    await view.setProps({ turn: offered(900, 't2'), now: at(0) }) // the next turn: the same three, once each
    texts.length = 0
    expect(said()).toBe('')
    for (let seconds = 1; seconds <= 930; seconds++) await view.setProps({ now: at(seconds) })
    expect(texts).toEqual(ONCE)
  })

  it('reads "Time" in the warning colour once the time is up, and not before', async () => {
    setActivePinia(createPinia())
    useRoom().debate = debate
    const view = strip(offered(900), at(0))
    const text = () => (view.element.textContent ?? '').replace(/\s+/g, ' ').trim()
    const timeUp = () => view.find('[data-testid="time-up"]')
    expect(text()).toContain('00:00 / 15:00')
    expect(timeUp().exists()).toBe(false)

    await view.setProps({ now: at(870) }) // thirty seconds left: under the limit
    expect(text()).toContain('00:30 left')
    expect(text()).toContain('Ending')
    expect(timeUp().exists()).toBe(false)
    await view.setProps({ now: at(899) }) // a second left: still under the limit
    expect(text()).toContain('00:01 left')
    expect(timeUp().exists()).toBe(false)

    await view.setProps({ now: at(900) }) // the limit: nothing is left
    expect(timeUp().text()).toBe('Time')
    expect(timeUp().classes()).toContain('soon') // the warning colour, as the last ten seconds
    expect(text()).toContain('15:00 / 15:00')
    expect(text()).not.toContain('left')
    expect(text()).not.toContain('Ending')
    await view.setProps({ now: at(930) }) // over the limit
    expect(timeUp().text()).toBe('Time')

    await view.setProps({ turn: offered(900, 't2'), now: at(0) }) // the next turn starts with its time ahead of it
    expect(timeUp().exists()).toBe(false)
    expect(text()).toContain('00:00 / 15:00')
  })

  it('says nothing of a turn first shown with its time up, and of a jump to the end the end alone', async () => {
    setActivePinia(createPinia())
    useRoom().debate = debate
    // Opened with the turn already past its limit: "Time" is shown, and the end is no news (ADWEB-21).
    const opened = strip(offered(900), at(900))
    expect(opened.get('[data-testid="time-up"]').text()).toBe('Time')
    expect(opened.get('[data-testid="timer-said"]').text()).toBe('')
    await opened.setProps({ now: at(901) })
    expect(opened.get('[data-testid="timer-said"]').text()).toBe('')

    // A catch-up after a gap, from thirty seconds left straight to the limit: the end is said, and
    // not the ten seconds that were crossed with it.
    const jumped = strip(offered(900), at(0))
    const texts = heard(jumped)
    await jumped.setProps({ now: at(870) })
    expect(texts).toEqual(['One minute left in this turn.'])
    await jumped.setProps({ now: at(900) })
    expect(texts).toEqual(['One minute left in this turn.', 'Time is up for this turn.'])
    await jumped.setProps({ now: at(901) })
    expect(texts).toEqual(['One minute left in this turn.', 'Time is up for this turn.'])
  })
})

// The timer on the server's clock (I-080; NEW-557; design 34 section 9.3 step 4). A deadline and
// the turn's `at` are the server's time, and the browser's own clock may stand minutes from it: two
// minutes behind, the strip still showed time left after the server closed the turn. The offset
// between the two clocks is measured from the `Date` header of an answer, which the API client
// reads (`api/client.ts`, serverClock.ts): at connect and again on each later answer; between two,
// the room's tick is carried on the browser's monotonic clock, so a correction of the browser's own
// moves no timer (WS-2).
describe("the timer on the server's clock (I-080)", () => {
  const opened = () => {
    setActivePinia(createPinia())
    useRoom().debate = debate
  }

  it('shows the time used, the time left and the end as the server counts them, with the browser 90 seconds behind', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(NOW) // the browser's clock: 90 seconds behind the server's
    await answered(at(90)) // an answer at connect, with the server's clock on it
    opened()
    const view = strip(offered(900), at(0))
    const text = () => (view.element.textContent ?? '').replace(/\s+/g, ' ').trim()
    const said = () => view.get('[data-testid="timer-said"]').text()
    expect(text()).toContain('01:30 / 15:00') // the turn opened at NOW by the server's clock, 90 seconds ago
    expect(said()).toBe('')

    await view.setProps({ now: at(750) }) // 840 by the server's clock: a minute left
    expect(text()).toContain('01:00 left')
    expect(text()).toContain('14:00 / 15:00')
    expect(said()).toBe('One minute left in this turn.')

    await view.setProps({ now: at(780) }) // 870: thirty seconds left
    expect(text()).toContain('00:30 left')
    expect(text()).toContain('Ending')

    await view.setProps({ now: at(800) }) // 890: ten seconds left
    expect(text()).toContain('00:10 left')
    expect(view.get('.timer .label:not(.inline-flex)').classes()).toContain('soon')
    expect(said()).toBe('Ten seconds left in this turn.')

    await view.setProps({ now: at(810) }) // 900 by the server's clock: the limit, while the browser's own says 90 seconds are left
    expect(view.get('[data-testid="time-up"]').text()).toBe('Time')
    expect(text()).toContain('15:00 / 15:00')
    expect(text()).not.toContain('left')
    expect(said()).toBe('Time is up for this turn.')

    await view.setProps({ now: at(840) }) // the browser's own reaches a minute left: the server closed the turn 30 seconds ago
    expect(view.get('[data-testid="time-up"]').text()).toBe('Time')
    expect(said()).toBe('Time is up for this turn.')
  })

  it('reads a tick that a correction of the browser\'s clock does not move, and follows a later answer', async () => {
    vi.useFakeTimers({ toFake: ['Date'] }) // the monotonic clock is the real one: no time passes in this case
    vi.setSystemTime(at(750)) // the browser's clock; the server's stands 90 seconds ahead of it
    await answered(at(840))
    opened()
    const view = strip(offered(900), steadyNow()) // the room's tick, as Room.vue reads it
    const text = () => (view.element.textContent ?? '').replace(/\s+/g, ' ').trim()
    expect(text()).toContain('01:00 left')

    // The browser's clock is set 84 seconds forward (the server's stands still): the room's tick is
    // carried on the clock that does not step, so until another answer comes the timer reads what it
    // did, and not the turn over (WS-2).
    vi.setSystemTime(at(834))
    await view.setProps({ now: steadyNow() })
    expect(view.find('[data-testid="time-up"]').exists()).toBe(false)
    expect(text()).toContain('01:00 left')

    await answered(at(840)) // a later answer: the server's clock now stands 6 seconds ahead of the browser's
    await view.setProps({ now: at(835) }) // the next tick
    expect(view.find('[data-testid="time-up"]').exists()).toBe(false)
    expect(text()).toContain('14:01 / 15:00') // one second on: 59 seconds left, on the server's clock
    expect(text()).toContain('00:59 left')
  })
})
