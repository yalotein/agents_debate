// Row K.3 (I-050, NEW-386): the states a room's link carries (design 30 line 183). The room's open
// panel is `?view=<ledger tab>`; a selected claim, source and question are `?claim=`, `?source=` and
// `?question=`; a selection writes its own key and keeps every other; a link with one of them, or
// with a speech (`?speech=`), opens the room on it, brought into view clear of the room's sticky
// bands. The keys and the scroll itself are in sharedLink.test.ts, the report's states in
// reportLink.test.ts.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { i18n, setLang } from './i18n'
import type { Entry } from './pages/report/record'
import Transcript from './pages/report/Transcript.vue'
import {
  FakeResizeObserver, FakeSource, mountRoom, nextFrame, openOverflowMenu, resetRoom, sampleDebate, sampleEvents,
  scrollToDispatchesScroll, speech, stubResizeObserver, storedEvent,
} from './testSupport/roomKit'
import { failOnVueWarn } from './testSupport/vueWarn'

type Row = Record<string, unknown>
const flush = async () => {
  await flushPromises()
  await flushPromises()
}
const scrolled = () => HTMLElement.prototype.scrollIntoView as unknown as ReturnType<typeof vi.fn>

/** A ledger with two claims, two sources (S1 cited for A1, S2 against it) and two questions. */
function ledger(): Row {
  return {
    debate_id: 'd1',
    claims: [
      {
        label: 'A1', seat_id: 's1', round: 1, text: 'Ships fast', status: 'contested',
        evidence: [{ url: 'https://a.example/one', title: 'One', reachable: true, grounded: null }],
        replies: [{
          seat_id: 's2', round: 2, move: 'rebut', text: 'Needs tests',
          evidence: [{ url: 'https://b.example/two', title: 'Two', reachable: false, grounded: null }],
          answered_round: null, withdrawn_round: null,
        }],
      },
      { label: 'B1', seat_id: 's2', round: 2, text: 'Conceded point', status: 'conceded', evidence: [], replies: [] },
    ],
    questions: [
      { label: 'Q1', seat_id: 's2', to_seat_id: 's1', claim: 'A1', text: 'What is the cost?', status: 'open', round: 2 },
      { label: 'Q2', seat_id: null, to_seat_id: null, claim: null, text: 'Who pays?', status: 'open', round: 2 },
    ],
    blind_spots: [],
  }
}

/** The stored events, with the turn offered to Ana, who owes an answer on A1 and on Q1. */
function withDuty(): Row[] {
  const offered = {
    ...storedEvent(5, 'turn.offered', {
      turn_id: 't1', stage: 'rebuttal', deadline_at: '2026-11-23T08:18:00Z', obligations: [{ label: 'A1', by: 'B' }, { label: 'Q1', by: 'B' }],
    }),
    seat_id: 's1', actor: { kind: 'runner', id: null },
  }
  return [...sampleEvents(), offered]
}

const ended = (method: string, path: string) =>
  method === 'GET' && path.endsWith('/debates/d1') ? new Response(JSON.stringify({ ...sampleDebate(), status: 'completed' })) : null

beforeEach(() => {
  setActivePinia(createPinia())
  FakeSource.instances = []
  FakeSource.latest = null
  vi.stubGlobal('EventSource', FakeSource)
  Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', { value: vi.fn(), configurable: true, writable: true })
  Object.defineProperty(navigator, 'clipboard', { value: { writeText: vi.fn().mockResolvedValue(undefined) }, configurable: true })
})

afterEach(resetRoom)

