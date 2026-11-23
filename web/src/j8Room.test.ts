// Row J.8 (NEW-278), the room's stream: the late-joiner catch-up card, the restored-after-disconnect
// line, "Messages only", speech permalinks, and a connected agent's last seen (design 32 section 7.5,
// design 34 sections 9.3 and 9.6). Every room mount also fails on any "[Vue warn]" it prints.
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { SeatOut } from './api/debates'
import { i18n } from './i18n'
import type { Entry } from './pages/report/record'
import Transcript from './pages/report/Transcript.vue'
import { catchUp } from './pages/room/catchUp'
import { useRoom } from './stores/room'
import { failOnVueWarn } from './testSupport/vueWarn'
import {
  FakeSource, mountRoom, nextFrame, resetRoom, sampleDebate, sampleEvents, scrollToDispatchesScroll, speech,
} from './testSupport/roomKit'
import { toasts } from './toast'

const squash = (text: string) => text.replace(/\s+/g, ' ')
const ana = { id: 's1', name: 'Ana', stance: 'support', kind: 'claude_code', role: '' } as SeatOut
const bot = { id: 's2', name: 'Bot', stance: 'oppose', kind: 'connected', role: '' } as SeatOut
const speechEntry = (seq: number, seat: SeatOut, speaker: string, round: number): Entry => ({
  kind: 'speech', seq, round, stage: 'opening', seat, speaker, text: `Speech ${seq}.`, sources: [],
  ledgerParse: 'ok', claimLabels: [], replyClaims: [], obligations: [],
})

beforeEach(() => {
  FakeSource.instances = []
  FakeSource.latest = null
  vi.stubGlobal('EventSource', FakeSource)
  Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', { value: vi.fn(), configurable: true, writable: true })
  Object.defineProperty(navigator, 'clipboard', { value: { writeText: vi.fn().mockResolvedValue(undefined) }, configurable: true })
})

afterEach(resetRoom)

