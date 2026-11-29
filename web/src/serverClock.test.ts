// The server's clock as the browser knows it (I-080; NEW-557; design 34 section 9.3 step 4): every
// timestamp the server sends is on the server's clock, and the browser's own may stand minutes
// from it. The offset between the two is measured from the `Date` header of an answer, which the
// API client reads (`api/client.ts`): at connect and again on each later answer. Until one is
// measured, the browser's clock stands in. Between two answers the server's moment is carried on
// the browser's monotonic clock (`steadyNow`, the room's tick): a browser's clock corrected while
// the page is open moves no timer (WS-2), and the next answer places the two clocks together again,
// after a step of the browser's clock or a sleep of the system's (WS-5).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { call } from './api/client'
import { noteServerDate, resetServerClock, serverNow, serverTime, steadyNow } from './serverClock'

/** A quarter of a second past the minute: the browser's own fraction of a second. */
const NOW = Date.parse('2026-11-23T08:03:00.250Z')
/** The header as the server writes it: the second, in GMT, and no fraction of it. */
const header = (serverTimeMs: number) => new Date(serverTimeMs).toUTCString()

beforeEach(() => {
  vi.useFakeTimers()
  vi.setSystemTime(NOW)
})

afterEach(() => {
  resetServerClock()
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('the server clock', () => {
  it('is the browser\'s own clock until an answer is measured', () => {
    expect(serverNow()).toBe(NOW)
    expect(serverTime(NOW + 5000)).toBe(NOW + 5000)
    expect(steadyNow()).toBe(NOW) // and the room ticks by it
    expect(Date.parse(header(NOW))).toBe(NOW - 250) // what a header gives: no fraction
  })

  it('is measured from the Date header of an answer, in whole seconds, keeping the browser\'s fraction of a second', () => {
    noteServerDate(header(NOW + 90_000)) // the browser stands 90 seconds behind the server
    expect(serverNow()).toBe(NOW + 90_000)
    expect(serverNow() % 1000).toBe(250)
    vi.advanceTimersByTime(1000) // a second passes, on both clocks
    expect(serverNow()).toBe(NOW + 91_000)
    expect(serverTime(NOW + 1000)).toBe(NOW + 91_000)
  })

  it('is measured at the client\'s first answer, and again on a later one', async () => {
    // The server's clock stands on its own; `ahead` is how far it stands from the browser's.
    let ahead = 90_000
    vi.stubGlobal('fetch', () => Promise.resolve(new Response('{}', { headers: { Date: header(Date.now() + ahead) } })))
    expect(serverNow()).toBe(NOW) // nothing answered yet
    await call('GET', '/ad/v1/meta')
    expect(serverNow()).toBe(NOW + 90_000)

    // The browser's clock is corrected while the page is open (it was 85 seconds slow): the next
    // answer says where the server's clock stands from it now. Until it comes, the server's moment
    // is carried on the clock that does not step, and the correction moves nothing.
    vi.setSystemTime(NOW + 85_000)
    expect(serverNow()).toBe(NOW + 90_000) // not 175 seconds: the server's clock did not move
    ahead = 5_000
    await call('GET', '/ad/v1/meta')
    expect(serverNow() - Date.now()).toBe(5_000)
    expect(serverNow()).toBe(NOW + 90_000)
  })

  it('carries the server\'s moment on the clock that does not step, so a correction of the browser\'s clock moves no timer until the next answer', () => {
    noteServerDate(header(NOW + 90_000))
    vi.advanceTimersByTime(5000) // five seconds pass, on both clocks
    expect(steadyNow()).toBe(NOW + 5000) // the room's tick
    expect(serverNow()).toBe(NOW + 95_000)

    // The browser's clock is corrected: two minutes forward, while the server's stands still. The
    // tick keeps the time it had, so every timer read against it keeps its own.
    vi.setSystemTime(NOW + 125_000)
    expect(steadyNow()).toBe(NOW + 5000)
    expect(serverNow()).toBe(NOW + 95_000)
    vi.advanceTimersByTime(1000)
    expect(serverNow()).toBe(NOW + 96_000)

    vi.setSystemTime(NOW - 120_000) // and two minutes back: a fresh turn would have read 0:00 for two minutes
    expect(steadyNow()).toBe(NOW + 6000)
    expect(serverNow()).toBe(NOW + 96_000)

    // The next answer places the two clocks together again: the server's time where it was.
    noteServerDate(header(NOW + 96_000))
    expect(serverNow()).toBe(NOW + 96_000)
    expect(serverNow() - Date.now()).toBe(216_000) // the offset the corrected browser's clock needs
    vi.advanceTimersByTime(1000)
    expect(serverNow()).toBe(NOW + 97_000)
  })

  it('keeps its measure through a later answer that differs by the header\'s own second, and follows one further than that', () => {
    noteServerDate(header(NOW + 90_000))
    noteServerDate(header(NOW + 91_000)) // the server answered in the next second of its clock
    expect(serverNow()).toBe(NOW + 90_000) // not 91: the header rounds, a clock does not jump
    noteServerDate(header(NOW + 120_000))
    expect(serverNow()).toBe(NOW + 120_000)
    noteServerDate(header(NOW + 118_000))
    expect(serverNow()).toBe(NOW + 118_000)
  })

  it('is placed on the browser\'s clock again by the first answer after a sleep, its offset the same', () => {
    // A system that suspends its monotonic clock (WebKit's bug 225610, on Darwin): through a sleep
    // the browser's clock and the server's move on and `performance.now()` stands still. The server's
    // clock has moved with the browser's, so the next answer finds the offset it kept (WS-5).
    noteServerDate(header(NOW + 90_000))
    vi.advanceTimersByTime(10_000) // ten seconds awake, on both clocks
    expect(serverNow()).toBe(NOW + 100_000)
    vi.setSystemTime(NOW + 3_610_000) // an hour asleep: the browser's clock moved, the monotonic one not
    expect(serverNow()).toBe(NOW + 100_000) // behind by the hour, until an answer
    noteServerDate(header(NOW + 3_700_000))
    expect(serverNow()).toBe(NOW + 3_700_000) // placed again: not an hour behind through every later answer
    vi.advanceTimersByTime(1000)
    expect(serverNow()).toBe(NOW + 3_701_000)
    expect(serverTime(NOW + 3_611_000)).toBe(NOW + 3_701_000) // the offset it kept: 90 seconds
  })

  it('measures nothing from an answer without a Date header, or with one that does not read', () => {
    noteServerDate(null)
    expect(serverNow()).toBe(NOW)
    noteServerDate('not a date')
    expect(serverNow()).toBe(NOW)
    noteServerDate(header(NOW + 90_000))
    noteServerDate(null)
    noteServerDate('not a date')
    expect(serverNow()).toBe(NOW + 90_000) // the last good measure stands
  })

  it('is measured again by an answer the server refused, as by one it took', async () => {
    vi.stubGlobal('fetch', () => Promise.resolve(new Response('', { status: 409, headers: { Date: header(NOW + 90_000) } })))
    await expect(call('GET', '/ad/v1/meta')).rejects.toMatchObject({ status: 409 })
    expect(serverNow()).toBe(NOW + 90_000)
  })
})