describe('?view= names the open panel', () => {
  it('is written by each ledger tab, by People and by Memory, and taken out by the Stream', async () => {
    const check = failOnVueWarn()
    const { wrapper, router } = await mountRoom({ ledger: ledger() })
    check()
    const query = () => router.currentRoute.value.query
    expect(query()).toEqual({})
    expect(wrapper.get('.stream-col').classes()).not.toContain('hidden_small')
    await wrapper.get('.switch button:nth-child(2)').trigger('click') // the ledger, on its first tab
    await flush()
    expect(query()).toEqual({ view: 'claims' })
    await wrapper.get('#ledger-tab-evidence').trigger('click')
    await flush()
    expect(query()).toEqual({ view: 'evidence' })
    await wrapper.get('[data-testid="room-here"]').trigger('click') // "n here" opens People
    await flush()
    expect(query()).toEqual({ view: 'people' })
    await wrapper.findAll('[role="tab"]').find((tab) => tab.text() === 'Memory')!.trigger('click')
    await flush()
    expect(query()).toEqual({ view: 'memory' })
    expect(wrapper.get('[data-testid="memory-tab-shell"]').isVisible()).toBe(true)
    await wrapper.get('.switch button:nth-child(1)').trigger('click') // back to the stream
    await flush()
    expect(query()).toEqual({})
    expect(wrapper.get('.stream-col').classes()).not.toContain('hidden_small')
  })

  it('opens the room on the panel a link names, on a phone where one column is shown at a time', async () => {
    scrollToDispatchesScroll()
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom({ ledger: ledger(), query: { view: 'people' }, narrow: true })
    check()
    expect(wrapper.get('#ledger-panel-people').isVisible()).toBe(true)
    expect(wrapper.get('#ledger-panel-claims').isVisible()).toBe(false)
    expect(wrapper.get('.stream-col').classes()).toContain('hidden_small')
    expect(wrapper.get('.dock').classes()).toContain('hidden_small') // a ledger tab has the screen to itself
    expect(window.scrollTo).not.toHaveBeenCalled() // not at the live end: on the panel the sender saw
    wrapper.unmount()

    const memory = await mountRoom({ ledger: ledger(), query: { view: 'memory' }, narrow: true })
    expect(memory.wrapper.get('[data-testid="memory-tab-shell"]').isVisible()).toBe(true)
    memory.wrapper.unmount()

    // A value that names no panel is ignored: the room opens on the stream and keeps the link as it is.
    const odd = await mountRoom({ ledger: ledger(), query: { view: 'stream' } })
    expect(odd.wrapper.get('.stream-col').classes()).not.toContain('hidden_small')
    expect(odd.router.currentRoute.value.query).toEqual({ view: 'stream' })
  })
})

describe('?speech= names one speech', () => {
  const entries: Entry[] = [
    { kind: 'speech', seq: 2, round: 1, stage: 'opening', seat: null, speaker: 'Ana', text: 'First.', sources: [], ledgerParse: 'ok', claimLabels: [], replyClaims: [], obligations: [] },
    { kind: 'speech', seq: 4, round: 2, stage: 'rebuttal', seat: null, speaker: 'Bot', text: 'Second.', sources: [], ledgerParse: 'ok', claimLabels: [], replyClaims: [], obligations: [] },
  ]
  const mountTranscript = (props: Record<string, unknown> = {}) =>
    mount(Transcript, {
      attachTo: document.body,
      props: { entries: [], letters: new Map(), seats: [], speech: '4', ...props },
      global: { plugins: [i18n] },
    })

  it('is brought into view once the list shows it, as late as the events that land after a page is drawn, and never again', async () => {
    const view = mountTranscript() // drawn before its events: nothing to bring into view yet
    expect(scrolled()).not.toHaveBeenCalled()
    await view.setProps({ entries }) // the events land
    await flushPromises()
    expect(view.get('#seq-4').classes()).toContain('speech-highlighted')
    expect(scrolled()).toHaveBeenCalledTimes(1)
    expect(scrolled().mock.instances[0]).toBe(document.getElementById('seq-4'))
    await view.setProps({ entries: [...entries, { ...entries[0], seq: 6 }] }) // a later speech
    await flushPromises()
    expect(scrolled()).toHaveBeenCalledTimes(1)
    view.unmount()
  })

  it('opens the room on that speech by the room\'s own scroll too: the catch-up card stays until the reader scrolls', async () => {
    const height = vi.spyOn(document.body, 'scrollHeight', 'get')
    height.mockReturnValue(1400) // a page longer than the window: its scroll events are not at the end
    HTMLElement.prototype.scrollIntoView = vi.fn(() => window.dispatchEvent(new Event('scroll')))
    const { wrapper } = await mountRoom({ ledger: ledger(), query: { speech: '4' } })
    await nextFrame()
    await nextFrame()
    expect(wrapper.find('[data-testid="catchup-card"]').exists()).toBe(true) // the room scrolled, not the reader
    expect(wrapper.get('#seq-4').classes()).toContain('speech-highlighted')
    window.dispatchEvent(new Event('scroll')) // the reader scrolls: the card goes
    await flushPromises()
    expect(wrapper.find('[data-testid="catchup-card"]').exists()).toBe(false)
    height.mockRestore()
  })
})

