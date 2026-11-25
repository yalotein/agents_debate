// The Lineage tab's own logic (design 33 section 7.7; I-039), pure: the page loads, this lays out.
// The line of a debate is read from the rows of `debates.list`, each of which says in short what
// its record holds: the debate's verdict, its claims by final state and the labels it carried from
// its parent. What became of each carried item is in the debate's own result (`carried[]`: its
// state at the end of the parent and of this debate, found by the label the debaters were given)
// and in its events.
import type { Carried, DebateEvent, ListedDebate, Result } from '../../api/debates'
import type { LocationQueryRaw } from 'vue-router'

export interface LineRow {
  debate: ListedDebate
  /** Generations from the debate whose tab this is: 0 for it, negative above it, positive below. */
  depth: number
}

/** The line of `id`: its ancestors from the earliest, itself, then the follow-ups that continue it
 * and theirs, the oldest first and each under the one it continues. A parent or a follow-up that
 * is gone leaves no row, and a line that loops ends where it would come back. */
export function lineOf(items: readonly ListedDebate[], id: string): LineRow[] {
  const byId = new Map(items.map((item) => [item.id, item]))
  const oldest = (a: ListedDebate, b: ListedDebate) => a.createdAt.localeCompare(b.createdAt) || a.id.localeCompare(b.id)
  const seen = new Set([id])
  const ancestors: ListedDebate[] = []
  for (let at = byId.get(id); at?.fromDebateId && !seen.has(at.fromDebateId); at = byId.get(at.fromDebateId)) {
    if (!byId.has(at.fromDebateId)) break // its parent is gone
    seen.add(at.fromDebateId)
    ancestors.push(byId.get(at.fromDebateId) as ListedDebate)
  }
  const below: LineRow[] = []
  const under = (of: string, depth: number) => {
    for (const child of items.filter((item) => item.fromDebateId === of).sort(oldest)) {
      if (seen.has(child.id)) continue
      seen.add(child.id)
      below.push({ debate: child, depth })
      under(child.id, depth + 1)
    }
  }
  under(id, 1)
  return [
    ...ancestors.reverse().map((debate, i) => ({ debate, depth: i - ancestors.length })),
    ...(byId.has(id) ? [{ debate: byId.get(id) as ListedDebate, depth: 0 }] : []),
    ...below,
  ]
}

/** The states a claim can end in, in the order the report counts them. */
export const CLAIM_STATES = ['agreed', 'contested', 'conceded', 'unanswered', 'open'] as const

/** `(state, count)` for the states a debate's claims ended in; a state with none is left out. */
export const counted = (claims: Record<string, number>): [string, number][] =>
  CLAIM_STATES.flatMap((state) => (claims[state] ? [[state, claims[state]] as [string, number]] : []))

export interface Settled {
  item: Carried
  /** What this debate's claim or question of that label says; null when this debate never touched it. */
  ownText: string | null
  /** The link opens the parent's item: this debate never touched the label, and it is where the
   * parent left it: the claim's card or the question's row on the parent's report page. */
  inParent: boolean
  /** Where it was settled: the claim's speeches, the speech that answered a question, an open
   * question's row on the report page. The tab is named in the path, so the link opens there
   * from a fresh address and from the debate's own other tabs alike. */
  link: { path: string; query: LocationQueryRaw }
}

const word = (value: unknown) => (typeof value === 'string' ? value : null)

/** What became of one carried item in the debate whose result `result` is. Labels are the hub's,
 * per debate, so "this debate's item of that label" is what the ledger holds under the label; its
 * own text is shown beside the state for the reader to compare (I-039). */
export function settled(item: Carried, result: Result, events: readonly DebateEvent[], ws: string): Settled {
  const debate = (id: string) => `/w/${encodeURIComponent(ws)}/debates/${encodeURIComponent(id)}`
  const page = (id: string, tab: 'report' | 'transcript', query: LocationQueryRaw) => ({ path: `${debate(id)}/${tab}`, query })
  const parent = (query: LocationQueryRaw) => page(item.fromDebateId, 'report', query)
  const here = (tab: 'report' | 'transcript', query: LocationQueryRaw) => page(result.debateId, tab, query)
  if (item.ownState === 'not_examined') {
    return item.label.startsWith('Q')
      ? { item, ownText: null, inParent: true, link: parent({ question: item.label }) }
      : { item, ownText: null, inParent: true, link: parent({ claim: item.label }) }
  }
  if (!item.label.startsWith('Q')) {
    const claims = [...(result.agreed ?? []), ...(result.contested ?? []), ...(result.unansweredAttacks ?? []), ...(result.unexamined ?? []), ...(result.conceded ?? [])]
    return { item, ownText: word(claims.find((claim) => claim.label === item.label)?.text), inParent: false, link: here('transcript', { claim: item.label }) }
  }
  const of = (type: string) => events.find((event) => event.type === type && event.payload.label === item.label)
  // The speech that answered it: the ledger's entry is stored right after the speech it moved.
  const answered = of('question.answered')
  const speech = answered && [...events].reverse().find((event) => event.type === 'speech.accepted' && event.seq < answered.seq)
  return {
    item,
    ownText: word(of('question.added')?.payload.text),
    inParent: false,
    // answered: the speech that answered it; left open or unanswered: its row on the report page
    link: item.ownState === 'answered' && speech ? here('transcript', { speech: String(speech.seq) }) : here('report', { question: item.label }),
  }
}
