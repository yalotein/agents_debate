// One page's clock: the browser's as its monotonic one carries it (`steadyNow`, `serverClock.ts`),
// read again each second while the page lives and no more once it is gone (design 34 section 9.3
// step 4; the whole-system review's WS-2). A step of the system's time moves it not, so it moves no
// relative time on the page before the page's next answer, which places it again (wave O's
// whole-system review, WS-5: at every answer, after a sleep too).
//
// The ref holds the browser's clock, not the server's moment: the offset between the two is measured
// by the answers, after a page's clock starts, so a ref filled with the server's moment at setup would
// hold the clock as it was before the first measure. A helper that holds a server timestamp against it
// reads it on the server's as it is drawn (`when(at, serverTime(now))`; `format.ts`).
//
// The room, Settings, Keys, the bindings, Agents, Agent and the Feishu page hold it: a page that draws
// a relative time has this one thing to call.
import { onScopeDispose, ref, type Ref } from 'vue'
import { steadyNow } from './serverClock'

/** The browser's clock as its monotonic one carries it, read again each second while the caller's
 * scope lives (a page's, from its setup); the interval is cleared when the scope ends. */
export function useSteadyNow(): Ref<number> {
  const now = ref(steadyNow())
  const tick = setInterval(() => (now.value = steadyNow()), 1000)
  onScopeDispose(() => clearInterval(tick))
  return now
}
