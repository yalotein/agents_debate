// Following the live end (design 32 section 7.5, its follow rule; design 34 section 9.3). What
// scrolls the room's content is the band in the column layout (columnLayout.ts) and the window below
// it. The room opens at its live end and goes on following a new block only while the reader is at
// the end: nothing moves a reader who scrolled up, and what arrives waits behind "Jump to live
// (n new)". The room's own scrolls are not the reader's: to the live end, to the start from the
// catch-up card, to what a link names, the scroll the browser reports when the page settles after
// its first render, and the one it makes for a control the keyboard just focused, which would take
// the card away before the keyboard reached its own buttons; nor is the one the browser makes when
// the window changes, which keeps what the reader looks at where it is. Only a scroll the reader
// makes dismisses that card: in the band, in the ledger panel in it, or in the page. It goes once
// that scroll has come to rest, and what the reader looks at stays where it is when it goes: the
// card is a band over the room's content, and a band that changed size while a scroll was still
// moving would cut that scroll short.
import { nextTick, onBeforeUnmount, ref, watch, type Ref } from 'vue'
import { onFreeBand, onOwnScroll, onScroller } from '../../sharedLink'

/** What scrolls the room's content: how far it is scrolled, how much of it is in view, how long its content is, and a scroll of its own. */
interface Scroller {
  where(): number
  view(): number
  extent(): number
  to(top: number): void
}
const page: Scroller = {
  where: () => window.scrollY,
  view: () => window.innerHeight,
  extent: () => document.body.scrollHeight,
  to: (top) => window.scrollTo({ top }),
}
const inside = (el: HTMLElement): Scroller => ({
  where: () => el.scrollTop,
  view: () => el.clientHeight,
  extent: () => el.scrollHeight,
  to: (top) => {
    el.scrollTop = top
  },
})

const NEAR = 120 // what still counts as the end: the page may settle shorter under a reader who stands there
const FOCUS_SCROLL_MS = 150 // the frame or two in which the browser scrolls a focused control into view
const RESIZE_SCROLL_MS = 150 // the frames in which the browser keeps what the reader looks at where it is after the window changed
/** A scroll of the reader's that has stopped reporting for this long has come to rest. */
export const REST_MS = 160
/** How a reader's scroll of the band begins; one that has begun has not reported yet. */
const INPUTS = ['wheel', 'keydown', 'pointerdown'] as const
const nextFrame = typeof requestAnimationFrame === 'function' ? requestAnimationFrame : (fn: () => void) => setTimeout(fn, 0)
const shown = (el: HTMLElement | null) => (el?.getClientRects().length ? el : null)

/** The ledger panel's own scroll area, named for LedgerPanel.vue. */
export const PANEL_SCROLL = '.panel-scroll'

