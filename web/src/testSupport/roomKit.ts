// Test support for the room: a fake EventSource the test opens, drops and feeds by hand, the stored
// answers of one sample debate, and a room mounted on a memory router. Nothing here is app code.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { i18n, setLang } from '../i18n'
import Room from '../pages/room/Room.vue'
import { REST_MS } from '../pages/room/follow'
import { prefs } from '../prefs'
import { resetServerClock } from '../serverClock'
import { useRoom } from '../stores/room'
import { useSession } from '../stores/session'
import { toasts } from '../toast'

export type Listener = (event: MessageEvent) => void
type Row = Record<string, unknown>

export class FakeSource {
  static CLOSED = 2
  static instances: FakeSource[] = []
  static latest: FakeSource | null = null
  readyState = 0
  url: string
  listeners = new Map<string, Listener[]>()
  onopen: (() => void) | null = null
  onerror: (() => void) | null = null
  closed = false
  constructor(url: string) {
    this.url = url
    FakeSource.latest = this
    FakeSource.instances.push(this)
  }
  addEventListener(type: string, fn: Listener) {
    const list = this.listeners.get(type) ?? []
    list.push(fn)
    this.listeners.set(type, list)
  }
  open() {
    this.readyState = 1
    this.onopen?.()
  }
  drop(closed = false) {
    this.readyState = closed ? FakeSource.CLOSED : 0
    this.onerror?.()
  }
  emit(type: string, data: unknown) {
    const msg = { data: JSON.stringify(data) } as MessageEvent
    for (const fn of this.listeners.get(type) ?? []) fn(msg)
  }
  close() {
    this.closed = true
    this.readyState = FakeSource.CLOSED
  }
}

/** An answer as the service gives it. With `serverAheadMs` it carries a `Date` header that names the
 * server's clock that far ahead of the browser's, as an answer of the real service does (I-080). */
export const ok = (body: unknown, status = 200, serverAheadMs?: number) =>
  new Response(JSON.stringify(body), {
    status,
    headers: serverAheadMs === undefined ? undefined : { Date: new Date(Date.now() + serverAheadMs).toUTCString() },
  })

/** The clock of every room test: the sample debate is two minutes old. */
export const NOW = new Date('2026-11-23T08:03:00Z')

export function sampleDebate(overrides: Row = {}): Row {
  return {
    id: 'd1',
    workspace_id: 'team_1',
    title: 'Should we ship J.8?',
    topic: 'Should we ship J.8?',
    brief: '',
    language: 'en',
    config: { rounds: 4, interventions: 'all' },
    status: 'running',
    status_reason: null,
    round: 2,
    rounds: 4,
    seats_by_kind: { claude_code: 1, connected: 1, human: 1, a2a: 1 },
    created_by: 'u-host',
    created_at: '2026-11-23T08:00:00Z',
    started_at: '2026-11-23T08:01:00Z',
    ended_at: null,
    last_seq: 4,
    imported: false,
    seats: [
      { id: 's1', position: 0, status: 'active', name: 'Ana', stance: 'support', kind: 'claude_code', role: '' },
      { id: 's2', position: 1, status: 'active', name: 'Bot', stance: 'oppose', kind: 'connected', role: '', agent_id: 'agent-bot', agent: 'Bot' },
      { id: 's3', position: 2, status: 'active', name: 'Lin', stance: 'neutral', kind: 'human', role: '', user_id: 'u-lin' },
      { id: 's4', position: 3, status: 'active', name: 'Far', stance: 'support', kind: 'a2a', role: '', agent_id: 'agent-far', agent: 'Far' },
    ],
    ...overrides,
  }
}

export function speech(seq: number, round: number, seatId: string, name: string, text: string, at: string): Row {
  return {
    seq, type: 'speech.accepted', round, seat_id: seatId, at, actor: { kind: 'seat', id: seatId }, v: 1, debate_id: 'd1',
    payload: { speaker: name, stage: 'opening', text },
  }
}

