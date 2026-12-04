// A ledger event that names seats by their letters finds their row ids through the room store
// (R2 fixes:ADFIX-2-2). The runner stores `question.added` with no seat of its own: its letters
// are in `from` and `to`, and the map the store hands `applyLedgerEvent` goes from a letter to
// its seat's id.
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useRoom } from './stores/room'
import { FakeSource, mountRoom, resetRoom } from './testSupport/roomKit'
import { failOnVueWarn } from './testSupport/vueWarn'

beforeEach(() => {
  FakeSource.instances = []
  FakeSource.latest = null
  vi.stubGlobal('EventSource', FakeSource)
  vi.stubGlobal('scrollTo', vi.fn())
})

afterEach(resetRoom)

describe('a question that arrives live', () => {
  it('gets its asker and its addressee from their letters', async () => {
    const check = failOnVueWarn()
    const { wrapper } = await mountRoom()
    FakeSource.latest?.open()
    await flushPromises()

    FakeSource.latest?.emit('question.added', {
      v: 1, debate_id: 'd1', seq: 5, type: 'question.added', at: '2026-11-23T08:03:10Z',
      actor: { kind: 'runner', id: null }, round: 2, seat_id: null,
      payload: { label: 'Q9', from: 'A', to: 'B', round: 2, text: 'Who pays for it?' },
    })
    await flushPromises()

    const asked = useRoom().ledger?.questions.find((question) => question.label === 'Q9')
    expect(asked?.text).toBe('Who pays for it?') // the event was applied
    expect([asked?.seatId, asked?.toSeatId]).toEqual(['s1', 's2']) // Ana is A, Bot is B
    check()
    wrapper.unmount()
  })
})
