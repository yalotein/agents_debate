import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import type { Component } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { call } from './api/client'
import { i18n, setLang } from './i18n'
import { health, ONLINE_S, seatCommands, shellWord } from './pages/agents/agent'
import AgentPage from './pages/agents/Agent.vue'
import AgentsPage from './pages/agents/Agents.vue'
import { readPrefs } from './prefs'
import { resetServerClock } from './serverClock'
import { useSession } from './stores/session'

afterEach(() => {
  resetServerClock() // a measure of the server's clock that a test's answer made is not the next test's
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('agent health', () => {
  it('waits until the first poll, then is ready while the polls keep coming', () => {
    const now = Date.parse('2026-11-22T12:00:00Z')
    expect(health({ lastSeenAt: null }, now)).toBe('waiting')
    expect(health({ lastSeenAt: new Date(now - ONLINE_S * 1000).toISOString() }, now)).toBe('ready')
    expect(health({ lastSeenAt: new Date(now - ONLINE_S * 1000 - 1).toISOString() }, now)).toBe('offline')
  })

  it('counts a last seen against the server\'s clock: the browser\'s own may stand minutes from it (I-080)', async () => {
    vi.useFakeTimers({ toFake: ['Date', 'performance'] }) // both clocks held: the server's moment is carried on the second
    const now = Date.parse('2026-11-22T12:00:00Z')
    vi.setSystemTime(now)
    // An answer says the server's clock stands 90 seconds behind the browser's. Counted against the
    // browser's own, every connected agent read offline (NEW-557); `lastSeenAt` is the server's time.
    vi.stubGlobal('fetch', () => Promise.resolve(new Response('{}', { headers: { Date: new Date(now - 90_000).toUTCString() } })))
    await call('GET', '/ad/v1/meta')
    const serverNow = now - 90_000
    expect(health({ lastSeenAt: new Date(serverNow - ONLINE_S * 1000).toISOString() })).toBe('ready')
    expect(health({ lastSeenAt: new Date(serverNow - ONLINE_S * 1000 - 1000).toISOString() })).toBe('offline')
  })
})

describe('seat commands', () => {
  it('quote a name another member chose, so a paste runs nothing else', () => {
    expect(shellWord('lin-laptop')).toBe('lin-laptop')
    expect(shellWord('$(reboot)')).toBe("'$(reboot)'")
    expect(shellWord("a';rm${IFS}x;'")).toBe(`'a'\\'';rm\${IFS}x;'\\'''`)
  })

  it('never put the token in a command', () => {
    const [address, seat] = seatCommands('https://debate.example', 'ws-1', 'lin`id`')
    expect(address).toBe('export AGENTS_DEBATE_URL=https://debate.example')
    expect(seat).toBe("agents-debate --workspace ws-1 seat --agent='lin`id`' --provider claude_code --seat-token-stdin")
    expect(seat).not.toMatch(/sk_ad_seat_/)
  })

  it('print no command for a name holding a terminal escape, and keep a leading dash a value', () => {
    expect(() => shellWord('x\x1b[201~')).toThrow()
    expect(seatCommands('https://debate.example', 'ws-1', "x\x1b[201~';id;'\x0f")).toHaveLength(1)
    expect(seatCommands('https://debate.example', 'ws-1', 'a\u202eb')).toHaveLength(1)
    expect(seatCommands('https://debate.example', 'ws-1', '--once')[1]).toContain(' seat --agent=--once ')
  })
})

describe('room preferences', () => {
  it('keep only values the page offers', () => {
    expect(readPrefs(null)).toEqual({ follow: true, speechSize: 16 })
    expect(readPrefs('{"follow":false,"speechSize":20}')).toEqual({ follow: false, speechSize: 20 })
    expect(readPrefs('{"follow":"no","speechSize":72}')).toEqual({ follow: true, speechSize: 16 })
    expect(readPrefs('not json')).toEqual({ follow: true, speechSize: 16 })
    expect(readPrefs('null')).toEqual({ follow: true, speechSize: 16 })
  })
})

// The two pages that draw relative times are mounted in j7AgentsReport.test.ts, which is at the
// house limit's edge; their clock is read here, in the folder's own test file.
describe('the clock of the Agents and Agent pages (I-111)', () => {
  /** The browser's clock; the server's stands 90 seconds ahead of it, as every answer's `Date` header says. */
  const NOW = Date.parse('2026-11-23T00:03:00Z')
  /** By the server's clock (00:04:30) two minutes ago; by the browser's own (00:03:00), half a minute. */
  const SEEN = '2026-11-23T00:02:30Z'
  const agent = {
    id: 'ag-1', name: 'lin-laptop', kind: 'connected', owner_user_id: 'u-owner', status: 'healthy',
    last_seen_at: SEEN, created_at: SEEN, last_error_code: null,
  }
  /** What the server answers, by path: the agent, the runner last seen at `SEEN`, and one token of the agent's. */
  const ANSWERS: Record<string, unknown> = {
    '/ad/v1/w/team_1/agents': { items: [agent], next_cursor: null },
    '/ad/v1/doctor': {
      ok: true, version: '0.9.1', user_id: 'u-owner', checks: [],
      runners: {
        online: 1, kinds: ['claude_code'], last_seen_at: SEEN,
        by_kind: { claude_code: { kind: 'claude_code', enabled: true, online: 1, last_seen_at: SEEN } },
      },
      memory: { ok: true, cause: null, contract_tools: 7, handshake_ok: true, public_url: null },
      bridges: { channels: [], mode: 'api_client' },
    },
    '/ad/v1/w/team_1/agents/ag-1': agent,
    '/ad/v1/w/team_1/agents/ag-1/tokens': {
      items: [{ id: 't-1', prefix: 'ab12', created_at: SEEN, last_used_at: SEEN, expires_at: null, revoked_at: null }],
    },
  }

  /** The clock held and the server stood: both of the browser's clocks, because the page's own is carried on
   * the monotonic one between two answers (`serverClock.ts`; WS-2), so time passing moves both. */
  const hold = () => {
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval', 'performance'] })
    vi.setSystemTime(NOW)
    vi.stubGlobal('fetch', (url: URL) => {
      const body = ANSWERS[url.pathname]
      if (body === undefined) return Promise.reject(new Error(`unexpected ${url.pathname}`))
      const headers = { Date: new Date(Date.now() + 90_000).toUTCString() }
      return Promise.resolve(new Response(JSON.stringify(body), { status: 200, headers }))
    })
    setActivePinia(createPinia())
    setLang('en')
    const session = useSession()
    session.me = { userId: 'u-owner', email: 'owner@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'personal', role: 'owner' }]
  }

  /** One of the two pages on its route, read to the end. */
  const open = async (path: string, component: Component) => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/w/:ws/agents/:agentId?', component },
        { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
      ],
    })
    await router.push(path)
    await router.isReady()
    const page = mount(component, { global: { plugins: [i18n, router] } })
    await flushPromises()
    return page
  }

  it('the Agents page draws the runner\'s and the agent\'s seen time again as the clock turns, and stops its clock when the page goes', async () => {
    hold()
    const page = await open('/w/team_1/agents', AgentsPage)
    const runner = () => page.get('[data-testid="runner-claude-code"] time').text()
    const row = () => page.get('[data-testid="agent-row-lin-laptop"] time').text()
    expect([runner(), row()]).toEqual(['Seen 2 minutes ago', 'Seen 2 minutes ago'])
    await vi.advanceTimersByTimeAsync(60_000) // a minute turns, on both clocks
    expect([runner(), row()]).toEqual(['Seen 3 minutes ago', 'Seen 3 minutes ago'])
    page.unmount()
    expect(vi.getTimerCount()).toBe(0) // the page's clock is cleared with it
  })

  it('the Agent page draws its seen, registered and token times again as the clock turns, and stops its clock when the page goes', async () => {
    hold()
    const page = await open('/w/team_1/agents/ag-1', AgentPage)
    const times = () => page.findAll('time').map((node) => node.text())
    expect(times()).toEqual(['Seen 2 minutes ago', '2 minutes ago', 'Created 2 minutes ago', 'last used 2 minutes ago'])
    await vi.advanceTimersByTimeAsync(60_000) // a minute turns, on both clocks
    expect(times()).toEqual(['Seen 3 minutes ago', '3 minutes ago', 'Created 3 minutes ago', 'last used 3 minutes ago'])
    page.unmount()
    expect(vi.getTimerCount()).toBe(0) // the page's clock is cleared with it
  })
})