/** A ledger with two claims (A1 contested, with a reply that cites S2; B1 conceded), two sources (S1 cited for A1, S2 against it) and two questions: what a shared link can name. */
export function linkedLedger(): Row {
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

export function sampleEvents(): Row[] {
  return [
    { seq: 1, type: 'round.started', round: 1, seat_id: null, at: '2026-11-23T08:01:05Z', actor: { kind: 'runner', id: null }, v: 1, debate_id: 'd1', payload: { stage: 'opening' } },
    speech(2, 1, 's1', 'Ana', 'Opening claim A1.', '2026-11-23T08:02:00Z'),
    { seq: 3, type: 'intervention.posted', round: 1, seat_id: null, at: '2026-11-23T08:02:30Z', actor: { kind: 'user', id: 'u-host' }, v: 1, debate_id: 'd1', payload: { intervention_id: 'm1', sender: 'host', kind: 'comment', text: 'Please cite numbers.' } },
    speech(4, 2, 's2', 'Bot', 'Rebutting A1.', '2026-11-23T08:03:00Z'),
  ]
}

export function sampleLedger(): Row {
  return {
    debate_id: 'd1',
    claims: [
      { label: 'A1', seat: 'A', seat_id: 's1', round: 1, text: 'Ships fast', status: 'contested', sources: [], replies: [{ round: 2, seat: 'B', move: 'rebut', text: 'Needs tests' }] },
      { label: 'B1', seat: 'B', seat_id: 's2', round: 2, text: 'Conceded point', status: 'conceded', sources: [], replies: [] },
    ],
    questions: [{ label: 'Q1', from_seat: 'B', to_seat: 'A', claim: 'A1', text: 'What is the cost?', status: 'open', round: 2 }],
    blind_spots: [],
  }
}

/** `GET /ad/v1/w/team_1/agents` as the service answers it: the agents of the connected and the endpoint seats, each with its last poll. */
export const sampleAgents = (): Row => ({
  items: [
    {
      id: 'agent-bot', name: 'Bot', kind: 'connected', owner_user_id: 'u-lin', status: 'healthy',
      last_seen_at: '2026-11-23T08:02:40Z', created_at: '2026-11-20T08:00:00Z',
    },
    {
      id: 'agent-far', name: 'Far', kind: 'a2a', owner_user_id: 'u-host', status: 'healthy',
      last_seen_at: '2026-11-23T08:02:50Z', created_at: '2026-11-20T08:00:00Z',
    },
  ],
  next_cursor: null,
})

/** `window.matchMedia` as a browser at 390 wide (`narrow`) or a desktop answers it; the return resizes. Each query is answered as that browser would answer it: one that asks for a maximum width is true on the phone, any other (the room's column layout asks for a minimum) on the desktop. `'tablet'` is a tablet in portrait, from 768 to 1023 wide and high enough for the column layout: there one column is shown at a time in it, so every query the room asks is true. */
export function stubMatchMedia(narrow: boolean | 'tablet'): (next: boolean | 'tablet') => void {
  type Listener = (event: { matches: boolean }) => void
  const listeners = new Map<string, Set<Listener>>()
  const of = (query: string) => {
    const mine = listeners.get(query) ?? new Set<Listener>()
    listeners.set(query, mine)
    return mine
  }
  const matches = (query: string, phone: boolean | 'tablet') =>
    phone === 'tablet' || (query.includes('max-width') ? phone : !phone)
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches: matches(query, narrow),
    addEventListener: (_type: string, fn: Listener) => void of(query).add(fn),
    removeEventListener: (_type: string, fn: Listener) => void of(query).delete(fn),
  }))
  return (next) => {
    for (const [query, mine] of listeners) for (const fn of mine) fn({ matches: matches(query, next) })
  }
}

export interface RoomOptions {
  role?: 'owner' | 'member'
  userId?: string
  /** The stored events, as `events.list` serves them; a test may push more, as the server stores them. */
  events?: Row[]
  ledger?: Row
  debate?: Row
  query?: Record<string, string>
  /** 390 wide (`true`), a desktop, or a tablet in portrait (`'tablet'`: one column at a time, in the column layout). */
  narrow?: boolean | 'tablet'
  /** A reader who turned "follow the newest speech" off opens at the top (the default follows). */
  follow?: boolean
  /** How far the server's clock stands ahead of the browser's: every answer's `Date` header says so (I-080); none, and no answer carries one, so the browser's clock stands in. */
  ahead?: number
  onFetch?: (method: string, path: string, body?: unknown) => Response | null
}

/** What every room test runs after itself. */
export function resetRoom() {
  vi.restoreAllMocks() // what a test spied (a scroller it drew, a box it placed) is the page's own again
  useRoom().leave()
  document.body.innerHTML = ''
  window.history.replaceState(null, '', '/')
  toasts.value = []
  vi.unstubAllGlobals()
  vi.useRealTimers()
  resetServerClock() // a measure of the server's clock that a test's answers made is not the next test's
  setLang('en')
}

