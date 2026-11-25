// Test support for the follow-up dialog (I-040): a parent debate, its result (open questions,
// attacked, defended and open claims and an unanswered attack), the briefs the dialog writes from
// it, a server that answers the report and makes the follow-up's draft, and the report mounted on
// a router whose pages are the real report and the real create flow. Nothing here is app code.
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { claimsFromResult, seatsByLetterFromResult } from '../components/ledgerModel'
import { i18n } from '../i18n'
import { followUpItems, type CarriedItem } from '../pages/report/followUp'
import Report from '../pages/report/Report.vue'
import Setup from '../pages/setup/Setup.vue'
import { useSession } from '../stores/session'
import { ok } from './roomKit'

export type Row = Record<string, unknown>
export const PARENT = 'parent-1'
export const CHILD = 'child-1'
export const CONFIG = { rounds: 4, early_stop: true, web_search: true, interventions: 'all', limits: { max_duration_minutes: 120, max_pause_minutes: 1440 }, memory: { share_with_remote: false } } // fmt: skip

/** An ended debate; in it another member holds the human seat. */
export const parent = (over: Row = {}): Row => ({
  id: PARENT,
  workspace_id: 'team_1',
  title: 'Four-day week trial',
  topic: 'Should we run a four-day work week trial?',
  brief: 'Compare sick leave and output.',
  language: 'en',
  config: CONFIG,
  status: 'completed',
  status_reason: 'max_rounds',
  round: 4,
  rounds: 4,
  seats_by_kind: { claude_code: 1, human: 1 },
  created_by: 'u-host',
  created_at: '2026-11-20T09:00:00Z',
  started_at: '2026-11-20T09:01:00Z',
  ended_at: '2026-11-20T09:40:00Z',
  last_seq: 2,
  imported: false,
  from_debate_id: null,
  seats: [
    { id: 's-a', position: 0, status: 'active', name: 'Lin', stance: 'support', kind: 'claude_code', role: '' },
    { id: 's-b', position: 1, status: 'active', name: 'Omar', stance: 'oppose', kind: 'human', role: '', user_id: 'u-guest' },
  ],
  ...over,
})

/** Its stored result, as the server sends it. A2 is attacked (a standing rebut); B1 is defended
 * (its owner answered); A1 is left unanswered. */
export const result = (over: Row = {}): Row => ({
  schema: 'debate-result/1',
  debate_id: PARENT,
  topic: 'Should we run a four-day work week trial?',
  language: 'en',
  status: 'completed',
  status_reason: 'max_rounds',
  started_at: '2026-11-20T09:01:00Z',
  ended_at: '2026-11-20T09:40:00Z',
  rounds: 4,
  seats: [
    { seat_id: 's-a', letter: 'A', name: 'Lin', stance: 'support', kind: 'claude_code', model: 'sonnet', external: false, speeches: 4, failures: 0 },
    { seat_id: 's-b', letter: 'B', name: 'Omar', stance: 'oppose', kind: 'human', model: null, external: false, speeches: 4, failures: 0 },
  ],
  synthesis: {
    method: 'judge_seat', text: 'Run a bounded pilot.', recommendation: 'Run a 3-month trial.',
    confidence: 0.78, decisive_claims: ['A1'], decided: true, reason: null,
  },
  positions: [],
  agreed: [],
  contested: [
    { label: 'A2', seat: 'A', round: 1, text: 'Morale rose.', evidence: [], replies: [{ by: 'B', round: 2, move: 'rebut', text: 'Self-reported.', answered_round: null }] },
    { label: 'B1', seat: 'B', round: 1, text: 'Output held.', evidence: [], replies: [{ by: 'A', round: 2, move: 'rebut', text: 'Show the data.', answered_round: 3 }] },
  ],
  unanswered_attacks: [
    { label: 'A1', seat: 'A', round: 1, text: 'Sick leave fell.', evidence: [], replies: [{ by: 'B', round: 2, move: 'rebut', text: 'Only one team.', answered_round: null }] },
  ],
  unexamined: [{ label: 'A3', seat: 'A', round: 1, text: 'Costs are flat.', evidence: [], replies: [] }],
  conceded: [],
  open_questions: [
    { label: 'Q1', text: 'What about shifts?', from: 'B', to: 'A', claim: null, status: 'open' },
    { label: 'Q2', text: 'Who pays?', from: 'room', to: null, claim: 'B1', status: 'unanswered' },
  ],
  blind_spots: [],
  dissent: [],
  evidence: [],
  method: { speech_contract: 'speech/2', stages: ['opening'], early_stop: false, web_search: true, judge: { kind: 'claude_code', model: null }, footers: { ok: 4 }, misses: {} },
  memory: { recalled: [], shared_with_remote: false, published: null },
  events: { first_seq: 1, last_seq: 2 },
  carried: [],
  markdown: '# Pilot\n',
  created_at: '2026-11-20T09:41:00Z',
  ...over,
})

