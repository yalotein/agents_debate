// Row K.3 (I-050, NEW-386): the keys of a shared link, and the scroll that brings what a link names
// into view and keeps it there while the page settles: the module the room and the report share
// (design 30 line 183). The room's own states are in roomLink.test.ts, the report's in reportLink.test.ts.
import { flushPromises, mount } from '@vue/test-utils'
import { defineComponent, h } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { named, onFreeBand, onScroller, reportTab, revealIn, roomView, withNamed } from './sharedLink'
import { FakeResizeObserver, nextFrame, stubResizeObserver } from './testSupport/roomKit'

const place = (top: number, bottom: number): DOMRect =>
  ({ top, bottom, height: bottom - top, left: 0, right: 0, width: 0, x: 0, y: top }) as DOMRect

/** Where an element stands against a band, as the live Check measures it: clear of both edges, or starting below the first edge when it is taller than the band. */
const clear = (box: DOMRect, [top, bottom]: [number, number]): boolean =>
  box.top >= top - 1 && (box.height <= bottom - top ? box.bottom <= bottom + 1 : box.top < bottom)

/** An element a link names: brought into view while the page holds it (`id`), each time it comes back. */
const Item = defineComponent({
  props: { id: { type: String, default: null } },
  setup: (props) => {
    revealIn(() => props.id)
    return () => (props.id ? h('article', { id: props.id, class: 'item' }, 'A speech') : null)
  },
})

/** A page 844 high, as a browser reports it. An element lies on the page where the test puts it
 * (`spots`, by id), a scroll moves the page, `scrollIntoView` goes to the middle of the window, and
 * `free` is what the page leaves free of its sticky bands. */
function drawPage(free: () => [number, number]) {
  const spots = new Map<string, { at: number; height: number }>()
  const page = { scrollY: 0, spots }
  const box = (el: HTMLElement): DOMRect => {
    const spot = spots.get(el.id) ?? { at: 782, height: 278 }
    return place(spot.at - page.scrollY, spot.at - page.scrollY + spot.height)
  }
  const asked: string[] = [] // what was asked of the browser, in order
  vi.stubGlobal('scrollTo', vi.fn((options: ScrollToOptions) => {
    asked.push('scrollTo')
    page.scrollY = Math.max(0, options.top ?? 0)
  }))
  vi.spyOn(window, 'scrollY', 'get').mockImplementation(() => page.scrollY)
  Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', {
    value: vi.fn(function (this: HTMLElement) {
      asked.push('scrollIntoView')
      const spot = spots.get(this.id) ?? { at: 782, height: 278 }
      page.scrollY = Math.max(0, spot.at - (844 - spot.height) / 2)
    }),
    configurable: true,
    writable: true,
  })
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    if (!this.classList.contains('item')) return place(0, 0)
    asked.push('box')
    return box(this)
  })
  vi.spyOn(HTMLElement.prototype, 'getClientRects').mockImplementation(function (this: HTMLElement) {
    return (this.isConnected ? [{}] : []) as unknown as DOMRectList
  })
  onFreeBand(free)
  return { page, spots, box, asked, scrollTo: window.scrollTo as unknown as ReturnType<typeof vi.fn> }
}

/** The page open on an element: mounted, and what it does on opening done. */
const show = async (id?: string) => {
  const view = mount(Item, { attachTo: document.body, props: { id } })
  await flushPromises()
  return view
}

beforeEach(stubResizeObserver)

