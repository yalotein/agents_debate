// A Codex seat in the web app (wave L review, WL-1; ruling F103). Since row L.5 the service takes
// a `codex` seat while a live runner offers the kind (its Codex read canary printed REFUSED;
// rulings F35, F98), and the Agents page says so from `system.doctor`, but the seat drawer listed
// "Codex CLI" disabled on every host and a follow-up turned a parent's Codex seat into a Claude
// Code seat. The roster now reads what the Agents page reads: the kind is offered while the doctor
// says a live runner offers it, and listed disabled with its line otherwise, a report the browser
// could not read included. Pages jsdom can drive, in both languages; the live Check of the roster
// on real services, where no Codex runner runs, is tests/web/test_debates_live.py (the option
// disabled).
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { i18n, setLang, type Lang } from './i18n'
import { useDraft } from './pages/setup/draft'
import { problems } from './pages/setup/plan'
import Setup from './pages/setup/Setup.vue'
import StepRoster from './pages/setup/StepRoster.vue'
import { useSession } from './stores/session'
import { doctorWire } from './testSupport/feishuKit'
import { failOnVueWarn } from './testSupport/vueWarn'

const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

const CONFIG = {
  rounds: 4, early_stop: true, web_search: true, interventions: 'all',
  limits: { max_duration_minutes: 120, max_pause_minutes: 1440 },
}

const DRAFT = {
  id: 'draft-1', workspace_id: 'team_01', title: '', topic: 'Adopt X?', brief: '', language: 'en',
  config: CONFIG, status: 'draft', status_reason: null, round: 0, rounds: 4, seats_by_kind: { claude_code: 2 },
  created_by: 'u-host', created_at: '2026-11-22T10:00:00Z', started_at: null, ended_at: null, last_seq: 0,
  imported: false,
  seats: [
    { id: 's1', position: 0, status: 'active', name: 'Ana', stance: 'support', kind: 'claude_code', role: '' },
    { id: 's2', position: 1, status: 'active', name: 'Bo', stance: 'oppose', kind: 'claude_code', role: '' },
  ],
}  // fmt: skip

/** The doctor's report as the Agents page reads it: `codex` is enabled while a live runner offers the kind. */
const doctor = (offered: boolean) =>
  ok({
    ...doctorWire(),
    runners: {
      online: offered ? 1 : 0,
      kinds: offered ? ['codex'] : [],
      last_seen_at: null,
      by_kind: { codex: { kind: 'codex', enabled: offered, online: offered ? 1 : 0, last_seen_at: null } },
    },
  })

/** A report the browser cannot read: the service's own error envelope. */
const refused = () =>
  ok({ error: { code: 'INTERNAL_ERROR', message: 'The store is away.', message_zh: '存储不可用。', request_id: 'req_1', details: {} } }, 500)

/** A signed-in host in one team. The server answers the doctor with `report` and records every
 * other ask (the roster's members and the draft, which takes its updates). */
function theServer(report: () => Promise<Response>) {
  const session = useSession()
  session.me = { userId: 'u-host', email: 'host@example.test', authMethod: 'session', keyKind: null }
  session.workspaces = [{ workspaceId: 'team_01', name: 'Lab', kind: 'team', role: 'owner' }]
  const asks: { path: string; body: unknown }[] = []
  vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
    const path = `${url.pathname}${url.search}`
    if (url.pathname === '/ad/v1/doctor') return report()
    asks.push({ path, body: init?.body ? JSON.parse(String(init.body)) : null })
    if (url.pathname.startsWith('/ad/v1/w/team_01/members'))
      return Promise.resolve(ok({ members: [], next_cursor: null }))
    if (url.pathname === '/ad/v1/w/team_01/debates/draft-1') return Promise.resolve(ok(DRAFT))
    return Promise.reject(new Error(`unexpected fetch ${path}`))
  })
  return asks
}

type Sent = { name: string; stance: string; kind: string; role: string; model: string | null }
const seatsOf = (ask: { body: unknown } | undefined) =>
  ((ask?.body as { seats: Sent[] } | undefined)?.seats ?? []).map((s) => [s.name, s.stance, s.kind, s.model])

const router = () =>
  createRouter({ history: createMemoryHistory(), routes: [{ path: '/:pathMatch(.*)*', component: { template: '<div />' } }] })

const bodyDialog = () => document.body.querySelector('[role="dialog"]') as HTMLElement

/** The roster of the draft, its first seat's drawer open. The drawer is drawn at the end of the
 * page's body (a portal), so its controls are driven there: the product select, then the model's. */
