// Wave J review fixes on the report page: the pages of an earlier debate (J.1 FRONTEND-1), a debate
// that failed with no report (J.1 FRONTEND-3), the wait for result.ready (J.8 FRONTEND-8), the
// follow-up button for hosts only (J.1 TRUTH-5), stage words (J.1 FRONTEND-8a, RESULT-1), count
// wording (RESULT-5), the recall line (RESULT-3), images in the Markdown export (J.1 SECURITY-2,
// J.8 SECURITY-2) and a link that names a speech (J.8 FRONTEND-7).
import { flushPromises, mount } from '@vue/test-utils'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { i18n, setLang } from './i18n'
import Report from './pages/report/Report.vue'
import { noImages, resultMarkdown, toMarkdown, transcript } from './pages/report/record'
import { BACKOFF } from './pages/room/reconnect'
import { FakeSource, NOW, ok, resetRoom, speech, storedEvent } from './testSupport/roomKit'
import { useSession } from './stores/session'

type Row = Record<string, unknown>
const okRow = (body: Row, status = 200) => ok(body, status)
const notReady = () => okRow({ error: { code: 'RESULT_NOT_READY', message: 'Not ready' } }, 404)

const debate = (id: string, over: Row = {}): Row => ({
  id,
  workspace_id: 'team_1',
  title: 'A debate',
  topic: 'Should we pause rollout?',
  brief: '',
  language: 'en',
  config: { rounds: 4 },
  status: 'completed',
  status_reason: 'max_rounds',
  round: 4,
  rounds: 4,
  seats_by_kind: { claude_code: 2 },
  created_by: 'u-host',
  created_at: '2026-11-23T00:00:00Z',
  started_at: '2026-11-23T00:01:00Z',
  ended_at: '2026-11-23T00:02:00Z',
  last_seq: 3,
  imported: false,
  seats: [
    { id: 's1', position: 0, status: 'active', name: 'Ana', stance: 'support', kind: 'claude_code', role: '' },
    { id: 's2', position: 1, status: 'active', name: 'Ben', stance: 'oppose', kind: 'claude_code', role: '' },
  ],
  ...over,
})

const result = (over: Row = {}): Row => ({
  schema: 'debate-result/1',
  debate_id: 'd1',
  topic: 'Should we pause rollout?',
  language: 'en',
  status: 'completed',
  status_reason: 'max_rounds',
  started_at: '2026-11-23T00:01:00Z',
  ended_at: '2026-11-23T00:02:00Z',
  rounds: 4,
  seats: [{ seat_id: 's1', letter: 'A', name: 'Ana', stance: 'support', kind: 'claude_code', model: null, external: false, speeches: 1, failures: 0 }],
  synthesis: { method: 'none', text: null, recommendation: null, confidence: null, decisive_claims: [], decided: false, reason: 'X' },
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
  markdown: '# A debate\n',
  created_at: '2026-11-23T00:02:05Z',
  ...over,
})

const speechOf = (id: string, seq: number, text: string) => ({
  ...speech(seq, 1, 's1', 'Ana', text, '2026-11-23T00:01:10Z'),
  debate_id: id,
})

/** What the server answers for one report; a test's own answers come first. */
async function openReport(path: string, own: (url: URL) => Response | null | undefined, role: 'owner' | 'member' = 'owner') {
  const session = useSession()
  session.me = { userId: 'u-host', email: 'host@example.test', authMethod: 'session', keyKind: null }
  session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role }]
  vi.stubGlobal('fetch', (url: URL) => {
    const mine = own(url)
    if (mine) return Promise.resolve(mine)
    const path = `${url.pathname}${url.search}`
    if (path.endsWith('/result')) return Promise.resolve(okRow(result()))
    if (path.includes('/events')) return Promise.resolve(okRow({ items: [], last_seq: 3 }))
    if (path.includes('/debates/')) return Promise.resolve(okRow(debate('d1')))
    if (path === '/ad/v1/meta') return Promise.resolve(okRow({ service: 'agents-debate', version: '1.0', min_cli: '1.0', memory_public_url: null }))
    return Promise.reject(new Error(`unexpected ${path}`))
  })
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/w/:ws/debates/:id/:tab(report|claims|evidence|transcript|memory)?', component: Report },
      { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
    ],
  })
  await router.push(path)
  await router.isReady()
  const page = mount(Report, { global: { plugins: [i18n, router] } })
  await flushPromises()
  await flushPromises()
  return { page, router }
}

