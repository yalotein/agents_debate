// The server's clock, as far as the browser can know it (design 34 section 9.3 step 4; I-080).
//
// Every timestamp the server sends, a turn's deadline, an event's time, a last poll, is on the
// server's clock, and the browser's own may stand minutes from it. The API client reads the `Date`
// header of each answer (`api/client.ts`): the two are the same origin, and the server that
// answers writes its own time there (uvicorn's default header; a reverse proxy in front may write
// its host's instead, which on the accepted topology is the same host). No stream frame carries a
// time, and a stream's headers cannot be read, so the stream measures nothing.
//
// The header names the second and no fraction of it, and the server re-reads its clock once a
// second (uvicorn's default header): the offset is kept in whole seconds and the browser's own
// fraction is kept, so the room's clock turns second by second as before, on the server's seconds.
// A measure reads at worst two seconds behind the server's clock and one ahead of it.
//
// Measured at connect and again on each later answer. Between two, the server's moment is carried
// on the browser's monotonic clock (`steadyNow`, the clock the pages tick by): `performance.now()`
// moves as time does and no correction of the system's time moves it, so a browser's clock stepped
// while the page is open, by a time sync, a VM's resume or a hand's fix, moves no timer. Before
// that (wave N's whole-system review, WS-2) the offset was added to the browser's clock itself, and
// a room whose seats were all connected received no answer while its stream was healthy
// (`loadAgents` reads only for a `connected` seat), so every timer moved by the step until the
// reader posted or the stream reconnected. The next answer places the two clocks together again
// and trims what the monotonic clock drifted or, on a system that suspends it, slept through: that
// is the bound that remains, and it ends at the next answer, whatever its offset. Dated
// 2026-11-29 (the whole-system review of wave O, WS-5): until then the anchor moved only with the
// offset, and after a sleep the server's clock had moved with the browser's, so every answer found
// the offset it kept and the anchor stood: the carried moment stayed behind by the time slept
// through every later answer, until a reload or an answer more than a second slow, and with it
// every timer and every relative line. A measure that stands within a second of the kept one
// leaves the offset, being the header's own rounding: followed, it would move a clock that is
// right back and forth by a second at every answer. So an offset that moved by less than two
// seconds stays as it was, for at most a second of it; the anchor follows the browser's clock at
// every answer, so a correction of the browser's clock under that moves the carried moment by as
// much, at the answer and no sooner. Until a measure is had, the browser's clock stands in for
// the server's.
//
// The offset is plain state, not a ref: the room's clocks are worked out again at each tick
// (`useSteadyNow`, the page clock `Room.vue` holds, reads `steadyNow` every second), and a measure is
// had before the room draws.

const SECOND = 1000

/** How far the server's clock stands from the browser's, in whole seconds; 0 until a measure is had. */
let offset = 0
let measured = false
/** Where the last taken measure found the browser's clock and its monotonic one: the steady clock's anchor. */
let anchoredAt = 0
let monotonicAt = 0

/** The `Date` header of an answer, as `headers.get` gives it. None, or one that does not read,
 * measures nothing: the last measure stands. `browserNow` is the browser's clock as the answer came.
 * Every measured answer moves the anchor; the offset only when it moved by more than a second. */
export function noteServerDate(date: string | null, browserNow = Date.now()): void {
  const server = date === null ? Number.NaN : Date.parse(date)
  if (Number.isNaN(server)) return
  const found = server - Math.floor(browserNow / SECOND) * SECOND
  if (!measured || Math.abs(found - offset) > SECOND) offset = found
  anchoredAt = browserNow
  monotonicAt = performance.now()
  measured = true
}

/** The browser's clock as the pages' clocks tick by it. From the last taken measure it advances as
 * the browser's monotonic clock does, so a step of the browser's own moves it not; until one is
 * taken it is the browser's clock itself. */
export function steadyNow(): number {
  return measured ? anchoredAt + (performance.now() - monotonicAt) : Date.now()
}

/** A moment of the browser's clock, on the server's. */
export function serverTime(browserNow: number): number {
  return browserNow + offset
}

/** Now, on the server's clock. */
export function serverNow(): number {
  return serverTime(steadyNow())
}

/** What a test runs after itself: no measure, the browser's clock again. */
export function resetServerClock(): void {
  offset = 0
  measured = false
}