describe('?claim= names the selected claim', () => {
  it('is written by selecting a claim, which opens the stream: the other keys kept, `view` out; the same claim again takes it out', async () => {
    const check = failOnVueWarn()
    const { wrapper, router } = await mountRoom({ ledger: ledger(), query: { speech: '4', view: 'evidence', source: 'S1' } })
    check()
    const query = () => router.currentRoute.value.query
    expect(wrapper.get('#ledger-panel-evidence').isVisible()).toBe(true) // opened as the link says
    await wrapper.get('#ledger-tab-claims').trigger('click')
    await flush()
    expect(query()).toEqual({ speech: '4', source: 'S1', view: 'claims' })
    await wrapper.get('[data-testid="claim-A1"] .claim-trigger').trigger('click')
    await flush()
    expect(query()).toEqual({ speech: '4', source: 'S1', claim: 'A1' }) // the claim's speeches take the screen
    expect(wrapper.get('.stream-col').classes()).not.toContain('hidden_small')
    expect(wrapper.get('[data-testid="claim-stream-filter"]').text()).toContain('Showing speeches for A1')
    expect(wrapper.get('[data-testid="claim-A1"] .claim-trigger').attributes('aria-pressed')).toBe('true')

    // Back in the ledger: another claim replaces it, and the same one again takes it out.
    await wrapper.get('.switch button:nth-child(2)').trigger('click')
    await flush()
    await wrapper.get('[data-testid="claim-B1"] .claim-trigger').trigger('click')
    await flush()
    expect(query()).toEqual({ speech: '4', source: 'S1', claim: 'B1' })
    await wrapper.get('.switch button:nth-child(2)').trigger('click')
    await flush()
    await wrapper.get('[data-testid="claim-B1"] .claim-trigger').trigger('click')
    await flush()
    expect(query()).toEqual({ speech: '4', source: 'S1', view: 'claims' })
    expect(wrapper.find('[data-testid="claim-stream-filter"]').exists()).toBe(false)

    // "Show all" in the stream takes the claim out of the link too.
    await wrapper.get('[data-testid="claim-A1"] .claim-trigger').trigger('click')
    await flush()
    await wrapper.get('[data-testid="claim-stream-filter"] button').trigger('click')
    await flush()
    expect(query()).toEqual({ speech: '4', source: 'S1' })
  })

  it('opens the room on the claim a link names: its speeches in the stream, the first of them in view, not the live end', async () => {
    scrollToDispatchesScroll()
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom({ ledger: ledger(), query: { claim: 'A1' } })
    check()
    expect(window.scrollTo).not.toHaveBeenCalled()
    expect(wrapper.get('[data-testid="claim-stream-filter"]').text()).toContain('Showing speeches for A1')
    expect(wrapper.get('#seq-2').classes()).toContain('speech-highlighted') // the speech that made the claim
    expect(wrapper.get('#seq-4').classes()).toContain('speech-highlighted') // and the rebuttal of it
    expect(wrapper.find('#seq-3').exists()).toBe(false) // the message between them is no speech of the claim
    expect(scrolled()).toHaveBeenCalledTimes(1)
    expect(scrolled().mock.instances[0]).toBe(document.getElementById('seq-2'))
    expect(scrolled()).toHaveBeenLastCalledWith({ block: 'center' }) // to the middle: the turn strip and the composer cover the edges
  })

  it("brings what it names into view by the room's own scroll: the catch-up card stays until the reader scrolls", async () => {
    const height = vi.spyOn(document.body, 'scrollHeight', 'get')
    height.mockReturnValue(1400) // a page longer than the window: its scroll events are not at the end
    HTMLElement.prototype.scrollIntoView = vi.fn(() => window.dispatchEvent(new Event('scroll')))
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom({ ledger: ledger(), query: { view: 'evidence', source: 'S2' }, narrow: true })
    check()
    await nextFrame()
    expect(wrapper.find('[data-testid="catchup-card"]').exists()).toBe(true) // the room scrolled, not the reader
    expect(wrapper.get('[data-testid="source-S2"]').classes()).toContain('picked')

    window.dispatchEvent(new Event('scroll')) // the reader scrolls: the card goes
    await flushPromises()
    expect(wrapper.find('[data-testid="catchup-card"]').exists()).toBe(false)
    height.mockRestore()
  })

  it('ends on a speech of the claim the link names too, which the transcript brings into view itself', async () => {
    const both = await mountRoom({ ledger: ledger(), query: { claim: 'A1', speech: '4' } }) // Bot's rebuttal of A1
    expect(scrolled()).toHaveBeenCalledTimes(1)
    expect(scrolled().mock.instances[0]).toBe(document.getElementById('seq-4'))
    both.wrapper.unmount()
    scrolled().mockClear()

    // A speech the link names that is none of the claim's (here the message between them): the
    // transcript brings none into view, and the room comes to the speech that made the claim.
    await mountRoom({ ledger: ledger(), query: { claim: 'A1', speech: '3' } })
    expect(scrolled()).toHaveBeenCalledTimes(1)
    expect(scrolled().mock.instances[0]).toBe(document.getElementById('seq-2'))
  })

  it('keeps what it brings into view below the turn strip and above the composer, where the middle of the window is not the middle of what is free', async () => {
    scrollToDispatchesScroll()
    // A phone 844 high: the turn strip with the catch-up card ends at 324, the composer starts at 608.
    const place = (top: number, bottom: number) => ({ top, bottom, height: bottom - top, left: 0, right: 0, width: 0, x: 0, y: top }) as DOMRect
    let lands = place(0, 0) // where the element stands after the browser centred it in a 768-high window
    const box = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      if (this.classList.contains('sticky-strip')) return place(60, 324)
      if (this.classList.contains('dock')) return place(608, 844)
      return lands
    })
    vi.spyOn(HTMLElement.prototype, 'getClientRects').mockImplementation(function (this: HTMLElement) {
      return (this.isConnected ? [{}] : []) as unknown as DOMRectList
    })
    try {
      // A row 250 high centred in the window (384) would start under the card: it is moved below it.
      lands = place(259, 509)
      const under = await mountRoom({ ledger: ledger(), query: { view: 'evidence', source: 'S2' } })
      expect(window.scrollTo).toHaveBeenLastCalledWith({ top: 259 - 324 })
      under.wrapper.unmount()
      // One that would end under the composer, and one taller than the free band (moved to start below the card).
      for (const [where, to] of [[[400, 650], 650 - 608], [[300, 600], 300 - 324]] as const) {
        lands = place(where[0], where[1])
        const room = await mountRoom({ ledger: ledger(), query: { view: 'evidence', source: 'S2' } })
        expect(window.scrollTo).toHaveBeenLastCalledWith({ top: to })
        room.wrapper.unmount()
      }
    } finally {
      box.mockRestore()
      vi.restoreAllMocks()
    }
  })

  it('keeps a speech clear of the bands once the browser has given it the size of its text, a frame or two after it was brought into view', async () => {
    scrollToDispatchesScroll()
    stubResizeObserver()
    const place = (top: number, bottom: number) => ({ top, bottom, height: bottom - top, left: 0, right: 0, width: 0, x: 0, y: top }) as DOMRect
    const rendered = (el: HTMLElement) => el.isConnected && el.style.display !== 'none'
    let measured = 0 // undrawn, a speech off screen has the size the browser gives it, not that of its text
    const box = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      if (this.classList.contains('sticky-strip')) return place(60, 324)
      if (this.classList.contains('dock')) return place(608, 844)
      if (!rendered(this)) return place(0, 0)
      return measured++ < 2 ? place(362, 482) : place(362, 640) // its box is read twice before it is laid out
    })
    vi.spyOn(HTMLElement.prototype, 'getClientRects').mockImplementation(function (this: HTMLElement) {
      return (rendered(this) ? [{}] : []) as unknown as DOMRectList
    })
    try {
      const { wrapper } = await mountRoom({ ledger: ledger(), query: { claim: 'A1' } })
      // The placeholder fits the free band: the page does not move yet.
      expect(window.scrollTo).not.toHaveBeenCalled()
      FakeResizeObserver.resized(document.getElementById('seq-2')!) // the browser has laid out its text
      expect(window.scrollTo).toHaveBeenCalledTimes(1)
      expect(window.scrollTo).toHaveBeenLastCalledWith({ top: 640 - 608 })
      wrapper.unmount()

      // A speech hidden before then (the reader opened the ledger) is left where it is.
      const hidden = await mountRoom({ ledger: ledger(), query: { claim: 'A1' } })
      document.getElementById('seq-2')!.style.display = 'none'
      vi.mocked(window.scrollTo).mockClear()
      FakeResizeObserver.resized(document.getElementById('seq-2')!)
      expect(window.scrollTo).not.toHaveBeenCalled()
      hidden.wrapper.unmount()
    } finally {
      box.mockRestore()
      vi.restoreAllMocks()
    }
  })

  it('selects a claim the ledger brings after the room opened, and comes to its speech when it arrives', async () => {
    const check = failOnVueWarn()
    const { wrapper, router } = await mountRoom({ ledger: ledger(), query: { claim: 'A2' } })
    check()
    expect(wrapper.find('[data-testid="claim-stream-filter"]').exists()).toBe(false) // not stored yet: nothing to select
    FakeSource.latest?.emit('speech.accepted', speech(5, 2, 's1', 'Ana', 'Late claim.', '2026-11-23T08:03:20Z'))
    await flush()
    expect(wrapper.find('[data-testid="claim-stream-filter"]').exists()).toBe(false) // the speech alone names no claim yet
    expect(scrolled()).not.toHaveBeenCalled()
    FakeSource.latest?.emit('claim.added', storedEvent(6, 'claim.added', { label: 'A2', seat: 'A', round: 2, text: 'Late claim.', evidence: [] }))
    await flush()
    expect(wrapper.get('[data-testid="claim-stream-filter"]').text()).toContain('Showing speeches for A2')
    expect(wrapper.get('[data-testid="claim-A2"] .claim-trigger').attributes('aria-pressed')).toBe('true')
    expect(scrolled()).toHaveBeenCalledTimes(1) // the speech that made it
    expect(scrolled().mock.instances[0]).toBe(document.getElementById('seq-5'))
    // A later speech does not pull the reader back to it.
    FakeSource.latest?.emit('speech.accepted', speech(7, 2, 's2', 'Bot', 'Another speech.', '2026-11-23T08:03:40Z'))
    await flush()
    expect(scrolled()).toHaveBeenCalledTimes(1)
    expect(router.currentRoute.value.query).toEqual({ claim: 'A2' })
  })

  it('is left alone when it names no claim of this debate: nothing is selected and the room opens at its top', async () => {
    scrollToDispatchesScroll()
    const check = failOnVueWarn()
    const { wrapper, router } = await mountRoom({ ledger: ledger(), query: { claim: 'Z9' } })
    check()
    expect(wrapper.find('[data-testid="claim-stream-filter"]').exists()).toBe(false)
    expect(window.scrollTo).not.toHaveBeenCalled()
    expect(router.currentRoute.value.query).toEqual({ claim: 'Z9' })
  })
})

