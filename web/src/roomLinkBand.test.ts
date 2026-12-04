// Row K.6 (I-046): what a shared link names inside the room's band, the box that scrolls in the
// column layout (columnLayout.ts). A speech or a ledger row is brought into view inside it by the
// room's own scroll, and kept there while the page settles; the window does not move. What a link
// does on the page below that layout is in roomLink.test.ts, the scroll itself in sharedLink.test.ts.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import {
  drawScroller, FakeResizeObserver, FakeSource, mountRoom, nextFrame, resetRoom, rest, linkedLedger,
  stubResizeObserver,
} from './testSupport/roomKit'

beforeEach(() => {
  setActivePinia(createPinia())
  FakeSource.instances = []
  FakeSource.latest = null
  vi.stubGlobal('EventSource', FakeSource)
  Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', { value: vi.fn(), configurable: true, writable: true })
})

afterEach(resetRoom)

describe('inside the band, what a link names', () => {
  it('opens the room on that speech by the room\'s own scroll too: the catch-up card stays until the reader scrolls', async () => {
    const scroll = drawScroller('desk', { extent: 1400, view: 400 }) // longer than what is in view: a scroll in it is not at the end
    // The browser scrolls the speech into the band and reports that scroll.
    HTMLElement.prototype.scrollIntoView = vi.fn(() => document.querySelector('.band')!.dispatchEvent(new Event('scroll')))
    const { wrapper } = await mountRoom({ ledger: linkedLedger(), query: { speech: '4' } })
    await nextFrame()
    await nextFrame()
    expect(wrapper.find('[data-testid="catchup-card"]').exists()).toBe(true) // the room scrolled, not the reader
    expect(wrapper.get('#seq-4').classes()).toContain('speech-highlighted')
    scroll.reader(300) // the reader scrolls: the card goes once the scroll has come to rest
    await rest()
    expect(wrapper.find('[data-testid="catchup-card"]').exists()).toBe(false)
  })

  it('keeps what it brings into view inside the ledger panel\'s own scroll area, which is what is free in the column layout', async () => {
    // The panel's area is the band's height, 400; the row a link names stands where the browser left it.
    const scroll = drawScroller('desk', { extent: 1400, view: 400 })
    const place = (top: number, bottom: number) => ({ top, bottom, height: bottom - top, left: 0, right: 0, width: 0, x: 0, y: top }) as DOMRect
    let lands = place(0, 0)
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      if (this.classList.contains('panel-scroll') || this.classList.contains('band')) return place(0, 400)
      return lands
    })
    vi.spyOn(HTMLElement.prototype, 'getClientRects').mockImplementation(function (this: HTMLElement) {
      return (this.isConnected ? [{}] : []) as unknown as DOMRectList
    })
    try {
      // A row that would start above the area is moved below its top edge.
      for (const [where, to] of [[[-50, 200], -50], [[300, 450], 50]] as const) {
        lands = place(where[0], where[1])
        scroll.move(0) // nothing asked since the room before
        const room = await mountRoom({ ledger: linkedLedger(), query: { view: 'evidence', source: 'S2' } })
        expect(scroll.asked).toBe(to)
        room.wrapper.unmount()
      }
      // One taller than the area starts below its top edge already: the band does not move.
      lands = place(100, 600)
      scroll.move(0)
      const tall = await mountRoom({ ledger: linkedLedger(), query: { view: 'evidence', source: 'S2' } })
      expect(scroll.asked).toBeNull()
      tall.wrapper.unmount()
    } finally {
      vi.restoreAllMocks()
    }
  })

  it('keeps a speech inside the band once the browser has given it the size of its text, a frame or two after it was brought into view', async () => {
    const scroll = drawScroller('desk', { extent: 1400, view: 400 })
    stubResizeObserver()
    const place = (top: number, bottom: number) => ({ top, bottom, height: bottom - top, left: 0, right: 0, width: 0, x: 0, y: top }) as DOMRect
    const rendered = (el: HTMLElement) => el.isConnected && el.style.display !== 'none'
    let measured = 0 // undrawn, a speech off screen has the size the browser gives it, not that of its text
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      if (this.id !== 'seq-2') return this.classList.contains('band') ? place(0, 400) : place(0, 0)
      if (!rendered(this)) return place(0, 0)
      return measured++ < 2 ? place(250, 370) : place(250, 528) // its box is read twice before it is laid out
    })
    vi.spyOn(HTMLElement.prototype, 'getClientRects').mockImplementation(function (this: HTMLElement) {
      return (rendered(this) ? [{}] : []) as unknown as DOMRectList
    })
    try {
      const { wrapper } = await mountRoom({ ledger: linkedLedger(), query: { claim: 'A1' } })
      // The placeholder fits the band: it does not move yet.
      expect(scroll.asked).toBeNull()
      FakeResizeObserver.resized(document.getElementById('seq-2')!) // the browser has laid out its text
      expect(scroll.asked).toBe(528 - 400)
      wrapper.unmount()

      // A speech hidden before then (the reader opened the ledger) is left where it is.
      const hidden = await mountRoom({ ledger: linkedLedger(), query: { claim: 'A1' } })
      document.getElementById('seq-2')!.style.display = 'none'
      scroll.move(40) // forgets what was asked; where the band stands is the reader's
      FakeResizeObserver.resized(document.getElementById('seq-2')!)
      expect(scroll.asked).toBeNull()
      hidden.wrapper.unmount()
    } finally {
      vi.restoreAllMocks()
    }
  })

})