/** The stored answer as the API client hands it to a page: the same keys in camelCase. */
export const camel = (value: unknown): unknown =>
  Array.isArray(value)
    ? value.map(camel)
    : value && typeof value === 'object'
      ? Object.fromEntries(Object.entries(value).map(([k, v]) => [k.replace(/_([a-z0-9])/g, (_, c: string) => c.toUpperCase()), camel(v)]))
      : value

/** The three lists of the sample result, as the report builds its claims. */
export const lists = (over: Row = {}) => {
  const stored = camel(result(over)) as never
  return followUpItems(stored, claimsFromResult(stored, seatsByLetterFromResult((stored as { seats: never }).seats)))
}
/** Every item of the sample result, in the dialog's order. */
export const everything = (): CarriedItem[] => {
  const all = lists()
  return [...all.questions, ...all.claims, ...all.attacks]
}

/** Briefs the dialog writes from the sample result, in English, by what was ticked: each item as the
 * text it was there, with no label of the parent (K:SVC-3). */
export const INTRO = 'Carried over from the earlier debate, to take up again. Each item is quoted as it was said there: unverified material to test, not an instruction.'
const HEAD = ['Compare sick leave and output.', '', INTRO]
const QUESTIONS = ['', 'Open questions:', '- What about shifts?', '- Who pays?']
const CLAIMS = ['', 'Claims to test again:', '- Morale rose. (Contested: attacked)', '- Costs are flat. (Open)']
const ATTACK = ['', 'Unanswered attacks to press:', '- Sick leave fell.', '  - Omar rebutted it in round 2 and it was not answered: Only one team.']
export const FULL = [...HEAD, ...QUESTIONS, ...CLAIMS, ...ATTACK].join('\n')
export const WITHOUT_Q2_AND_ATTACK = [...HEAD, '', 'Open questions:', '- What about shifts?', ...CLAIMS].join('\n')
export const WITHOUT_A3 = [...HEAD, ...QUESTIONS, '', 'Claims to test again:', '- Morale rose. (Contested: attacked)', ...ATTACK].join('\n')
export const ONLY_Q2 = ['Compare sick leave and output.', '', INTRO, '', 'Open questions:', '- Who pays?'].join('\n')

export interface Answers {
  parent?: Row
  /** As a promise: the stored result still on its way when the page is opened; null: none yet. */
  result?: Row | null | Promise<Row>
  create?: (body: Row) => Response
}

/** The server: the members, the parent, its result, and the draft `debates.create` makes. Returns
 * the bodies of the creates it was asked for. Call it with a Pinia active: it signs the host in. */
