// The room's skip links (R1 lenses:ADWEB-5): the keyboard reaches the stream, the ledger and the
// message box after a few stops, not after every permalink of a long transcript and every control
// of the ledger (124, on the room the review measured).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { FakeSource, mountRoom, resetRoom, sampleEvents, speech } from './testSupport/roomKit'
import { failOnVueWarn } from './testSupport/vueWarn'

const FOCUSABLE = 'a[href], button, input, select, textarea, [tabindex]'
/** What the Tab key stops at under `root`, in its order: what is focusable, neither disabled, nor
 * kept out of the order, nor under something hidden. */
const stops = (root: ParentNode): HTMLElement[] =>
  [...root.querySelectorAll<HTMLElement>(FOCUSABLE)].filter(
    (el) => !el.hasAttribute('disabled') && el.getAttribute('tabindex') !== '-1' && !el.closest('[hidden]'),
  )
const said = (els: HTMLElement[]) => els.map((el) => (el.textContent ?? '').replace(/\s+/g, ' ').trim())

/** A debate two seats have filled with forty speeches in round 1. */
const longDebate = () => [
  sampleEvents()[0],
  ...Array.from({ length: 40 }, (_, i) =>
    speech(i + 2, 1, i % 2 ? 's2' : 's1', i % 2 ? 'Bot' : 'Ana', `Speech number ${i}.`, '2026-11-23T08:02:00Z'),
  ),
]

// Every mount of this file is held to a console Vue never warned on (I-105, NEW-726): the check
// the guard returns alone fails on a warning and restores its spy, so it runs after each test.
let unwarned: () => void
beforeEach(() => {
  unwarned = failOnVueWarn()
  vi.stubGlobal('EventSource', FakeSource)
})
afterEach(() => {
  unwarned()
  resetRoom()
})

describe("the room's skip links", () => {
  it('come right after the way back, before every other stop of a long room', async () => {
    const { wrapper } = await mountRoom({ events: longDebate() })
    const order = stops(wrapper.element)
    const links = wrapper.findAll('nav.skip-links a')

    expect(said(links.map((a) => a.element as HTMLElement))).toEqual([
      'Skip to stream',
      'Skip to ledger',
      'Skip to the message box',
    ])
    expect(order.slice(1, 4)).toEqual(links.map((a) => a.element as HTMLElement)) // the first stop is the way back
    // What the links pass: a permalink per speech, then the ledger's controls, all before the message box.
    const dock = wrapper.get('.dock').element
    const first = order.findIndex((el) => dock.contains(el))
    expect(first).toBeGreaterThan(40)
    expect(stops(dock)[0].tagName).toBe('SELECT') // the message box's kind, then its text
  })

  it('take the focus to the part each names, where the next Tab starts inside it', async () => {
    const { wrapper } = await mountRoom({ events: longDebate() })
    const links = wrapper.findAll('nav.skip-links a')
    const stream = wrapper.get('.stream-col').element
    const ledger = wrapper.get('.ledger-col').element
    const dock = wrapper.get('.dock').element
    // The containers take the focus and are no stops of their own: the links are the way in.
    expect([stream, ledger, dock].map((el) => el.getAttribute('tabindex'))).toEqual(['-1', '-1', '-1'])
    expect(links.map((a) => a.attributes('href'))).toEqual([`#${stream.id}`, `#${ledger.id}`, `#${dock.id}`])

    await links[0].trigger('click')
    await flushPromises()
    expect(document.activeElement).toBe(stream)

    await links[1].trigger('click')
    await flushPromises()
    expect(document.activeElement).toBe(ledger)

    await links[2].trigger('click')
    await flushPromises()
    expect(document.activeElement).toBe(dock)
    // Side by side (a wide screen) nothing else moved: the ledger stays where it was and the link names no tab.
    expect(wrapper.vm.$route.query.view).toBeUndefined()
  })

  it('open the column each names first where one column is shown at a time', async () => {
    const { wrapper } = await mountRoom({ events: longDebate(), narrow: 'tablet' }) // one column at a time
    const links = wrapper.findAll('nav.skip-links a')

    await links[1].trigger('click')
    await flushPromises()
    const stream = wrapper.get('.stream-col')
    const ledger = wrapper.get('.ledger-col')
    expect(ledger.classes()).not.toContain('hidden_small') // shown before it took the focus
    expect(stream.classes()).toContain('hidden_small')
    expect(document.activeElement).toBe(ledger.element)
    expect(wrapper.vm.$route.query.view).toBe('claims')

    await links[2].trigger('click') // the message box goes with the stream
    await flushPromises()
    expect(wrapper.get('.stream-col').classes()).not.toContain('hidden_small')
    expect(wrapper.get('.dock').classes()).not.toContain('hidden_small')
    expect(wrapper.get('.ledger-col').classes()).toContain('hidden_small')
    expect(document.activeElement).toBe(wrapper.get('.dock').element)
    expect(wrapper.vm.$route.query.view).toBeUndefined()
  })
})
