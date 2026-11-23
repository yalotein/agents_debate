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
    expect(hereNow(review)).toEqual({ label: 'Here now (0)', people: [], note: 'Checking who is in the lobby...' })
    expect(review.text()).not.toContain('not here yet') // unknown is not "away"
    review.unmount()
  })
})
