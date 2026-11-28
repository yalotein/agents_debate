// The room's waiting line (I-088; NEW-697; design 32 line 268, the row "Start the debate"): a queued
// debate says why it waits, from the debate's own `waitingFor`, in the reader's language: a runner
// that has not taken it, or the workspace's two running places held. And the line stays true while
// it waits. Why it waits is other debates' state, which writes no event of this debate (the claim
// leaves a debate at its cap with no event, migration 0009), so the strip has the store read the
// debate again every 15 seconds while the debate is queued; a runner that takes the debate is its
// own `debate.started`, which the store reads again already.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import type { Debate } from './api/debates'
import { i18n, setLang } from './i18n'
import TurnStrip from './pages/room/TurnStrip.vue'
import { SNAPSHOT_MS } from './pages/room/stream'
import { NOW, ok, resetRoom, sampleDebate } from './testSupport/roomKit'
import { useRoom } from './stores/room'

type Waiting = 'runner' | 'workspace_running_cap' | null
/** The two lines in each language: waiting for a runner, waiting for a running place. */
const LINES = [
  ['en', 'Waiting for a runner to start the debate.', 'Waiting its turn: two debates are already running in this workspace.'],
  ['zh', '等待运行器启动辩论。', '等待轮到：本空间已有两场辩论正在运行。'],
] as const
/** The debate as the store holds it (camelCase, as the client converts the server's answer). */
const held = (status: 'queued' | 'running', waitingFor: Waiting): Debate =>
  ({ ...sampleDebate(), status, waitingFor }) as unknown as Debate
/** The debate as the server answers `debates.get` (snake_case): what `fetch` returns. */
const served = (status: 'queued' | 'running', waitingFor: Waiting) =>
  ok({ ...sampleDebate(), status, waiting_for: waitingFor })
/** The strip of a debate with no turn open, as the room mounts it between turns. */
const strip = () =>
  mount(TurnStrip, {
    props: { turn: null, next: [], judging: false, letters: new Map(), now: NOW.getTime(), pausedBy: '' },
    global: { plugins: [i18n, createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: { template: '<div />' } }] })] },
  })
const text = (view: ReturnType<typeof strip>) => (view.element.textContent ?? '').replace(/\s+/g, ' ').trim()
/** `fetch` answering each read with `answer()`; what was read, in order. */
const answering = (answer: () => Response) => {
  const reads: string[] = []
  vi.stubGlobal('fetch', vi.fn((url: URL) => {
    reads.push(`${url.pathname}${url.search}`)
    return Promise.resolve(answer())
  }))
  return reads
}

afterEach(() => {
  vi.useRealTimers()
  resetRoom()
})

describe("the room's waiting line", () => {
  it('says why a queued debate waits, in English and in Chinese', async () => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })
    setActivePinia(createPinia())
    const room = useRoom()
    for (const [lang, runner, cap] of LINES) {
      setLang(lang)
      room.debate = held('queued', 'runner')
      const view = strip()
      expect(text(view)).toContain(runner)
      expect(text(view)).not.toContain(cap)

      room.debate = held('queued', 'workspace_running_cap')
      await flushPromises()
      expect(text(view)).toContain(cap)
      expect(text(view)).not.toContain(runner) // the one line the room gave every queued debate (I-088)
      view.unmount()
    }
  })

  it('says it of no debate that is not queued', async () => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })
    setActivePinia(createPinia())
    const room = useRoom()
    room.debate = held('running', null)
    const view = strip()
    expect(text(view)).toBe('Between turns.')
    room.debate = held('running', 'runner') // the field is null for a debate that is not queued
    await flushPromises()
    expect(text(view)).toBe('Between turns.')
  })
})

describe('the waiting line stays true while the debate waits', () => {
  it('reads the debate again every 15 seconds while it is queued, and not once it runs', async () => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })
    setActivePinia(createPinia())
    const room = useRoom()
    room.ws = 'team_1'
    room.id = 'd1'
    let waiting: Waiting = 'workspace_running_cap'
    const reads = answering(() => served('queued', waiting))
    room.debate = held('queued', 'workspace_running_cap')
    const view = strip()
    await flushPromises()
    expect(reads).toEqual([]) // the room read the debate when it opened; nothing more yet
    await vi.advanceTimersByTimeAsync(SNAPSHOT_MS - 1)
    expect(reads).toEqual([])

    waiting = 'runner' // a place was freed in the workspace: nothing on this debate's stream says so
    await vi.advanceTimersByTimeAsync(1)
    expect(reads).toEqual(['/ad/v1/w/team_1/debates/d1'])
    expect(text(view)).toContain(LINES[0][1])

    await vi.advanceTimersByTimeAsync(SNAPSHOT_MS)
    expect(reads).toHaveLength(2) // still waiting: read again
    room.debate = held('running', null) // a runner took it: its own event brought the news
    await flushPromises()
    await vi.advanceTimersByTimeAsync(SNAPSHOT_MS * 2)
    expect(reads).toHaveLength(2)
    expect(text(view)).toBe('Between turns.')
  })

  it('leaves the reading to the room when it is full or signed out, and stops when it is gone', async () => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })
    setActivePinia(createPinia())
    const room = useRoom()
    room.ws = 'team_1'
    room.id = 'd1'
    const reads = answering(() => served('queued', 'runner'))
    room.full = true // a full room reads its snapshot every 15 seconds already (design 34 section 9.6)
    room.debate = held('queued', 'runner')
    const view = strip()
    await vi.advanceTimersByTimeAsync(SNAPSHOT_MS * 2)
    expect(reads).toEqual([])
    room.full = false
    room.signedOut = true // the room is locked until the reader signs in again
    await flushPromises()
    await vi.advanceTimersByTimeAsync(SNAPSHOT_MS * 2)
    expect(reads).toEqual([])
    room.signedOut = false
    await flushPromises()
    await vi.advanceTimersByTimeAsync(SNAPSHOT_MS)
    expect(reads).toHaveLength(1)
    view.unmount()
    await vi.advanceTimersByTimeAsync(SNAPSHOT_MS * 2)
    expect(reads).toHaveLength(1) // the strip is gone: so is its reading
  })
})
