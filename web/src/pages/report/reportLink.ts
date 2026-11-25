// The state a report's link carries (design 30 line 183; issue I-050). A claim, a source and a
// question are what the address says, and the page's own data decides which one that is. A change
// writes the key of what changed and keeps every other. A tab the path names is kept by a
// selection and changes only where the reader goes to a claim's speeches; the link from one tab to
// another carries what the other tab shows.
import { computed, type ComputedRef } from 'vue'
import type { LocationQuery, LocationQueryRaw, Router } from 'vue-router'
import { firstSpeech, speechesForClaim, type ViewClaim } from '../../components/ledgerModel'
import { named, revealIn, reportTab, rowLabel, withNamed, type LinkKey } from '../../sharedLink'
import type { Entry } from './record'

export type Tab = 'report' | 'claims' | 'evidence' | 'transcript' | 'memory' | 'lineage'

/** What each tab of the report shows of what a link names. */
const SHOWN_ON: Record<Tab, LinkKey[]> = {
  report: ['claim', 'source', 'question'],
  claims: ['claim'],
  evidence: ['source'],
  transcript: ['speech', 'claim'],
  memory: [],
  lineage: [],
}

/** The query of the link to `tab`: what that tab shows of what the link names. */
export function tabQuery(tab: Tab, query: LocationQuery): LocationQueryRaw {
  const next: LocationQueryRaw = {}
  for (const key of SHOWN_ON[tab]) if (query[key] !== undefined) next[key] = query[key]
  return next
}

/** The tab a link opens the report on when it must leave the one its path names: a link that named no tab opens on the tab that shows what it names, and a speech is read only in the transcript. Null: the report opens on the tab of its path. */
export function opensOn(query: LocationQuery, namedTab: string | string[] | undefined): Tab | null {
  return namedTab ? (named(query, 'speech') ? 'transcript' : null) : reportTab(query)
}

export function useReportLink(
  router: Router,
  query: () => LocationQuery,
  tab: ComputedRef<Tab>,
  transcript: () => string,
  claims: ComputedRef<ViewClaim[]>,
  entries: ComputedRef<Entry[]>,
  seatIdByLetter: ComputedRef<Map<string, string>>,
) {
  const selectedClaim = computed(() => claims.value.find((c) => c.label === named(query(), 'claim')) ?? null)
  const selectedSource = computed(() => rowLabel('S', named(query(), 'source')))
  const selectedQuestion = computed(() => rowLabel('Q', named(query(), 'question')))
  const claimFilter = computed(() =>
    selectedClaim.value
      ? { label: selectedClaim.value.label, seqs: speechesForClaim(entries.value, selectedClaim.value, seatIdByLetter.value) }
      : null,
  )
  // A link brings what it names into view once the page holds it: in the transcript the speech that
  // made the claim (a speech the link names too is brought into view by the transcript instead), on
  // the Claims tab and the report page its card.
  revealIn(() => {
    const seqs = claimFilter.value?.seqs
    if (tab.value !== 'transcript' || !seqs?.size || seqs.has(Number(named(query(), 'speech')))) return null
    const first = firstSpeech(seqs)
    return first === null ? null : `seq-${first}`
  })
  revealIn(() =>
    (tab.value === 'report' || tab.value === 'claims') && selectedClaim.value ? `claim-${selectedClaim.value.label}` : null,
  )

  /** Names a claim, a source or a question in the link, or takes it out (null): every other key is kept. */
  function name(part: 'claim' | 'source' | 'question', value: string | null) {
    return router.replace({ query: withNamed(query(), { [part]: value }) })
  }
  /** A source or a question is named by its label; the same one again is no longer named. */
  const selectSource = (id: string) => name('source', selectedSource.value === id ? null : id)
  const selectQuestion = (label: string) => name('question', selectedQuestion.value === label ? null : label)

  /** "Show in stream": the transcript narrowed to the claim's speeches; the claim already named shows every speech. */
  function jumpToClaim(claim: ViewClaim) {
    const kept = selectedClaim.value?.label === claim.label ? null : claim.label
    return router.push({ path: transcript(), query: withNamed(query(), { claim: kept }) })
  }

  return { selectedClaim, selectedSource, selectedQuestion, claimFilter, name, selectSource, selectQuestion, jumpToClaim }
}