export function useFollowing(
  band: Ref<HTMLElement | null>,
  inColumn: Ref<boolean>,
  room: { strip: Ref<HTMLElement | null>; dock: Ref<HTMLElement | null>; grows: () => number; leave: () => void },
) {
  const unseen = ref(0)
  const scroller = (): Scroller => (inColumn.value && band.value ? inside(band.value) : page)
  const edge = () => scroller().where() + scroller().view() // the far edge of what is in view
  const atEnd = () => edge() >= scroller().extent() - 1
  const atBottom = () => edge() >= scroller().extent() - NEAR

  let own = false
  function ownScrollTo(scroll: number | (() => void)) {
    own = true
    if (typeof scroll === 'number') scroller().to(scroll)
    else scroll()
    nextFrame(() => (own = false)) // the scroll event of this call comes before the next frame
  }
  // Whether the reader stands at the live end. There they stay while what is before them changes
  // size: a speech the browser kept off screen takes the size of its text once the band shows it
  // (`content-visibility`), and the end moves on under a reader who had reached it.
  let sticking = false
  const toEnd = () => {
    sticking = true
    ownScrollTo(scroller().extent())
  }
  const toStart = () => {
    sticking = false
    ownScrollTo(0)
  }

  let focusedAt = -Infinity
  const onFocusIn = () => {
    focusedAt = performance.now()
  }
  let resizedAt = -Infinity
  const onResize = () => {
    resizedAt = performance.now()
  }
  /** Whether a scroll reported now can be the reader's: not just after a focus or a window change. */
  const readers = () => performance.now() - focusedAt >= FOCUS_SCROLL_MS && performance.now() - resizedAt >= RESIZE_SCROLL_MS
  let settling: ReturnType<typeof setTimeout> | undefined
  /** The card goes once the reader's scroll has come to rest (each further scroll waits again), and
   * what they look at stays where it is: the band grows upward by as much as the card was high, so
   * its scroll goes down by as much, by the room's own scroll. Below the column layout the page
   * does not move when the card goes, as before. */
  const leaveAtRest = () => {
    clearTimeout(settling)
    settling = setTimeout(() => {
      settling = undefined
      const el = inColumn.value ? band.value : null
      const top = el?.getBoundingClientRect().top
      room.leave()
      if (!el || top === undefined) return
      void nextTick(() => {
        const grown = top - el.getBoundingClientRect().top
        if (grown > 0) ownScrollTo(el.scrollTop - grown)
      })
    }, REST_MS)
  }
  // A scroll the reader begins inside the band while the card is waiting to go makes it wait for
  // that one too: the room's own scroll of the card's going must not land under a scroll still moving.
  const onInput = (event: Event) => {
    if (settling !== undefined && band.value?.contains(event.target as Node)) leaveAtRest()
  }
  const onScroll = () => {
    if (own) return
    // Not the reader's while the page settles at the live end: the browser keeps them there and reports a scroll all the same.
    if (!atEnd() && readers()) leaveAtRest()
    sticking = atEnd()
    if (atBottom()) unseen.value = 0
  }
  // The band, and the ledger panel in it, scroll without telling the window. A scroll of the panel
  // is always the reader's: the stream may stand at its live end all the same.
  const onInner = (event: Event) => {
    if (event.target === band.value) onScroll()
    else if (event.target instanceof HTMLElement && event.target.matches(PANEL_SCROLL)) {
      if (own) return
      if (readers()) leaveAtRest()
    }
  }

  watch(room.grows, async (count, before) => {
    if (!before) return
    if (!atBottom()) {
      unseen.value += Math.max(0, count - before) // the follow rule: nothing moves a reader who scrolled up
      return
    }
    await nextTick()
    toEnd()
  })
  function jump() {
    unseen.value = 0
    toEnd()
  }

  // What the room leaves free is below the turn strip (and the card under it) and, where the
  // composer is shown, above it; what a link names inside the band is kept inside the box that
  // scrolls it (the band, or the ledger panel).
  onFreeBand(() => [
    shown(room.strip.value)?.getBoundingClientRect().bottom ?? 0,
    shown(room.dock.value)?.getBoundingClientRect().top ?? window.innerHeight,
  ])
  onOwnScroll(ownScrollTo)
  onScroller((el) => (inColumn.value ? ((el.closest(PANEL_SCROLL) ?? el.closest('.band')) as HTMLElement | null) : null))
  window.addEventListener('scroll', onScroll, { passive: true })
  document.addEventListener('scroll', onInner, { capture: true, passive: true })
  window.addEventListener('focusin', onFocusIn)
  window.addEventListener('resize', onResize)
  for (const name of INPUTS) document.addEventListener(name, onInput, { capture: true, passive: true })
  // What the band holds: its size is what moves the live end.
  const settled = typeof ResizeObserver === 'function' ? new ResizeObserver(() => { if (sticking) toEnd() }) : undefined
  let held: Element | null = null
  watch(
    band,
    (el) => {
      if (held) settled?.unobserve(held)
      held = el?.firstElementChild ?? null
      if (held) settled?.observe(held)
    },
    { flush: 'post' },
  )
  onBeforeUnmount(() => {
    clearTimeout(settling)
    settled?.disconnect()
    for (const name of INPUTS) document.removeEventListener(name, onInput, { capture: true })
    window.removeEventListener('scroll', onScroll)
    document.removeEventListener('scroll', onInner, { capture: true })
    window.removeEventListener('focusin', onFocusIn)
    window.removeEventListener('resize', onResize)
  })

  return { unseen, jump, toStart, toEnd }
}
