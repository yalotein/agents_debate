// One page's clock, `useSteadyNow` (`useSteadyNow.ts`): the clock that does not step (`steadyNow`,
// `serverClock.ts`), read again each second while the page lives (design 34 section 9.3 step 4;
// WS-2; I-111). The pages that hold it each read their own line in their own test file.
import { mount } from '@vue/test-utils'
import { defineComponent, h, type Ref } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { noteServerDate, resetServerClock, steadyNow } from './serverClock'
import { useSteadyNow } from './useSteadyNow'

afterEach(() => {
  vi.useRealTimers()
  resetServerClock() // the measure of the server's clock a case made is not the next case's
})

describe('a page\'s clock', () => {
  it('is the clock that does not step, read again each second, and stops when the page goes', async () => {
    const NOW = Date.parse('2026-11-23T08:03:00Z')
    // Both of the browser's clocks are held: the server's moment is carried on the monotonic one between
    // two answers, so time passing must move both, and a step of the browser's own alone moves nothing.
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval', 'performance'] })
    vi.setSystemTime(NOW)
    noteServerDate(new Date(NOW).toUTCString()) // an answer measured the server's clock, level with the browser's
    let clock: Ref<number> | undefined
    const Page = defineComponent({
      setup() {
        clock = useSteadyNow()
        return () => h('p', clock!.value)
      },
    })
    const page = mount(Page)
    expect(clock!.value).toBe(NOW)

    await vi.advanceTimersByTimeAsync(1000) // a second passes, on both clocks
    expect(clock!.value).toBe(NOW + 1000)
    expect(page.text()).toBe(String(NOW + 1000)) // the page is drawn again with it

    vi.setSystemTime(NOW + 120_000) // the browser's clock steps two minutes forward, a time sync's
    expect(clock!.value).toBe(NOW + 1000) // the page's clock stands where time has it
    await vi.advanceTimersByTimeAsync(1000)
    expect(clock!.value).toBe(steadyNow()) // one second on: it turns as time does, not as the step did
    expect(clock!.value).toBe(NOW + 2000)

    page.unmount()
    expect(vi.getTimerCount()).toBe(0) // the clock is stopped with the page
    await vi.advanceTimersByTimeAsync(1000)
    expect(clock!.value).toBe(NOW + 2000) // and turns no more
  })
})
