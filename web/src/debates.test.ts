// Row 6.2's own logic: the untrusted-text renderer, the create flow's rules and the result record.
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import type { Debate, DebateEvent, Result } from './api/debates'
import {
  defaultSeats,
  estimate,
  inherited,
  problems,
  reservedName,
  stagesFor,
  toRequest,
  type Defaults,
  type DraftSeat,
} from './pages/setup/plan'
import { confidenceLevel, fileName, toMarkdown, transcript, verdict } from './pages/report/record'
import SafeText, { blocks } from './render/SafeText'

const render = (text: string) => mount(SafeText, { props: { text } })

describe('SafeText', () => {
  it('keeps markup as text and draws only the subset', () => {
    const view = render('<img src=x onerror=alert(1)> **bold** and *em*\n\n- one\n- two\n\n1. first\n# Title\n\n$5 and $6')
    expect(view.find('img').exists()).toBe(false)
    expect(view.text()).toContain('<img src=x onerror=alert(1)>')
    expect(view.find('strong').text()).toBe('bold')
    expect(view.find('em').text()).toBe('em')
    expect(view.findAll('ul li').map((li) => li.text())).toEqual(['one', 'two'])
    expect(view.find('ol li').text()).toBe('first')
    expect(view.findAll('h1, h2, h3')).toHaveLength(0)
    expect(view.text()).toContain('$5 and $6')
  })

  it('links only http and https, in a new tab without opener or referrer', () => {
    const view = render('[ok](https://example.org/a) [bad](javascript:alert(1)) [data](data:text/html,x)')
    const links = view.findAll('a')
    expect(links).toHaveLength(1)
    expect(links[0].attributes()).toMatchObject({ href: 'https://example.org/a', target: '_blank', rel: 'noopener noreferrer nofollow' })
    expect(view.text()).toContain('[bad](javascript:alert(1))')
  })

  it('renders a speech-sized line of brackets in linear time', () => {
    for (const line of ['['.repeat(65536), '[a](http://'.repeat(5957)]) {
      const started = performance.now()
      blocks(line)
      expect(performance.now() - started).toBeLessThan(500) // the unbounded link pattern took seconds
    }
  })
})

