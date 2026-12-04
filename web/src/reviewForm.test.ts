// Wave J review fixes in the human turn form (J.1 FRONTEND-2, FRONTEND-5, FRONTEND-6, FRONTEND-12d,
// ROOM-2), the claim list's accessible names (J.1 FRONTEND-13) and the Workbench link (J.1
// SECURITY-1, ROOM-5).
import { flushPromises, mount } from '@vue/test-utils'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Debate, Ledger } from './api/debates'
import ClaimList from './components/ClaimList.vue'
import type { ViewClaim } from './components/ledgerModel'
import WorkbenchLink from './components/WorkbenchLink.vue'
import { i18n, setLang } from './i18n'
import HumanTurnForm from './pages/room/HumanTurnForm.vue'
import { derivePosition, replyMovesFor } from './pages/room/buildHumanFooter'
import type { Turn } from './pages/room/live'
import { useRoom } from './stores/room'

const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })
const claim = (label: string, seatId: string, status: string, replies: unknown[] = []) =>
  ({ label, seatId, round: 1, text: `${label} text.`, evidence: [], status, replies }) as object

/** A human seat (Lin, `s-b`) in a running debate, with the given claims and questions in the ledger. */
function seedRoom(claims: object[], questions: object[] = [], obligations: { label: string; by: string }[] = []) {
  const room = useRoom()
  room.ws = 'team_1'
  room.id = 'deb-1'
  room.debate = {
    id: 'deb-1',
    workspaceId: 'team_1',
    title: 'T',
    topic: 'Should we ship?',
    brief: '',
    language: 'en',
    config: { rounds: 4, interventions: 'all' },
    status: 'running',
    statusReason: null,
    round: 2,
    rounds: 4,
    seatsByKind: { claude_code: 1, human: 1 },
    createdBy: 'usr_a',
    createdAt: '2026-11-22T10:00:00Z',
    startedAt: '2026-11-22T10:00:00Z',
    endedAt: null,
    lastSeq: 4,
    imported: false,
    seats: [
      { id: 's-a', position: 0, status: 'active', name: 'Ada', stance: 'support', kind: 'claude_code', role: '' },
      { id: 's-b', position: 1, status: 'active', name: 'Lin', stance: 'oppose', kind: 'human', role: '', userId: 'usr_b' },
    ],
  } as Debate
  room.ledger = { debateId: 'deb-1', claims, questions, blindSpots: [] } as Ledger
  const turn: Turn = {
    turnId: 't-2',
    seat: room.debate.seats[1],
    round: 2,
    stage: 'rebuttal',
    offered: true,
    at: '2026-11-22T10:05:00Z',
    deadlineAt: '2026-11-22T10:20:00Z',
    obligations,
  }
  return { turn, letters: new Map([['s-a', 'A'], ['s-b', 'B']]) }
}

/** The form, with `turns.next` and the speech post answered; what was posted comes back. */
async function mountForm(claims: object[], questions: object[] = [], obligations: { label: string; by: string }[] = []) {
  const { turn, letters } = seedRoom(claims, questions, obligations)
  const posted: Record<string, unknown>[] = []
  vi.stubGlobal('fetch', (url: URL, init?: RequestInit) => {
    if (url.pathname.endsWith('/turns/next')) {
      return Promise.resolve(
        ok({
          turn_id: 't-2',
          debate_id: 'deb-1',
          seat_id: 's-b',
          seat: 'Lin',
          kind: 'human',
          round: 2,
          stage: 'rebuttal',
          instruction: 'Speak.',
          system_prompt: '',
          policy: {},
          obligations,
          deadline_at: '2026-11-22T10:20:00Z',
          turn_token: 'tok-abc',
        }),
      )
    }
    if (url.pathname.endsWith('/turns/t-2/speech')) {
      posted.push(JSON.parse(String(init?.body ?? '{}')))
      return Promise.resolve(ok({ turn_id: 't-2', status: 'submitted' }))
    }
    return Promise.reject(new Error(`unexpected ${url.pathname}`))
  })
  // Attached to the document: Submit moves focus to the first error, which only works on a mounted element.
  const wrapper = mount(HumanTurnForm, { attachTo: document.body, props: { turn, locked: false, letters }, global: { plugins: [i18n] } })
  await flushPromises()
  await wrapper.get('button.btn-primary').trigger('click') // Start writing: the editor opens on the offered turn
  await flushPromises()
  return { wrapper, posted }
}