export async function mountRoom(opts: RoomOptions = {}) {
  const userId = opts.userId ?? 'u-host'
  const role = opts.role ?? 'owner'
  const debateData = opts.debate ?? sampleDebate()
  const eventsData = opts.events ?? sampleEvents()
  const ledgerData = opts.ledger ?? sampleLedger()
  setActivePinia(createPinia())
  vi.useRealTimers()
  vi.setSystemTime(NOW)
  const resize = stubMatchMedia(opts.narrow ?? false)
  prefs.follow = opts.follow ?? true
  prefs.speechSize = 16
  const session = useSession()
  session.me = { userId, email: `${userId}@example.test`, authMethod: 'session', keyKind: null }
  session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role }]

  const answer = (body: unknown) => ok(body, 200, opts.ahead)
  vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
    const method = init?.method ?? 'GET'
    const path = `${url.pathname}${url.search}`
    const parsed = init?.body ? JSON.parse(String(init.body)) : undefined
    const custom = opts.onFetch?.(method, path, parsed)
    if (custom) return Promise.resolve(custom)
    if (path.endsWith('/workspaces')) return Promise.resolve(answer({ workspaces: [{ workspace_id: 'team_1', name: 'Lab', kind: 'team', role }] }))
    if (path.includes('/members')) {
      return Promise.resolve(answer({
        members: [
          { user_id: 'u-host', email: 'diana@example.test', status: 'active', role: 'owner', added_at: '' },
          { user_id: 'u-lin', email: 'lin@example.test', status: 'active', role: 'member', added_at: '' },
        ],
        next_cursor: null,
      }))
    }
    if (path.includes('/agents')) return Promise.resolve(answer(sampleAgents()))
    if (path.includes('/events')) {
      const after = Number(url.searchParams.get('after_seq') ?? '0')
      return Promise.resolve(answer({ items: eventsData.filter((event) => Number(event.seq) > after), last_seq: eventsData.at(-1)?.seq ?? 0 }))
    }
    if (path.includes('/ledger')) return Promise.resolve(answer(ledgerData))
    if (path.endsWith('/debates/d1')) return Promise.resolve(answer({ ...debateData, last_seq: eventsData.at(-1)?.seq ?? 0 }))
    if (path.endsWith('/auth/session')) return Promise.resolve(answer({ user_id: userId, email: `${userId}@example.test`, expires_at: '2026-12-01T00:00:00Z' }))
    if (path.endsWith('/me')) return Promise.resolve(answer({ user_id: userId, email: `${userId}@example.test`, auth_method: 'session', key_kind: null }))
    return Promise.reject(new Error(`unexpected ${method} ${path}`))
  })

  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/w/:ws/debates/:id/room', component: Room },
      { path: '/w/:ws/debates/:id/:tab(report|transcript)?', component: { template: '<div />' } },
      { path: '/w/:ws/debates/:id/setup/review', component: { template: '<div />' } },
      { path: '/w/:ws', component: { template: '<div />' } },
      { path: '/signin', component: { template: '<div />' } },
      { path: '/not-found', component: { template: '<div />' } },
    ],
  })
  await router.push({ path: '/w/team_1/debates/d1/room', query: opts.query })
  await router.isReady()
  const wrapper = mount(Room, { attachTo: document.body, global: { plugins: [i18n, router] } })
  await flushPromises()
  return { wrapper, router, resize }
}

const squashText = (text: string) => text.replace(/\s+/g, ' ').trim()

/** The room's overflow menu, open: opened as a keyboard does when it is shut, and left as it is when
 * it is already open (so a test can watch its items change). */
export async function openOverflowMenu(wrapper: { get: (selector: string) => { trigger: (event: string, options?: object) => Promise<void> } }) {
  if (!document.body.querySelector('[data-testid="room-overflow-menu"]')) {
    await wrapper.get('[data-testid="room-overflow-trigger"]').trigger('keydown', { key: 'Enter' })
    await flushPromises()
  }
  // Text sizes are radio items (role menuitemradio, design 34 section 10.1): listed with the rest.
  return [...document.body.querySelectorAll('[role="menuitem"], [role="menuitemradio"]')] as HTMLElement[]
}

/** The ids of what the open overflow menu lists, in order. */
export async function overflowItems(wrapper: Awaited<ReturnType<typeof mountRoom>>['wrapper']) {
  return (await openOverflowMenu(wrapper)).map((item) => item.dataset.testid ?? item.textContent?.trim())
}

/** The stop dialog, once it is open: its text and its buttons (`[Cancel, Stop]`). */
export const dialogText = () => squashText(document.body.querySelector('[role="dialog"]')?.textContent ?? '')
export const dialogButtons = () => [...document.body.querySelectorAll('[role="dialog"] button')] as HTMLButtonElement[]

/** A stored event the server would push on the stream. */
export function storedEvent(seq: number, type: string, payload: Row = {}): Row {
  return { seq, type, round: 2, seat_id: null, at: '2026-11-23T08:03:10Z', actor: { kind: 'user', id: 'u-lin' }, v: 1, debate_id: 'd1', payload }
}

