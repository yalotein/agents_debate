// The room's column layout (issue I-046, finding NEW-391; design 32, its layout rules): from 1024px
// wide and 640px high, or from 768px wide and 800px high, the room is a column as high as the
// viewport under the app bar. The room bar,
// the turn strip and the composer stay where they are, and the band between them is the one that
// scrolls, split into the stream and the ledger. Here is what a unit test can see of it: the query
// and the class it keys, the band as the room's scroller and as a stop for the Tab key, the panels
// under the flag, the column's height, and what follows in the band. What the page really looks
// like is the live Check, tests/web/test_room_layout_live.py. The catch-up card through a scroll is
// in j8Room.test.ts, what a link names inside the band in roomLink.test.ts.
import { flushPromises } from '@vue/test-utils'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { setLang } from './i18n'
import { online } from './online'
import { BAND_FLOOR, COLUMN, DOCK_FLOOR } from './pages/room/columnLayout'
import { REST_MS } from './pages/room/follow'
import {
  drawScroller, FakeResizeObserver, FakeSource, mountRoom, nextFrame, resetRoom, rest, linkedLedger, sampleEvents, speech,
  stubResizeObserver, storedEvent,
} from './testSupport/roomKit'
import { failOnVueWarn } from './testSupport/vueWarn'

/** The room's styles as the page holds them: Room.vue's own block, then the stylesheet it imports
 * for the column layout (`columnLayout.css`, scoped to the page as the first is), in that order. */
const room = () =>
  readFileSync(join(__dirname, 'pages/room/Room.vue'), 'utf8') + readFileSync(join(__dirname, 'pages/room/columnLayout.css'), 'utf8')
const element = (wrapper: Awaited<ReturnType<typeof mountRoom>>['wrapper'], selector: string) =>
  wrapper.get(selector).element as HTMLElement
const card = (wrapper: Awaited<ReturnType<typeof mountRoom>>['wrapper']) =>
  wrapper.find('[data-testid="catchup-card"]').exists()

beforeEach(() => {
  setActivePinia(createPinia())
  FakeSource.instances = []
  FakeSource.latest = null
  vi.stubGlobal('EventSource', FakeSource)
  Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', { value: vi.fn(), configurable: true, writable: true })
  vi.stubGlobal('scrollTo', vi.fn())
})

afterEach(resetRoom)

