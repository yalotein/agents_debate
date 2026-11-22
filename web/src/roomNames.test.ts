// Row J.3 / NEW-277: "Here now" (presence) and human seat holders in the room and setup lobby
// always show the F40 sender name (email part before `@`, else user id) when email is available,
// never a raw account id.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { recordName, resolveName, senderName } from './components/names'
import { i18n } from './i18n'
import People from './pages/room/People.vue'
import { useDraft } from './pages/setup/draft'
import StepReview from './pages/setup/StepReview.vue'
import StepRoster from './pages/setup/StepRoster.vue'
import { useRoom } from './stores/room'
import { useSession } from './stores/session'

type Listener = (event: MessageEvent) => void

class FakeSource {
  static CLOSED = 2
  static latest: FakeSource | null = null
  readyState = 0
  listeners = new Map<string, Listener[]>()
  onopen: (() => void) | null = null
  onerror: (() => void) | null = null
  constructor() {
    FakeSource.latest = this
  }
  addEventListener(type: string, fn: Listener) {
    const list = this.listeners.get(type) ?? []
    list.push(fn)
    this.listeners.set(type, list)
  }
  emit(type: string, data: unknown) {
    const msg = { data: JSON.stringify(data) } as MessageEvent
    for (const fn of this.listeners.get(type) ?? []) fn(msg)
  }
  close() {}
}

const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })

beforeEach(() => {
  setActivePinia(createPinia())
  FakeSource.latest = null
  vi.stubGlobal('EventSource', FakeSource)
})

afterEach(() => {
  useRoom().leave()
  vi.unstubAllGlobals()
})

describe('F40 senderName helper', () => {
  it('uses the email part before @ and falls back to userId only when missing', () => {
    expect(senderName('alice@example.test', 'usr_raw_001')).toBe('alice')
    expect(senderName('  dr.lin@corp.example  ', 'ad-1234567890ab')).toBe('dr.lin')
    expect(senderName('bob', 'usr_raw_002')).toBe('bob')
    expect(senderName('@example.test', 'usr_fallback')).toBe('usr_fallback')
    expect(senderName('', 'usr_empty')).toBe('usr_empty')
    expect(senderName(null, 'usr_none')).toBe('usr_none')
  })

  it('never lets a raw userId overwrite a resolved member name', () => {
    const map = new Map<string, string>()
    recordName(map, 'usr_a', 'alice@example.test')
    recordName(map, 'usr_a', 'usr_a')
    expect(resolveName(map, null, 'usr_a')).toBe('alice')

    recordName(map, 'usr_b', 'usr_b')
    recordName(map, 'usr_b', 'bob@example.test')
    expect(resolveName(map, null, 'usr_b')).toBe('bob')
  })
})