async function openFirstSeat() {
  const draft = useDraft()
  await draft.load('team_01', 'draft-1')
  await draft.readOffered()
  const roster = mount(StepRoster, { attachTo: document.body, global: { plugins: [i18n, router()] } })
  await flushPromises()
  await roster.get('li.row button').trigger('click')
  await flushPromises()
  const dialog = bodyDialog()
  const [product, model] = [...dialog.querySelectorAll('select')]
  return { roster, dialog, product: product!, model: model! }
}

const options = (select: HTMLSelectElement) =>
  [...select.querySelectorAll('option')].map((option) => [(option as HTMLOptionElement).disabled, option.textContent?.trim()])

beforeEach(() => {
  setActivePinia(createPinia())
  setLang('en')
})

afterEach(() => {
  document.body.innerHTML = ''
  vi.unstubAllGlobals()
  setLang('en')
})

describe("the seat drawer and the judge's list offer a Codex seat as the server does (WL-1)", () => {
  it.each([
    ['en', 'Codex CLI - Not enabled on this server', ['Default model', 'sonnet', 'opus', 'haiku']],
    ['zh', 'Codex CLI - 本服务器未启用', ['默认模型', 'sonnet', 'opus', 'haiku']],
  ])('list it disabled, with its line, while no live runner offers the kind (%s)', async (lang, line, claudeModels) => {
    const check = failOnVueWarn()
    setLang(lang as Lang)
    theServer(() => Promise.resolve(doctor(false)))
    const { roster, product, model } = await openFirstSeat()

    expect(options(product)).toEqual([[false, 'Claude Code CLI'], [true, line]])
    expect(product.value).toBe('claude_code') // a local seat is Claude Code's until the host picks
    expect(options(model)).toEqual(claudeModels.map((text) => [false, text])) // Claude Code's models
    expect(options(roster.get('select').element as HTMLSelectElement)).toEqual([
      [false, 'Claude Code CLI'], [true, line], [false, lang === 'en' ? 'No judge' : '不设裁判'],
    ]) // the judge's list says the same
    check()
    roster.unmount()
  })

  it.each([
    ['en', 'Default model'],
    ['zh', '默认模型'],
  ])('offer it while a live runner offers the kind, and send no Claude Code model with it (%s)', async (lang, defaultModel) => {
    const check = failOnVueWarn()
    setLang(lang as Lang)
    const asks = theServer(() => Promise.resolve(doctor(true)))
    const { roster, dialog, product, model } = await openFirstSeat()

    expect(options(product)).toEqual([[false, 'Claude Code CLI'], [false, 'Codex CLI']])
    const judge = roster.get('select')
    expect(options(judge.element as HTMLSelectElement)).toEqual([
      [false, 'Claude Code CLI'], [false, 'Codex CLI'], [false, lang === 'en' ? 'No judge' : '不设裁判'],
    ])

    // A Claude Code model chosen before the switch is not a Codex seat's: the model is the CLI's own.
    model.value = 'opus'
    model.dispatchEvent(new Event('change'))
    await flushPromises()
    product.value = 'codex'
    product.dispatchEvent(new Event('change'))
    await flushPromises()
    expect(options(model)).toEqual([[false, defaultModel]])

    dialog.querySelector('form')!.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }))
    await flushPromises()
    expect(seatsOf(asks.find((ask) => ask.path === '/ad/v1/w/team_01/debates/draft-1' && ask.body))).toEqual([
      ['Ana', 'support', 'codex', null], ['Bo', 'oppose', 'claude_code', null],
    ])
    expect(roster.get('li.row').text()).toContain('Codex CLI') // the seat line names the product

    // The judge on Codex, from the judge's list.
    await judge.setValue('codex')
    await flushPromises()
    expect(seatsOf(asks.filter((ask) => ask.body).at(-1))).toEqual([
      ['Ana', 'support', 'codex', null], ['Bo', 'oppose', 'claude_code', null],
      [i18n.global.t('setup.judge_name'), 'judge', 'codex', null], // named in the reader's language
    ])
    check()
    roster.unmount()
  })

  it.each([
    ['a refused report', () => Promise.resolve(refused())],
    ['no answer', () => Promise.reject(new Error('the network is down'))],
  ])('offers nothing when the doctor cannot be read (%s): the kind stays listed disabled', async (_said, report) => {
    const check = failOnVueWarn()
    theServer(report)
    const { roster, product, model } = await openFirstSeat()

    expect(options(product)).toEqual([[false, 'Claude Code CLI'], [true, 'Codex CLI - Not enabled on this server']])
    expect(useDraft().codexOffered).toBe(false)
    expect(options(model).length).toBe(4)
    check()
    roster.unmount()
  })
})

