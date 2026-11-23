// Row J.8 (NEW-278), lobby presence: the review step of a saved draft is live (design 32 section 7.4,
// design 34 section 9.2). Who is here and the seats taken arrive over the debate's stream, a seated
// person who is not here is a warning, and everyone on the page moves to the room when it starts.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { i18n } from './i18n'
import StepReview from './pages/setup/StepReview.vue'
import { useDraft } from './pages/setup/draft'
import { failOnVueWarn } from './testSupport/vueWarn'
import { BACKOFF } from './pages/room/reconnect'
import { FakeSource, ok, resetRoom, sampleDebate } from './testSupport/roomKit'
import { useSession } from './stores/session'

const presence = (users: { user_id: string; display_name: string; role: string }[]) =>
  FakeSource.latest?.emit('presence', { users })

/** The lobby's "Here now" row: its label, who it lists (a host marked), or its one note. */
const hereNow = (review: { get: (selector: string) => { element: Element; text: () => string; findAll: (selector: string) => { text: () => string }[] } }) => {
  const row = review.get('[data-testid="lobby-presence"]')
  return {
    label: (row.element as HTMLElement).previousElementSibling?.textContent?.trim(),
    people: row.findAll('li').map((item) => item.text().replace(/(Host)$/, ' [Host]')),
    note: row.text(),
  }
}

beforeEach(() => {
  FakeSource.instances = []
  FakeSource.latest = null
  vi.stubGlobal('EventSource', FakeSource)
  setActivePinia(createPinia())
})

afterEach(resetRoom)