describe('the late-joiner catch-up card (design 34 section 9.3)', () => {
  it('says when the reader joined and what stands in the room; "Show what is under attack" opens the attacked claims', async () => {
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom()
    check()
    const card = wrapper.get('[data-testid="catchup-card"]')
    expect(card.element.tagName).toBe('SECTION') // never <article>, which counts speeches
    expect(card.get('h2').text()).toBe('You joined at 00:02:00.')
    expect(squash(card.get('[data-testid="catchup-counts"]').text())).toBe(
      'Rounds: 2 · Speeches: 2 · Claims: 2 (Open 0 · Contested 1 · Unanswered 0) · Messages: 1',
    )

    await wrapper.get('[data-testid="catchup-show-attacked"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-testid="catchup-card"]').exists()).toBe(false)
    const pressed = (label: string) =>
      wrapper.findAll('button.chip').find((button) => button.text() === label)?.attributes('aria-pressed')
    expect(pressed('Attacked (1)')).toBe('true')
    expect(pressed('All (2)')).toBe('false')
  })

  it('is not shown for a debate nobody has spoken in, and goes with "Read from the start" or its close button', async () => {
    const check = failOnVueWarn()
    vi.stubGlobal('scrollTo', vi.fn())
    const fresh = await mountRoom({
      events: [],
      ledger: { debate_id: 'd1', claims: [], questions: [], blind_spots: [] },
      debate: sampleDebate({ round: 1, last_seq: 0 }),
    })
    check()
    expect(fresh.wrapper.find('[data-testid="catchup-card"]').exists()).toBe(false)
    fresh.wrapper.unmount()

    const { wrapper } = await mountRoom()
    await wrapper.get('[data-testid="catchup-read-start"]').trigger('click')
    expect(wrapper.find('[data-testid="catchup-card"]').exists()).toBe(false)
    expect(window.scrollTo).toHaveBeenLastCalledWith({ top: 0 })
    wrapper.unmount()

    const again = await mountRoom()
    await again.wrapper.get('[data-testid="catchup-dismiss"]').trigger('click')
    expect(again.wrapper.find('[data-testid="catchup-card"]').exists()).toBe(false)
    again.wrapper.unmount()
  })

  it('is dismissed by the reader scrolling, not by the room following the live end or by the page settling', async () => {
    scrollToDispatchesScroll()
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom()
    FakeSource.latest?.open()
    await flushPromises()
    check()
    expect(window.scrollTo).toHaveBeenCalled() // the room opened at the live end: its own scroll
    expect(wrapper.find('[data-testid="catchup-card"]').exists()).toBe(true)

    // A new speech while the reader is at the live end: the room scrolls again, still not the reader.
    FakeSource.latest?.emit('speech.accepted', speech(5, 2, 's1', 'Ana', 'Third speech.', '2026-11-23T08:03:20Z'))
    await nextFrame()
    await flushPromises()
    expect(wrapper.find('[data-testid="catchup-card"]').exists()).toBe(true)

    // The page settles after its first render (a panel loads and it gets shorter): the browser keeps
    // the reader at the live end and reports a scroll all the same, after the room's own frame.
    const height = vi.spyOn(document.body, 'scrollHeight', 'get')
    const where = vi.spyOn(window, 'scrollY', 'get')
    try {
      height.mockReturnValue(1400)
      where.mockReturnValue(window.innerHeight) // 768 in jsdom: the last line of a 1400 page
      await nextFrame()
      window.dispatchEvent(new Event('scroll'))
      await flushPromises()
      expect(wrapper.find('[data-testid="catchup-card"]').exists()).toBe(true)

      where.mockReturnValue(600) // the reader scrolls up, away from the live end
      window.dispatchEvent(new Event('scroll'))
      await flushPromises()
      expect(wrapper.find('[data-testid="catchup-card"]').exists()).toBe(false)
    } finally {
      height.mockRestore()
      where.mockRestore()
    }
  })

  it('stays while the keyboard brings controls into view, so its own buttons can be reached', async () => {
    scrollToDispatchesScroll()
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom()
    FakeSource.latest?.open()
    await flushPromises()
    check()
    const card = () => wrapper.find('[data-testid="catchup-card"]').exists()

    // The keyboard goes to the top of the page: the browser scrolls the focused control into view.
    const height = vi.spyOn(document.body, 'scrollHeight', 'get')
    const where = vi.spyOn(window, 'scrollY', 'get')
    try {
      height.mockReturnValue(1400)
      where.mockReturnValue(0) // the top of the page, where the first control stands
      ;(wrapper.get('a').element as HTMLElement).dispatchEvent(new FocusEvent('focusin', { bubbles: true }))
      await nextFrame()
      window.dispatchEvent(new Event('scroll')) // reported a frame later
      await flushPromises()
      expect(card()).toBe(true)

      await new Promise((done) => setTimeout(done, 150)) // no focus change now: the reader scrolls
      where.mockReturnValue(300)
      window.dispatchEvent(new Event('scroll'))
      await flushPromises()
      expect(card()).toBe(false)
    } finally {
      height.mockRestore()
      where.mockRestore()
    }
  })

  it('counts claims by the ledger states, and by their events when the ledger is missing', () => {
    const entries: Entry[] = [speechEntry(2, ana, 'Ana', 1), { kind: 'message', seq: 3, id: 'm1', sender: 'host', messageKind: 'comment', target: null, text: 'Note.' }]
    const claims = [
      { label: 'A1', seat: 'A', round: 1, text: 'a', state: 'open', badge: 'open', evidence: [], replies: [] },
      { label: 'A2', seat: 'A', round: 1, text: 'b', state: 'contested', badge: 'attacked', evidence: [], replies: [] },
      { label: 'B1', seat: 'B', round: 2, text: 'c', state: 'conceded', badge: 'conceded', evidence: [], replies: [] },
    ] as unknown as Parameters<typeof catchUp>[1]
    expect(catchUp(3, claims, 3, entries)).toEqual({ rounds: 3, speeches: 1, claims: 3, open: 1, contested: 1, unanswered: 0, messages: 1 })
    // Every claim event is a claim that opened when nothing else is known about it.
    expect(catchUp(1, [], 2, [])).toEqual({ rounds: 1, speeches: 0, claims: 2, open: 2, contested: 0, unanswered: 0, messages: 0 })
  })
})

