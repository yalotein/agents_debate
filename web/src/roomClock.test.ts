// The room's clocks on the server's clock (I-080; NEW-557; design 34 section 9.3, steps 3 and 4).
// Every timestamp the room reads is the server's, and the browser's own clock may stand minutes
// from it. The offset between the two is measured from the `Date` header of the room's answers,
// which the API client reads (`api/client.ts`, serverClock.ts). Here every answer says the server
// stands 90 seconds ahead of the browser, so the room at connect reads the server's time in the
// catch-up card's "You joined at", in the time the debate has run, in a connected agent's "last
// seen" and in the turn's timer. With no answer carrying the header, the browser's clock stands in.
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { FakeSource, mountRoom, NOW, resetRoom, sampleEvents } from './testSupport/roomKit'
import { failOnVueWarn } from './testSupport/vueWarn'

/** The server's clock stands 90 seconds ahead of the browser's. */
const AHEAD = 90_000
/** The stored events of a debate whose turn is offered to the human seat now, 150 seconds to its
 * deadline: by the server's clock 60, by the browser's alone two and a half minutes. */
const offered = (): Record<string, unknown>[] => [
  sampleEvents()[0],
  {
    seq: 2, type: 'turn.offered', round: 1, seat_id: 's3', at: NOW.toISOString(),
    actor: { kind: 'runner', id: null }, v: 1, debate_id: 'd1',
    payload: { turn_id: 't1', stage: 'opening', deadline_at: new Date(NOW.getTime() + 150_000).toISOString() },
  },
]
const squash = (text: string) => text.replace(/\s+/g, ' ').trim()

beforeEach(() => {
  FakeSource.instances = []
  FakeSource.latest = null
  vi.stubGlobal('EventSource', FakeSource) // the room's stream, opened by the test
})
afterEach(resetRoom)

describe("the room's clocks on the server's clock", () => {
  it('counts the time the debate has run, and the catch-up card\'s "You joined at", from the server\'s clock', async () => {
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom({ ahead: AHEAD })
    check()
    // The debate started at 08:01:00. The browser's clock says 08:03:00 (two minutes); the server's 08:04:30.
    expect(wrapper.get('[data-testid="catchup-card"] h2').text()).toBe('You joined at 00:03:30.')
    expect(wrapper.get('[title="Time the debate has run, without pauses"]').text()).toBe('00:03:30')
  })

  it('reads a connected agent\'s "last seen" against the server\'s clock', async () => {
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom({ ahead: AHEAD })
    check()
    await wrapper.get('[data-testid="room-here"]').trigger('click')
    await flushPromises()
    // Bot last polled at 08:02:40: twenty seconds ago by the browser's clock, two minutes by the server's.
    expect(wrapper.get('[data-testid="seat-Bot"]').text()).toContain('last seen 2 minutes ago')
  })

  it('shows the turn\'s timer on the server\'s clock', async () => {
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom({ events: offered(), ahead: AHEAD })
    const timer = squash(wrapper.get('.timer').text())
    expect(timer).toContain('14:00 / 15:00') // 840 seconds used: the turn's last minute, by the server's count
    expect(timer).toContain('01:00 left')
    check()
  })

  it('shows it on the browser\'s own clock while no answer has said the server\'s', async () => {
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom({ events: offered() }) // no answer carries the server's clock
    const timer = squash(wrapper.get('.timer').text())
    expect(timer).toContain('12:30 / 15:00') // 750 seconds used by the browser's count: a minute and a half more left
    expect(timer).not.toContain('left')
    check()
  })
})