describe('?source= names a row of the evidence table', () => {
  it('is written by the row\'s label, a toggle that replaces the row named before; the same row again takes it out', async () => {
    const check = failOnVueWarn()
    const { wrapper, router } = await mountRoom({ ledger: ledger(), query: { claim: 'B1', speech: '2' } })
    check()
    const query = () => router.currentRoute.value.query
    await wrapper.get('#ledger-tab-evidence').trigger('click')
    await flush()
    await wrapper.get('[data-testid="source-S2"] .pick').trigger('click')
    await flush()
    expect(query()).toEqual({ claim: 'B1', speech: '2', view: 'evidence', source: 'S2' }) // the claim and the speech are kept
    const row = wrapper.get('[data-testid="source-S2"]')
    expect(row.classes()).toContain('picked')
    expect(row.get('.pick').attributes('aria-pressed')).toBe('true')
    expect(row.get('.pick').attributes('aria-label')).toBe('Select source S2')
    expect(wrapper.get('[data-testid="source-S1"] .pick').attributes('aria-pressed')).toBe('false')
    expect(wrapper.get('[data-testid="source-S1"]').classes()).not.toContain('picked')
    setLang('zh')
    await flush()
    expect(wrapper.get('[data-testid="source-S2"] .pick').attributes('aria-label')).toBe('选中来源 S2')
    setLang('en')
    await flush()
    await wrapper.get('[data-testid="source-S1"] .pick').trigger('click') // another row replaces it
    await flush()
    expect(query().source).toBe('S1')
    expect(wrapper.get('[data-testid="source-S2"]').classes()).not.toContain('picked')
    await wrapper.get('[data-testid="source-S1"] .pick').trigger('click') // the same again: out
    await flush()
    expect(query()).toEqual({ claim: 'B1', speech: '2', view: 'evidence' })
    expect(wrapper.get('[data-testid="source-S1"]').classes()).not.toContain('picked')
  })

  it('opens the Evidence tab on the row a link names, by its label or by the number the design writes, and brings it into view', async () => {
    for (const value of ['S2', '2']) {
      scrolled().mockClear()
      const check = failOnVueWarn()
      const { wrapper } = await mountRoom({ ledger: ledger(), query: { source: value }, narrow: true })
      check()
      expect(wrapper.get('#ledger-panel-evidence').isVisible()).toBe(true)
      expect(wrapper.get('[data-testid="source-S2"]').classes()).toContain('picked')
      expect(wrapper.get('[data-testid="source-S1"]').classes()).not.toContain('picked')
      expect(scrolled()).toHaveBeenCalledTimes(1)
      expect(scrolled().mock.instances[0]).toBe(document.getElementById('source-S2'))
      wrapper.unmount()
    }
    // A row of a tab the link names instead stays selected for when the reader opens that tab.
    const other = await mountRoom({ ledger: ledger(), query: { source: 'S1', view: 'claims' } })
    expect(other.wrapper.get('#ledger-panel-claims').isVisible()).toBe(true)
    expect(other.wrapper.find('[data-testid="source-S1"]').exists()).toBe(false)
    await other.wrapper.get('#ledger-tab-evidence').trigger('click')
    await flush()
    expect(other.wrapper.get('[data-testid="source-S1"]').classes()).toContain('picked')
  })
})