describe('the create flow', () => {
  const seats = () => defaultSeats((l) => `Agent ${l}`, 'Judge')

  it('follows the stages from the round count', () => {
    expect(stagesFor(3)).toEqual(['opening', 'rebuttal', 'closing'])
    expect(stagesFor(5)).toEqual(['opening', 'cross_examination', 'rebuttal', 'closing'])
  })

  it('starts from three sides and a judge, with only warnings about one model', () => {
    const start = seats()
    expect(start.map((s) => [s.name, s.stance, s.kind])).toEqual([
      ['Agent A', 'support', 'claude_code'], ['Agent B', 'oppose', 'claude_code'],
      ['Agent C', 'neutral', 'claude_code'], ['Judge', 'judge', 'claude_code'],
    ])
    expect(problems(start, 'Q?')).toEqual({ errors: [], warnings: ['same_model'] })
    expect(estimate(start, 5)).toEqual({ seats: 3, speeches: 15, longest: 3 })
  })

  it('blocks what the service refuses and warns about the rest', () => {
    const one: DraftSeat[] = [{ name: 'A', stance: 'support', kind: 'human', role: '' }]
    expect(problems(one, ' ').errors).toEqual(['topic', 'seat_count'])
    const bad: DraftSeat[] = [
      { name: 'A', stance: 'support', kind: 'connected', role: '' },
      { name: 'A', stance: 'support', kind: 'codex', role: '' },
    ]
    expect(problems(bad, 'Q').errors).toEqual(['names_unique', 'agent_missing', 'codex_off'])
    expect(problems(bad, 'Q').warnings).toEqual(['one_side', 'no_judge'])
    // A Codex seat is taken as the service takes it: while a live runner offers the kind (what
    // the doctor says, as the Agents page reads it; WL-1, ruling F103). A report that says
    // nothing of the kind, or could not be read, is the same as none offering it.
    expect(problems(bad, 'Q', true).errors).toEqual(['names_unique', 'agent_missing'])
    expect(problems(bad, 'Q', undefined).errors).toContain('codex_off')
    expect(problems(bad, 'Q', false).errors).toContain('codex_off')
  })

  it('refuses a seat named as the engine names its own lines, in any case, but lets the judge seat be Judge', () => {
    // R1 fixes:ADFIX-5: the service answers `seats.<place>.name` / `reserved`; the form says so before it is sent.
    for (const name of ['Human', 'SYSTEM', ' moderator ', 'Judge']) expect(reservedName(name, 'support'), name).toBe(true)
    expect(reservedName('Human', 'judge')).toBe(true) // the judge takes none of the other names
    expect(reservedName('Judge', 'judge')).toBe(false) // the judge seat's own name
    expect(reservedName('Ada', 'oppose')).toBe(false)
    const taken: DraftSeat[] = [
      { name: 'Ana', stance: 'support', kind: 'human', role: '' },
      { name: 'System', stance: 'oppose', kind: 'claude_code', role: '', model: null },
    ]
    expect(problems(taken, 'Q').errors).toEqual(['names_reserved'])
    // a judge named System is refused too (one debater left: the count is short as well)
    expect(problems([{ ...taken[1], stance: 'judge' }, taken[0]], 'Q').errors).toEqual(['seat_count', 'names_reserved'])
    expect(problems(seats(), 'Q').errors).toEqual([]) // the judge seat the form names Judge passes
  })

  it('puts a parent\'s refused seats right before a follow-up creates them (ADWEB-20)', () => {
    const names: Defaults = { seats: [], debater: (letter) => `Agent ${letter}`, judge: 'Judge' }
    const old: DraftSeat[] = [
      { name: 'Human', stance: 'support', kind: 'human', role: '', model: null },
      { name: 'system', stance: 'oppose', kind: 'codex', role: '', model: 'gpt-5' },
      { name: 'Agent B', stance: 'neutral', kind: 'claude_code', role: '', model: 'opus' },
      { name: 'Moderator', stance: 'judge', kind: 'codex', role: '', model: null },
    ]
    expect(inherited(old, names).map((s) => [s.name, s.stance, s.kind, s.model])).toEqual([
      ['Agent A', 'support', 'human', null],
      ['Agent B 2', 'oppose', 'claude_code', null], // its letter's name is taken: the next free one
      ['Agent B', 'neutral', 'claude_code', 'opus'],
      ['Judge', 'judge', 'claude_code', null], // the judge seat keeps the product's name
    ])
    const fine: DraftSeat[] = [
      { name: 'Judge', stance: 'judge', kind: 'claude_code', role: '' },
      { name: 'Ada', stance: 'support', kind: 'claude_code', role: '', model: 'haiku' },
    ]
    expect(inherited(fine, names)).toEqual(fine) // nothing the service refuses: as they were
    const claudeModel: DraftSeat[] = [{ name: 'Ada', stance: 'support', kind: 'codex', role: '', model: 'opus' }]
    expect(inherited(claudeModel, names)[0]).toMatchObject({ kind: 'claude_code', model: 'opus' })
    // While a live runner offers the kind, a parent's Codex seats are its follow-up's, as they
    // are: the seat's own model with them, the judge on Codex too (WL-1). Only the name the
    // service refuses is put right.
    expect(inherited(old, names, true).map((s) => [s.name, s.stance, s.kind, s.model, s.agent])).toEqual([
      ['Agent A', 'support', 'human', null, undefined],
      ['Agent B 2', 'oppose', 'codex', 'gpt-5', undefined],
      ['Agent B', 'neutral', 'claude_code', 'opus', undefined],
      ['Judge', 'judge', 'codex', null, undefined],
    ])
    expect(problems(inherited(old, names, true), 'Q', true).errors).toEqual([])
    expect(problems(inherited(old, names, true), 'Q').errors).toEqual(['codex_off']) // the kind gone meanwhile
  })

  it('makes a connected or a2a seat whose agent is gone a Claude Code seat (ADWEB-30)', () => {
    const names: Defaults = { seats: [], debater: (letter) => `Agent ${letter}`, judge: 'Judge' }
    // The parent ended and its agents were removed afterwards: debates.get answers the seats
    // with no agent, and the service refuses such a seat at the first create.
    const gone: DraftSeat[] = [
      { name: 'Ada', stance: 'support', kind: 'claude_code', role: '', model: null },
      { name: 'Ben', stance: 'oppose', kind: 'connected', role: '', agent: null },
      { name: 'Cy', stance: 'neutral', kind: 'a2a', role: '', agent: null },
    ]
    expect(inherited(gone, names)).toEqual([
      gone[0],
      { name: 'Ben', stance: 'oppose', kind: 'claude_code', role: '', agent: null, model: null },
      { name: 'Cy', stance: 'neutral', kind: 'claude_code', role: '', agent: null, model: null },
    ])
    expect(problems(inherited(gone, names), 'Q').errors).toEqual([]) // the roster step opens
    const seated: DraftSeat[] = [
      { name: 'Ada', stance: 'support', kind: 'connected', role: '', agent: 'ben-laptop' },
      { name: 'Ben', stance: 'oppose', kind: 'a2a', role: '', agent: 'remote-one' },
    ]
    expect(inherited(seated, names)).toEqual(seated) // a seat that still names its agent is kept
  })

  it('sends a model only for a local seat and an agent only for a connected one', () => {
    const sent = toRequest([
      { name: ' Lin ', stance: 'oppose', kind: 'human', role: 'r', model: 'opus', agent: 'x', holder: 'u1' },
      { name: 'Bot', stance: 'support', kind: 'connected', role: '', model: 'opus', agent: 'lab' },
      { name: 'Cl', stance: 'neutral', kind: 'claude_code', role: '', model: '' },
    ])
    expect(sent).toEqual([
      { name: 'Lin', stance: 'oppose', kind: 'human', role: 'r', model: null, agent: null },
      { name: 'Bot', stance: 'support', kind: 'connected', role: '', model: null, agent: 'lab' },
      { name: 'Cl', stance: 'neutral', kind: 'claude_code', role: '', model: null, agent: null },
    ])
  })
})