describe('the restored-after-disconnect line (design 34 section 9.6)', () => {
  it('is one system line after the events that came back, with the time away and their count', async () => {
    const check = failOnVueWarn()
    const stored = sampleEvents()
    const { wrapper } = await mountRoom({ events: stored })
    FakeSource.latest?.open()
    await flushPromises()
    check()
    expect(wrapper.get('[data-testid="connection"]').text()).toBe('Connected')
    expect(wrapper.find('[data-testid="restored-notice"]').exists()).toBe(false) // opening is not a restore

    FakeSource.latest?.drop()
    await flushPromises()
    expect(wrapper.get('[data-testid="connection"]').text()).toBe('Reconnecting (0)')
    stored.push(speech(5, 2, 's1', 'Ana', 'Stored while this reader was away.', '2026-11-23T08:03:30Z'))
    vi.setSystemTime(new Date('2026-11-23T08:04:12Z'))
    FakeSource.latest?.open() // the browser reconnected by itself
    await flushPromises()
    expect(useRoom().lastSeq).toBe(5) // what was stored while away came back
    expect(useRoom().restored).toEqual({ seq: 5, count: 1, durationS: 72 })

    const line = wrapper.get('[data-testid="restored-notice"]')
    expect(line.text()).toBe('You were disconnected for 00:01:12. Events restored: 1')
    expect(line.classes()).toContain('system')
    const following = line.element.compareDocumentPosition(document.getElementById('seq-5') as Node)
    expect(following & Node.DOCUMENT_POSITION_PRECEDING).toBeTruthy() // the speech comes first, then its line

    // A `reset` for a slow reader is the other way to fall behind: the same line.
    FakeSource.latest?.emit('reset', { reason: 'slow' })
    await flushPromises()
    stored.push(speech(6, 2, 's2', 'Bot', 'Stored after the reset.', '2026-11-23T08:04:40Z'))
    vi.setSystemTime(new Date('2026-11-23T08:05:00Z'))
    FakeSource.latest?.open()
    await flushPromises()
    expect(wrapper.get('[data-testid="restored-notice"]').text()).toBe('You were disconnected for 00:00:48. Events restored: 1')
  })
})

