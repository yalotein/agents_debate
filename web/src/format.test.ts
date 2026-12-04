// Relative times on the server's clock (I-095; NEW-714; design 31 section 4.14 rule 14). Every
// timestamp the server sends, a last seen, a created at, a bound at, is on the server's clock, and
// the browser's own may stand minutes from it. `when()` reads such a time against the server's
// clock, which `serverClock.ts` measures from the `Date` header of an answer, and stands on the
// browser's own until one is measured. A caller that holds a time of the browser's own (the Feishu
// page's "Checked") hands the browser's clock as `now`. The pages are j7Web.test.ts (Settings),
// j7AgentsReport.test.ts (Agents) and j9Feishu.test.ts (the Feishu page).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { absolute, when } from './format'
import { noteServerDate, resetServerClock } from './serverClock'

const SECOND = 1000
/** The browser's clock: 08:03:00. */
const NOW = Date.parse('2026-11-23T08:03:00Z')
/** The `Date` header of an answer, as a server writes it: the second, in GMT, no fraction of it. */
const header = (serverNow: number) => new Date(serverNow).toUTCString()

beforeEach(() => {
  vi.useFakeTimers()
  vi.setSystemTime(NOW)
})

afterEach(() => {
  resetServerClock()
  vi.useRealTimers()
})

describe('when()', () => {
  it("reads a server's time against the browser's own clock while no answer has said the server's", () => {
    expect(when('2026-11-23T08:02:40Z')).toBe('20 seconds ago')
  })

  it("reads it against the server's clock once an answer has, with the browser's standing 90 seconds behind", () => {
    noteServerDate(header(NOW + 90 * SECOND)) // the server's clock stands on 08:04:30
    // Last seen at 08:04:10 by the server's clock: twenty seconds ago. By the browser's own, which
    // stands on 08:03:00, that moment is more than a minute ahead still.
    expect(when('2026-11-23T08:04:10Z')).toBe('20 seconds ago')
    // A day old and more by the server's clock is its date. By the browser's it is not yet a day,
    // so where the day begins is the server's too.
    const dayOld = '2026-11-22T08:04:00Z'
    expect(when(dayOld)).toBe(absolute(dayOld, false))
    expect(when(dayOld, Date.now())).toBe('24 hours ago')
  })

  it("takes the caller's clock for a time of the browser's own", () => {
    noteServerDate(header(NOW + 90 * SECOND))
    const asked = new Date(NOW) // the Feishu page's "Checked": the moment this browser asked
    expect(when(asked, Date.now())).toBe('now')
    expect(when(asked)).toBe('1 minute ago') // read on the server's clock instead
  })
})
