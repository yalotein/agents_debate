// What a follow-up takes up from its parent's result (design 32 section 7.6; I-040): the three
// lists the host ticks in the follow-up dialog, and the brief the ticked items are written into.
// `debates.create` has no `carry` field (design 34 section 10.3): the ticked items go into the
// brief, each under its heading, and the follow-up recalls the parent's published result through
// memory at its start, as any follow-up does (F70). A line carries no label of the parent: the hub
// counts labels per debate, so in the follow-up `A2` is its own seat A's second claim, and a
// debater that answered `Q1` or rebutted `A2` by the parent's label would hit another statement,
// or nothing.
import type { Result } from '../../api/debates'
import type { ViewClaim } from '../../components/ledgerModel'

export type CarriedKind = 'question' | 'claim' | 'attack'

export interface Attack {
  by: string
  round: number
  text: string
}

export interface CarriedItem {
  kind: CarriedKind
  /** One key per item, whatever list it is in: `question:Q1`, `claim:A3`, `attack:A1`. */
  key: string
  label: string
  text: string
  /** A question: who asked (a seat letter, or `room`), whom, and its state. */
  from?: string
  to?: string | null
  status?: string
  /** A claim: the seat that made it, and its state as the report shows it: open, or contested and attacked. */
  seat?: string
  state?: 'open' | 'attacked'
  /** An unanswered claim: the rebuts by other seats that its owner never answered. */
  attacks?: Attack[]
}

export interface CarriedLists {
  questions: CarriedItem[]
  claims: CarriedItem[]
  attacks: CarriedItem[]
}

/** A catalogue line in the debate's language: a stored document is in that language, whoever
 * reads it (design 40 section 2). */
export type Translate = (key: string, params?: Record<string, unknown>) => string

/** Quoted text as one line. A line break would let text a seat wrote start a line of its own in
 * the brief: one of its headings, or the end of the brief in a debater's instruction. */
export function line(text: string): string {
  return text.replace(/[\u0000-\u001f\u007f-\u009f\u2028\u2029]/g, ' ').replace(/\s+/g, ' ').trim()
}

/** The three checklists: the open questions, the open and the attacked claims, and the unanswered
 * attacks with the rebuts that were not answered. A defended claim is in none of them. Each text
 * is one line, as the brief gets it. */
export function followUpItems(result: Result | null, claims: ViewClaim[]): CarriedLists {
  const unanswered = (claim: ViewClaim): Attack[] =>
    claim.replies
      .filter((r) => r.move === 'rebut' && r.by !== claim.seat && r.answeredRound == null && r.withdrawnRound == null)
      .map((r) => ({ by: r.by, round: r.round, text: line(r.text) }))
  const item = <T extends CarriedItem>(value: T): T => ({ ...value, text: line(value.text) })
  return {
    questions: (result?.openQuestions ?? []).map((q) =>
      item({ kind: 'question', key: `question:${q.label}`, label: q.label, text: q.text, from: q.from, to: q.to, status: q.status }),
    ),
    claims: claims
      .filter((c) => c.state === 'open' || c.badge === 'attacked')
      .map((c) =>
        item({ kind: 'claim', key: `claim:${c.label}`, label: c.label, text: c.text, seat: c.seat, state: c.state === 'open' ? 'open' : 'attacked' }),
      ),
    attacks: claims
      .filter((c) => c.state === 'unanswered')
      .map((c) => item({ kind: 'attack', key: `attack:${c.label}`, label: c.label, text: c.text, seat: c.seat, attacks: unanswered(c) })),
  }
}

const HEADINGS: Record<CarriedKind, (t: Translate) => string> = {
  question: (t) => t('report.brief_questions'),
  claim: (t) => t('report.brief_claims'),
  attack: (t) => t('report.brief_attacks'),
}

function itemLine(item: CarriedItem, by: (letter: string) => string, t: Translate): string[] {
  const state = item.state ? ` (${t(`claim.state_${item.state}`)})` : ''
  return [
    `- ${item.text}${state}`,
    ...(item.attacks ?? []).map((a) => `  - ${t('report.brief_attack', { by: by(a.by), n: a.round, text: a.text })}`),
  ]
}

/** The brief of a follow-up: the parent's brief, then each ticked item under its heading, as the
 * text it was there (no label: the parent's labels are not this debate's). A heading is a plain
 * line, as the brief's own template writes them. With nothing ticked the brief is the parent's
 * alone. `by` names a seat. */
export function followUpBrief(
  parentBrief: string, picked: readonly CarriedItem[], by: (letter: string) => string, t: Translate,
): string {
  const out = [parentBrief.trim()]
  let carried = false
  for (const kind of ['question', 'claim', 'attack'] as const) {
    const items = picked.filter((item) => item.kind === kind)
    if (!items.length) continue
    if (!carried) out.push('', t('report.brief_intro'))
    carried = true
    out.push('', HEADINGS[kind](t), ...items.flatMap((item) => itemLine(item, by, t)))
  }
  return out.join('\n').replace(/^\n+/, '')
}
