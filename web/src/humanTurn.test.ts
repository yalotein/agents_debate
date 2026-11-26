// Row J.5 / NEW-224 / Ruling F53: unit tests for buildHumanFooter.ts and HumanTurnForm.vue.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Debate, Ledger } from './api/debates'
import { i18n, setLang } from './i18n'
import {
  buildHumanFooter,
  composeHumanSpeech,
  validateHumanTurn,
  type HumanTurnStructured,
} from './pages/room/buildHumanFooter'
import HumanTurnForm from './pages/room/HumanTurnForm.vue'
import type { Turn } from './pages/room/live'
import { useRoom } from './stores/room'

const emptyStructured = (over: Partial<HumanTurnStructured> = {}): HumanTurnStructured => ({
  dutyClaims: [],
  dutyQuestions: [],
  extraReplies: [],
  newClaims: [],
  openQuestions: [],
  sources: [],
  wouldChangeMyMind: '',
  ...over,
})

const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })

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

describe('buildHumanFooter pure serializer and validator', () => {
  it('returns plain prose with no footer when no structured field is filled', () => {
    const input = emptyStructured({
      dutyClaims: [{ label: 'B1', move: 'clarify', text: '   ' }],
      dutyQuestions: [{ label: 'Q1', text: '' }],
    })
    expect(buildHumanFooter('Plain human view.', input)).toBeNull()
    const composed = composeHumanSpeech('  Plain human view.\n\nSecond paragraph.  ', input)
    expect(composed.footer).toBeNull()
    expect(composed.text).toBe('Plain human view.\n\nSecond paragraph.')
    expect(composed.text).not.toContain('```json')
    expect(composed.sourceUrls).toEqual([])
  })

  it('serializes duty replies, question answers, new claims, open questions, and deduplicated sources into valid speech-footer/2', () => {
    const input = emptyStructured({
      dutyClaims: [{ label: 'B1', move: 'clarify', text: 'The trial ran six months across 4 teams.' }],
      dutyQuestions: [{ label: 'Q1', text: 'Cost stays flat on existing GPUs.' }],
      extraReplies: [{ claim: 'A1', move: 'concede', text: 'Agreed on unit-test speed.' }],
      newClaims: [
        { text: 'Onboarding drops by 2 days.', sourceUrls: 'https://example.org/study, https://example.org/bench' },
      ],
      openQuestions: [{ text: 'What is the worst-case latency?', to: 'A', claim: 'A1' }],
      sources: [
        { url: 'https://example.org/study', title: 'Field study' },
        { url: 'https://example.org/extra', title: 'Extra note' },
      ],
      wouldChangeMyMind: 'A controlled study showing regressions.',
    })
    expect(validateHumanTurn('My detailed response.\nSecond line.', input, 'rebuttal')).toEqual([])
    const composed = composeHumanSpeech('My detailed response.\nSecond line.', input, 'rebuttal')
    expect(composed.footer).toEqual({
      position: 'My detailed response.',
      claims: [{ text: 'Onboarding drops by 2 days.', sources: [1, 3] }],
      replies: [
        { claim: 'B1', move: 'clarify', text: 'The trial ran six months across 4 teams.' },
        { claim: 'A1', move: 'concede', text: 'Agreed on unit-test speed.' },
      ],
      answers: [{ question: 'Q1', text: 'Cost stays flat on existing GPUs.' }],
      open_questions: [{ text: 'What is the worst-case latency?', to: 'A', claim: 'A1' }],
      would_change_my_mind: 'A controlled study showing regressions.',
      sources: [
        { url: 'https://example.org/study', title: 'Field study' },
        { url: 'https://example.org/extra', title: 'Extra note' },
        { url: 'https://example.org/bench' },
      ],
    })
    expect(composed.sourceUrls).toEqual([
      'https://example.org/study',
      'https://example.org/extra',
      'https://example.org/bench',
    ])
    const match = composed.text.match(/^My detailed response\.\nSecond line\.\n\n```json\n(.+)\n```$/)
    expect(match).not.toBeNull()
    expect(JSON.parse(match![1])).toEqual(composed.footer)
  })

  it('omits new claims in closing stage while keeping would_change_my_mind', () => {
    const input = emptyStructured({
      newClaims: [{ text: 'Late claim ignored in closing.', sourceUrls: '' }],
      wouldChangeMyMind: 'Longer pilot data.',
    })
    const footer = buildHumanFooter('Closing thoughts.', input, 'closing')
    expect(footer).toEqual({
      position: 'Closing thoughts.',
      claims: [],
      replies: [],
      would_change_my_mind: 'Longer pilot data.',
    })
  })

  it('refuses a source URL with an upper-case scheme, as the server does (ADWEB-14)', () => {
    // The server's footer parser takes `^https?://` as it is written; a form that let the URL
    // through would have the whole footer of that speech dropped, with nothing said.
    const upper = validateHumanTurn(
      'Prose.',
      emptyStructured({ sources: [{ url: 'HTTP://EXAMPLE.ORG/A', title: 'Report' }] }),
    )
    expect(upper.some((e) => e.field === 'source-url-0' && e.key === 'human.err_bad_url')).toBe(true)
    expect(validateHumanTurn('Prose.', emptyStructured({ sources: [{ url: 'http://example.org/A', title: 'Report' }] }))).toEqual([])
  })

  it('validates empty prose, bad URLs, and length/count limits', () => {
    expect(validateHumanTurn('   ', emptyStructured())[0]?.key).toBe('human.err_prose_required')
    expect(validateHumanTurn('x'.repeat(8001), emptyStructured())[0]?.key).toBe('human.err_prose_too_long')

    const badUrl = validateHumanTurn(
      'Prose.',
      emptyStructured({ sources: [{ url: 'javascript:alert(1)', title: 'Bad' }] }),
    )
    expect(badUrl.some((e) => e.field === 'source-url-0' && e.key === 'human.err_bad_url')).toBe(true)

    const badClaimUrl = validateHumanTurn(
      'Prose.',
      emptyStructured({ newClaims: [{ text: 'Claim', sourceUrls: 'ftp://example.org/a' }] }),
    )
    expect(badClaimUrl.some((e) => e.field === 'claim-sources-0' && e.key === 'human.err_bad_url')).toBe(true)

    const tooManyItemUrls = validateHumanTurn(
      'Prose.',
      emptyStructured({
        newClaims: [
          {
            text: 'Claim',
            sourceUrls: 'https://a.test/1 https://a.test/2 https://a.test/3 https://a.test/4 https://a.test/5',
          },
        ],
      }),
    )
    expect(tooManyItemUrls.some((e) => e.key === 'human.err_too_many_item_sources')).toBe(true)

    const longReply = validateHumanTurn(
      'Prose.',
      emptyStructured({ dutyClaims: [{ label: 'B1', move: 'rebut', text: 'a'.repeat(601) }] }),
    )
    expect(longReply.some((e) => e.field === 'duty-claim-B1' && e.key === 'human.err_item_too_long')).toBe(true)
  })
})

