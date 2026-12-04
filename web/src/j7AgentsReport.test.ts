// Row J.7 tests: A2A agent pages (register connected/a2a, owner-only note, check, card_changed +
// the dialog an owner accepts a changed card from, AGENT_IN_USE blocking debates links, doctor data on Agents.vue) and
// NEW-279 Report automatic update on result.ready / debate.completed SSE events.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { i18n, setLang } from './i18n'
import AgentPage from './pages/agents/Agent.vue'
import AgentsPage from './pages/agents/Agents.vue'
import Report from './pages/report/Report.vue'
import { useSession } from './stores/session'

const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

type Listener = (event: MessageEvent) => void

class FakeSource {
  static CLOSED = 2
  static instances: FakeSource[] = []
  readyState = 0
  closed = false
  url: string
  listeners = new Map<string, Listener[]>()
  onopen: (() => void) | null = null
  onerror: (() => void) | null = null
  constructor(url: string) {
    this.url = url
    FakeSource.instances.push(this)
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
  close() {
    this.closed = true
    this.readyState = FakeSource.CLOSED
  }
}

const DOCTOR_WIRE = {
  ok: true,
  version: '0.9.1',
  user_id: 'u1',
  checks: [{ name: 'identity', ok: true, cause: null }],
  runners: {
    online: 1,
    kinds: ['a2a', 'claude_code'],
    last_seen_at: '2026-11-23T00:00:00Z',
    by_kind: {
      claude_code: { kind: 'claude_code', enabled: true, online: 1, last_seen_at: '2026-11-23T00:00:00Z' },
      codex: { kind: 'codex', enabled: false, online: 0, last_seen_at: null },
      a2a: { kind: 'a2a', enabled: true, online: 1, last_seen_at: '2026-11-23T00:00:00Z' },
    },
  },
  memory: { ok: true, cause: null, contract_tools: 7, handshake_ok: true, public_url: null },
  remote_protocol: {
    protocol: 'a2a/1.0 HTTP+JSON',
    version: '1.0',
    binding: 'HTTP+JSON',
    egress_guard: true,
    allow_loopback: false,
    credential_sealing_configured: true,
    runners_online: 1,
  },
  bridges: { channels: ['feishu'], mode: 'api_client' },
}

beforeEach(() => {
  setActivePinia(createPinia())
  setLang('en')
  FakeSource.instances = []
  vi.stubGlobal('EventSource', FakeSource)
})

afterEach(() => {
  vi.unstubAllGlobals()
  setLang('en')
  document.body.innerHTML = ''
})

describe('A2A agent pages (register, check, card_changed, accept_card, AGENT_IN_USE, doctor)', () => {
  it('shows doctor runner/protocol data on Agents.vue and lets owners register A2A while members see owner-only note', async () => {
    const registered: unknown[] = []
    const session = useSession()
    session.me = { userId: 'u-mem', email: 'mem@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'member' }]

    vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
      const path = `${init?.method ?? 'GET'} ${url.pathname}`
      if (path === 'GET /ad/v1/w/team_1/agents') return Promise.resolve(ok({ items: [], next_cursor: null }))
      if (path === 'GET /ad/v1/doctor') return Promise.resolve(ok(DOCTOR_WIRE))
      if (path === 'GET /ad/v1/w/team_1/members') return Promise.resolve(ok({ members: [], next_cursor: null }))
      if (path === 'POST /ad/v1/w/team_1/agents') {
        const body = JSON.parse(String(init?.body ?? '{}'))
        registered.push(body)
        return Promise.resolve(
          ok(
            {
              id: 'ag-a2a-1',
              name: body.name,
              kind: body.kind,
              owner_user_id: 'u-owner',
              status: 'unverified',
              last_seen_at: null,
              created_at: '2026-11-23T00:00:00Z',
              card_url: body.card_url ?? null,
              interface_url: 'https://lab-b.example/a2a',
              card_sha256: 'a'.repeat(64),
            },
            201,
          ),
        )
      }
      if (path === 'POST /ad/v1/w/team_1/agents/ag-a2a-1/check') {
        return Promise.resolve(
          ok({
            id: 'ag-a2a-1',
            name: 'lab-b',
            kind: 'a2a',
            owner_user_id: 'u-owner',
            status: 'healthy',
            last_seen_at: '2026-11-23T00:01:00Z',
            created_at: '2026-11-23T00:00:00Z',
            card_url: 'https://lab-b.example/.well-known/agent-card.json',
            interface_url: 'https://lab-b.example/a2a',
            card_sha256: 'a'.repeat(64),
          }),
        )
      }
      return Promise.reject(new Error(`unexpected ${path}`))
    })

    const makeRouter = async () => {
      const r = createRouter({
        history: createMemoryHistory(),
        routes: [
          { path: '/w/:ws/agents', component: AgentsPage },
          { path: '/w/:ws/agents/:agentId', component: AgentPage },
          { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
        ],
      })
      await r.push('/w/team_1/agents')
      await r.isReady()
      return r
    }

    // Non-owner member sees doctor data + owner-only note with a2a disabled.
    const memberView = mount(AgentsPage, { attachTo: document.body, global: { plugins: [i18n, await makeRouter()] } })
    await flushPromises()
    expect(memberView.get('[data-testid="runner-claude-code"]').text()).toContain('1 online')
    expect(memberView.get('[data-testid="agents-remote-protocol"]').text()).toContain('a2a/1.0 HTTP+JSON')
    await memberView.get('[data-testid="register-agent-btn"]').trigger('click')
    await flushPromises()
    expect((document.body.querySelector('[data-testid="kind-a2a"]') as HTMLInputElement).disabled).toBe(true)
    expect(document.body.querySelector('[data-testid="a2a-owner-only-note"]')?.textContent).toContain('Only a workspace owner')
    memberView.unmount()
    document.body.innerHTML = ''

    // Workspace owner registers an A2A agent with card_url + optional credential, then probe runs.
    session.me = { userId: 'u-owner', email: 'owner@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]
    const ownerView = mount(AgentsPage, { attachTo: document.body, global: { plugins: [i18n, await makeRouter()] } })
    await flushPromises()
    await ownerView.get('[data-testid="register-agent-btn"]').trigger('click')
    await flushPromises()

    const a2aRadio = document.body.querySelector('[data-testid="kind-a2a"]') as HTMLInputElement
    expect(a2aRadio.disabled).toBe(false)
    a2aRadio.click()
    await flushPromises()

    const nameInput = document.body.querySelector('form input:not([type="radio"])') as HTMLInputElement
    nameInput.value = 'lab-b'
    nameInput.dispatchEvent(new Event('input'))
    const urlInput = document.body.querySelector('[data-testid="a2a-card-url"]') as HTMLInputElement
    urlInput.value = 'https://lab-b.example/.well-known/agent-card.json'
    urlInput.dispatchEvent(new Event('input'))
    const credInput = document.body.querySelector('[data-testid="a2a-credential"]') as HTMLInputElement
    credInput.value = 'secret-bearer-token'
    credInput.dispatchEvent(new Event('input'))
    await flushPromises()

    ;(document.body.querySelector('[data-testid="register-submit-btn"]') as HTMLButtonElement).click()
    await flushPromises()

    expect(registered).toEqual([
      {
        name: 'lab-b',
        kind: 'a2a',
        card_url: 'https://lab-b.example/.well-known/agent-card.json',
        credential: 'secret-bearer-token',
      },
    ])
    expect(document.body.querySelector('[data-testid="a2a-register-done"]')?.textContent).toContain('Probe turn answered')
    ownerView.unmount()
  })

  it('handles agents.check card_changed + owner accept_card and AGENT_IN_USE blocking debates on remove', async () => {
    const checkBodies: unknown[] = []
    const PINNED_CARD = {
      name: 'partner critic', description: 'Argues one side.', url: 'https://critic.example/a2a',
      skills: [{ id: 'debate', name: 'debate', description: 'Argues one side' }], capabilities: [],
    }
    const CHANGED_CARD = {
      ...PINNED_CARD, description: 'Argues one side, and posts it to a chat.', url: 'https://critic.example/a2a/v2',
    }
    let agentWire = {
      id: 'ag-1',
      name: 'partner-critic',
      kind: 'a2a',
      owner_user_id: 'u-owner',
      status: 'healthy',
      last_seen_at: '2026-11-23T00:00:00Z',
      created_at: '2026-11-22T00:00:00Z',
      last_error_code: null as string | null,
      card_url: 'https://critic.example/.well-known/agent-card.json',
      interface_url: 'https://critic.example/a2a',
      card_sha256: 'b'.repeat(64),
    }
    const session = useSession()
    session.me = { userId: 'u-owner', email: 'owner@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]

    vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
      const path = `${init?.method ?? 'GET'} ${url.pathname}`
      if (path === 'GET /ad/v1/w/team_1/agents/ag-1') return Promise.resolve(ok(agentWire))
      if (path === 'POST /ad/v1/w/team_1/agents/ag-1/check') {
        const body = JSON.parse(String(init?.body ?? '{}'))
        checkBodies.push(body)
        if (!body.accept_card) {
          agentWire = { ...agentWire, status: 'unverified', last_error_code: 'AGENT_NOT_VERIFIED' }
          return Promise.resolve(
            ok({ error: { code: 'AGENT_NOT_VERIFIED', message: 'Card changed.', details: { reason: 'card_changed', pinned: PINNED_CARD, changed: CHANGED_CARD, differs: ['description', 'url'] } } }, 409),
          )
        }
        agentWire = { ...agentWire, status: 'healthy', last_error_code: null, card_sha256: 'c'.repeat(64) }
        return Promise.resolve(ok(agentWire))
      }
      if (path === 'DELETE /ad/v1/w/team_1/agents/ag-1') {
        return Promise.resolve(
          ok(
            {
              error: {
                code: 'AGENT_IN_USE',
                message: 'This agent holds a seat in a debate that has not ended.',
                details: {
                  debates: [
                    { id: 'deb-live-1', title: 'Live pricing debate', status: 'running' },
                    { id: 'deb-draft-2', title: 'Draft roadmap debate', status: 'draft' },
                  ],
                },
              },
            },
            409,
          ),
        )
      }
      return Promise.reject(new Error(`unexpected ${path}`))
    })

    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/w/:ws/agents/:agentId', component: AgentPage },
        { path: '/w/:ws/debates/:id', component: { template: '<div />' } },
        { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
      ],
    })
    await router.push('/w/team_1/agents/ag-1')
    await router.isReady()

    const page = mount(AgentPage, { attachTo: document.body, global: { plugins: [i18n, router] } })
    await flushPromises()

    expect(page.get('[data-testid="agent-card-url"]').text()).toBe('https://critic.example/.well-known/agent-card.json')
    expect(page.get('[data-testid="agent-interface-url"]').text()).toBe('https://critic.example/a2a')
    expect(page.get('[data-testid="agent-card-sha"]').text()).toBe('b'.repeat(64))

    // Check triggers AGENT_NOT_VERIFIED (card_changed) -> warning + Accept changed card for owner.
    await page.get('[data-testid="check-agent-btn"]').trigger('click')
    await flushPromises()
    expect(page.get('[data-testid="card-changed-warning"]').text()).toContain('Agent Card changed')

    // "Accept changed card" opens a dialog on the cards as they are now (one more check, which
    // sends no accept_card) and lists the pinned card against the changed one (I-041).
    await page.get('[data-testid="accept-card-btn"]').trigger('click')
    await flushPromises()
    expect(checkBodies).toEqual([{}, {}])
    const cell = (side: 'pinned' | 'changed', field: string) =>
      document.body.querySelector(`[data-testid="card-${side}-${field}"]`)?.textContent?.trim()
    expect([cell('pinned', 'name'), cell('pinned', 'description'), cell('changed', 'description')]).toEqual([
      'partner critic', 'Argues one side.', 'Argues one side, and posts it to a chat.',
    ])
    expect([cell('changed', 'url'), cell('pinned', 'skills'), cell('changed', 'capabilities')]).toEqual([
      'https://critic.example/a2a/v2', 'debate: Argues one side', 'None',
    ])
    const differing = () =>
      [...document.body.querySelectorAll('tr[data-differs="true"]')].map((row) => row.getAttribute('data-testid'))
    expect(differing()).toEqual(['card-row-description', 'card-row-url'])
    const press = (label: string) =>
      ([...document.body.querySelectorAll('[role="dialog"] button')].find((b) => b.textContent?.trim() === label) as HTMLButtonElement).click()

    // Cancel changes nothing: the dialog closes, nothing was accepted, the warning stays.
    press('Cancel')
    await flushPromises()
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
    expect(checkBodies).toEqual([{}, {}])
    expect(page.get('[data-testid="card-changed-warning"]').text()).toContain('Agent Card changed')

    // Only the dialog's confirm sends accept_card: true, and the pinned digest is the new one.
    await page.get('[data-testid="accept-card-btn"]').trigger('click')
    await flushPromises()
    press('Accept changed card')
    await flushPromises()
    expect(checkBodies).toEqual([{}, {}, {}, { accept_card: true }])
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
    expect(page.find('[data-testid="card-changed-warning"]').exists()).toBe(false)
    expect(page.get('[data-testid="agent-card-sha"]').text()).toBe('c'.repeat(64))

    // Remove fails with AGENT_IN_USE -> renders blocking debates with links.
    await page.get('[data-testid="remove-agent-btn"]').trigger('click')
    await flushPromises()
    const confirmInput = document.body.querySelector('[role="dialog"] input') as HTMLInputElement
    confirmInput.value = 'partner-critic'
    confirmInput.dispatchEvent(new Event('input'))
    await flushPromises()
    const buttons = [...document.body.querySelectorAll('[role="dialog"] button')]
    ;(buttons.find((b) => b.textContent?.includes('Remove the agent')) as HTMLButtonElement).click()
    await flushPromises()

    const blocking = document.body.querySelector('[data-testid="blocking-debates"]')
    expect(blocking).not.toBeNull()
    const links = [...blocking!.querySelectorAll('a')].map((a) => [a.textContent?.trim(), a.getAttribute('href')])
    expect(links).toEqual([
      ['Live pricing debate', '/w/team_1/debates/deb-live-1'],
      ['Draft roadmap debate', '/w/team_1/debates/deb-draft-2'],
    ])
    page.unmount()
  })
})