const radios = (wrapper: Awaited<ReturnType<typeof mountForm>>['wrapper'], i: number) =>
  wrapper.findAll(`[name="extra-move-${i}"]`).map((input) => input.attributes('id'))

beforeEach(() => {
  setActivePinia(createPinia())
  localStorage.clear()
  setLang('en')
})

afterEach(() => {
  useRoom().leave()
  vi.unstubAllGlobals()
  localStorage.clear()
  setLang('en')
})

describe('what a reply to a claim may do', () => {
  it('follows the ledger: an own claim can be conceded, and rebutted or clarified only while contested', () => {
    expect(replyMovesFor(undefined, 's-b')).toEqual(['clarify', 'rebut', 'concede'])
    expect(replyMovesFor({ seatId: 's-a', status: 'open' }, 's-b')).toEqual(['clarify', 'rebut', 'concede'])
    expect(replyMovesFor({ seatId: 's-b', status: 'open' }, 's-b')).toEqual(['concede'])
    expect(replyMovesFor({ seatId: 's-b', status: 'contested' }, 's-b')).toEqual(['clarify', 'rebut'])
    expect(derivePosition('  First line here\nSecond line')).toBe('First line here')
  })

  it('offers only Concede on the speaker\'s own open claim, and Rebut with Clarify on an own contested one', async () => {
    const { wrapper } = await mountForm([claim('A1', 's-a', 'open'), claim('B2', 's-b', 'open'), claim('B3', 's-b', 'contested')])
    const buttons = wrapper.findAll('button[type="button"]')
    await buttons.find((button) => button.text().includes('Reply to claim'))!.trigger('click')
    await flushPromises()
    expect(radios(wrapper, 0)).toEqual(['extra-move-0-clarify', 'extra-move-0-rebut', 'extra-move-0-concede'])

    await wrapper.get('#extra-reply-claim-0').setValue('B2') // the speaker's own claim, never attacked
    expect(radios(wrapper, 0)).toEqual(['extra-move-0-concede'])
    expect((wrapper.get('#extra-move-0-concede').element as HTMLInputElement).checked).toBe(true) // rebut was dropped

    await wrapper.get('#extra-reply-claim-0').setValue('B3') // the speaker's own claim under attack
    expect(radios(wrapper, 0)).toEqual(['extra-move-0-clarify', 'extra-move-0-rebut'])

    await wrapper.get('#extra-reply-claim-0').setValue('A1') // another seat's claim: every move
    expect(radios(wrapper, 0)).toEqual(['extra-move-0-clarify', 'extra-move-0-rebut', 'extra-move-0-concede'])
    wrapper.unmount()
  })
})