describe('?question= names an open question', () => {
  it('is written by the question\'s label and by its chip under "Must answer"; the same question again takes it out', async () => {
    const check = failOnVueWarn()
    const { wrapper, router } = await mountRoom({ ledger: ledger(), events: withDuty(), query: { source: 'S1' } })
    check()
    const query = () => router.currentRoute.value.query
    await wrapper.get('[data-testid="must-answer"] .ob-chip:nth-child(2)').trigger('click') // "Q1 asked by B Bot"
    await flush()
    expect(query()).toEqual({ source: 'S1', view: 'questions', question: 'Q1' })
    const row = wrapper.get('[data-testid="question-Q1"]')
    expect(row.classes()).toContain('picked')
    expect(row.get('.pick').attributes('aria-pressed')).toBe('true')
    expect(row.get('.pick').attributes('aria-label')).toBe('Select question Q1')
    expect(wrapper.get('[data-testid="question-Q2"] .pick').attributes('aria-pressed')).toBe('false')

    await wrapper.get('[data-testid="question-Q2"] .pick').trigger('click') // another question replaces it
    await flush()
    expect(query()).toEqual({ source: 'S1', view: 'questions', question: 'Q2' })
    expect(wrapper.get('[data-testid="question-Q1"]').classes()).not.toContain('picked')
    await wrapper.get('[data-testid="question-Q2"] .pick').trigger('click') // the same again: out
    await flush()
    expect(query()).toEqual({ source: 'S1', view: 'questions' })
    expect(wrapper.get('[data-testid="question-Q2"]').classes()).not.toContain('picked')
  })

  it('opens the Questions tab on the question a link names, by its label or by its number, and brings it into view', async () => {
    for (const value of ['Q2', '2']) {
      scrolled().mockClear()
      const check = failOnVueWarn()
      const { wrapper } = await mountRoom({ ledger: ledger(), query: { question: value }, narrow: true })
      check()
      expect(wrapper.get('#ledger-panel-questions').isVisible()).toBe(true)
      expect(wrapper.get('[data-testid="question-Q2"]').classes()).toContain('picked')
      expect(wrapper.get('[data-testid="question-Q1"]').classes()).not.toContain('picked')
      expect(scrolled()).toHaveBeenCalledTimes(1)
      expect(scrolled().mock.instances[0]).toBe(document.getElementById('question-Q2'))
      wrapper.unmount()
    }
  })
})