describe('the column layout', () => {
  it('is keyed on one query, and the room keys what it holds on the class that query gives', () => {
    // From 1024px, with the stream and the ledger side by side, that is from 640px high; from 768px,
    // where the switch and a room bar of two rows stand in the column too, from 800px: what is left
    // for the band must be worth scrolling.
    expect(COLUMN).toBe('(min-width: 1024px) and (min-height: 640px), (min-width: 768px) and (min-height: 800px)')
    // There the room is a column and its band is the one that scrolls; below that the page scrolls
    // and the strip and the composer are sticky.
    expect(room()).toMatch(/\.room\.in-column \{ display: flex; flex-direction: column; \}/)
    expect(room()).toMatch(/\.room\.in-column \.band \{[^}]*overflow-y: auto/)
    expect(room()).toMatch(/\.sticky-strip \{ position: sticky/)
    // The column layout's rules are in the stylesheet the page imports as its own scoped style,
    // after its own block (ADFIX-8): scoped, they reach the room's bands and nothing else.
    expect(room()).toMatch(/<style scoped src="\.\/columnLayout\.css"><\/style>/)
    // Where one column is shown at a time (below 1024px), the other and the composer stay hidden in
    // this layout too: by a rule that comes after the two above, which it has to beat. (A real
    // browser shows it; a unit test can only read the order.)
    expect(room()).toMatch(/\.room\.in-column \.ledger-col \{[^}]*display: flex/)
    // The composer's place takes at most three fifths of the room, so the band keeps room under a
    // human seat's editor.
    expect(room()).toMatch(/\.room\.in-column \.dock \{[^}]*max-height: 60%; display: flex/)
    const hidden = room().indexOf('.room.in-column .hidden_small { display: none; }')
    expect(hidden).toBeGreaterThan(room().indexOf('.room.in-column .dock {'))
  })

  it('in the column layout the band is what scrolls and a stop for the Tab key; below it the page scrolls and the band is no stop', async () => {
    const check = failOnVueWarn()
    const { wrapper, resize } = await mountRoom()
    check()
    expect(element(wrapper, '.room').classList.contains('in-column')).toBe(true)
    const band = element(wrapper, '.band')
    expect(band.getAttribute('tabindex')).toBe('0')
    expect(band.getAttribute('role')).toBe('region')
    expect(band.getAttribute('aria-label')).toBe('Stream and ledger')
    setLang('zh')
    await flushPromises()
    expect(band.getAttribute('aria-label')).toBe('实时发言与账本')
    setLang('en')
    // The panels are told: the ledger keeps its tabs and scrolls what is under them, the composer is two rows.
    expect(element(wrapper, '.ledger-panel').classList.contains('in-column')).toBe(true)
    expect(element(wrapper, '.composer').classList.contains('in-column')).toBe(true)
    // The window is now a phone's, below the query.
    resize(true)
    await flushPromises()
    expect(element(wrapper, '.room').classList.contains('in-column')).toBe(false)
    expect(band.hasAttribute('tabindex')).toBe(false)
    expect(band.hasAttribute('role')).toBe(false)
    expect(element(wrapper, '.ledger-panel').classList.contains('in-column')).toBe(false)
    expect(element(wrapper, '.composer').classList.contains('in-column')).toBe(false)
  })

  it('the ledger: the tabs first, then one scroll area holding what the open tab shows and "Must answer" under it', async () => {
    const { wrapper } = await mountRoom({ events: withDuty() })
    const panel = element(wrapper, '.ledger-panel')
    expect(panel.firstElementChild?.classList.contains('panel-tabs')).toBe(true)
    const area = element(wrapper, '.panel-scroll')
    expect(area.contains(element(wrapper, '#ledger-panel-claims'))).toBe(true)
    expect(area.contains(element(wrapper, '#ledger-panel-memory'))).toBe(true)
    const duties = element(wrapper, '[data-testid="must-answer"]')
    expect(area.contains(duties)).toBe(true)
    expect(area.lastElementChild).toBe(duties) // after every list: the list is what the tab is for
    // Its padding leaves room for the focus ring of a control flush with its first or last line; what
    // it scrolls to stops short of its edges. (A real browser shows it: the live Check.)
    const styles = readFileSync(join(__dirname, 'pages/room/LedgerPanel.vue'), 'utf8')
    expect(styles).toMatch(/\.in-column \.panel-scroll \{[^}]*padding: 4px; scroll-padding: 4px;/)
  })

  it('a tab opens from the top of its list, by a scroll of the room\'s own: the catch-up card stays', async () => {
    const scroll = drawScroller('desk', { extent: 1400, view: 400 })
    // A link names a source low in the Evidence tab: the room brings it into view inside the ledger's area.
    const place = (top: number, bottom: number) => ({ top, bottom, height: bottom - top, left: 0, right: 0, width: 0, x: 0, y: top }) as DOMRect
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      if (this.classList.contains('panel-scroll') || this.classList.contains('band')) return place(0, 400)
      return this.id === 'source-S2' ? place(450, 550) : place(0, 0)
    })
    vi.spyOn(HTMLElement.prototype, 'getClientRects').mockImplementation(function (this: HTMLElement) {
      return (this.isConnected ? [{}] : []) as unknown as DOMRectList
    })
    const { wrapper } = await mountRoom({ ledger: linkedLedger(), query: { view: 'evidence', source: 'S2' } })
    const area = element(wrapper, '.panel-scroll')
    expect(area.scrollTop).toBe(150) // the row's bottom edge brought up to the area's
    expect(card(wrapper)).toBe(true)
    scroll.move(0) // forgets the scroll that brought the row

    await wrapper.get('#ledger-tab-claims').trigger('click') // Claims opens from its top
    await flushPromises()
    expect(area.scrollTop).toBe(0)
    expect(scroll.asked).toBe(0)
    expect(card(wrapper)).toBe(true) // not the reader's scroll
    wrapper.unmount()

    // Below the column layout the page scrolls: a tab does not scroll anything.
    const phone = await mountRoom({ ledger: linkedLedger(), query: { view: 'evidence', source: 'S1' }, narrow: true })
    await phone.wrapper.get('#ledger-tab-claims').trigger('click')
    await flushPromises()
    expect(window.scrollTo).not.toHaveBeenCalled()
  })

  it('the column is as high as the viewport under what stands above it, with the page\'s padding under it won back; measured again when the window changes or the offline banner comes', async () => {
    const height = vi.spyOn(document.documentElement, 'clientHeight', 'get').mockReturnValue(900)
    vi.spyOn(window, 'getComputedStyle').mockImplementation(() => ({ paddingBottom: '32px' }) as CSSStyleDeclaration)
    let under = 118 // the app bar, the page's padding and the breadcrumb
    const place = (top: number, bottom: number) => ({ top, bottom, height: bottom - top, left: 0, right: 0, width: 0, x: 0, y: top }) as DOMRect
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('room') ? place(under, under) : place(0, 0)
    })
    const { wrapper, resize } = await mountRoom()
    const column = element(wrapper, '.room')
    expect(column.style.height).toBe('782px') // 900 - 118: the composer ends at the viewport's edge
    expect(column.style.marginBottom).toBe('-32px') // and the page's padding under it is won back

    under = 156 // the offline banner (38) came in over the room
    online.value = false
    await flushPromises()
    expect(column.style.height).toBe('744px')

    height.mockReturnValue(800) // the window is made shorter
    window.dispatchEvent(new Event('resize'))
    expect(column.style.height).toBe('644px')

    under = 118 // the banner is gone
    online.value = true
    await flushPromises()
    expect(column.style.height).toBe('682px')

    resize(true) // a phone: the page scrolls, the column has no height of its own
    await flushPromises()
    expect(column.style.height).toBe('')
    expect(column.style.marginBottom).toBe('')
  })

  it('gives the band a floor that yields only to keep the composer\'s place its own: measured from what the two share, and written again when a band above changes size', async () => {
    // K:WEB-2: a human seat's editor with a duty grows to three fifths of the column. The band keeps
    // `BAND_FLOOR` while the composer's place keeps `DOCK_FLOOR`; when both do not fit in what they
    // share, the band gives way first. (What the page really does with it is the live Check.)
    expect(room()).toMatch(/\.room\.in-column \.band \{[^}]*min-height: var\(--band-floor, 0px\)/)
    stubResizeObserver()
    vi.spyOn(document.documentElement, 'clientHeight', 'get').mockReturnValue(900)
    // The composer's place stands 12px under the band, at its own margin above it (`margin-top`,
    // Room.vue): what the two share runs from the band's top to the composer's foot, and the margin
    // between them is neither's, so the 160 the composer keeps are its own box.
    const between = 12
    vi.spyOn(window, 'getComputedStyle').mockImplementation(() => ({ paddingBottom: '32px', marginTop: `${between}px` }) as CSSStyleDeclaration)
    let window_ = 900, above = 276 // the room bar and the turn strip, down to the band's top
    const place = (top: number, bottom: number) => ({ top, bottom, height: bottom - top, left: 0, right: 0, width: 0, x: 0, y: top }) as DOMRect
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      if (this.classList.contains('band')) return place(above, 0)
      if (this.classList.contains('dock')) return place(0, window_ - 118) // its foot at the column's foot
      return this.classList.contains('room') ? place(118, 118) : place(0, 0)
    })
    const shown = vi.spyOn(HTMLElement.prototype, 'getClientRects').mockImplementation(
      function (this: HTMLElement) { return (this.isConnected ? [{}] : []) as unknown as DOMRectList }, // laid out, as a browser shows it
    )
    const { wrapper, resize } = await mountRoom()
    const column = element(wrapper, '.room')
    const floor = () => column.style.getPropertyValue('--band-floor')
    expect(floor()).toBe(`${BAND_FLOOR}px`) // 782 - 12 - 276 = 494 shared: room for the band's floor and more

    above = 392 // the catch-up card comes over the band: 378 shared
    FakeResizeObserver.resized(element(wrapper, '.sticky-strip'))
    expect(floor()).toBe(`${BAND_FLOOR}px`) // 180 for the band, 198 for the composer's place

    window_ = 650 // a short window: 532 - 12 - 392 = 128 shared, less than the composer's place alone
    above = 392
    window.dispatchEvent(new Event('resize'))
    expect(floor()).toBe('0px')
    above = 276 // the card goes: 244 shared
    FakeResizeObserver.resized(element(wrapper, '.sticky-strip'))
    expect(floor()).toBe(`${244 - DOCK_FLOOR}px`) // the band takes what leaves the composer's place its 160

    above = 176 // 344 shared: its whole floor as soon as both fit
    FakeResizeObserver.resized(element(wrapper, '.room > .bar'))
    expect(floor()).toBe(`${BAND_FLOOR}px`)

    shown.mockReturnValue([] as unknown as DOMRectList) // a ledger tab where one column is shown: no composer
    above = 392
    FakeResizeObserver.resized(element(wrapper, '.sticky-strip'))
    expect(floor()).toBe('') // no composer's place: the band keeps all
    resize(true) // below the column layout
    await flushPromises()
    expect(floor()).toBe('')
  })

  it('back from a ledger tab, where the composer\'s place was hidden, the band has its floor again once the place is shown', async () => {
    // ADFIX-1: on a tablet in portrait (one column at a time, in the column layout) a ledger tab
    // hides the composer's place, and a band above that changes then takes the floor off. Back on
    // the Stream the place is shown again and reports its size, as a browser's ResizeObserver tells:
    // the floor is measured again, and is not left off until the window changes.
    stubResizeObserver()
    vi.spyOn(document.documentElement, 'clientHeight', 'get').mockReturnValue(900)
    vi.spyOn(window, 'getComputedStyle').mockImplementation(() => ({ paddingBottom: '32px', marginTop: '12px' }) as CSSStyleDeclaration)
    const place = (top: number, bottom: number) => ({ top, bottom, height: bottom - top, left: 0, right: 0, width: 0, x: 0, y: top }) as DOMRect
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      if (this.classList.contains('band')) return place(276, 0) // the room bar and the turn strip above
      if (this.classList.contains('dock')) return place(0, 782) // its foot at the column's foot
      return this.classList.contains('room') ? place(118, 118) : place(0, 0)
    })
    // Laid out as a browser shows it: a column hidden where one is shown at a time has no box.
    vi.spyOn(HTMLElement.prototype, 'getClientRects').mockImplementation(
      function (this: HTMLElement) {
        return (this.isConnected && !this.classList.contains('hidden_small') ? [{}] : []) as unknown as DOMRectList
      },
    )
    const { wrapper } = await mountRoom({ narrow: 'tablet' })
    const column = element(wrapper, '.room')
    const floor = () => column.style.getPropertyValue('--band-floor')
    expect(floor()).toBe(`${BAND_FLOOR}px`) // opened on the Stream: 494 shared

    await wrapper.get('.switch button:nth-child(2)').trigger('click') // a ledger tab takes the panel
    await flushPromises()
    expect(element(wrapper, '.dock').classList.contains('hidden_small')).toBe(true)
    FakeResizeObserver.resized(element(wrapper, '.sticky-strip')) // the catch-up card comes or goes
    expect(floor()).toBe('') // no composer's place shown: the band keeps all

    await wrapper.get('.switch button:nth-child(1)').trigger('click') // back on the Stream
    await flushPromises()
    expect(element(wrapper, '.dock').classList.contains('hidden_small')).toBe(false)
    FakeResizeObserver.resized(element(wrapper, '.dock')) // the place, shown again, reports its size
    expect(floor()).toBe(`${BAND_FLOOR}px`)
  })
})