describe('HumanTurnForm.vue', () => {
  function seedRoom() {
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
    room.ledger = {
      debateId: 'deb-1',
      claims: [
        {
          label: 'A1',
          seatId: 's-a',
          round: 1,
          text: 'Benchmarks are strong.',
          evidence: [],
          status: 'open',
          replies: [],
        },
        {
          label: 'B1',
          seatId: 's-b',
          round: 1,
          text: 'Latency spikes under load.',
          evidence: [],
          status: 'contested',
          replies: [
            {
              seatId: 's-a',
              round: 2,
              move: 'rebut',
              text: 'Only on cold start.',
              evidence: [],
              answeredRound: null,
              withdrawnRound: null,
            },
          ],
        },
      ],
      questions: [
        {
          label: 'Q1',
          seatId: null,
          toSeatId: 's-b',
          claim: 'B1',
          round: 2,
          text: 'What p99 latency was measured?',
          status: 'open',
        },
      ],
      blindSpots: [],
    } as Ledger
    const letters = new Map([['s-a', 'A'], ['s-b', 'B']])
    const turn: Turn = {
      turnId: 't-2',
      seat: room.debate.seats[1],
      round: 2,
      stage: 'rebuttal',
      offered: true,
      at: '2026-11-22T10:05:00Z',
      deadlineAt: '2026-11-22T10:20:00Z',
      obligations: [{ label: 'B1', by: 'A' }, { label: 'Q1', by: 'room' }],
    }
    return { room, letters, turn }
  }

  it('shows duties from turns.next, submits structured speech-footer/2 when filled, and plain prose when empty', async () => {
    const { letters, turn } = seedRoom()
    const submitted: Record<string, unknown>[] = []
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
            instruction: 'Answer B1 and Q1.',
            system_prompt: '',
            policy: { web_search: false },
            obligations: [{ label: 'B1', by: 'A' }, { label: 'Q1', by: 'room' }],
            deadline_at: '2026-11-22T10:20:00Z',
            turn_token: 'tok-abc',
          }),
        )
      }
      if (url.pathname.endsWith('/turns/t-2/speech')) {
        submitted.push(JSON.parse(String(init?.body ?? '{}')))
        return Promise.resolve(ok({ turn_id: 't-2', status: 'submitted' }))
      }
      return Promise.reject(new Error(`unexpected ${url.pathname}`))
    })

    const wrapper = mount(HumanTurnForm, {
      props: { turn, locked: false, letters },
      global: { plugins: [i18n] },
    })
    expect(wrapper.get('[data-testid="human-duty-count"]').text()).toContain('2')

    await wrapper.get('button.btn-primary').trigger('click')
    await flushPromises()

    // Duties rendered with claim/rebut/question context from ledger
    const dutiesText = wrapper.get('[data-testid="human-duties"]').text()
    expect(dutiesText).toContain('B1')
    expect(dutiesText).toContain('Latency spikes under load.')
    expect(dutiesText).toContain('Only on cold start.')
    expect(dutiesText).toContain('Q1')
    expect(dutiesText).toContain('What p99 latency was measured?')

    // Fill prose + claim duty move (rebut) + claim summary + Q1 answer + new claim + open question + source
    await wrapper.get('#human-speech-prose').setValue('Warm cache still spikes at peak traffic.')
    await wrapper.get('#duty-move-B1-rebut').setValue(true)
    await wrapper.get('#duty-claim-B1').setValue('Observed after warm-up too.')
    await wrapper.get('#duty-question-Q1').setValue('p99 reached 850 ms.')

    const buttons = wrapper.findAll('button[type="button"]')
    await buttons.find((b) => b.text().includes('Add claim'))!.trigger('click')
    await wrapper.get('#claim-text-0').setValue('Queue depth doubles past 100 RPS.')
    await wrapper.get('#claim-sources-0').setValue('https://example.org/load-test')

    await buttons.find((b) => b.text().includes('Ask question'))!.trigger('click')
    await wrapper.get('#question-text-0').setValue('Was tail latency tested?')
    await wrapper.get('#question-to-0').setValue('A')

    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(submitted).toHaveLength(1)
    const body = submitted[0]
    expect(body.turn_token).toBe('tok-abc')
    expect(body.sources).toEqual(['https://example.org/load-test'])
    const sentText = String(body.text)
    expect(sentText).toContain('Warm cache still spikes at peak traffic.')
    const match = sentText.match(/```json\n(.+)\n```$/)
    expect(match).not.toBeNull()
    expect(JSON.parse(match![1])).toEqual({
      position: 'Warm cache still spikes at peak traffic.',
      claims: [{ text: 'Queue depth doubles past 100 RPS.', sources: [1] }],
      replies: [{ claim: 'B1', move: 'rebut', text: 'Observed after warm-up too.' }],
      answers: [{ question: 'Q1', text: 'p99 reached 850 ms.' }],
      open_questions: [{ text: 'Was tail latency tested?', to: 'A' }],
      sources: [{ url: 'https://example.org/load-test' }],
    })
    wrapper.unmount()
  })

  it('submits plain prose without a footer when structured fields are left blank, validates bad URLs, and renders in zh', async () => {
    const { letters, turn } = seedRoom()
    const submitted: Record<string, unknown>[] = []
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
            obligations: [],
            deadline_at: '2026-11-22T10:20:00Z',
            turn_token: 'tok-plain',
          }),
        )
      }
      if (url.pathname.endsWith('/turns/t-2/speech')) {
        submitted.push(JSON.parse(String(init?.body ?? '{}')))
        return Promise.resolve(ok({ turn_id: 't-2', status: 'submitted' }))
      }
      return Promise.reject(new Error(`unexpected ${url.pathname}`))
    })

    setLang('zh')
    const wrapper = mount(HumanTurnForm, {
      props: { turn, locked: false, letters },
      global: { plugins: [i18n] },
    })
    expect(wrapper.text()).toContain('轮到你了')
    expect(wrapper.text()).toContain('必须回应')

    await wrapper.get('button.btn-primary').trigger('click')
    await flushPromises()

    // Empty prose fails validation and sets aria-invalid="true"
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(submitted).toHaveLength(0)
    expect(wrapper.get('#human-speech-prose').attributes('aria-invalid')).toBe('true')

    // Invalid source URL blocks submit
    await wrapper.get('#human-speech-prose').setValue('纯文本发言内容。')
    const addSrc = wrapper.findAll('button[type="button"]').find((b) => b.text().includes('附加来源'))!
    await addSrc.trigger('click')
    await wrapper.get('#source-url-0').setValue('not-a-url')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(submitted).toHaveLength(0)
    expect(wrapper.get('#source-url-0').attributes('aria-invalid')).toBe('true')

    // Remove the invalid source row and submit plain prose -> no ```json block!
    await wrapper.get('[aria-label="移除来源 1"]').trigger('click')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(submitted).toHaveLength(1)
    expect(submitted[0]).toEqual({ turn_token: 'tok-plain', text: '纯文本发言内容。' })
    wrapper.unmount()
  })
})
