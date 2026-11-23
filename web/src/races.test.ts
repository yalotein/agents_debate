// Answers that arrive late or out of order (W6-01, W6-02, W6-05, W6-06): a load an earlier room
// started never lands in the next room, a page left while loading opens no stream, a roster saved
// while being edited assigns the seat it sent, and an older list answer never replaces a newer one.
// The network is the browser's own boundary: fetch answers when the test says so, and EventSource
// only records what was opened.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { i18n } from './i18n'
import Debates from './pages/Debates.vue'
import { useDraft } from './pages/setup/draft'
import type { DraftSeat } from './pages/setup/plan'
import { useRoom } from './stores/room'

interface Asked { method: string; path: string; answer: (body: unknown) => void }
let waiting: Asked[] = []
const asked: string[] = []
const streams: string[] = []

class FakeSource {
  static CLOSED = 2
  readyState = 0
  constructor(url: string) {
    streams.push(url)
  }
  addEventListener() {}
  close() {}
}

/** Answer the first waiting request whose method and path contain `part`. */
const answer = (part: string, body: unknown) => {
  const found = waiting.find((item) => `${item.method} ${item.path}`.includes(part))
  if (!found) throw new Error(`no request for ${part}: ${waiting.map((w) => `${w.method} ${w.path}`).join(', ')}`)
  waiting = waiting.filter((item) => item !== found)
  found.answer(body)
}
const settle = () => new Promise((done) => setTimeout(done, 0))
const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })

beforeEach(() => {
  setActivePinia(createPinia())
  waiting = []
  asked.length = 0
  streams.length = 0
  vi.stubGlobal('EventSource', FakeSource)
  vi.stubGlobal('fetch', (url: URL, init: RequestInit) => new Promise((done) => {
    const path = `${url.pathname}${url.search}`
    asked.push(`${init.method} ${path}`)
    if (path.includes('/w/ws-slow/members')) {
      waiting.push({ method: init.method ?? 'GET', path, answer: (body) => done(ok(body)) })
      return
    }
    if (path.includes('/w/ws-fast/members')) {
      return done(ok({ members: [{ user_id: 'u-shared', email: 'fast@example.test', role: 'member' }], next_cursor: null }))
    }
    if (path.includes('/members')) return done(ok({ members: [], next_cursor: null }))
    if (path.endsWith('/workspaces')) return done(ok({ workspaces: [{ workspace_id: 'w', role: 'owner', kind: 'team', name: 'W' }] }))
    waiting.push({ method: init.method ?? 'GET', path, answer: (body) => done(ok(body)) })
  }))
})
afterEach(() => {
  useRoom().leave()
  vi.unstubAllGlobals()
})

describe('the room store', () => {
  const debate = (id: string) => ({ id, status: 'running', seats: [], config: {} })
  const event = (seq: number, debateId: string) => ({ seq, type: 'speech.accepted', payload: {}, debate_id: debateId })

  it('opens no stream for a room left while it was loading', async () => {
    const room = useRoom()
    const opening = room.open('w', 'A')
    room.leave() // Back pressed before the first page came
    answer('/debates/A/events', { items: [], last_seq: 0 })
    await settle()
    if (waiting.length) answer('/debates/A', debate('A'))
    await opening
    await settle()
    expect(streams).toEqual([])
    expect(room.debate).toBeNull()
  })

  it("keeps an earlier room's events and summary out of the next room", async () => {
    const room = useRoom()
    const first = room.open('w', 'A')
    const second = room.open('w', 'B')
    answer('/debates/A/events', { items: [event(1, 'A'), event(2, 'A'), event(3, 'A')], last_seq: 3 })
    await settle()
    answer('/debates/B/events?after_seq=0', { items: [event(1, 'B')], last_seq: 1 })
    await settle()
    answer('/debates/B', debate('B'))
    await Promise.all([first, second])
    await settle()
    expect(room.events.map((e) => [e.seq, e.debateId])).toEqual([[1, 'B']])
    expect(room.debate?.id).toBe('B')
    expect(streams).toEqual([expect.stringContaining('/debates/B/events/stream?after_seq=1')])
  })

  it('discards stale loadNames() responses after switching rooms (NEW-276)', async () => {
    const room = useRoom()
    const first = room.open('ws-slow', 'A')
    await settle()
    const second = room.open('ws-fast', 'B')
    answer('/w/ws-fast/debates/B/events?after_seq=0', { items: [], last_seq: 0 })
    await settle()
    answer('/w/ws-fast/debates/B', debate('B'))
    await second
    expect(room.nameOf('u-shared')).toBe('fast')

    // Now the stale members_list from ws-slow finally resolves after we switched to ws-fast.
    answer('/w/ws-slow/members', {
      members: [
        { user_id: 'u-shared', email: 'stale@example.test', role: 'member' },
        { user_id: 'u-only-slow', email: 'ghost@example.test', role: 'member' },
      ],
      next_cursor: null,
    })
    if (waiting.some((w) => w.path.includes('/debates/A/events'))) {
      answer('/w/ws-slow/debates/A/events', { items: [], last_seq: 0 })
    }
    await first
    await settle()

    expect(room.ws).toBe('ws-fast')
    expect(room.nameOf('u-shared')).toBe('fast')
    expect(room.names.has('u-only-slow')).toBe(false)
  })
})

describe('the roster save', () => {
  it('assigns the seat it sent, even when the roster changed during the save', async () => {
    const draft = useDraft()
    const claude: DraftSeat = { name: 'A', stance: 'support', kind: 'claude_code', role: '', model: null, agent: null }
    const human: DraftSeat = { name: 'B', stance: 'oppose', kind: 'human', role: '', model: null, agent: null, holder: 'u-x' }
    draft.begin('w', 'q', [claude, human])
    draft.debate = { id: 'D' } as never
    const saving = draft.saveSeats('u-me')
    await settle()
    draft.seats = [human] // the host removes seat A while the save is in flight
    answer('PATCH /ad/v1/w/w/debates/D', { id: 'D', seats: [{ id: 's-a', user_id: null }, { id: 's-b', user_id: null }] })
    await settle()
    answer('/assignee', { id: 'D', seats: [{ id: 's-a', user_id: null }, { id: 's-b', user_id: 'u-x' }] })
    await saving
    expect(asked.filter((line) => line.includes('/assignee'))).toEqual(['PUT /ad/v1/w/w/debates/D/seats/s-b/assignee'])
  })
})

describe('the debate list', () => {
  it('shows the newest query when an older answer arrives last', async () => {
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/w/:ws', component: Debates, meta: { archive: true } }] })
    await router.push('/w/w')
    const page = mount(Debates, { global: { plugins: [i18n, router] } })
    await flushPromises()
    await router.replace({ query: { q: 'rust' } })
    await flushPromises()
    const row = (id: string, topic: string) => ({ id, topic, title: '', status: 'completed', created_at: '2026-11-22T10:00:00Z' })
    answer('q=rust', { items: [row('r', 'Rust topic')], next_cursor: null })
    await flushPromises()
    answer('/debates', { items: [row('a', 'Every topic')], next_cursor: null }) // the first load, still unfiltered
    await flushPromises()
    expect(page.text()).toContain('Rust topic')
    expect(page.text()).not.toContain('Every topic')
    page.unmount()
  })
})