const flush = async () => {
  await flushPromises()
  await flushPromises()
}

beforeEach(() => {
  setActivePinia(createPinia())
  FakeSource.instances = []
  FakeSource.latest = null
  vi.stubGlobal('EventSource', FakeSource)
})

afterEach(resetRoom)


describe('the report of one debate', () => {
  it('keeps the event pages of an earlier debate out of the report opened meanwhile', async () => {
    let release: (response: Response) => void = () => undefined
    const { page, router } = await openReport('/w/team_1/debates/old-1/report', (url) => {
      if (url.pathname.includes('/debates/old-1/events')) {
        return new Promise<Response>((done) => {
          release = done
        }) as unknown as Response
      }
      if (url.pathname.includes('/debates/new-2/events')) return okRow({ items: [speechOf('new-2', 1, 'New debate speech.')], last_seq: 1 })
      if (url.pathname.includes('/debates/')) return okRow(debate(url.pathname.includes('old-1') ? 'old-1' : 'new-2'))
      return null
    })
    await router.push('/w/team_1/debates/new-2/transcript')
    await flush()
    expect(page.text()).toContain('New debate speech.')

    release(okRow({ items: [speechOf('old-1', 1, 'Old debate speech.')], last_seq: 1 })) // the earlier debate's page lands late
    await flush()
    expect(page.text()).not.toContain('Old debate speech.')
    expect(page.text()).toContain('New debate speech.')
    page.unmount()
  })

  it('says that no report was written for a debate that failed, and opens no stream', async () => {
    const { page } = await openReport('/w/team_1/debates/d1/report', (url) => {
      if (url.pathname.includes('/debates/d1')) return okRow(debate('d1', { status: 'failed', status_reason: 'reclaim_limit' }))
      if (url.pathname.endsWith('/result')) return notReady()
      return null
    })
    expect(page.get('[data-testid="no-synthesis-notice"]').text()).toContain('No report was written for this debate.')
    expect(page.get('[data-testid="no-synthesis-notice"]').text()).not.toContain('being written')
    expect(FakeSource.instances).toHaveLength(0)
    page.unmount()
  })

  it('waits for result.ready again on the back-off after a stream that failed for good, and a 401 reaches the error block', async () => {
    let expired = false
    const { page } = await openReport('/w/team_1/debates/d1/report', (url) => {
      if (url.pathname.endsWith('/result')) {
        return expired ? okRow({ error: { code: 'UNAUTHORIZED', message: 'Session ended' } }, 401) : notReady()
      }
      return null
    })
    expect(page.get('[data-testid="no-synthesis-notice"]').text()).toContain('The report is being written.')
    expect(FakeSource.instances).toHaveLength(1)

    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    vi.setSystemTime(NOW)
    FakeSource.instances[0].drop(true) // the server restarted behind a proxy
    await flush()
    expect(FakeSource.instances).toHaveLength(1) // not at once
    vi.advanceTimersByTime(BACKOFF[0] * 1.5 * 1000)
    await flush()
    expect(FakeSource.instances).toHaveLength(2) // listening again, from what is stored
    expect(page.get('[data-testid="no-synthesis-notice"]').text()).toContain('The report is being written.')

    expired = true
    FakeSource.instances[1].drop(true)
    vi.advanceTimersByTime(BACKOFF.at(-1)! * 2000)
    await flush()
    expect(page.get('[role="alert"]').text()).toContain('Session ended')
    expect(FakeSource.instances).toHaveLength(2) // the wait is over: sign in again
    page.unmount()
  })

  it('closes a stream that dropped but would connect again before the retry opens another (ADWEB-32)', async () => {
    const { page } = await openReport('/w/team_1/debates/d1/report', (url) =>
      url.pathname.endsWith('/result') ? notReady() : null,
    )
    expect(FakeSource.instances.map((source) => source.closed)).toEqual([false])
    const first = FakeSource.instances[0]

    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    vi.setSystemTime(NOW)
    first.drop(false) // the connection dropped; the browser would connect it again by itself
    await flush()
    expect(first.closed).toBe(true) // over for this wait: never a second stream beside it
    expect(FakeSource.instances).toHaveLength(1) // not at once
    vi.advanceTimersByTime(BACKOFF[0] * 1.5 * 1000)
    await flush()
    expect(FakeSource.instances.map((source) => source.closed)).toEqual([true, false]) // one, new
    expect(page.get('[data-testid="no-synthesis-notice"]').text()).toContain('The report is being written.')
    page.unmount()
  })

  it('lets a stream a newer wait replaced drop without letting go of the newer one (ADWEB-32)', async () => {
    const { page, router } = await openReport('/w/team_1/debates/d1/report', (url) =>
      url.pathname.endsWith('/result') ? notReady() : null,
    )
    await router.push('/w/team_1/debates/d2/report') // another report on the same page: a new wait
    await flush()
    expect(FakeSource.instances.map((source) => source.closed)).toEqual([true, false])

    FakeSource.instances[0].onerror?.() // the replaced stream's drop arrives late
    await flush()
    expect(FakeSource.instances).toHaveLength(2) // no retry for a wait that is over
    page.unmount()
    expect(FakeSource.instances[1].closed).toBe(true) // the newer stream was still the one held
  })

  it('offers the follow-up to the host only', async () => {
    const host = await openReport('/w/team_1/debates/d1/report', () => null)
    expect(host.page.find('[data-testid="start-followup-btn"]').exists()).toBe(true)
    host.page.unmount()
    const member = await openReport('/w/team_1/debates/d1/report', (url) =>
      url.pathname.includes('/debates/d1') ? okRow(debate('d1', { created_by: 'u-other' })) : null, 'member',
    )
    expect(member.page.find('[data-testid="start-followup-btn"]').exists()).toBe(false)
    member.page.unmount()
  })

  it('names the stages and the counts in words that fit one and many', async () => {
    const { page } = await openReport('/w/team_1/debates/d1/report', (url) =>
      url.pathname.includes('/events')
        ? okRow({ items: [speechOf('d1', 1, 'Opening claim.')], last_seq: 1 })
        : url.pathname.endsWith('/result')
        ? okRow(
            result({
              synthesis: { method: 'none', text: 'Ship it.', recommendation: 'Ship', confidence: 'medium', decisive_claims: ['A1'], decided: true, reason: null },
              method: {
                speech_contract: 'speech/2',
                stages: ['opening', 'cross_exam', 'rebuttal', 'closing', 'judge'],
                early_stop: false,
                web_search: true,
                judge: { stance: 'judge' },
                footers: { ok: 1 },
                misses: {},
              },
            }),
          )
        : null,
    )
    expect(page.get('[data-testid="method-stages"]').text()).toBe('Opening, Cross-examination, Rebuttal, Closing, Judge')
    expect(page.text()).toContain('Limited byopen claims: 1') // the label, then its list
    expect(page.text()).toContain('speeches: 1, messages: 0, failed turns: 0')
    expect(page.text()).not.toMatch(/\b1 (open claims|speeches|sources)\b/)
    setLang('zh')
    await flush()
    expect(page.get('[data-testid="method-stages"]').text()).toBe('开篇，质询，反驳，总结，裁判')
    page.unmount()
  })

  it('says what memory did: gave findings, matched nothing, or was unreachable', async () => {
    const recalled = (seq: number, payload: Row) => ({ ...storedEvent(seq, 'memory.recalled', payload), debate_id: 'd1' })
    const { page, router } = await openReport('/w/team_1/debates/d1/report', (url) =>
      url.pathname.includes('/events')
        ? okRow({
            items: [
              recalled(1, { status: 'ok', method: 'title', lines: ['a', 'b'] }),
              recalled(2, { status: 'none', method: 'title' }),
              recalled(3, { status: 'failed', reason: 'down' }),
            ],
            last_seq: 3,
          })
        : null,
    )
    await router.push('/w/team_1/debates/d1/transcript')
    await flush()
    const text = page.text()
    expect(text).toContain('Earlier findings given to the debaters (2)')
    expect(text).toContain('Memory recall ran; nothing matched')
    expect(text).toContain('Memory was unreachable; nothing was recalled')
    expect(text).not.toContain('Recalled earlier findings from memory')
    page.unmount()
  })

  it('opens a link that names a speech on the transcript, and keeps the link', async () => {
    const { router } = await openReport('/w/team_1/debates/d1?speech=3', () => null)
    await flush()
    expect(router.currentRoute.value.path).toBe('/w/team_1/debates/d1/transcript')
    expect(router.currentRoute.value.query).toEqual({ speech: '3' })
  })
})

