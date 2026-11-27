// The turn strip's timer (R1 lenses:ADWEB-10; design 34, its Timer row): in the last minute it
// shows the time left, and it says of itself to a screen reader once at a minute left and once at
// ten seconds. The timer is no live region: between those two it keeps quiet, second by second.
import { afterEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import type { Debate, DebateEvent } from './api/debates'
import { i18n } from './i18n'
import { openTurn, type Turn } from './pages/room/live'
import TurnStrip from './pages/room/TurnStrip.vue'
import { resetRoom, NOW, sampleDebate, sampleEvents } from './testSupport/roomKit'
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

const strip = (turn: Turn | null, now: number) =>
  mount(TurnStrip, {
    props: { turn, next: [], judging: false, letters: new Map(), now, pausedBy: '' },
    global: { plugins: [i18n] },
  })
const at = (seconds: number) => NOW.getTime() + seconds * SECOND

afterEach(() => {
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
