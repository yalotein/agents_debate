// The state a shared link carries (design 30 line 183; issue I-050): what a page has open is in its
// query string, so that a reader who copies the address bar, or the room's Copy link, sends the page
// as they see it. A change writes the key of what changed and keeps every other key.
//   `speech`    one speech, by its seq (`?speech=12`): in the room, and in the transcript after the debate
//   `claim`     one claim, by its label (`?claim=A1`): the stream or the transcript shows its speeches
//   `source`    one row of the evidence table, by its label (`S3`) or by its number (`3`, as the design writes it)
//   `question`  one open question, by its label (`Q2`) or by its number
//   `view`      the room's open panel: a tab of its ledger. No `view` is the stream.
import { getCurrentScope, nextTick, onScopeDispose, watch } from 'vue'
import type { LocationQuery, LocationQueryRaw } from 'vue-router'

export type LinkKey = 'view' | 'claim' | 'speech' | 'source' | 'question'
/** The panels a room's link can name: the tabs of its ledger. */
export const ROOM_VIEWS = ['claims', 'evidence', 'questions', 'people', 'memory'] as const
export type RoomView = (typeof ROOM_VIEWS)[number]

/** The one value a link names for `key`, or null: absent, empty or not a string. */
export function named(query: LocationQuery | undefined, key: LinkKey): string | null {
  const raw = query?.[key]
  const value = Array.isArray(raw) ? raw[0] : raw
  return typeof value === 'string' && value !== '' ? value : null
}

/** The query of the link once `change` is made: a key of `change` is replaced (null takes it out), every other key is kept. */
export function withNamed(
  query: LocationQuery | undefined,
  change: Partial<Record<LinkKey, string | null>>,
): LocationQueryRaw {
  const next: LocationQueryRaw = { ...query }
  for (const [key, value] of Object.entries(change)) {
    if (value) next[key] = value
    else delete next[key]
  }
  return next
}

/** The label of a ledger row as the page shows it: a source's or a question's own (`S3`), or the number the design writes (`?source=3`). */
export const rowLabel = (prefix: string, value: string | null) =>
  value && /^\d+$/.test(value) ? `${prefix}${value}` : value

const roomViewOf = (view: string | null): RoomView | null =>
  view && (ROOM_VIEWS as readonly string[]).includes(view) ? (view as RoomView) : null

/** The panel a room's link opens on: the tab `view` names, else the tab of the source or of the question the link names (a link to a row opens the table that holds it), else null: the stream. */
export function roomView(query: LocationQuery | undefined): RoomView | null {
  const view = roomViewOf(named(query, 'view'))
  if (view) return view
  if (named(query, 'source')) return 'evidence'
  if (named(query, 'question')) return 'questions'
  return null
}

/** The report's tab that shows what a link names, for a link that left the tab out: a speech or a claim is read in the transcript, a source in the evidence table. A question is on the report itself. */
export function reportTab(query: LocationQuery | undefined): 'transcript' | 'evidence' | null {
  if (named(query, 'speech') || named(query, 'claim')) return 'transcript'
  return named(query, 'source') ? 'evidence' : null
}

/** What a page does around a scroll of its own; the room keeps its catch-up card through one (design 34 section 9.3). */
let aroundOwnScroll: (scroll: () => void) => void = (scroll) => scroll()
export const onOwnScroll = (handler: (scroll: () => void) => void): void => {
  aroundOwnScroll = handler
}
/** Runs `scroll` as a scroll of the page's own, wherever it is made: what the page does around one is done around it. */
export const ownScroll = (scroll: () => void): void => aroundOwnScroll(scroll)
/** The band of the viewport a page leaves free of its sticky bands (its top and bottom edge); the room sets its own. */
let freeBand: () => [number, number] = () => [0, window.innerHeight]
export const onFreeBand = (band: () => [number, number]): void => {
  freeBand = band
}
/** The box of a page that scrolls in place of its window for the element given: the box's own area is then what is free (the room's band in its column layout, and the ledger panel in it). Null, the page itself scrolls. */
let scrollerOf: (el: HTMLElement) => HTMLElement | null = () => null
export const onScroller = (find: (el: HTMLElement) => HTMLElement | null): void => {
  scrollerOf = find
}

const frame = typeof requestAnimationFrame === 'function' ? requestAnimationFrame : (run: () => void) => setTimeout(run, 0)

/** Whether the scroll events before the next frame are those of a scroll made here. */
let owed = false