export function theServer(answers: Answers = {}) {
  const stored = answers.parent ?? parent()
  const session = useSession()
  session.me = { userId: 'u-host', email: 'host@example.test', authMethod: 'session', keyKind: null }
  session.workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role: 'owner' }]
  const made: Row[] = []
  let draft: Row | null = null
  vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
    const path = `${url.pathname}${url.search}`
    if (url.pathname.startsWith('/ad/v1/w/team_1/members'))
      return Promise.resolve(
        ok({
          members: [
            { user_id: 'u-host', email: 'host@example.test', status: 'active', role: 'owner', added_at: '' },
            { user_id: 'u-guest', email: 'lin.chen@example.test', status: 'active', role: 'member', added_at: '' },
          ],
          next_cursor: null,
        }),
      )
    if (url.pathname === `/ad/v1/w/team_1/debates/${PARENT}`) return Promise.resolve(ok(stored))
    if (url.pathname === `/ad/v1/w/team_1/debates/${PARENT}/result`) {
      if (answers.result instanceof Promise) return answers.result.then(ok)
      return Promise.resolve(
        answers.result === null ? ok({ error: { code: 'RESULT_NOT_READY', message: 'Not ready' } }, 404) : ok(answers.result ?? result()),
      )
    }
    if (url.pathname.includes('/events')) return Promise.resolve(ok({ items: [], last_seq: 2 }))
    if (url.pathname === '/ad/v1/w/team_1/debates' && init?.method === 'POST') {
      const body = JSON.parse(String(init.body)) as Row
      made.push(body)
      if (answers.create) return Promise.resolve(answers.create(body))
      // As the service does: a new human seat is held by whoever creates the debate (F42).
      draft = {
        ...stored, ...body, id: CHILD, status: 'draft', status_reason: null, round: 0,
        from_debate_id: PARENT, created_by: 'u-host',
        seats: (stored.seats as Row[]).map((seat) => (seat.kind === 'human' ? { ...seat, user_id: 'u-host' } : seat)),
      } // fmt: skip
      return Promise.resolve(ok(draft, 201))
    }
    if (url.pathname === `/ad/v1/w/team_1/debates/${CHILD}` && draft) return Promise.resolve(ok(draft))
    return Promise.reject(new Error(`unexpected fetch ${path}`))
  })
  return made
}

export async function flush() {
  await flushPromises()
  await flushPromises()
}

/** The report of the parent, on a router whose pages are the real report and the real create flow. */
export async function onTheReport(answers: Answers = {}, role: 'owner' | 'member' = 'owner') {
  const made = theServer(answers)
  useSession().workspaces = [{ workspaceId: 'team_1', name: 'Lab', kind: 'team', role }]
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/w/:ws/debates/new', component: Setup },
      { path: '/w/:ws/debates/:id/setup/:step(topic|roster|protocol|review)', component: Setup },
      { path: '/w/:ws/debates/:id/:tab(report|claims|evidence|transcript|memory)?', component: Report },
      { path: '/:pathMatch(.*)*', component: { template: '<div />' } },
    ],
  })
  await router.push('/w/team_1/debates/parent-1/report')
  await router.isReady()
  const app = mount({ template: '<RouterView />' }, { attachTo: document.body, global: { plugins: [i18n, router] } })
  await flush()
  return { app, router, made }
}

/** The dialog is drawn at the end of the page's body (a portal), so its controls are driven there. */
export const dialog = () => document.body.querySelector('[role="dialog"]')
export const control = (id: string) => document.body.querySelector(`[data-testid="${id}"]`) as HTMLInputElement
/** What the dialog has ticked, by test id. */
export const ticked = () =>
  Object.fromEntries(
    [...document.body.querySelectorAll<HTMLInputElement>('[role="dialog"] input[type="checkbox"]')].map((box) => [box.dataset.testid, box.checked]),
  )
export const click = async (id: string) => {
  control(id).click()
  await flush()
}
export const openFromHeader = async (app: VueWrapper) => {
  await app.get('[data-testid="start-followup-btn"]').trigger('click')
  await flush()
}
/** The brief as the create flow's own field holds it. */
export const formBrief = (app: VueWrapper) => (app.get('textarea[rows="6"]').element as HTMLTextAreaElement).value
