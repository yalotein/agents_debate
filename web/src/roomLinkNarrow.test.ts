// The room's link where one column is shown at a time, below 1024px (K:WEB-12): the Stream and the
// Ledger switch stands there, and the stream shows no row of the ledger. So when the stream takes
// the panel, a source or a question named in the link goes out with `view`: a reader of a link
// that kept one is opened on the ledger's table of it, not on the stream the sender saw. Side by
// side, from 1024px, the ledger and its row stay in view and the keys are kept. The other states a
// link carries are in roomLink.test.ts.
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { FakeSource, linkedLedger, mountRoom, resetRoom } from './testSupport/roomKit'
import { failOnVueWarn } from './testSupport/vueWarn'

const flush = async () => {
  await flushPromises()
  await flushPromises()
}

beforeEach(() => {
  setActivePinia(createPinia())
  FakeSource.instances = []
  FakeSource.latest = null
  vi.stubGlobal('EventSource', FakeSource)
  Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', { value: vi.fn(), configurable: true, writable: true })
})

afterEach(resetRoom)

it('where one column is shown at a time, the Stream takes a named row out too, so a link copied there opens the stream', async () => {
  const check = failOnVueWarn()
  // A source named in the link opens the Evidence tab. A reader who then shows the Stream sees no
  // row, so the link must not name one; a speech is the stream's own and stays.
  const { wrapper, router } = await mountRoom({
    ledger: linkedLedger(), narrow: true, query: { view: 'evidence', source: 'S2', speech: '4' },
  })
  check()
  const query = () => router.currentRoute.value.query
  expect(wrapper.get('#ledger-panel-evidence').isVisible()).toBe(true)
  await wrapper.get('.switch button:nth-child(1)').trigger('click') // the Stream
  await flush()
  expect(query()).toEqual({ speech: '4' })

  // Back in the ledger a source and a question are picked again; "Show in stream" from the Claims
  // tab takes both out with the panel.
  await wrapper.get('.switch button:nth-child(2)').trigger('click')
  await wrapper.get('#ledger-tab-evidence').trigger('click')
  await wrapper.get('[data-testid="source-S2"] .pick').trigger('click')
  await wrapper.get('#ledger-tab-questions').trigger('click')
  await flush()
  await wrapper.get('[data-testid="question-Q1"] .pick').trigger('click')
  await flush()
  expect(query()).toEqual({ speech: '4', source: 'S2', view: 'questions', question: 'Q1' })
  await wrapper.get('#ledger-tab-claims').trigger('click')
  await wrapper.get('[data-testid="claim-A1"] .claim-trigger').trigger('click')
  await flush()
  expect(query()).toEqual({ speech: '4', claim: 'A1' })
  // That link opens the room on the stream, the claim's speeches in it.
  const sent = await mountRoom({ ledger: linkedLedger(), narrow: true, query: { speech: '4', claim: 'A1' } })
  expect(sent.wrapper.get('.stream-col').classes()).not.toContain('hidden_small')
  expect(sent.wrapper.get('[data-testid="claim-stream-filter"]').text()).toContain('Showing speeches for A1')
  sent.wrapper.unmount()
  wrapper.unmount()

  // Side by side, from 1024px, the ledger and its row stay in view: the keys are kept.
  const desk = await mountRoom({ ledger: linkedLedger(), query: { view: 'evidence', source: 'S2' } })
  await desk.wrapper.get('.switch button:nth-child(1)').trigger('click')
  await flush()
  expect(desk.router.currentRoute.value.query).toEqual({ source: 'S2' })
  desk.resize(true) // a window narrowed since: the next write to the stream names no row
  await desk.wrapper.get('.switch button:nth-child(2)').trigger('click')
  await desk.wrapper.get('#ledger-tab-evidence').trigger('click')
  await desk.wrapper.get('[data-testid="source-S1"] .pick').trigger('click')
  await desk.wrapper.get('#ledger-tab-claims').trigger('click')
  await desk.wrapper.get('[data-testid="claim-A1"] .claim-trigger').trigger('click')
  await flush()
  expect(desk.router.currentRoute.value.query).toEqual({ claim: 'A1' })
  desk.wrapper.unmount()
  check()
})

it('narrowed into one column while the stream is shown, a row named in the link leaves it at once: a link copied there opens the stream', async () => {
  const check = failOnVueWarn()
  // ADFIX-2: side by side, a source picked in Evidence stays named when the stream is shown, since
  // the ledger and its row stay in view. The window is then narrowed into one column: the ledger is
  // hidden and the stream is what the reader sees, so the row leaves the link as it would by
  // "Stream": a link copied from here opens the stream, not the ledger's table of that row.
  const { wrapper, router, resize } = await mountRoom({ ledger: linkedLedger(), query: { view: 'evidence', source: 'S2' } })
  await wrapper.get('.switch button:nth-child(1)').trigger('click') // the Stream, side by side
  await flush()
  expect(router.currentRoute.value.query).toEqual({ source: 'S2' })
  resize(true) // narrowed to 900: one column, the stream shown
  await flush()
  expect(router.currentRoute.value.query).toEqual({})
  wrapper.unmount()
  // The room a reader opens on the address copied from there: the stream, with no row picked.
  const sent = await mountRoom({
    ledger: linkedLedger(), narrow: true, query: router.currentRoute.value.query as Record<string, string>,
  })
  expect(sent.wrapper.get('.stream-col').classes()).not.toContain('hidden_small')
  expect(sent.wrapper.get('.ledger-col').classes()).toContain('hidden_small')
  sent.wrapper.unmount()
  check()
})