// A follow-up's human seats (I-056, ADWEB-20, ADWEB-30): the seats a follow-up copies from its
// parent are the starter's, and what the service refuses is put right before the first create.
// Pages jsdom can drive; moved out of gapPages.test.ts, which had grown past the room the house
// keeps below the size rule (R3 fixes:ADFIX-3-6). The live Check of the same screens on real
// services is tests/web/test_gap_pages_live.py.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import type { Seat } from './api/debates'
import { i18n, setLang } from './i18n'
import { useDraft } from './pages/setup/draft'
import { problems, reservedName, type Defaults } from './pages/setup/plan'
import Setup from './pages/setup/Setup.vue'
import { useSession } from './stores/session'
import { failOnVueWarn } from './testSupport/vueWarn'

const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

/** The catalogue's default names, as the setup page hands them to the store. */
const NAMES: Defaults = { seats: [], debater: (letter) => `Agent ${letter}`, judge: 'Judge' }

beforeEach(() => {
  setActivePinia(createPinia())
  setLang('en')
})

afterEach(() => {
  document.body.innerHTML = ''
  vi.unstubAllGlobals()
  setLang('en')
})

describe("a follow-up's human seats (I-056)", () => {
  const PARENT = 'parent-1'
  const parent = (holder: string) => ({
    id: PARENT, workspace_id: 'team_01', title: 'Four-day week trial', topic: 'Should we run a four-day work week trial?',
    brief: 'Compare sick leave and output.', language: 'en',
    config: { rounds: 4, early_stop: true, web_search: true, interventions: 'all', limits: { max_duration_minutes: 120, max_pause_minutes: 1440 } },
    status: 'completed', status_reason: 'max_rounds', round: 4, rounds: 4, seats_by_kind: { claude_code: 1, human: 1 },
    created_by: 'u-host', created_at: '2026-11-20T09:00:00Z', started_at: '2026-11-20T09:01:00Z', ended_at: '2026-11-20T09:40:00Z',
    last_seq: 2, imported: false, from_debate_id: null,
    seats: [
      { id: 's-a', position: 0, status: 'active', name: 'Lin', stance: 'support', kind: 'claude_code', role: '' },
      { id: 's-b', position: 1, status: 'active', name: 'Omar', stance: 'oppose', kind: 'human', role: '', user_id: holder },
    ],
  })  // fmt: skip

  /** The host signed in, the server answering the members list, the parent (with ``seats``) and
   * the follow-up's create, refused as the service refuses it. Returns what each create sent. */
  function theServer(holder: string, seats: Record<string, unknown>[] = parent(holder).seats) {
    const created: Record<string, unknown>[] = []
    // The follow-up as the service stores what was sent: a new human seat is held by whoever
    // creates the debate.
    let child: Record<string, unknown> = {}
    const session = useSession()
    session.me = { userId: 'u-host', email: 'host@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_01', name: 'Lab', kind: 'team', role: 'owner' }]
    vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
      const path = `${url.pathname}${url.search}`
      if (url.pathname.startsWith('/ad/v1/w/team_01/members'))
        return Promise.resolve(
          ok({
            members: [
              { user_id: 'u-host', email: 'host@example.test', status: 'active', role: 'owner', added_at: '' },
              { user_id: holder, email: 'lin.chen@example.test', status: 'active', role: 'member', added_at: '' },
            ],
            next_cursor: null,
          }),
        )
      if (url.pathname === `/ad/v1/w/team_01/debates/${PARENT}`) return Promise.resolve(ok({ ...parent(holder), seats }))
      if (url.pathname === '/ad/v1/w/team_01/debates/child-1') return Promise.resolve(ok(child))
      if (url.pathname === '/ad/v1/w/team_01/debates' && init?.method === 'POST') {
        const body = JSON.parse(String(init.body))
        created.push(body)
        // As the service does: a seat named as the engine names its own lines, a Codex seat, and
        // a connected or a2a seat that names no agent, are refused before anything is written.
        type Sent = { name: string; kind: string; stance: Seat['stance']; role: string; model: string | null; agent: string | null }
        const taken = body.seats.find((s: Sent) => reservedName(s.name, s.stance))
        if (taken)
          return Promise.resolve(
            ok({ error: { code: 'VALIDATION_ERROR', message: 'Some input is invalid.', message_zh: '部分输入无效。', request_id: 'req_1', details: { fields: [{ field: `seats.${body.seats.indexOf(taken)}.name`, reason: 'reserved' }] } } }, 400),
          )
        if (body.seats.some((s: Sent) => s.kind === 'codex'))
          return Promise.resolve(
            ok({ error: { code: 'NO_RUNNER_FOR_KIND', message: 'No runner offers this kind.', message_zh: '没有运行器提供这种席位。', request_id: 'req_1', details: { kind: 'codex' } } }, 503),
          )
        const nameless = body.seats.find((s: Sent) => (s.kind === 'connected' || s.kind === 'a2a') && !s.agent)
        if (nameless)
          return Promise.resolve(
            ok({ error: { code: 'VALIDATION_ERROR', message: 'Some input is invalid.', message_zh: '部分输入无效。', request_id: 'req_1', details: { fields: [{ field: `seats.${body.seats.indexOf(nameless)}.agent`, reason: 'invalid' }] } } }, 400),
          )
        child = {
          ...parent('u-host'), id: 'child-1', status: 'draft', from_debate_id: PARENT,
          seats: body.seats.map((s: Sent, position: number) => ({
            id: `c-${position}`, position, status: 'active', name: s.name, stance: s.stance, kind: s.kind,
            role: s.role, model: s.model, user_id: s.kind === 'human' ? 'u-host' : undefined,
          })),
        }
        return Promise.resolve(ok(child, 201))
      }
      return Promise.reject(new Error(`unexpected fetch ${path}`))
    })
    return created
  }

  it('are the starter\'s from the first step, never the parent\'s holder, and the banner says so', async () => {
    const check = failOnVueWarn()
    theServer('u-guest') // in the parent, another member holds the human seat
    const draft = useDraft()
    await draft.beginFromParent('team_01', PARENT, NAMES)
    await flushPromises()
    const held = Object.fromEntries(draft.seats.filter((seat) => seat.kind === 'human').map((seat) => [seat.name, draft.nameOf(seat.holder)]))
    expect(held, 'the roster would show the parent\'s holder').toEqual({ Omar: 'host' })

    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/w/:ws/debates/new', component: Setup },
        { path: '/w/:ws/debates/:id/setup/:step(topic|roster|protocol|review)', component: Setup },
        { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
      ],
    })
    await router.push(`/w/team_01/debates/new?from=${PARENT}`)
    await router.isReady()
    const app = mount({ template: '<RouterView />' }, { attachTo: document.body, global: { plugins: [i18n, router] } })
    await flushPromises()
    const banner = app.get('[data-testid="followup-banner"]').text()
    expect(banner).toContain('Human seats are yours unless you change who takes them.')
    expect(banner).not.toContain('copied from the parent debate and can be edited. When') // the old sentence, which said nothing of the seats' holders

    // On to the roster: the step shows the starter under the human seat, by name.
    await app.get('button.btn-primary').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/w/team_01/debates/child-1/setup/roster')
    const row = app.findAll('li.row').find((found) => found.text().includes('Omar'))
    expect(row?.text()).toContain('host')
    expect(row?.text()).not.toContain('lin.chen')
    check()
    app.unmount()
  })

  it('put right, before the first create, the seats the service now refuses (ADWEB-20)', async () => {
    const check = failOnVueWarn()
    // A parent made before the refusals: a human seat named Human, and a Codex seat on a Codex
    // model. As the seats were copied, Next was refused before any draft existed, and the roster
    // step that would show the reason stayed disabled.
    const created = theServer('u-guest', [
      { id: 's-a', position: 0, status: 'active', name: 'Human', stance: 'support', kind: 'human', role: '', user_id: 'u-guest' },
      { id: 's-b', position: 1, status: 'active', name: 'Agent A', stance: 'oppose', kind: 'claude_code', role: '', model: 'opus' },
      { id: 's-c', position: 2, status: 'active', name: 'Ada', stance: 'neutral', kind: 'codex', role: '', model: 'gpt-5' },
    ])
    const draft = useDraft()
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/w/:ws/debates/new', component: Setup },
        { path: '/w/:ws/debates/:id/setup/:step(topic|roster|protocol|review)', component: Setup },
        { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
      ],
    })
    await router.push(`/w/team_01/debates/new?from=${PARENT}`)
    await router.isReady()
    const app = mount({ template: '<RouterView />' }, { attachTo: document.body, global: { plugins: [i18n, router] } })
    await flushPromises()
    expect(draft.seats.map((seat) => [seat.name, seat.kind, seat.model])).toEqual([
      ['Agent A 2', 'human', null], // its letter's default name, taken by the next seat already
      ['Agent A', 'claude_code', 'opus'],
      ['Ada', 'claude_code', null], // a Codex seat: Claude Code now, on the CLI's default model
    ])
    expect(problems(draft.seats, draft.topic).errors).toEqual([])

    await app.get('button.btn-primary').trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.path).toBe('/w/team_01/debates/child-1/setup/roster') // past the topic step
    expect(created).toHaveLength(1)
    expect(created[0].seats).toEqual([
      { name: 'Agent A 2', stance: 'support', kind: 'human', role: '', model: null, agent: null },
      { name: 'Agent A', stance: 'oppose', kind: 'claude_code', role: '', model: 'opus', agent: null },
      { name: 'Ada', stance: 'neutral', kind: 'claude_code', role: '', model: null, agent: null },
    ])
    expect(app.findAll('li.row').find((found) => found.text().includes('Agent A 2'))).toBeDefined() // shown there, to rename
    check()
    app.unmount()
  })

  it('puts right, before the first create, a connected seat whose agent is gone (ADWEB-30)', async () => {
    const check = failOnVueWarn()
    // The parent ended and its agents were removed afterwards: it answers its connected and a2a
    // seats with no agent. As the seats were copied, the first create was refused (such a seat
    // names its agent) and the roster step that would show the seat stayed shut.
    const created = theServer('u-guest', [
      { id: 's-a', position: 0, status: 'active', name: 'Lin', stance: 'support', kind: 'claude_code', role: '', model: null },
      { id: 's-b', position: 1, status: 'active', name: 'Ben', stance: 'oppose', kind: 'connected', role: '', agent: null },
      { id: 's-c', position: 2, status: 'active', name: 'Cy', stance: 'neutral', kind: 'a2a', role: '', agent: null },
    ])
    const draft = useDraft()
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/w/:ws/debates/new', component: Setup },
        { path: '/w/:ws/debates/:id/setup/:step(topic|roster|protocol|review)', component: Setup },
        { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
      ],
    })
    await router.push(`/w/team_01/debates/new?from=${PARENT}`)
    await router.isReady()
    const app = mount({ template: '<RouterView />' }, { attachTo: document.body, global: { plugins: [i18n, router] } })
    await flushPromises()
    expect(draft.seats.map((seat) => [seat.name, seat.kind, seat.model, seat.agent])).toEqual([
      ['Lin', 'claude_code', null, null],
      ['Ben', 'claude_code', null, null], // Claude Code now: the roster shows it, to point at an agent again
      ['Cy', 'claude_code', null, null],
    ])
    expect(problems(draft.seats, draft.topic).errors).toEqual([])

    await app.get('button.btn-primary').trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.path).toBe('/w/team_01/debates/child-1/setup/roster') // past the topic step
    expect(created).toHaveLength(1)
    expect((created[0].seats as { kind: string; agent: string | null }[]).map((s) => [s.kind, s.agent])).toEqual([
      ['claude_code', null], ['claude_code', null], ['claude_code', null],
    ])
    expect(app.findAll('li.row').find((found) => found.text().includes('Ben'))).toBeDefined()
    check()
    app.unmount()
  })
})
