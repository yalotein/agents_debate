// The room's column layout (design 32, its layout rules; issue I-046). Where the window leaves the
// room's bands enough height, the room is a column as high as the viewport under the app bar: the
// room bar, the turn strip and the composer stay where they are, and the band between them is the
// one that scrolls. From 1024px, where the stream and the ledger stand side by side, that is from
// 640px high; from 768px, where the switch between them and a room bar of two rows stand in the
// column too, from 800px. Below that the page scrolls, with the turn strip and the composer sticky,
// as before. Room.vue and the panels in it key the layout on the `in-column` class this gives, read
// from this query, so the page and what scrolls in it never disagree.
// The band's floor (K:WEB-2): a human seat's editor with a duty grows to three fifths of the column
// and left the band a sliver on a desktop, less still under the catch-up card. The band now keeps
// `BAND_FLOOR` while the composer's place can keep `DOCK_FLOOR` under it (the editor scrolls inside
// itself below what its content needs); when the two do not both fit, the band gives way first.
import { nextTick, onBeforeUnmount, ref, watch, type Ref } from 'vue'

export const COLUMN = '(min-width: 1024px) and (min-height: 640px), (min-width: 768px) and (min-height: 800px)'

export const BAND_FLOOR = 180
export const DOCK_FLOOR = 160

/** Whether the page is in the column layout; kept as the page is resized. */
export function useColumnLayout(): Ref<boolean> {
  const query = typeof window.matchMedia === 'function' ? window.matchMedia(COLUMN) : null
  const inColumn = ref(query?.matches ?? false)
  const changed = (event: MediaQueryListEvent) => (inColumn.value = event.matches)
  query?.addEventListener('change', changed)
  onBeforeUnmount(() => query?.removeEventListener('change', changed))
  return inColumn
}

/** Gives the room's column its height in the column layout: from where the page puts it to the
 * bottom of the viewport, with the page's own padding under it won back (a margin of as much), so
 * the composer ends at the viewport's edge and the window does not scroll. Measured from the page,
 * so the app bar, the page's own padding, the breadcrumb and the offline banner are each as they
 * are. Below the column layout the column has no height and no margin of its own. */
export function useColumnHeight(column: Ref<HTMLElement | null>, inColumn: Ref<boolean>, online: Ref<boolean>): void {
  const fit = () => {
    const el = column.value
    if (!el) return
    if (!inColumn.value) {
      el.style.removeProperty('height')
      el.style.removeProperty('margin-bottom')
      return
    }
    const under = parseFloat(getComputedStyle(el.parentElement!).paddingBottom) || 0
    const top = el.getBoundingClientRect().top + window.scrollY
    el.style.height = `${Math.max(0, document.documentElement.clientHeight - top)}px`
    el.style.marginBottom = under ? `-${under}px` : ''
  }
  watch([column, inColumn], fit, { flush: 'post' }) // once the column is in the page
  watch(online, () => void nextTick(fit)) // the offline banner comes and goes above the room
  window.addEventListener('resize', fit)
  onBeforeUnmount(() => window.removeEventListener('resize', fit))
}

/** Gives the band its floor in the column layout, as `--band-floor` on the room (Room.vue reads it):
 * the most the band may keep short of what leaves the composer's place `DOCK_FLOOR`, out of what the
 * two share, from the band's top to the composer's foot less the composer's own margin above it.
 * Measured, not counted: the bands above (the room bar, the turn strip and a late joiner's catch-up
 * card) are each as they are. Written again when the window changes, when a band above changes size,
 * since the card comes and goes, and when the composer's place changes size, since it is hidden by a
 * ledger tab where one column is shown at a time and shown again by the stream. With no composer's
 * place shown the band keeps all. */
export function useBandFloor(room: Ref<HTMLElement | null>, inColumn: Ref<boolean>): void {
  let watched: ResizeObserver | undefined
  const fit = () => {
    const el = room.value
    if (!el) return
    const band = el.querySelector<HTMLElement>('.band')
    const dock = el.querySelector<HTMLElement>('.dock')
    if (!inColumn.value || !band || !dock || !dock.getClientRects().length) return el.style.removeProperty('--band-floor')
    // From the band's top to the composer's own foot. What lies between the two, the composer's
    // margin above it, is neither's: so the `DOCK_FLOOR` the composer keeps are its own box (the
    // live Check measures the box).
    const between = parseFloat(getComputedStyle(dock).marginTop) || 0
    const shared = dock.getBoundingClientRect().bottom - between - band.getBoundingClientRect().top
    el.style.setProperty('--band-floor', `${Math.max(0, Math.min(BAND_FLOOR, shared - DOCK_FLOOR))}px`)
  }
  const settle = () => {
    watched?.disconnect()
    fit()
    // A band above that changes size moves the band's top: the card comes, or the room bar wraps.
    // The composer's place is watched too (ADFIX-1): on a tablet in portrait a ledger tab hides it
    // and the Stream shows it again, and an element reports its size once it is shown, so the floor
    // is measured again there and not left off until the window changes. What the measuring writes
    // may change the place's own size once more; the value it reads does not move, so it converges.
    if (typeof ResizeObserver === 'function' && room.value) {
      watched = new ResizeObserver(fit)
      for (const child of room.value.children) {
        if (child instanceof HTMLElement && !child.classList.contains('band')) watched.observe(child)
      }
    }
  }
  watch([room, inColumn], settle, { flush: 'post' }) // once the room is in the page, laid out
  window.addEventListener('resize', fit)
  onBeforeUnmount(() => {
    window.removeEventListener('resize', fit)
    watched?.disconnect()
  })
}