/** Scrolls to `top` the page, or the box of it that scrolls (`scroller`): the scroll event it causes comes before the next frame, and is not the reader's. */
function scrollTo(top: number, scroller: HTMLElement | null): void {
  owed = true
  if (scroller) scroller.scrollTop = top
  else window.scrollTo({ top })
  frame(() => (owed = false))
}

/** Moves the page so the element is where the page leaves it free: what lies under the band's top edge goes below it, and what fits in the band is kept above its bottom edge. In a box of the page that scrolls by itself, the box's own area is the band. */
function fit(el: HTMLElement): void {
  if (!el.getClientRects().length) return // gone from the page meanwhile (another tab was opened)
  const box = el.getBoundingClientRect()
  const scroller = scrollerOf(el)
  if (scroller) {
    const area = scroller.getBoundingClientRect()
    if (box.top < area.top) scrollTo(scroller.scrollTop + box.top - area.top, scroller)
    else if (box.height <= area.height && box.bottom > area.bottom) scrollTo(scroller.scrollTop + box.bottom - area.bottom, scroller)
    return
  }
  const [top, bottom] = freeBand()
  if (box.top < top) scrollTo(window.scrollY + box.top - top, null)
  else if (box.height <= bottom - top && box.bottom > bottom) scrollTo(window.scrollY + box.bottom - bottom, null)
}

/** Scrolls to the element once it is in the page: to the middle of the viewport (a page's sticky bars cover its edges), then into what the page leaves free of its own sticky bands, where it is kept. */
function bring(id: string): (() => void) | null {
  const el = document.getElementById(id)
  if (!el) return null
  // The browser scrolls to an element as its last layout had it. A speech that was off screen keeps
  // a placeholder size until it is laid out (`content-visibility`: design 32 section 7.5): its box
  // is read first, which lays it out, so that it is scrolled to at the size of its text.
  el.getBoundingClientRect()
  owed = true // the scroll events of this and of the fitting below are not the reader's
  el.scrollIntoView?.({ block: 'center' })
  fit(el)
  frame(() => (owed = false)) // its scroll event comes before the next frame, as in the room
  return keep(el)
}

/** What the reader does that ends the keeping of an element, with scrolling. */
const TOLD = ['pointerdown', 'keydown'] as const

/** What ends the keeping of the element a link named: at most one is kept, the last brought into view. */
let keeping: (() => void) | null = null

/** Keeps the element where the page leaves it free while the page changes under it. A page is not yet as it will be in the moments after it comes to hold what a link names: in the room the composer takes its full height a frame or two after the debate's seats land, and the catch-up card comes with the stored history, so what the page leaves free shrinks under the speech just fitted into it. The element is fitted again whenever the page or the element changes size, until the reader scrolls, taps or types: from there the page is theirs. Returns what ends it. */
function keep(el: HTMLElement): () => void {
  keeping?.()
  // What scrolls under the element: a box of the page, else the page itself. Its reader is told by its own scroll events, and what changes size under the element is its box, not the page.
  const scroller = scrollerOf(el)
  const page: EventTarget = scroller ?? window
  const end = () => {
    observer?.disconnect()
    page.removeEventListener('scroll', onScroll)
    for (const name of TOLD) window.removeEventListener(name, end)
    if (keeping === end) keeping = null
  }
  const onScroll = () => {
    if (!owed) end()
  }
  const observer = typeof ResizeObserver === 'function' ? new ResizeObserver(() => ownScroll(() => fit(el))) : undefined
  observer?.observe(scroller ?? document.body)
  observer?.observe(el)
  page.addEventListener('scroll', onScroll, { passive: true })
  for (const name of TOLD) window.addEventListener(name, end)
  keeping = end
  return end
}

/** Brings the element `target` names into view, once each time the page comes to hold it: a row or a speech that the ledger or the events bring after the page opened is waited for, and once the reader has scrolled, tapped or typed, a later change of the page leaves them where they are. `target` gives the element's id, or null while it is not shown. */
export function revealIn(target: () => string | null): void {
  let brought: string | null = null // what was brought into view since the page last held nothing
  let kept: (() => void) | null = null // what ends its keeping
  const stop = () => {
    kept?.()
    kept = null
  }
  watch(
    target,
    async (id) => {
      stop() // another element, or none: the one before is no longer kept
      if (!id) {
        brought = null
        return
      }
      if (brought === id) return
      brought = id
      await nextTick()
      ownScroll(() => {
        kept = bring(id)
      })
    },
    { immediate: true },
  )
  if (getCurrentScope()) onScopeDispose(stop) // the page that asked is gone
}