/** A browser dispatches the scroll event of the room's own `scrollTo` before the next frame. */
export function scrollToDispatchesScroll() {
  vi.stubGlobal('scrollTo', vi.fn(() => window.dispatchEvent(new Event('scroll'))))
}

/** The room's two layouts (columnLayout.ts): the column layout, where the band scrolls, and the page layout below it, where the window scrolls. */
export type Layout = 'desk' | 'phone'

/** The room's scroller as a browser reports it in a unit test, which has no layout: the band in the column layout (`desk`), the window below that (`phone`). `size` is how long the room's content is and how much of it is in view. A scroll is clamped as a browser clamps it, and its scroll event comes at once, before the next frame, as a browser dispatches it. Drawn before the room is mounted, so that its opening scroll is seen. */
export function drawScroller(layout: Layout, size: { extent: number; view: number }) {
  const state = { top: 0, asked: null as number | null }
  const panel = new WeakMap<Element, number>() // where the ledger panel's own scroll area stands
  const view = () => (layout === 'desk' ? size.view : window.innerHeight)
  const clamp = (top: number) => Math.max(0, Math.min(top, size.extent - view()))
  const box = () => document.querySelector('.band') ?? window
  const told = () => box().dispatchEvent(new Event('scroll'))
  const isBand = (el: object) => el instanceof HTMLElement && el.classList.contains('band')
  // The ledger panel's own scroll area (LedgerPanel.vue) scrolls by itself in the column layout.
  const scrolls = (el: object) => el instanceof HTMLElement && (isBand(el) || el.classList.contains('panel-scroll'))
  if (layout === 'desk') {
    vi.spyOn(HTMLElement.prototype, 'scrollHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return isBand(this) ? size.extent : 0
    })
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return isBand(this) ? size.view : 0
    })
    vi.spyOn(HTMLElement.prototype, 'scrollTop', 'get').mockImplementation(function (this: HTMLElement) {
      return isBand(this) ? state.top : ((scrolls(this) && (panel.get(this) ?? 0)) || 0)
    })
    vi.spyOn(HTMLElement.prototype, 'scrollTop', 'set').mockImplementation(function (this: HTMLElement, top: number) {
      if (!scrolls(this)) return
      state.asked = top // what the room asked for, before a browser clamped it
      if (isBand(this)) state.top = clamp(top)
      else panel.set(this, Math.max(0, top))
      this.dispatchEvent(new Event('scroll'))
    })
  } else {
    vi.spyOn(document.body, 'scrollHeight', 'get').mockImplementation(() => size.extent)
    vi.spyOn(window, 'scrollY', 'get').mockImplementation(() => state.top)
    vi.stubGlobal('scrollTo', vi.fn((options: ScrollToOptions) => {
      state.asked = options.top ?? 0
      state.top = clamp(state.asked)
      told()
    }))
  }
  return {
    /** Where the room's content is scrolled to now. */
    get top() {
      return state.top
    },
    /** The last place the room asked to scroll to (the band, or the ledger panel's own area), before a browser clamped it; null while it asked for none. */
    get asked() {
      return state.asked
    },
    /** The browser scrolls the content to `top` for a control the keyboard just focused; it reports that a frame later. */
    move(top: number) {
      state.asked = null
      state.top = clamp(top)
    },
    /** The reader scrolls the room's content to `top`. */
    reader(top: number) {
      state.top = clamp(top)
      told()
    },
    /** The browser reports a scroll while the room stands where it is (the page settling after its first render). */
    settles: told,
  }
}

/** Let a frame pass, as the browser does between a scroll and what follows it. */
export const nextFrame = () => new Promise<void>((done) => setTimeout(done, 40))

/** The reader's scroll has come to rest: what waited for that (the catch-up card's going) has happened. */
export const rest = () => new Promise<void>((done) => setTimeout(done, REST_MS + 40))

/** A page's ResizeObserver in a unit test: nothing fires by itself, for a unit test has no layout;
 * `FakeResizeObserver.resized` fires the observers that watch any of the elements, as the browser
 * does in the frame in which their size changed. */
export class FakeResizeObserver {
  static all = new Set<FakeResizeObserver>()
  readonly watched = new Set<Element>()
  constructor(private readonly changed: () => void) {
    FakeResizeObserver.all.add(this)
  }
  observe(el: Element) {
    this.watched.add(el)
  }
  unobserve(el: Element) {
    this.watched.delete(el)
  }
  disconnect() {
    this.watched.clear()
    FakeResizeObserver.all.delete(this)
  }
  static resized(...elements: Element[]) {
    for (const observer of [...FakeResizeObserver.all]) {
      if (elements.some((el) => observer.watched.has(el))) observer.changed()
    }
  }
}
export const stubResizeObserver = () => vi.stubGlobal('ResizeObserver', FakeResizeObserver)
