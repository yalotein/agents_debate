// The state a room's link carries (design 30 line 183; issue I-050). What the link names is what
// the room has selected: the address says which claim, source and question, and the ledger decides
// which one that is, so an item the room receives after it opened is selected as it arrives. The
// open panel alone is the room's own state: `view` is read when the room opens (`read`) and written
// by each change of panel. Every write keeps the keys it does not change, but one: where one column
// is shown at a time, the stream taking the panel takes the keys that name a ledger row out too,
// since the stream shows no row and a link that kept one opens the ledger again (K:WEB-12); so does
// the window narrowing into one column while the stream is shown (ADFIX-2).
import { computed, onScopeDispose, ref, watch, type ComputedRef } from 'vue'
import type { LocationQuery, Router } from 'vue-router'
import { firstSpeech, speechesForClaim, type ViewClaim } from '../../components/ledgerModel'
import { named, revealIn, roomView, rowLabel, withNamed, type LinkKey, type RoomView } from '../../sharedLink'
import type { Entry } from '../report/record'
import type { SideTab } from './LedgerPanel.vue'

/** Where one column of the room is shown at a time and the Stream and the Ledger switch stands in
 * it (Room.vue): below 1024px. */
export const ONE_COLUMN = '(max-width: 1023px)'

export function useRoomLink(
  router: Router,
  query: () => LocationQuery,
  claims: ComputedRef<ViewClaim[]>,
  entries: ComputedRef<Entry[]>,
  seatIdByLetter: ComputedRef<Map<string, string>>,
) {
  const panel = ref<'stream' | 'ledger'>('stream')
  const sideTab = ref<SideTab>('claims')
  const oneColumnQuery = typeof window.matchMedia === 'function' ? window.matchMedia(ONE_COLUMN) : null
  const oneColumn = ref(oneColumnQuery?.matches ?? false)
  const onOneColumn = (event: MediaQueryListEvent) => (oneColumn.value = event.matches)
  oneColumnQuery?.addEventListener('change', onOneColumn)
  onScopeDispose(() => oneColumnQuery?.removeEventListener('change', onOneColumn))

  const selectedClaim = computed(() => claims.value.find((c) => c.label === named(query(), 'claim')) ?? null)
  const selectedSource = computed(() => rowLabel('S', named(query(), 'source')))
  const selectedQuestion = computed(() => rowLabel('Q', named(query(), 'question')))
  const claimFilter = computed(() =>
    selectedClaim.value
      ? { label: selectedClaim.value.label, seqs: speechesForClaim(entries.value, selectedClaim.value, seatIdByLetter.value) }
      : null,
  )
  // The room comes to the speech that made the claim a link names, the first of its speeches in the
  // stream, once the room holds it; a speech of that claim the link names is brought into view by
  // the transcript itself, and the room ends on it.
  revealIn(() => {
    const seqs = claimFilter.value?.seqs
    if (!seqs?.size || seqs.has(Number(named(query(), 'speech')))) return null
    const first = firstSpeech(seqs)
    return first === null ? null : `seq-${first}`
  })

  /** Writes what changed into the link, every other key kept. Two changes in one moment go one
   * after the other, so the second keeps what the first wrote. */
  let writing: Promise<unknown> = Promise.resolve()
  function setLink(change: Partial<Record<LinkKey, string | null>>): Promise<unknown> {
    writing = writing.catch(() => undefined).then(() => router.replace({ query: withNamed(query(), change) }))
    return writing
  }

  /** As the room opens, before it is drawn: the panel the link names (null: the stream), on its tab. */
  function read(): RoomView | null {
    const opens = roomView(query())
    sideTab.value = opens ?? 'claims'
    panel.value = opens ? 'ledger' : 'stream'
    return opens
  }

  /** A ledger tab takes the panel, where one column is shown at a time, and names itself in the link. */
  function openSideTab(tab: SideTab) {
    sideTab.value = tab
    panel.value = 'ledger'
    void setLink({ view: tab })
  }

  /** The stream takes the panel. Where one column is shown at a time, a source or a question named
   * in the link goes with `view`: the stream shows neither, and a reader of a link that kept one
   * would be opened on the ledger's table of it, not on the stream the sender saw. Side by side,
   * from 1024px, the ledger and its row stay in view beside the stream, and the keys are kept. */
  const toStream = (change: Partial<Record<LinkKey, string | null>> = {}) =>
    setLink({ view: null, ...(oneColumn.value ? { source: null, question: null } : {}), ...change })

  const showStream = () => {
    panel.value = 'stream'
    void toStream()
  }
  // The window narrowed into one column while the stream is shown: the ledger and its row are no
  // longer in view beside it, so the row leaves the link as it does by "Stream" (K:WEB-12), and a
  // link copied from here opens the stream the sender sees (ADFIX-2).
  watch(oneColumn, (one, was) => {
    if (one && !was && panel.value === 'stream') void toStream()
  })

  /** "Show in stream": the claim's speeches take the stream; the same claim again shows every speech. */
  function selectClaim(claim: ViewClaim) {
    if (selectedClaim.value?.label === claim.label) return void setLink({ claim: null })
    panel.value = 'stream'
    void toStream({ claim: claim.label })
  }

  /** A source or a question is named in the link by its label; the same one again is no longer named. */
  const selectSource = (id: string) => void setLink({ source: selectedSource.value === id ? null : id })
  const selectQuestion = (label: string) => void setLink({ question: selectedQuestion.value === label ? null : label })

  return {
    panel, sideTab, oneColumn, selectedClaim, selectedSource, selectedQuestion, claimFilter,
    read, openSideTab, showStream, selectClaim, selectSource, selectQuestion,
    /** "Show all speeches" in the stream: the claim is no longer named in the link. */
    clearClaim: () => void setLink({ claim: null }),
  }
}