afterEach(() => {
  document.body.innerHTML = ''
  onFreeBand(() => [0, window.innerHeight])
  onScroller(() => null)
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('the keys of a link', () => {
  it('are replaced one at a time, the others kept; a key taken out leaves no empty value', () => {
    const query = { speech: '12', claim: 'A1', view: 'claims' }
    expect(withNamed(query, { claim: 'A2' })).toEqual({ speech: '12', claim: 'A2', view: 'claims' })
    expect(withNamed(query, { source: 'S3' })).toEqual({ speech: '12', claim: 'A1', view: 'claims', source: 'S3' })
    expect(withNamed(query, { view: null })).toEqual({ speech: '12', claim: 'A1' })
    expect(withNamed(query, { claim: null, speech: null })).toEqual({ view: 'claims' })
    expect(query).toEqual({ speech: '12', claim: 'A1', view: 'claims' }) // the link's own query is not changed
    // One value only: a key repeated in a link names its first value, and an empty one names nothing.
    expect(named({ claim: ['A1', 'A2'] }, 'claim')).toBe('A1')
    expect(named({ claim: '' }, 'claim')).toBeNull()
    expect(named({}, 'claim')).toBeNull()
    expect(named(undefined, 'claim')).toBeNull()
  })

  it("name the room's panel: the tab `view` names, else the tab of the source or the question it names, else the stream", () => {
    expect(roomView({ view: 'memory' })).toBe('memory')
    expect(roomView({ view: 'people', claim: 'A1' })).toBe('people')
    expect(roomView({ source: '3' })).toBe('evidence') // a link that names a source opens the tab that shows it
    expect(roomView({ question: 'Q2' })).toBe('questions')
    expect(roomView({ view: 'evidence', question: 'Q2' })).toBe('evidence') // the panel the link names wins
    expect(roomView({ claim: 'A1', speech: '12' })).toBeNull() // a claim and a speech are in the stream
    expect(roomView({ view: 'stream' })).toBeNull() // not a panel a link can name
    expect(roomView({ view: 'nonsense' })).toBeNull()
    expect(roomView({})).toBeNull()
  })

  it("name the report's tab when the link leaves it out: the transcript for a speech or a claim, the evidence table for a source, none for a question", () => {
    expect(reportTab({ speech: '12' })).toBe('transcript')
    expect(reportTab({ claim: 'A1' })).toBe('transcript')
    expect(reportTab({ source: 'S3' })).toBe('evidence')
    expect(reportTab({ question: 'Q2' })).toBeNull() // a question is on the report itself
    expect(reportTab({ view: 'people' })).toBeNull()
    expect(reportTab(undefined)).toBeNull()
  })
})

describe('revealIn brings what a link names into view', () => {
  it("to the middle of the window, after reading the element's box: the browser scrolls to an element as its last layout had it", async () => {
    const page = drawPage(() => [0, 844])
    const view = await show('seq-8')
    expect(page.asked).toEqual(['box', 'scrollIntoView', 'box']) // the box first: a speech laid out off screen keeps a placeholder size
    expect(page.scrollTo).not.toHaveBeenCalled() // nothing pinned: the middle of the window is clear
    view.unmount()
  })

  it("clear of the page's sticky bands: below what is pinned on top, and above what is pinned at the bottom when it fits between them", async () => {
    for (const [free, at, height, lands] of [
      [[324, 608], 782, 278, [324, 602]], // centred it would start under the turn strip: moved below it
      [[100, 500], 782, 278, [222, 500]], // and end under what is pinned at the bottom: kept above it
      [[324, 608], 782, 400, [324, 724]], // taller than the band: it starts below the turn strip, and reaches under the rest
      [[100, 700], 782, 100, [372, 472]], // already clear: the page does not move
    ] as const) {
      const page = drawPage(() => [free[0], free[1]])
      page.spots.set('seq-8', { at, height })
      const view = await show('seq-8')
      expect([page.box(document.getElementById('seq-8')!).top, page.box(document.getElementById('seq-8')!).bottom]).toEqual(lands)
      expect(clear(page.box(document.getElementById('seq-8')!), [free[0], free[1]])).toBe(true)
      view.unmount()
    }
  })

  it('keeps it clear while the page changes under it: the catch-up card comes with the stored history', async () => {
    await nextFrame() // nothing of a page before is owed a scroll event
    // A speech read where the room opens: clear, until what is pinned on top grows by 142.
    let top = 182
    const card = drawPage(() => [top, 624])
    const speech = await show('seq-8')
    expect(card.scrollTo).not.toHaveBeenCalled()
    await nextFrame()
    top = 324
    expect(clear(card.box(document.getElementById('seq-8')!), [top, 624])).toBe(false)
    FakeResizeObserver.resized(document.body)
    expect(card.scrollTo).toHaveBeenCalledTimes(1)
    expect(clear(card.box(document.getElementById('seq-8')!), [top, 624])).toBe(true)
    window.dispatchEvent(new Event('scroll')) // the event of that refit is not the reader's either
    await nextFrame()
    top = 400 // and the debate goes on: the turn strip says more
    FakeResizeObserver.resized(document.body)
    expect(card.scrollTo).toHaveBeenCalledTimes(2)
    expect(clear(card.box(document.getElementById('seq-8')!), [top, 624])).toBe(true)
    speech.unmount()
  })

  it('and when the composer takes its full height under a row', async () => {
    // A row in a band that just holds it: the composer grows by 16 under it.
    let bottom = 472
    const row = drawPage(() => [324, bottom])
    row.spots.set('source-S2', { at: 782, height: 100 })
    const table = await show('source-S2')
    vi.mocked(row.scrollTo).mockClear()
    bottom = 456
    expect(clear(row.box(document.getElementById('source-S2')!), [324, bottom])).toBe(false)
    FakeResizeObserver.resized(document.body)
    expect(row.scrollTo).toHaveBeenCalledTimes(1)
    expect(clear(row.box(document.getElementById('source-S2')!), [324, bottom])).toBe(true)
    table.unmount()
  })

  it('or when the element itself grows: its text takes more lines once the page has its fonts', async () => {
    const page = drawPage(() => [324, 608])
    page.spots.set('seq-8', { at: 782, height: 100 })
    const view = await show('seq-8')
    vi.mocked(page.scrollTo).mockClear()
    page.spots.set('seq-8', { at: 782, height: 278 })
    expect(clear(page.box(document.getElementById('seq-8')!), [324, 608])).toBe(false)
    FakeResizeObserver.resized(document.getElementById('seq-8')!)
    expect(page.scrollTo).toHaveBeenCalledTimes(1)
    expect(clear(page.box(document.getElementById('seq-8')!), [324, 608])).toBe(true)
    view.unmount()
  })

  it("and does not take the scroll that brought it for the reader's", async () => {
    await nextFrame() // nothing of a page before is owed a scroll event
    const page = drawPage(() => [324, 608])
    page.spots.set('seq-8', { at: 782, height: 100 })
    const view = await show('seq-8') // nothing to fit: the one scroll is the browser's own, and its event comes before the next frame
    window.dispatchEvent(new Event('scroll'))
    await nextFrame()
    vi.mocked(page.scrollTo).mockClear()
    page.spots.set('seq-8', { at: 782, height: 278 })
    FakeResizeObserver.resized(document.getElementById('seq-8')!)
    expect(page.scrollTo).toHaveBeenCalledTimes(1) // still kept
    view.unmount()
  })

  it('until the reader scrolls, taps or types: from there the page is theirs', async () => {
    const acts = [
      ['scrolls', (page: ReturnType<typeof drawPage>) => {
        page.page.scrollY += 60
        window.dispatchEvent(new Event('scroll'))
      }],
      ['taps', () => window.dispatchEvent(new Event('pointerdown'))],
      ['types', () => window.dispatchEvent(new Event('keydown'))],
    ] as const
    for (const [act, told] of acts) {
      await nextFrame() // nothing of a page before is owed a scroll event
      let bottom = 472
      const page = drawPage(() => [324, bottom])
      page.spots.set('seq-8', { at: 782, height: 100 })
      const view = await show('seq-8')
      await nextFrame()
      bottom = 456 // the page moved it once already
      FakeResizeObserver.resized(document.body)
      await nextFrame()
      vi.mocked(page.scrollTo).mockClear()
      told(page)
      bottom = 440
      FakeResizeObserver.resized(document.body)
      expect(page.scrollTo, act).not.toHaveBeenCalled()
      view.unmount()
    }
  })

  it('one element at a time, the last brought into view, for as long as the page that asked is shown', async () => {
    const page = drawPage(() => [324, 608])
    page.spots.set('seq-8', { at: 782, height: 100 })
    page.spots.set('seq-9', { at: 1200, height: 100 })
    await show('seq-8')
    const second = await show('seq-9') // takes over from the first
    await nextFrame()
    vi.mocked(page.scrollTo).mockClear()
    page.spots.set('seq-8', { at: 782, height: 278 })
    page.spots.set('seq-9', { at: 1200, height: 278 })
    FakeResizeObserver.resized(document.body) // the page changed: only the last one is looked at
    expect(page.scrollTo).toHaveBeenCalledTimes(1)
    expect(FakeResizeObserver.all.size).toBe(1)
    second.unmount()
    expect(FakeResizeObserver.all.size).toBe(0) // the page that asked is gone: it observes nothing
    vi.mocked(page.scrollTo).mockClear()
    FakeResizeObserver.resized(document.body)
    expect(page.scrollTo).not.toHaveBeenCalled()
    document.body.innerHTML = ''
  })

  it("inside a box of the page that scrolls by itself (the room's band in the column layout): the box scrolls and not the window, and what changes under the element is the box", async () => {
    const page = drawPage(() => [0, 844])
    // A band 400 high, from 200 to 600 on the page. An element the browser brings into view is centred
    // in it as the band is then, and stands higher by as much as the band has been scrolled since.
    const band = document.createElement('div')
    document.body.appendChild(band)
    let frame = place(200, 600)
    let top = 0 // the band's scroll
    const scrolled: number[] = [] // what the page asked of the band, in order
    Object.defineProperty(band, 'scrollTop', {
      get: () => top,
      set: (at: number) => {
        scrolled.push(at)
        top = at
      },
      configurable: true,
    })
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      if (this === band) return frame
      if (!this.classList.contains('item')) return place(0, 0)
      const height = page.spots.get(this.id)?.height ?? 278
      const at = 200 + (400 - height) / 2 - top
      return place(at, at + height)
    })
    onScroller(() => band)
    page.spots.set('seq-8', { at: 782, height: 100 })
    const speech = await show('seq-8')
    const box = () => document.getElementById('seq-8')!.getBoundingClientRect()
    expect(scrolled).toEqual([]) // centred in the band, clear of both its edges: nothing moves
    expect(page.scrollTo).not.toHaveBeenCalled() // and the window never does
    await nextFrame()
    // The band gets shorter (the composer under it takes its full height): what ends under its
    // bottom edge, and fits, goes above it, by the band's own scroll.
    frame = place(200, 380)
    expect(clear(box(), [200, 380])).toBe(false)
    FakeResizeObserver.resized(band)
    expect(scrolled).toEqual([70]) // 450, its bottom edge, up to the band's
    expect(clear(box(), [200, 380])).toBe(true)
    band.dispatchEvent(new Event('scroll')) // the event of that refit is not the reader's either
    await nextFrame()
    frame = place(200, 300)
    FakeResizeObserver.resized(band)
    expect(scrolled).toEqual([70, 150]) // the band changed under it again: kept, as long as it fits
    expect(clear(box(), [200, 300])).toBe(true)
    expect(page.scrollTo).not.toHaveBeenCalled()
    await nextFrame()
    await nextFrame()
    top = 0 // the reader scrolls the band back up: the element ends under its bottom edge again
    band.dispatchEvent(new Event('scroll'))
    frame = place(200, 380)
    FakeResizeObserver.resized(band)
    expect(scrolled).toEqual([70, 150]) // from there the band is theirs
    expect(clear(box(), [200, 380])).toBe(false)
    speech.unmount()
    band.remove()
  })

  it('once each time the page comes to hold it', async () => {
    const page = drawPage(() => [0, 844])
    const view = await show('a')
    await view.setProps({ id: 'b' })
    await view.setProps({ id: 'b' }) // the same element: not again
    await view.setProps({ id: undefined }) // gone: the prop's default, null
    await view.setProps({ id: 'a' })
    await flushPromises()
    expect(page.asked.filter((step) => step === 'scrollIntoView')).toHaveLength(3)
    view.unmount()
  })
})