describe('following the live end in the band', () => {
  for (const layout of ['desk', 'phone'] as const) {
    it(`nothing moves a reader who scrolled up (${layout}); what arrives waits behind "Jump to live", and the jump goes to the end`, async () => {
      const scroll = drawScroller(layout, { extent: 1400, view: 400 })
      const { wrapper } = await mountRoom({ narrow: layout === 'phone' })
      FakeSource.latest?.open()
      await flushPromises()
      const end = layout === 'desk' ? 1000 : 1400 - window.innerHeight
      expect(scroll.top).toBe(end) // opened at the live end
      scroll.reader(400) // the reader scrolls up to read
      await nextFrame()

      FakeSource.latest?.emit('speech.accepted', speech(5, 2, 's1', 'Ana', 'Third speech.', '2026-11-23T08:03:20Z'))
      await nextFrame()
      await flushPromises()
      expect(scroll.top).toBe(400) // the follow rule: nothing moves a reader who scrolled up
      expect(wrapper.get('.jump').text()).toBe('Jump to live (1 new)')

      await wrapper.get('.jump').trigger('click')
      expect(scroll.top).toBe(end) // back at the live end
      expect(wrapper.find('.jump').exists()).toBe(false)
      expect(vi.mocked(window.scrollTo).mock.calls.length > 0).toBe(layout === 'phone')
    })
  }

  it('a reader who stands at the live end stays there while a speech kept off screen takes the size of its text; one who scrolled away is not moved', async () => {
    stubResizeObserver()
    const size = { extent: 1400, view: 400 }
    const scroll = drawScroller('desk', size)
    const { wrapper } = await mountRoom()
    FakeSource.latest?.open()
    await flushPromises()
    await nextFrame()
    expect(scroll.top).toBe(1000) // at the live end
    const held = wrapper.get('.band').element.firstElementChild as HTMLElement // what the band holds
    size.extent = 1700 // the browser laid out speeches it had kept off screen: the end moved on
    FakeResizeObserver.resized(held)
    expect(scroll.top).toBe(1300) // at the live end again
    await nextFrame()

    scroll.reader(400) // the reader scrolls up to read
    await nextFrame()
    size.extent = 2000
    FakeResizeObserver.resized(held)
    expect(scroll.top).toBe(400) // the follow rule: nothing moves a reader who scrolled up
    wrapper.unmount()
  })

  it('a scroll of the ledger panel is the reader\'s too: the stream may stand at its live end, the catch-up card still goes', async () => {
    const scroll = drawScroller('desk', { extent: 1400, view: 400 })
    const { wrapper } = await mountRoom()
    FakeSource.latest?.open()
    await flushPromises()
    await nextFrame() // the room's opening scroll is no longer owed
    expect(card(wrapper)).toBe(true)
    wrapper.get('.panel-scroll').element.dispatchEvent(new Event('scroll'))
    await flushPromises()
    expect(card(wrapper)).toBe(true) // while the scroll is still moving
    await rest()
    expect(card(wrapper)).toBe(false)
    expect(scroll.top).toBe(1000) // the stream did not move
  })

  it('a scroll the reader begins inside the band while the card is waiting to go makes it wait for that one too', async () => {
    const scroll = drawScroller('desk', { extent: 1400, view: 360 })
    const { wrapper } = await mountRoom()
    FakeSource.latest?.open()
    await flushPromises()
    await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))) // the room's opening scroll is no longer owed
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] }) // after the mount, which sets the clock back
    try {
      scroll.reader(600) // the reader scrolls up: the card goes once the scroll has come to rest
      await vi.advanceTimersByTimeAsync(100)
      await wrapper.get('.band').trigger('keydown', { key: 'PageDown' }) // and begins another before then
      await vi.advanceTimersByTimeAsync(100)
      expect(card(wrapper)).toBe(true) // past the first wait: the second scroll has not come to rest
      await vi.advanceTimersByTimeAsync(REST_MS - 100 + 1)
      expect(card(wrapper)).toBe(false)
      // An input outside the band, with no scroll waiting, is nothing.
      window.dispatchEvent(new KeyboardEvent('keydown'))
      await vi.advanceTimersByTimeAsync(REST_MS)
    } finally {
      vi.useRealTimers()
    }
  })

  it('the card goes once the reader\'s scroll has come to rest, and what they look at stays where it is: the band grew upward by as much as the card was high', async () => {
    const scroll = drawScroller('desk', { extent: 1400, view: 360 })
    const place = (top: number, bottom: number) => ({ top, bottom, height: bottom - top, left: 0, right: 0, width: 0, x: 0, y: top }) as DOMRect
    // The band's top edge, as the page lays it out: 116 lower while the catch-up card is over it.
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('band') ? place(document.querySelector('[data-testid="catchup-card"]') ? 392 : 276, 0) : place(0, 0)
    })
    const { wrapper } = await mountRoom()
    FakeSource.latest?.open()
    await flushPromises()
    await nextFrame() // the scroll that opened the room at its live end is no longer owed
    scroll.reader(600) // the reader scrolls up to read; and again before it came to rest
    await flushPromises()
    expect(card(wrapper)).toBe(true)
    scroll.reader(500)
    await flushPromises()
    expect(card(wrapper)).toBe(true) // while the scroll is still moving
    expect(scroll.top).toBe(500)
    await rest()
    expect(card(wrapper)).toBe(false)
    expect(scroll.top).toBe(500 - 116) // the band's top edge moved up by 116: what the reader looks at stays where it is
    wrapper.unmount()

    // Below the column layout the page does not move when the card goes.
    const page = drawScroller('phone', { extent: 1400, view: 400 })
    const phone = await mountRoom({ narrow: true })
    FakeSource.latest?.open()
    await flushPromises()
    await nextFrame()
    vi.mocked(window.scrollTo).mockClear()
    page.reader(300)
    await rest()
    expect(card(phone.wrapper)).toBe(false)
    expect(window.scrollTo).not.toHaveBeenCalled()
    phone.wrapper.unmount()
  })
})

/** The stored events, with the turn offered to Ana, who owes an answer on A1 and on Q1. */
function withDuty() {
  return [
    ...sampleEvents(),
    {
      ...storedEvent(5, 'turn.offered', {
        turn_id: 't1',
        stage: 'rebuttal',
        deadline_at: '2026-11-23T08:18:00Z',
        obligations: [{ label: 'A1', by: 'B' }, { label: 'Q1', by: 'B' }],
      }),
      seat_id: 's1',
      actor: { kind: 'runner', id: null },
    },
  ]
}