describe('the link a reader sends', () => {
  it('"Copy room link" copies the debate\'s one link with what the room\'s link names', async () => {
    const check = failOnVueWarn()
    const phone = await mountRoom({ ledger: ledger(), query: { view: 'people', claim: 'B1' }, narrow: true })
    check()
    const item = (await openOverflowMenu(phone.wrapper)).find((entry) => entry.dataset.testid === 'menu-copy-link')!
    item.click()
    await flush()
    expect(navigator.clipboard.writeText).toHaveBeenLastCalledWith(
      `${window.location.origin}/w/team_1/debates/d1?view=people&claim=B1`,
    )
    phone.wrapper.unmount()

    const desk = await mountRoom({ ledger: ledger() })
    await desk.wrapper.get('.bar-controls button').trigger('click') // the bar's own Copy button
    await flush()
    expect(navigator.clipboard.writeText).toHaveBeenLastCalledWith(`${window.location.origin}/w/team_1/debates/d1`)
  })

  it('a link to a room whose debate has ended opens the report on what the link names, the speech above all', async () => {
    const speechLink = await mountRoom({ query: { speech: '4', claim: 'A1', view: 'evidence', source: 'S1' }, onFetch: ended })
    await flush()
    expect(speechLink.router.currentRoute.value.fullPath).toBe(
      '/w/team_1/debates/d1/transcript?speech=4&claim=A1&view=evidence&source=S1',
    )
    speechLink.wrapper.unmount()

    const claimLink = await mountRoom({ query: { claim: 'A1' }, onFetch: ended })
    await flush()
    expect(claimLink.router.currentRoute.value.fullPath).toBe('/w/team_1/debates/d1/transcript?claim=A1')
    claimLink.wrapper.unmount()

    const rest = await mountRoom({ query: { view: 'memory', question: 'Q1' }, onFetch: ended })
    await flush()
    expect(rest.router.currentRoute.value.fullPath).toBe('/w/team_1/debates/d1/report?view=memory&question=Q1')
  })
})