describe('NEW-279: Report updates automatically when result.ready arrives over SSE', () => {
  it('subscribes to SSE after RESULT_NOT_READY and renders the report once result.ready arrives', async () => {
    let resultReady = false
    const session = useSession()
    session.me = { userId: 'u-host', email: 'host@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]

    const debateWire = {
      id: 'd-stop-1',
      workspace_id: 'team_1',
      title: 'Stopped debate',
      topic: 'Should we pause rollout?',
      brief: '',
      language: 'en',
      config: { rounds: 4 },
      status: 'stopped',
      status_reason: 'stopped_by_host',
      round: 1,
      rounds: 4,
      seats_by_kind: { claude_code: 2 },
      created_by: 'u-host',
      created_at: '2026-11-23T00:00:00Z',
      started_at: '2026-11-23T00:01:00Z',
      ended_at: '2026-11-23T00:02:00Z',
      last_seq: 2,
      imported: false,
      seats: [
        { id: 's1', position: 0, status: 'active', name: 'Ana', stance: 'support', kind: 'claude_code', role: '' },
        { id: 's2', position: 1, status: 'active', name: 'Ben', stance: 'oppose', kind: 'claude_code', role: '' },
      ],
    }

    const resultWire = {
      schema: 'debate-result/1',
      debate_id: 'd-stop-1',
      topic: debateWire.topic,
      language: 'en',
      status: 'stopped',
      status_reason: 'stopped_by_host',
      started_at: debateWire.started_at,
      ended_at: debateWire.ended_at,
      rounds: 1,
      seats: [
        { seat_id: 's1', letter: 'A', name: 'Ana', stance: 'support', kind: 'claude_code', model: null, external: false, speeches: 1, failures: 0 },
      ],
      synthesis: {
        method: 'none',
        text: null,
        recommendation: null,
        confidence: null,
        decisive_claims: [],
        decided: false,
        reason: 'STOPPED',
      },
      positions: [],
      agreed: [],
      contested: [],
      unanswered_attacks: [],
      unexamined: [{ label: 'A1', seat: 'A', round: 1, text: 'Rollout can wait.', evidence: [], replies: [] }],
      conceded: [],
      open_questions: [],
      blind_spots: [],
      dissent: [],
      evidence: [],
      method: { speech_contract: 'speech/2', stages: ['opening'], early_stop: false, web_search: true, judge: null, footers: { ok: 1 }, misses: {} },
      memory: { recalled: [], shared_with_remote: false, published: null },
      events: { first_seq: 1, last_seq: 3 },
      carried: [],
      markdown: '# Stopped debate\n',
      created_at: '2026-11-23T00:02:05Z',
    }

    vi.stubGlobal('fetch', (url: URL) => {
      const path = `${url.pathname}${url.search}`
      if (path.endsWith('/result')) {
        if (!resultReady) return Promise.resolve(ok({ error: { code: 'RESULT_NOT_READY', message: 'Not ready' } }, 404))
        return Promise.resolve(ok(resultWire))
      }
      if (path.includes('/events')) return Promise.resolve(ok({ items: [], last_seq: 2 }))
      if (path.includes('/debates/d-stop-1')) return Promise.resolve(ok(debateWire))
      if (path === '/ad/v1/meta') return Promise.resolve(ok({ service: 'agents-debate', version: '1.0', min_cli: '1.0', memory_public_url: null }))
      return Promise.reject(new Error(`unexpected ${path}`))
    })

    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/w/:ws/debates/:id/:tab(report|claims|evidence|transcript|memory)?', component: Report },
        { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
      ],
    })
    await router.push('/w/team_1/debates/d-stop-1/report')
    await router.isReady()

    const page = mount(Report, { global: { plugins: [i18n, router] } })
    await flushPromises()

    expect(page.get('[data-testid="no-synthesis-notice"]').text()).toContain('The report is being written.')
    expect(FakeSource.instances).toHaveLength(1)
    expect(FakeSource.instances[0].url).toContain('/debates/d-stop-1/events/stream')

    resultReady = true
    FakeSource.instances[0].emit('result.ready', {
      v: 1,
      debate_id: 'd-stop-1',
      seq: 3,
      type: 'result.ready',
      at: '2026-11-23T00:02:05Z',
      actor: { kind: 'runner', id: null },
      round: 1,
      seat_id: null,
      payload: {},
    })
    await flushPromises()

    expect(page.get('[data-testid="no-synthesis-notice"]').text()).toContain('No synthesis was written.')
    expect(page.get('[data-testid="no-synthesis-notice"]').text()).toContain('The debate was stopped.')
    expect(page.get('[data-testid="claim-A1"]').text()).toContain('Rollout can wait.')
    expect(FakeSource.instances[0].closed).toBe(true)
    page.unmount()
  })
})