describe('the Markdown export', () => {
  const hostile = 'We agree. ![x](https://example.invalid/p.png) and <img src=https://example.invalid/q.png> <image src=https://example.invalid/r.png>'
  const label = (key: string) => key
  /** An image Markdown would load: an `![` behind an even number of backslashes. */
  const loadable = /(^|[^\\])(?:\\\\)*!\[/

  it('leaves an image the server already wrote as text as it is: a second backslash would make it live', () => {
    expect(noImages('a \\![x](u) b')).toBe('a \\![x](u) b')
    expect(noImages('a \\\\![x](u) b')).toBe('a \\\\\\![x](u) b') // an escaped backslash in front of a live image
    const fromServer = resultMarkdown(
      debate('d1') as never,
      result({ markdown: `# Verdict\n\n${hostile} \\![y](https://example.invalid/q.png)\n` }) as never,
      null,
      [],
      label,
    )
    expect(fromServer).toContain('\\![y](https://example.invalid/q.png)')
    expect(fromServer).not.toMatch(loadable)
  })

  it('keeps a source title inside its own link: it cannot close the link and open one with another address (ADSEC-2)', () => {
    const closing = 'Read the report](javascript:alert(document.domain))'
    const speech: Row = speechOf('d1', 1, 'A speech.')
    const event = { ...speech, payload: { ...(speech.payload as Row), evidence: [{ url: 'https://example.org/pilot', title: closing }] } }
    const text = toMarkdown(debate('d1') as never, null, transcript(debate('d1') as never, [event] as never), label)
    const line = text.split('\n').find((part) => part.includes('https://example.org/pilot')) ?? ''
    // One link, as a viewer reads it: to the source's own address, with the whole title as its text.
    const links = [...line.matchAll(/(?<!\\)\[((?:\\.|[^\]\\])*)\]\(([^)\s]*)\)/g)].map((m) => [m[1], m[2]])
    expect(links).toEqual([['Read the report\\](javascript:alert(document.domain))', 'https://example.org/pilot']])
  })

  it('keeps a source address inside its own link: it cannot end the link and open one with another address (ADFIX-1)', () => {
    const closing = 'https://example.org/a)[Read](javascript:alert(1)'
    const speech: Row = speechOf('d1', 1, 'A speech.')
    const event = { ...speech, payload: { ...(speech.payload as Row), evidence: [{ url: closing, title: 'Report' }] } }
    const text = toMarkdown(debate('d1') as never, null, transcript(debate('d1') as never, [event] as never), label)
    const line = text.split('\n').find((part) => part.includes('https://example.org/a')) ?? ''
    // One link, to the address itself, with what could have ended it or started another encoded.
    const links = [...line.matchAll(/(?<!\\)\[((?:\\.|[^\]\\])*)\]\(([^)\s]*)\)/g)].map((m) => [m[1], m[2]])
    expect(links).toEqual([['Report', 'https://example.org/a%29%5BRead%5D%28javascript:alert%281%29']])
    expect(line).toBe('- [Report](https://example.org/a%29%5BRead%5D%28javascript:alert%281%29)')
  })

  it('writes an evidence address, and a title that holds a link of its own, as text (ADFIX-1)', () => {
    const url = 'https://example.org/a)[Read](javascript:alert(1)'
    const doc = result({
      markdown: null,
      evidence: [
        { id: 'S1', url, title: '[Read](javascript:alert(1))', cited_by: [], supports: [], against: [], reachable: null, grounded: null, contradicted: false },
      ],
    })
    const text = resultMarkdown(debate('d1') as never, doc as never, null, [], label)
    const links = [...text.matchAll(/(?<!\\)\[((?:\\.|[^\]\\])*)\]\(([^)\s]*)\)/g)].map((m) => [m[1], m[2]])
    expect(links).toEqual([]) // the evidence line opens no link
    expect(text).toContain('- S1: \\[Read\\](javascript:alert(1)) (https://example.org/a%29%5BRead%5D%28javascript:alert%281%29)')
  })

  it('writes an image in speech and message text as text, never as a loadable image', () => {
    const events = [
      speechOf('d1', 1, hostile),
      { ...storedEvent(2, 'intervention.posted', { intervention_id: 'i1', sender: 'host', kind: 'comment', text: hostile, target_seat_id: null }), debate_id: 'd1' },
    ]
    const text = toMarkdown(debate('d1') as never, null, transcript(debate('d1') as never, events as never), label)
    expect(text).toContain('We agree.')
    expect(text).not.toMatch(loadable)
    expect(text).not.toContain('<img')
    expect(text).not.toContain('<image')
    expect(text).toContain('\\![')
    expect(text).toContain('&lt;img')
    expect(text).toContain('&lt;image')
    expect(noImages('plain ![a](u) <IMG src=x> [link](https://e.org/![)')).toBe('plain \\![a](u) &lt;IMG src=x> [link](https://e.org/\\![)') // a tag as typed, its `<` as text
    // An HTML reader takes `<image>` for `<img>` (the HTML standard turns the one tag into the other),
    // and it is no prefix of `<image>`: the server's own `no_images` writes both names out.
    expect(noImages('<image src=x>')).toBe('&lt;image src=x>')
    const fromServer = resultMarkdown(
      debate('d1') as never,
      result({ markdown: '# Verdict\n\n' + hostile }) as never,
      null,
      [],
      label,
    )
    expect(fromServer).not.toMatch(loadable)
    expect(fromServer).toContain('&lt;img')
    expect(fromServer).toContain('&lt;image')
  })

  /** Elements a Markdown viewer that draws inline HTML would fetch from an agent's address (I-054). */
  const fetching = [
    '<video poster="https://example.invalid/a.png">',
    '<video src="https://example.invalid/v.mp4">',
    '<svg><use href="https://example.invalid/s.svg#x" /></svg>',
    '<input type="image" src="https://example.invalid/i.png">',
    '<iframe src="https://example.invalid/f.html"></iframe>',
    '<object data="https://example.invalid/o.swf">',
    '<link href="https://example.invalid/l.css">',
    '<meta http-equiv="refresh" content="0;url=https://example.invalid/">',
    '<div style="background: url(https://example.invalid/u.png)">',
  ]
  /** Markup that fetches nothing: written as text the same way, so it shows as typed in the file. */
  const harmless = ['<br>', '<b>bold</b>', '<em>italic</em>', '<!-- a note -->', '<!DOCTYPE html>']
  /** A tag's start as an HTML reader sees one: never left live in an export. */
  const tagShaped = /<[a-z/!]/i

  it('writes every tag-shaped `<` as text, fetching or not: there is no list of image tags (I-054)', () => {
    for (const tag of [...fetching, ...harmless, '<script>alert(1)</script>']) {
      const written = noImages(`a ${tag} b`)
      expect(written, tag).toBe(`a ${tag.replace(/</g, '&lt;')} b`) // as typed, each `<` as text
      expect(written, tag).not.toMatch(tagShaped)
      expect(noImages(written), tag).toBe(written) // written once
    }
    expect(noImages('</b> </DIV> </script>')).toBe('&lt;/b> &lt;/DIV> &lt;/script>')
    const plain = 'a < b, x <- y, 3<4, < 5, <?pi ?>'
    expect(noImages(plain)).toBe(plain) // not tag-shaped
    const events = [
      speechOf('d1', 1, `We agree. ${fetching[1]} and <b>fast</b>`),
      { ...storedEvent(2, 'intervention.posted', { intervention_id: 'i1', sender: 'host', kind: 'comment', text: hostile, target_seat_id: null }), debate_id: 'd1' },
    ]
    const text = toMarkdown(debate('d1') as never, null, transcript(debate('d1') as never, events as never), label)
    expect(text).toContain('&lt;video src="https://example.invalid/v.mp4">')
    expect(text).toContain(' &lt;b>fast&lt;/b>')
    expect(text).not.toMatch(tagShaped)
  })
})

it('keeps a dialog inside the viewport minus 64, with only its body scrolling (design 34 section 2)', () => {
  const css = readFileSync(join(__dirname, 'styles/base.css'), 'utf8')
  const rule = css.slice(css.indexOf('.dialog {'), css.indexOf('.btn-small {'))
  expect(rule).toMatch(/max-height: calc\(100vh - 64px\)/)
  expect(rule).toMatch(/flex-direction: column/)
  expect(rule).toMatch(/overflow: hidden/)
  expect(rule).toMatch(/\.dialog-body \{ min-height: 0; overflow: auto/)
  const modal = readFileSync(join(__dirname, 'components/Modal.vue'), 'utf8')
  expect(modal).toMatch(/<div class="dialog-body"><slot \/><\/div>/)
  expect(modal).toMatch(/<div v-if="\$slots\.footer" class="dialog-foot"><slot name="footer" \/><\/div>/)
})