describe('the duties of a human turn', () => {
  it('gives an answer box to five questions at most and says how many wait', async () => {
    const questions = [1, 2, 3, 4, 5, 6].map((n) => ({ label: `Q${n}`, seatId: null, toSeatId: 's-b', claim: null, round: 2, text: `Question ${n}?`, status: 'open' }))
    const { wrapper } = await mountForm([], questions, questions.map((q) => ({ label: q.label, by: 'room' })))
    expect(wrapper.findAll('[data-testid^="duty-Q"]')).toHaveLength(5)
    expect(wrapper.find('#duty-question-Q5').exists()).toBe(true)
    expect(wrapper.find('#duty-question-Q6').exists()).toBe(false)
    // The count sits in a label, so the line reads the same at one and at many (the second reader's FIXES-6).
    expect(wrapper.get('[data-testid="waiting-questions"]').text()).toBe(
      'For a later turn (1): one footer carries at most 5 answers.',
    )
    wrapper.unmount()
  })

  it('shows a too-many-sources error outside the Sources box, and focus lands on it', async () => {
    const { wrapper, posted } = await mountForm([claim('A1', 's-a', 'open')])
    await wrapper.get('#human-speech-prose').setValue('Four claims, sixteen addresses, no source rows.')
    const buttons = wrapper.findAll('button[type="button"]')
    for (let i = 0; i < 4; i += 1) {
      await buttons.find((button) => button.text().includes('Add claim'))!.trigger('click')
      await wrapper.get(`#claim-text-${i}`).setValue(`Claim number ${i}.`)
      await wrapper
        .get(`#claim-sources-${i}`)
        .setValue([1, 2, 3, 4].map((n) => `https://e${i}${n}.example.org/s`).join(', '))
    }
    await flushPromises()
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    const error = wrapper.get('[data-field="sources"]')
    expect(error.text()).toBe('At most 12 sources per speech.')
    expect(document.activeElement).toBe(error.element)
    expect(posted).toHaveLength(0) // nothing is sent while the form is not valid
    wrapper.unmount()
  })

  it('keeps Pass and Submit out of the editor\'s scroll area', () => {
    const source = readFileSync(join(__dirname, 'pages/room/HumanTurnForm.vue'), 'utf8')
    expect(source).toMatch(/class="turn-footer /)
    expect(source).toMatch(/\.turn-footer \{ position: sticky; bottom: 0/)
  })
})

describe('the claim trigger and the Workbench link', () => {
  it('names the claim with its state, author and reply count for assistive technology', () => {
    const claims = [
      { label: 'A1', seat: 'A', seatId: 's-a', seatInfo: { id: 's-a', letter: 'A', name: 'Ada', stance: 'support', kind: 'claude_code' }, round: 1, text: 'Benchmarks are strong.', state: 'contested', badge: 'attacked', evidence: [], replies: [{ seatId: 's-b', round: 2, move: 'rebut', text: 'No.', evidence: [], answeredRound: null, withdrawnRound: null }] },
      { label: 'B1', seat: 'B', seatId: 's-b', seatInfo: { id: 's-b', letter: 'B', name: 'Lin', stance: 'oppose', kind: 'human' }, round: 1, text: 'Latency spikes.', state: 'open', badge: 'open', evidence: [], replies: [] },
    ]
    const wrapper = mount(ClaimList, { props: { claims: claims as unknown as ViewClaim[], showStreamLink: true }, global: { plugins: [i18n] } })
    const names = wrapper.findAll('.claim-trigger').map((button) => button.attributes('aria-label'))
    expect(names).toEqual([
      'Show in stream: A1, Contested: attacked, Ada, Replies: 1',
      'Show in stream: B1, Open, Lin, Replies: 0',
    ])
    wrapper.unmount()
  })

  it('builds no link from an address that carries user information', async () => {
    vi.stubGlobal('fetch', () =>
      Promise.resolve(
        ok({ service: 'agents-debate', version: '1.0', min_cli: '1.0', memory_public_url: 'https://viewer:throwaway@memory.example.test' }),
      ),
    )
    const withUserInfo = mount(WorkbenchLink, {
      props: { hash: '/keys', cli: 'am keys list' },
      global: { plugins: [i18n] },
    })
    await flushPromises()
    expect(withUserInfo.find('[data-testid="workbench-link"]').exists()).toBe(false)
    expect(withUserInfo.get('[data-testid="workbench-cli-hint"]').text()).toContain('am keys list')
    withUserInfo.unmount()

    const plain = mount(WorkbenchLink, { props: { url: 'https://memory.example.test', hash: '/keys', cli: 'am keys list' }, global: { plugins: [i18n] } })
    expect(plain.get('[data-testid="workbench-link"]').attributes('href')).toBe('https://memory.example.test/workbench#/keys')
    plain.unmount()
  })

  it('names the command alone where no link can stand beside it', () => {
    const alone = mount(WorkbenchLink, { props: { hash: '/w/team_1/debates/d1/memory', url: null, cli: 'am investigations list', standalone: true }, global: { plugins: [i18n] } })
    expect(alone.get('[data-testid="workbench-cli-hint"]').text()).toBe('Command: am investigations list')
    alone.unmount()
    const beside = mount(WorkbenchLink, { props: { hash: '/keys', url: null, cli: 'am keys list' }, global: { plugins: [i18n] } })
    expect(beside.get('[data-testid="workbench-cli-hint"]').text()).toBe('Or run: am keys list')
    beside.unmount()
  })
})