describe("a follow-up keeps a parent's Codex seat while the kind is offered (WL-1)", () => {
  const PARENT = 'parent-1'
  const parent = () => ({
    id: PARENT, workspace_id: 'team_01', title: 'Four-day week trial', topic: 'Should we run a four-day work week trial?',
    brief: 'Compare sick leave and output.', language: 'en', config: CONFIG,
    status: 'completed', status_reason: 'max_rounds', round: 4, rounds: 4, seats_by_kind: { claude_code: 1, codex: 1 },
    created_by: 'u-host', created_at: '2026-11-20T09:00:00Z', started_at: '2026-11-20T09:01:00Z', ended_at: '2026-11-20T09:40:00Z',
    last_seq: 2, imported: false, from_debate_id: null,
    // A Codex seat on a Codex model, made over the CLI or the API.
    seats: [
      { id: 's-a', position: 0, status: 'active', name: 'Lin', stance: 'support', kind: 'claude_code', role: '', model: null },
      { id: 's-c', position: 1, status: 'active', name: 'Ada', stance: 'oppose', kind: 'codex', role: '', model: 'gpt-5' },
    ],
  })  // fmt: skip

  /** The host signed in; the server answers the doctor as `offered` says, the parent, and the
   * follow-up's create, taking a Codex seat as the service does while the kind is offered. Returns what each create sent. */
  function theFollowUpServer(offered: boolean) {
    const created: Record<string, unknown>[] = []
    let child: Record<string, unknown> = {}
    const session = useSession()
    session.me = { userId: 'u-host', email: 'host@example.test', authMethod: 'session', keyKind: null }
    session.workspaces = [{ workspaceId: 'team_01', name: 'Lab', kind: 'team', role: 'owner' }]
    vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
      const path = `${url.pathname}${url.search}`
      if (url.pathname === '/ad/v1/doctor') return Promise.resolve(doctor(offered))
      if (url.pathname.startsWith('/ad/v1/w/team_01/members'))
        return Promise.resolve(ok({ members: [{ user_id: 'u-host', email: 'host@example.test', status: 'active', role: 'owner', added_at: '' }], next_cursor: null }))
      if (url.pathname === `/ad/v1/w/team_01/debates/${PARENT}`) return Promise.resolve(ok(parent()))
      if (url.pathname === '/ad/v1/w/team_01/debates/child-1') return Promise.resolve(ok(child))
      if (url.pathname === '/ad/v1/w/team_01/debates' && init?.method === 'POST') {
        const body = JSON.parse(String(init.body))
        created.push(body)
        child = {
          ...parent(), id: 'child-1', status: 'draft', from_debate_id: PARENT,
          seats: body.seats.map((s: Sent, position: number) => ({
            id: `c-${position}`, position, status: 'active', name: s.name, stance: s.stance, kind: s.kind,
            role: s.role, model: s.model,
          })),
        }
        return Promise.resolve(ok(child, 201))
      }
      return Promise.reject(new Error(`unexpected fetch ${path}`))
    })
    return created
  }

  async function startFollowUp() {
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
    return app
  }

  it('creates the seat as the parent had it, on its own model', async () => {
    const check = failOnVueWarn()
    const created = theFollowUpServer(true)
    const app = await startFollowUp()
    const draft = useDraft()

    expect(draft.seats.map((seat) => [seat.name, seat.kind, seat.model])).toEqual([
      ['Lin', 'claude_code', null], ['Ada', 'codex', 'gpt-5'],
    ])
    expect(problems(draft.seats, draft.topic, draft.codexOffered).errors).toEqual([])

    await app.get('button.btn-primary').trigger('click')
    await flushPromises()

    expect(seatsOf({ body: created[0] })).toEqual([
      ['Lin', 'support', 'claude_code', null], ['Ada', 'oppose', 'codex', 'gpt-5'],
    ])
    check()
    app.unmount()
  })

  it('makes it a Claude Code seat while no live runner offers the kind, as before', async () => {
    const check = failOnVueWarn()
    const created = theFollowUpServer(false)
    const app = await startFollowUp()
    const draft = useDraft()

    expect(draft.seats.map((seat) => [seat.name, seat.kind, seat.model])).toEqual([
      ['Lin', 'claude_code', null], ['Ada', 'claude_code', null],
    ])
    await app.get('button.btn-primary').trigger('click')
    await flushPromises()
    expect(seatsOf({ body: created[0] })).toEqual([
      ['Lin', 'support', 'claude_code', null], ['Ada', 'oppose', 'claude_code', null],
    ])
    check()
    app.unmount()
  })
})
