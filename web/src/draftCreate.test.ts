// Final review round 1 (ADWEB-12): a draft's create carries one idempotency key, so pressing "Next"
// again after a lost answer returns the debate that exists instead of making a second one (B9).
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { ApiError } from './api/client'
import { useDraft } from './pages/setup/draft'
import type { Defaults } from './pages/setup/plan'
import { useSession } from './stores/session'

/** The catalogue's default names, as the setup page hands them to the store. */
const NAMES: Defaults = { seats: [], debater: (letter) => `Agent ${letter}`, judge: 'Judge' }

const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })
const debate = (id: string, topic: string) => ({
  id, workspace_id: 'team_1', title: '', topic, brief: '', language: 'en', config: {}, status: 'draft', status_reason: null,
  round: 0, rounds: 3, seats_by_kind: {}, created_by: 'u-host', created_at: '2026-11-23T08:00:00Z', started_at: null,
  ended_at: null, last_seq: 0, imported: false, seats: [], from_debate_id: null,
})

beforeEach(() => {
  setActivePinia(createPinia())
  const session = useSession()
  session.me = { userId: 'u-host', email: 'diana@example.test', authMethod: 'session', keyKind: null }
  session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]
})

afterEach(() => vi.unstubAllGlobals())

it('keeps the key when the follow-up dialog is pressed again after a lost answer (ADWEB-27)', async () => {
  const bodies: Record<string, unknown>[] = []
  vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
    if (url.pathname.endsWith('/debates/p1')) return Promise.resolve(ok({ ...debate('p1', 'Again?'), status: 'completed' }))
    if (init?.method === 'POST' && url.pathname === '/ad/v1/w/team_1/debates') {
      bodies.push(JSON.parse(String(init.body)))
      return bodies.length === 1 ? Promise.reject(new TypeError('Failed to fetch')) : Promise.resolve(ok(debate('d2', 'Again?')))
    }
    return Promise.resolve(ok({ members: [], next_cursor: null }))
  })
  const draft = useDraft()
  // FollowUpDialog's primary button: beginFromParent, then create. The first create is committed
  // and its answer lost; the host presses it once more.
  await draft.beginFromParent('team_1', 'p1', NAMES)
  await expect(draft.create()).rejects.toBeInstanceOf(ApiError)
  await draft.beginFromParent('team_1', 'p1', NAMES)
  expect(await draft.create()).toBe('d2')
  expect(bodies).toHaveLength(2)
  expect(bodies[1].idempotency_key).toBe(bodies[0].idempotency_key)

  await draft.beginFromParent('team_1', 'p1', NAMES) // that follow-up's draft exists: a new one is another create
  await draft.create()
  expect(bodies).toHaveLength(3)
  expect(bodies[2].idempotency_key).not.toBe(bodies[0].idempotency_key)
})

it('sends the same key with a create asked for again after a lost answer, and a new key for a new draft', async () => {
  const bodies: Record<string, unknown>[] = []
  vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
    if (init?.method === 'POST' && url.pathname === '/ad/v1/w/team_1/debates') {
      bodies.push(JSON.parse(String(init.body)))
      // The first create is committed but its answer is lost on the way back (B9: the next one
      // with the same key returns the debate that exists).
      return bodies.length === 1 ? Promise.reject(new TypeError('Failed to fetch')) : Promise.resolve(ok(debate('d1', 'Should we?')))
    }
    return Promise.resolve(ok({ members: [], next_cursor: null }))
  })
  const draft = useDraft()
  draft.begin('team_1', 'Should we?', [])
  await flushPromises()

  await expect(draft.create()).rejects.toBeInstanceOf(ApiError) // the person presses Next again
  expect(await draft.create()).toBe('d1')
  expect(bodies).toHaveLength(2)
  expect(bodies[0].idempotency_key).toMatch(/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/)
  expect(bodies[1].idempotency_key).toBe(bodies[0].idempotency_key)

  draft.begin('team_1', 'Another question', []) // a new draft is another create, with another key
  await flushPromises()
  await draft.create()
  expect(bodies).toHaveLength(3)
  expect(bodies[2].idempotency_key).not.toBe(bodies[0].idempotency_key)
})