describe('the result record', () => {
  const seat = (id: string, name: string) => ({ id, name, stance: 'support', kind: 'claude_code', role: '', position: 0, status: 'active' }) as Debate['seats'][number]
  const debate = { topic: 'Adopt X?', brief: '', status: 'stopped', seats: [seat('s1', 'Ana'), seat('s2', 'Ben')] } as unknown as Debate
  const event = (seq: number, type: string, payload: Record<string, unknown>, seatId: string | null = null) =>
    ({ seq, type, payload, seatId, round: 1, at: '', actor: { kind: 'runner', id: null }, v: 1, debateId: 'd' }) as DebateEvent

  it('lists speeches, failures, messages and system lines in order', () => {
    const events = [
      event(1, 'debate.created', {}),
      event(2, 'round.started', { stage: 'opening' }),
      event(3, 'speech.accepted', { text: 'Yes.', stage: 'opening' }, 's1'),
      event(4, 'speech.failed', { code: 'AGENT_TIMEOUT' }, 's2'),
      event(5, 'intervention.posted', { sender: 'kim', kind: 'question', targetSeatId: 's2', text: 'Why?' }),
      event(6, 'speech.imported', { speaker: 'Ben', text: 'No.', resources: [{ url: 'javascript:x' }, { url: 'https://a.org', title: 'A' }] }),
    ]
    const entries = transcript(debate, events)
    expect(entries.map((e) => e.kind)).toEqual(['system', 'speech', 'failed', 'message', 'speech'])
    expect(entries[4]).toMatchObject({ speaker: 'Ben', seat: { id: 's2' }, sources: [{ url: 'https://a.org', title: 'A' }] })
    expect(entries[3]).toMatchObject({ target: { name: 'Ben' }, text: 'Why?' })
  })

  it('reads the verdict from result.get, or from an imported archive', () => {
    const result = { markdown: 'Text', synthesis: { decided: true, recommendation: 'Trial', confidence: 0.5, decisiveClaims: ['A1'] } } as unknown as Result
    expect(verdict(result, [])).toMatchObject({ decided: true, recommendation: 'Trial', confidence: 0.5, claims: ['A1'], reason: null, text: 'Text' })
    const stopped = { markdown: 'Stopped.', synthesis: { decided: false, reason: 'STOPPED' } } as unknown as Result
    expect(verdict(stopped, [])).toMatchObject({ decided: false, recommendation: null, reason: 'STOPPED' })
    const imported = event(1, 'debate.imported', { synthesis: null, conclusion: { content: 'Adopt.' }, blindSpots: ['cost', { text: 'law' }] })
    expect(verdict(null, [imported])).toMatchObject({ decided: false, reason: null, text: 'Adopt.', blindSpots: ['cost', 'law'] })
    expect(verdict(null, [])).toBeNull()
    const empty = event(1, 'debate.imported', { synthesis: { decided: true } }) // an old archive: decided, states nothing
    expect(verdict(null, [empty])).toMatchObject({ decided: false, recommendation: null })
    expect([0.39, 0.4, 0.75].map(confidenceLevel)).toEqual(['low', 'medium', 'high'])
  })

  it('names and writes the export', () => {
    expect(fileName('Should K3 enter? 抗体', '2026-11-21T15:02:00Z', 'md')).toBe('should-k3-enter-抗体-2026-11-21.md')
    const md = toMarkdown(debate, null, transcript(debate, [event(3, 'speech.accepted', { text: 'Yes.' }, 's1')]), (k) => k)
    expect(md).toBe('# Adopt X?\n\nstatus: status_stopped\n\n## transcript\n\n### Ana (round 1)\n\nYes.\n')
  })
})