describe('lobby presence (design 32 section 7.4)', () => {
  it('shows who is here and whether a seated person is, and moves everyone to the room when it starts', async () => {
    const session = useSession()
    session.me = { userId: 'u-host', email: 'diana@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]
    const reads: string[] = []
    vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
      const path = `${init?.method ?? 'GET'} ${url.pathname}`
      reads.push(path)
      if (path.includes('/members')) {
        return Promise.resolve(ok({
          members: [
            { user_id: 'u-host', email: 'diana@example.test', status: 'active', role: 'owner', added_at: '' },
            { user_id: 'u-lin', email: 'lin@example.test', status: 'active', role: 'member', added_at: '' },
          ],
          next_cursor: null,
        }))
      }
      if (path.includes('/debates/draft-1')) return Promise.resolve(ok(sampleDebate({ id: 'draft-1', status: 'draft', round: 0, last_seq: 1 })))
      return Promise.reject(new Error(`unexpected ${path}`))
    })
    const draft = useDraft()
    await draft.load('team_1', 'draft-1')
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/w/:ws/debates/:id/setup/review', component: StepReview },
        { path: '/w/:ws/debates/:id/room', component: { template: '<div />' } },
      ],
    })
    await router.push('/w/team_1/debates/draft-1/setup/review')
    await router.isReady()

    const check = failOnVueWarn()
    const review = mount(StepReview, { props: { host: false }, global: { plugins: [i18n, router] } })
    await flushPromises()
    check()
    expect(FakeSource.latest?.url).toContain('/debates/draft-1/events/stream?after_seq=1') // from what is stored, live
    expect(hereNow(review)).toEqual({ label: 'Here now (0)', people: [], note: 'Checking who is in the lobby...' })

    presence([{ user_id: 'u-host', display_name: 'diana', role: 'host' }])
    await flushPromises()
    expect(hereNow(review)).toEqual({ label: 'Here now (1)', people: ['diana [Host]'], note: 'dianaHost' })
    expect(review.get('[data-testid="lobby-seat-status-Lin"]').text()).toBe('(not here yet)')
    expect(review.get('[data-testid="warn-holder-away"]').text()).toContain('lin is seated but not in the lobby yet.')

    presence([
      { user_id: 'u-host', display_name: 'diana', role: 'host' },
      { user_id: 'u-lin', display_name: 'lin', role: 'participant' },
    ])
    await flushPromises()
    expect(hereNow(review)).toEqual({ label: 'Here now (2)', people: ['diana [Host]', 'lin'], note: 'dianaHostlin' })
    expect(review.get('[data-testid="lobby-seat-status-Lin"]').text()).toBe('(here)')
    expect(review.find('[data-testid="warn-holder-away"]').exists()).toBe(false)

    // A seat changes elsewhere: the draft is read again.
    const before = reads.filter((path) => path === 'GET /ad/v1/w/team_1/debates/draft-1').length
    FakeSource.latest?.emit('seat.assigned', { seq: 2, type: 'seat.assigned', payload: { seat_id: 's3', user_id: 'u-host' } })
    await flushPromises()
    expect(reads.filter((path) => path === 'GET /ad/v1/w/team_1/debates/draft-1').length).toBe(before + 1)

    // The host starts the debate: everyone on this page moves to the room, and the lobby stops listening.
    FakeSource.latest?.emit('debate.queued', { seq: 3, type: 'debate.queued', payload: {} })
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/w/team_1/debates/draft-1/room')
    expect(FakeSource.latest?.closed).toBe(true)
    review.unmount()
  })

  it('forgets who was here when its stream is refused, so nobody is reported who may not be', async () => {
    const session = useSession()
    session.me = { userId: 'u-host', email: 'diana@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]
    vi.stubGlobal('fetch', (url: URL) => {
      const path = url.pathname
      if (path.includes('/members')) return Promise.resolve(ok({ members: [{ user_id: 'u-host', email: 'diana@example.test', status: 'active', role: 'owner', added_at: '' }], next_cursor: null }))
      if (path.includes('/debates/draft-1')) return Promise.resolve(ok(sampleDebate({ id: 'draft-1', status: 'draft', round: 0, last_seq: 1 })))
      return Promise.reject(new Error(`unexpected ${path}`))
    })
    await useDraft().load('team_1', 'draft-1')
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: '/w/:ws/debates/:id/setup/review', component: StepReview }],
    })
    await router.push('/w/team_1/debates/draft-1/setup/review')
    const review = mount(StepReview, { props: { host: true }, global: { plugins: [i18n, router] } })
    await flushPromises()
    presence([{ user_id: 'u-host', display_name: 'diana', role: 'host' }])
    await flushPromises()
    expect(hereNow(review).people).toEqual(['diana [Host]'])

    FakeSource.latest?.emit('reset', { reason: 'limit' })
    await flushPromises()
    // A refusal is final: the page says the list is unavailable, never "Checking" for good.
    expect(hereNow(review)).toEqual({ label: 'Here now (0)', people: [], note: 'The list of who is here is unavailable. Reload the page to see it again.' })
    expect(review.text()).not.toContain('Checking who is in the lobby')
    expect(review.text()).not.toContain('not here yet') // unknown is not "away"
    review.unmount()
  })

  /** The review step as its host sees it, with a saved draft and the members read. */
  async function openReview(startAnswer: Response) {
    const session = useSession()
    session.me = { userId: 'u-host', email: 'diana@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]
    const calls: string[] = []
    vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
      const path = `${init?.method ?? 'GET'} ${url.pathname}`
      calls.push(path)
      if (path.includes('/members')) return Promise.resolve(ok({ members: [{ user_id: 'u-host', email: 'diana@example.test', status: 'active', role: 'owner', added_at: '' }], next_cursor: null }))
      if (path === 'POST /ad/v1/w/team_1/debates/draft-1/start') return Promise.resolve(startAnswer)
      if (path.includes('/debates/draft-1')) return Promise.resolve(ok(sampleDebate({ id: 'draft-1', status: 'draft', round: 0, last_seq: 1 })))
      return Promise.reject(new Error(`unexpected ${path}`))
    })
    await useDraft().load('team_1', 'draft-1')
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/w/:ws/debates/:id/setup/review', component: StepReview },
        { path: '/w/:ws/debates/:id/room', component: { template: '<div />' } },
      ],
    })
    await router.push('/w/team_1/debates/draft-1/setup/review')
    await router.isReady()
    const review = mount(StepReview, { props: { host: true }, global: { plugins: [i18n, router] } })
    await flushPromises()
    presence([{ user_id: 'u-host', display_name: 'diana', role: 'host' }])
    await flushPromises()
    return { review, router, calls }
  }

  it('reopens its stream on the back-off once the browser gives up on it', async () => {
    const { review } = await openReview(ok({ error: { code: 'DEBATE_STATE_CONFLICT', message: 'No' } }, 409))
    const first = FakeSource.latest!
    const sources = FakeSource.instances.length
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    first.drop(true) // readyState CLOSED: the browser will not retry it by itself
    await flushPromises()
    expect(sources).toBe(1) // not at once: after the back-off's first step
    vi.advanceTimersByTime(BACKOFF[0] * 1.5 * 1000)
    await flushPromises()
    expect(FakeSource.instances.length).toBe(sources + 1) // listening again, from what is stored
    expect(FakeSource.latest?.url).toContain('/debates/draft-1/events/stream?after_seq=1')
    presence([{ user_id: 'u-host', display_name: 'diana', role: 'host' }, { user_id: 'u-lin', display_name: 'lin', role: 'participant' }])
    await flushPromises()
    expect(hereNow(review).people).toEqual(['diana [Host]', 'lin']) // live again
    review.unmount()
  })

  /** The review step once the browser gave up on its stream for good; `answer` is what the server
   * says to the one plain call the gate makes. */
  async function gaveUp(answer: () => Response) {
    const { review } = await openReview(ok({ error: { code: 'DEBATE_STATE_CONFLICT', message: 'No' } }, 409))
    const sources = FakeSource.instances.length
    const calls: string[] = []
    vi.stubGlobal('fetch', (url: URL) => {
      calls.push(`${url.pathname}${url.search}`)
      return Promise.resolve(answer())
    })
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    FakeSource.latest!.drop(true) // CLOSED: the server refused the stream at its HTTP gate
    await flushPromises()
    return {
      review,
      calls,
      sources,
      throughTheBackoff: async () => {
        vi.advanceTimersByTime(BACKOFF.at(-1)! * 1.5 * 1000)
        await flushPromises()
      },
    }
  }

  it('does not reopen a stream the server refused at its gate, and says the list is unavailable', async () => {
    const { review, calls, sources, throughTheBackoff } = await gaveUp(() =>
      ok({ error: { code: 'NOT_FOUND', message: 'Nothing answers to this request.' } }, 404),
    )
    expect(calls).toEqual(['/ad/v1/w/team_1/debates/draft-1']) // one plain call asks whether the reader was refused
    await throughTheBackoff()
    expect(FakeSource.instances.length).toBe(sources) // refused for good: the back-off never starts
    expect(hereNow(review)).toEqual({ label: 'Here now (0)', people: [], note: 'The list of who is here is unavailable. Reload the page to see it again.' })
    expect(review.text()).not.toContain('Checking who is in the lobby')
    review.unmount()
  })

  it('gives a 401 at that gate to the page, which shows it, and reopens nothing behind it', async () => {
    const { review, calls, sources, throughTheBackoff } = await gaveUp(() =>
      ok({ error: { code: 'UNAUTHORIZED', message: 'Sign in to continue.' } }, 401),
    )
    expect(calls).toEqual(['/ad/v1/w/team_1/debates/draft-1'])
    expect(review.get('[role="alert"]').text()).toContain('Sign in to continue.')
    await throughTheBackoff()
    expect(FakeSource.instances.length).toBe(sources)
    expect(hereNow(review).note).toBe('The list of who is here is unavailable. Reload the page to see it again.')
    review.unmount()
  })

  it('reopens nothing for a stream that was stopped while the server was being asked', async () => {
    const { review } = await openReview(ok({ error: { code: 'DEBATE_STATE_CONFLICT', message: 'No' } }, 409))
    const sources = FakeSource.instances.length
    let answer: (response: Response) => void = () => {}
    vi.stubGlobal('fetch', () => new Promise<Response>((resolve) => (answer = resolve)))
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    FakeSource.latest!.drop(true)
    await flushPromises()
    review.unmount() // the reader left the review step while the gate call was out
    answer(ok(sampleDebate({ id: 'draft-1', status: 'draft', round: 0, last_seq: 1 })))
    await flushPromises()
    vi.advanceTimersByTime(BACKOFF.at(-1)! * 1.5 * 1000)
    await flushPromises()
    expect(FakeSource.instances.length).toBe(sources) // a late answer about a stopped stream opens nothing
  })

  it('keeps listening when the server refuses Start', async () => {
    const { review } = await openReview(ok({ error: { code: 'DEBATE_STATE_CONFLICT', message: 'It started elsewhere' } }, 409))
    const listening = FakeSource.latest!
    await review.findAll('button').find((button) => button.text().trim() === 'Start the debate')!.trigger('click')
    await flushPromises()
    expect(listening.closed).toBe(false) // the stream outlives a refused Start
    expect(review.get('[role="alert"]').text()).toContain('It started elsewhere')
    presence([{ user_id: 'u-host', display_name: 'diana', role: 'host' }])
    await flushPromises()
    expect(hereNow(review).people).toEqual(['diana [Host]'])
    review.unmount()
  })
})