describe('room People panel and presence (NEW-277)', () => {
  it('shows F40 sender names in Here now and on human seats (including paginated/away holders), never raw account ids', async () => {
    const aliceId = 'usr_alice_raw_1111'
    const bobId = 'usr_bob_raw_2222'
    const carolId = 'usr_carol_raw_3333'
    let resolveMembersPage2!: () => void

    const session = useSession()
    session.me = { userId: aliceId, email: 'alice@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_01', name: 'Lab', kind: 'team', role: 'owner' }]

    vi.stubGlobal('fetch', (url: URL) => {
      const path = `${url.pathname}${url.search}`
      if (path.includes('/members?cursor=p2')) {
        return new Promise<Response>((done) => {
          resolveMembersPage2 = () =>
            done(ok({ members: [{ user_id: carolId, email: 'carol@example.test', status: 'active', role: 'member', added_at: '' }], next_cursor: null }))
        })
      }
      if (path.includes('/members')) {
        return Promise.resolve(
          ok({
            members: [
              { user_id: aliceId, email: 'alice@example.test', status: 'active', role: 'owner', added_at: '' },
              { user_id: bobId, email: 'bob@example.test', status: 'active', role: 'member', added_at: '' },
            ],
            next_cursor: 'p2',
          }),
        )
      }
      if (path.includes('/events')) return Promise.resolve(ok({ items: [], last_seq: 0 }))
      if (path.includes('/debates/d1')) {
        return Promise.resolve(
          ok({
            id: 'd1',
            workspace_id: 'team_01',
            title: 'Live test',
            topic: 'Topic',
            brief: '',
            language: 'en',
            config: { rounds: 3 },
            status: 'running',
            status_reason: null,
            round: 1,
            rounds: 3,
            seats_by_kind: { claude_code: 1, human: 1 },
            created_by: aliceId,
            created_at: '2026-11-22T10:00:00Z',
            started_at: '2026-11-22T10:00:00Z',
            ended_at: null,
            last_seq: 0,
            imported: false,
            seats: [
              { id: 's1', position: 0, status: 'active', name: 'Ana', stance: 'support', kind: 'claude_code', role: '' },
              { id: 's2', position: 1, status: 'active', name: 'Lin', stance: 'oppose', kind: 'human', role: '', user_id: carolId },
            ],
          }),
        )
      }
      return Promise.reject(new Error(`unexpected fetch ${path}`))
    })

    const room = useRoom()
    const opening = room.open('team_01', 'd1')
    await flushPromises()
    // Before members page 2 resolves, debate has not flashed a raw account id yet.
    expect(room.debate).toBeNull()
    resolveMembersPage2()
    await opening
    await flushPromises()

    // Presence arrives with F40 display_name for alice, and even a raw fallback for bob upgrades via members.list.
    FakeSource.latest?.emit('presence', {
      users: [
        { user_id: aliceId, display_name: 'alice', role: 'host' },
        { user_id: bobId, display_name: bobId, role: 'participant' },
      ],
    })
    await flushPromises()

    const view = mount(People, {
      props: { turn: null, letters: new Map([['s1', 'A'], ['s2', 'B']]), locked: false },
      global: { plugins: [i18n] },
    })

    const watching = view.get('[data-testid="watching"]').text()
    expect(watching).toContain('alice')
    expect(watching).toContain('bob')
    expect(watching).not.toContain(aliceId)
    expect(watching).not.toContain(bobId)
    expect(watching).not.toContain('@example.test')

    const seatLin = view.get('[data-testid="seat-Lin"]').text()
    expect(seatLin).toContain('carol')
    expect(seatLin).not.toContain(carolId)
    expect(seatLin).not.toContain(carolId.slice(0, 8))
    expect(seatLin).not.toContain('@example.test')
    view.unmount()
  })

  it('shows F40 display_name from presence immediately even if members.list is unavailable (personal workspace)', async () => {
    const soloId = 'usr_solo_9999'
    const session = useSession()
    session.me = { userId: soloId, email: 'diana@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: soloId, name: null, kind: 'personal', role: 'owner' }]

    vi.stubGlobal('fetch', (url: URL) => {
      const path = `${url.pathname}${url.search}`
      if (path.includes('/events')) return Promise.resolve(ok({ items: [], last_seq: 0 }))
      if (path.includes('/debates/d2')) {
        return Promise.resolve(
          ok({
            id: 'd2', workspace_id: soloId, title: '', topic: 'Solo', brief: '', language: 'en', config: { rounds: 3 },
            status: 'running', status_reason: null, round: 1, rounds: 3, seats_by_kind: { human: 1 },
            created_by: soloId, created_at: '2026-11-22T10:00:00Z', started_at: null, ended_at: null, last_seq: 0, imported: false,
            seats: [{ id: 's1', position: 0, status: 'active', name: 'Me', stance: 'support', kind: 'human', role: '', user_id: soloId }],
          }),
        )
      }
      return Promise.reject(new Error(`unexpected fetch ${path}`))
    })

    const room = useRoom()
    await room.open(soloId, 'd2')
    FakeSource.latest?.emit('presence', {
      users: [{ user_id: soloId, display_name: 'diana', role: 'host' }],
    })
    await flushPromises()

    expect(room.presence).toEqual([{ userId: soloId, name: 'diana', role: 'host' }])
    expect(room.nameOf(soloId)).toBe('diana')
  })
})

describe('setup roster and review lobby human seat holders (NEW-277)', () => {
  it('shows the F40 sender name on human seat cards instead of the raw userId', async () => {
    const hostId = 'usr_host_1111'
    const guestId = 'usr_guest_2222'
    const session = useSession()
    session.me = { userId: hostId, email: 'host@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_01', name: 'Lab', kind: 'team', role: 'owner' }]

    vi.stubGlobal('fetch', (url: URL) => {
      const path = `${url.pathname}${url.search}`
      if (path.includes('/members')) {
        return Promise.resolve(
          ok({
            members: [
              { user_id: hostId, email: 'host@example.test', status: 'active', role: 'owner', added_at: '' },
              { user_id: guestId, email: 'lin.chen@example.test', status: 'active', role: 'member', added_at: '' },
            ],
            next_cursor: null,
          }),
        )
      }
      if (path.includes('/debates/draft-1')) {
        return Promise.resolve(
          ok({
            id: 'draft-1', workspace_id: 'team_01', title: '', topic: 'Adopt X?', brief: '', language: 'en',
            config: { rounds: 4, early_stop: true, web_search: true, interventions: 'all', limits: { max_duration_minutes: 120, max_pause_minutes: 1440 } },
            status: 'draft', status_reason: null, round: 0, rounds: 4, seats_by_kind: { claude_code: 1, human: 1 },
            created_by: hostId, created_at: '2026-11-22T10:00:00Z', started_at: null, ended_at: null, last_seq: 0, imported: false,
            seats: [
              { id: 's1', position: 0, status: 'active', name: 'Agent A', stance: 'support', kind: 'claude_code', role: '' },
              { id: 's2', position: 1, status: 'active', name: 'Dr. Lin', stance: 'oppose', kind: 'human', role: '', user_id: guestId },
            ],
          }),
        )
      }
      return Promise.reject(new Error(`unexpected fetch ${path}`))
    })

    const draft = useDraft()
    await draft.load('team_01', 'draft-1')
    await flushPromises()

    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:pathMatch(.*)*', component: { template: '<div />' } }] })
    await router.push('/w/team_01/debates/draft-1/setup/roster')

    const roster = mount(StepRoster, { global: { plugins: [i18n, router] } })
    expect(roster.text()).toContain('lin.chen')
    expect(roster.text()).not.toContain(guestId)
    expect(roster.text()).not.toContain('@example.test')
    roster.unmount()

    const review = mount(StepReview, { props: { host: true }, global: { plugins: [i18n, router] } })
    expect(review.text()).toContain('lin.chen')
    expect(review.text()).not.toContain(guestId)
    expect(review.text()).not.toContain('@example.test')
    review.unmount()
  })
})