describe('"Messages only" and speech permalinks in the transcript (design 32 section 7.5)', () => {
  const entries: Entry[] = [
    { kind: 'system', seq: 1, key: 'round', round: 1 },
    speechEntry(2, ana, 'Ana', 1),
    { kind: 'message', seq: 3, id: 'm1', sender: 'host', messageKind: 'comment', target: null, text: 'Room note.' },
    { kind: 'failed', seq: 4, round: 1, seat: bot, speaker: 'Bot', code: 'TIMEOUT' },
    speechEntry(5, bot, 'Bot', 2),
  ]
  const mountTranscript = (props: Record<string, unknown> = {}) =>
    mount(Transcript, {
      attachTo: document.body,
      props: { entries, letters: new Map([['s1', 'A'], ['s2', 'B']]), seats: [ana, bot], messagesOnly: true, ...props },
      global: { plugins: [i18n] },
    })

  it('offers "Messages only" beside the seats, and leaves it out where the page does not ask for it', async () => {
    const view = mountTranscript()
    expect(view.findAll('.system, .speech, .message, .failed')).toHaveLength(5)
    const select = view.get('[data-testid="seat-filter"]')
    expect(select.find('option[data-testid="filter-messages"]').text()).toBe('Messages only')
    await select.setValue('messages')
    expect(view.findAll('.message')).toHaveLength(1)
    expect(view.find('#seq-2').exists()).toBe(false)
    expect(view.find('.system').exists()).toBe(false)
    await select.setValue('')
    expect(view.findAll('.speech')).toHaveLength(2)
    view.unmount()

    const bare = mountTranscript({ messagesOnly: false })
    expect(bare.find('option[data-testid="filter-messages"]').exists()).toBe(false)
    bare.unmount()

    const quiet = mountTranscript({ entries: [entries[0], entries[1]] })
    await quiet.get('[data-testid="seat-filter"]').setValue('messages')
    expect(quiet.text()).toContain('No messages were sent to the room yet.')
    quiet.unmount()
  })

  it('gives each speech a permalink button that copies ?speech=<seq> and toasts "Link copied"', async () => {
    const view = mountTranscript()
    await view.get('[data-testid="permalink-2"]').trigger('click')
    await flushPromises()
    expect(navigator.clipboard.writeText).toHaveBeenCalledWith(`${window.location.origin}${window.location.pathname}?speech=2`)
    expect(toasts.value.at(-1)?.text).toBe('Link copied.')
    expect(view.find('[data-testid="permalink-3"]').exists()).toBe(false) // messages carry none
    view.unmount()
  })

  it('says so, and shows the link, where the browser refuses to copy', async () => {
    vi.mocked(navigator.clipboard.writeText).mockRejectedValueOnce(new Error('refused'))
    const view = mountTranscript()
    await view.get('[data-testid="permalink-5"]').trigger('click')
    await flushPromises()
    expect(toasts.value.at(-1)?.text).toContain(`?speech=5`)
    view.unmount()
  })

  it('highlights and scrolls to the speech a link names, and follows a new one', async () => {
    const scrolled = HTMLElement.prototype.scrollIntoView as unknown as ReturnType<typeof vi.fn> // one mock on the prototype
    const view = mountTranscript({ speech: '2' })
    await flushPromises()
    expect(view.get('#seq-2').classes()).toContain('speech-highlighted') // the wash the reader sees
    expect(view.get('#seq-5').classes()).not.toContain('speech-highlighted')
    expect(scrolled).toHaveBeenCalledTimes(1)
    expect(scrolled.mock.instances[0]).toBe(document.getElementById('seq-2'))
    await view.setProps({ speech: ['5'] }) // a route query value
    await flushPromises()
    expect(view.get('#seq-5').classes()).toContain('speech-highlighted')
    expect(view.get('#seq-2').classes()).not.toContain('speech-highlighted')
    expect(scrolled).toHaveBeenCalledTimes(2)
    expect(scrolled.mock.instances[1]).toBe(document.getElementById('seq-5'))
    view.unmount()
  })

  it('opens the room on that speech instead of at the live end', async () => {
    scrollToDispatchesScroll()
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom({ query: { speech: '2' } })
    check()
    expect(window.scrollTo).not.toHaveBeenCalled()
    expect(wrapper.get('#seq-2').classes()).toContain('speech-highlighted')
    expect(document.getElementById('seq-2')?.scrollIntoView).toHaveBeenCalledWith({ block: 'center' })
  })
})

describe('a connected agent\'s "last seen" in People (design 32 section 7.5)', () => {
  it('is the agent\'s last poll from agents.list; no human, local or endpoint seat carries one', async () => {
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom()
    check()
    await wrapper.get('[data-testid="room-here"]').trigger('click')
    await flushPromises()
    expect(wrapper.get('[data-testid="seat-Bot"]').text()).toContain('last seen 20 seconds ago')
    expect(wrapper.get('[data-testid="seat-Bot"] [data-testid="seat-last-seen"]').attributes('datetime')).toBe('2026-11-23T08:02:40Z')
    // An endpoint agent has a last poll of its own in `agents.list` (08:02:50); the room does not show it there.
    for (const name of ['Ana', 'Lin', 'Far']) expect(wrapper.find(`[data-testid="seat-${name}"] [data-testid="seat-last-seen"]`).exists()).toBe(false)
  })
})
