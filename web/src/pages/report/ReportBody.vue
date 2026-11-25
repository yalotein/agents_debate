<script setup lang="ts">
// The Report tab for debate-result/1 (design 32 section 7.6; rulings 35 A1, A12, B8; F62):
// Verdict & confidence (or honest no-synthesis notice with reason code), count strip, carried-over
// items, positions, claim map, evidence table, concessions, unanswered attacks, open questions,
// blind spots, dissent, method, and a collapsible full transcript disclosure. The source and the
// question the report's link names are outlined here (design 30 line 183); the page writes the link.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ENDED, type Debate, type Result } from '../../api/debates'
import ClaimList from '../../components/ClaimList.vue'
import EvidenceTable from '../../components/EvidenceTable.vue'
import { resolveName } from '../../components/names'
import SeatLine from '../../components/SeatLine.vue'
import WorkbenchLink from '../../components/WorkbenchLink.vue'
import {
  claimsFromResult,
  openingPositions,
  seatsByLetterFromDebate,
  seatsByLetterFromResult,
  type ViewClaim,
} from '../../components/ledgerModel'
import { absolute } from '../../format'
import { online } from '../../online'
import SafeText from '../../render/SafeText'
import { useSession } from '../../stores/session'
import { meaning } from '../../ui/meaning'
import FindingsSections from './FindingsSections.vue'
import PositionsSection from './PositionsSection.vue'
import Transcript from './Transcript.vue'
import { confidenceLevel, STAGES, type Entry, type Verdict } from './record'

const props = defineProps<{
  ws: string
  debate: Debate
  result: Result | null
  verdict: Verdict | null
  entries: Entry[]
  events: import('../../api/debates').DebateEvent[]
  letters: Map<string, string>
  host?: boolean
  names?: Map<string, string>
  /** The debate failed and no report was written: said in place of "being written". */
  noReport?: boolean
  /** The claim, the source and the question the report's link names: outlined where the page shows them. */
  selectedClaim?: string | null
  selectedSource?: string | null
  selectedQuestion?: string | null
}>()
/** A stage in the reader's words (design 31 section 4.3); the raw code only where the catalogue has none. */
const stageLabel = (stage: string) => {
  if (stage === 'judge') return t('debate.stance_judge')
  const key = `debate.stage_${STAGES[stage] ?? stage}`
  return te(key) ? t(key) : stage
}
const emit = defineEmits<{
  openTab: [tab: 'claims' | 'evidence' | 'transcript' | 'memory']
  selectClaim: [claim: ViewClaim]
  selectSource: [id: string]
  selectQuestion: [label: string]
  publish: []
  /** The host's questions ticked to carry into a follow-up: "Follow up on the selected" (I-040). */
  followUp: [labels: string[]]
}>()

const { t, te } = useI18n()
const session = useSession()
const showTranscript = ref(false)
const published = computed(() => props.result?.memory?.published ?? null)
const publisherName = computed(() =>
  published.value ? resolveName(props.names ?? new Map(), session.me, published.value.by) : '',
)
const recalledCount = computed(() => props.result?.memory?.recalled?.length ?? 0)
const level = computed(() => (props.verdict?.confidence == null ? null : confidenceLevel(props.verdict.confidence)))
const filled = computed(() => ({ low: 1, medium: 2, high: 3 })[level.value ?? 'low'])
const seatMap = computed(() =>
  props.result?.seats?.length
    ? seatsByLetterFromResult(props.result.seats)
    : seatsByLetterFromDebate(props.debate.seats, props.letters),
)
const allClaims = computed(() => (props.result ? claimsFromResult(props.result, seatMap.value) : []))
const concededClaims = computed(() => allClaims.value.filter((c) => c.state === 'conceded'))
const unansweredClaims = computed(() => allClaims.value.filter((c) => c.state === 'unanswered'))
const opening = computed(() => openingPositions(props.events, props.letters))

const counts = computed(() => ({
  speeches: props.entries.filter((e) => e.kind === 'speech').length,
  messages: props.entries.filter((e) => e.kind === 'message').length,
  failed: props.entries.filter((e) => e.kind === 'failed').length,
}))
const claimCounts = computed(() => ({
  agreed: allClaims.value.filter((c) => c.state === 'agreed').length,
  defended: allClaims.value.filter((c) => c.badge === 'defended').length,
  attacked: allClaims.value.filter((c) => c.badge === 'attacked').length,
  conceded: concededClaims.value.length,
  unanswered: unansweredClaims.value.length,
  open: allClaims.value.filter((c) => c.state === 'open').length,
}))
const evidenceCounts = computed(() => {
  const list = props.result?.evidence ?? []
  return {
    total: list.length,
    ok: list.filter((s) => s.reachable === true).length,
    bad: list.filter((s) => s.reachable === false).length,
    unchecked: list.filter((s) => s.reachable === null).length,
  }
})
const limitsList = computed(() => {
  const notes: string[] = []
  if (claimCounts.value.open) notes.push(t('report.limit_open', { n: claimCounts.value.open }))
  if (claimCounts.value.unanswered) notes.push(t('report.limit_unanswered', { n: claimCounts.value.unanswered }))
  if (evidenceCounts.value.bad) notes.push(t('report.limit_bad_links', { n: evidenceCounts.value.bad }))
  if (props.result?.dissent?.length) notes.push(t('report.limit_dissent', { n: props.result.dissent.length }))
  return notes
})
const reason = computed(() => {
  const code = props.verdict?.reason
  const key = `report.no_synthesis_${code?.toLowerCase()}`
  return code && te(key) ? t(key) : code || null
})
const ended = computed(() => {
  const code = props.debate.statusReason
  if (!code) return t(`debate.status_${props.debate.status}`)
  return te(`report.ended_${code}`) ? t(`report.ended_${code}`) : code
})
const methodFooters = computed(() => {
  const f = props.result?.method?.footers
  if (!f) return null
  return { ok: f.ok ?? 0, failed: f.failed ?? 0, absent: f.absent ?? 0 }
})
</script>

<template>
  <section class="card mb-6" aria-labelledby="verdict" data-testid="verdict-section">
    <div class="mb-2 flex flex-wrap items-center justify-between gap-2">
      <h2 id="verdict" class="label">{{ t('report.verdict') }}</h2>
      <span v-if="level" class="flex items-center gap-2" :aria-label="t('report.confidence', { level: t(`report.level_${level}`) })">
        <span class="label text-secondary">{{ t('report.confidence_word') }}</span>
        <span v-for="n in 3" :key="n" class="square" :class="{ on: n <= filled }" aria-hidden="true" />
        <span class="label">{{ t(`report.level_${level}`) }}</span>
      </span>
    </div>
    <template v-if="verdict?.decided">
      <p class="statement" :lang="debate.language ?? undefined">{{ verdict.recommendation }}</p>
      <p v-if="verdict.claims.length" class="small mt-2">{{ t('report.rests_on', { claims: verdict.claims.join(' ') }) }}</p>
      <p v-if="limitsList.length" class="small mt-2">
        <span class="label mr-2 text-secondary">{{ t('report.limited_by') }}</span>{{ limitsList.join(' - ') }}
      </p>
      <p class="small mt-2 text-secondary">{{ t('report.model_written') }}</p>
    </template>
    <div v-else class="warning" role="status" data-testid="no-synthesis-notice">
      <component :is="meaning.warning" :size="20" aria-hidden="true" />
      <div>
        <p class="m-0 font-bold">{{ noReport ? t('report.no_report') : verdict ? t('report.no_synthesis') : t('report.not_ready') }}</p>
        <p v-if="reason" class="small m-0 mt-1">{{ reason }}</p>
      </div>
    </div>
    <div v-if="verdict?.text" class="mt-4 border-t-2 border-line pt-4" :lang="debate.language ?? undefined">
      <h3 class="label mb-2">{{ verdict.decided || debate.imported ? t('report.judge_text') : t('report.computed_text') }}</h3>
      <SafeText :text="verdict.text" />
    </div>
  </section>

  <div v-if="result" class="count-strip mb-6" data-testid="count-strip">
    <button type="button" class="count-cell" @click="emit('openTab', 'claims')">
      <span class="label text-secondary">{{ t('report.claims_heading', { n: allClaims.length }) }}</span>
      <span class="small">
        {{ t('report.claims_summary', claimCounts) }}
      </span>
    </button>
    <button type="button" class="count-cell" @click="emit('openTab', 'evidence')">
      <span class="label text-secondary">{{ t('report.evidence_heading', { n: evidenceCounts.total }) }}</span>
      <span class="small">
        {{ t('report.evidence_summary', evidenceCounts) }}
      </span>
    </button>
  </div>

  <template v-if="result">
    <PositionsSection
      :positions="result.positions ?? []"
      :opening="opening"
      :seat-map="seatMap"
      :claims="allClaims"
      :lang="debate.language"
    />

    <section class="mb-6" aria-labelledby="claim-map-heading" data-testid="claim-map-section">
      <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 id="claim-map-heading" class="label">{{ t('report.claims_heading', { n: allClaims.length }) }}</h2>
        <button type="button" class="btn btn-small" @click="emit('openTab', 'claims')">
          {{ t('report.open_claims_tab') }}
        </button>
      </div>
      <ClaimList
        :claims="allClaims"
        :selected="selectedClaim"
        :lang="debate.language"
        show-stream-link
        @select="(c) => emit('selectClaim', c)"
      />
    </section>

    <section class="mb-6" aria-labelledby="evidence-heading" data-testid="evidence-section">
      <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 id="evidence-heading" class="label">{{ t('report.evidence_heading', { n: result.evidence?.length ?? 0 }) }}</h2>
        <button type="button" class="btn btn-small" @click="emit('openTab', 'evidence')">
          {{ t('report.open_evidence_tab') }}
        </button>
      </div>
      <!-- Of several items a link names on this page, the first on it is brought into view. -->
      <EvidenceTable
        :sources="result.evidence ?? []"
        :seat-map="seatMap"
        :selected="selectedSource"
        :reveal="!selectedClaim"
        @select="emit('selectSource', $event)"
      />
    </section>

    <FindingsSections
      :ws="ws"
      :carried="result.carried ?? []"
      :conceded="concededClaims"
      :unanswered="unansweredClaims"
      :questions="result.openQuestions ?? []"
      :blind-spots="result.blindSpots ?? []"
      :dissent="result.dissent ?? []"
      :seat-map="seatMap"
      :lang="debate.language"
      :host="host"
      :selected-question="selectedQuestion"
      :reveal-questions="!selectedClaim && !selectedSource"
      @select-question="emit('selectQuestion', $event)"
      @follow-up="emit('followUp', $event)"
    />
  </template>

  <section v-else-if="verdict?.blindSpots.length" class="mb-6">
    <h2 class="label mb-2">{{ t('report.blind_spots', { n: verdict.blindSpots.length }) }}</h2>
    <ul class="ml-5 list-disc">
      <li v-for="(spot, i) in verdict.blindSpots" :key="i" class="prose">{{ spot }}</li>
    </ul>
  </section>

  <section v-if="result" class="card mb-6" aria-labelledby="memory-section-heading" data-testid="report-memory-section">
    <div class="mb-2 flex flex-wrap items-center justify-between gap-2">
      <h2 id="memory-section-heading" class="label flex items-center gap-2">
        <component :is="meaning.memory" :size="14" aria-hidden="true" />
        {{ t('report.tab_memory') }}
      </h2>
      <div class="flex flex-wrap items-center gap-2">
        <button type="button" class="btn btn-small" @click="emit('openTab', 'memory')">
          {{ t('memory.open_memory_tab') }}
        </button>
        <button
          v-if="!published && host"
          type="button"
          class="btn btn-small btn-primary"
          :disabled="!online"
          data-testid="publish-memory-btn"
          @click="emit('publish')"
        >
          <component :is="meaning.memory" :size="14" aria-hidden="true" />
          {{ t('memory.publish_action') }}
        </button>
      </div>
    </div>
    <template v-if="published">
      <div class="mb-1 flex flex-wrap items-center gap-2">
        <span class="badge label badge-agreed">{{ t('memory.published_badge') }}</span>
        <span class="small text-secondary">{{ t('memory.published_meta', { name: publisherName, at: absolute(published.at) }) }}</span>
      </div>
      <p class="small m-0">{{ t('memory.published_counts', published.counts) }}</p>
    </template>
    <template v-else>
      <p class="small m-0 font-bold">{{ t('memory.not_published') }}</p>
      <p v-if="!host" class="small m-0 mt-1 text-secondary">{{ t('memory.only_host_publish') }}</p>
    </template>
    <p v-if="recalledCount" class="small m-0 mt-2 text-secondary">
      {{ t('memory.recalled_summary', { n: recalledCount }) }}
    </p>
    <p class="small m-0 mt-2">
      <WorkbenchLink
        :hash="published ? `/w/${encodeURIComponent(ws)}/memory/investigations/${encodeURIComponent(published.investigationId)}` : `/w/${encodeURIComponent(ws)}/memory`"
        :cli="published ? `am investigations recall ${published.investigationId}` : 'am investigations list'"
      />
    </p>
  </section>

  <section class="mb-6" aria-labelledby="method-heading">
    <h2 id="method-heading" class="label mb-2">{{ t('report.method') }}</h2>
    <dl class="method">
      <template v-if="ENDED.includes(debate.status)">
        <dt class="label text-secondary">{{ t('report.how_it_ended') }}</dt>
        <dd class="m-0">{{ ended }}</dd>
      </template>
      <dt class="label text-secondary">{{ t('report.rounds') }}</dt>
      <dd class="m-0">{{ debate.config.rounds ? t('report.rounds_of', { n: debate.round, max: debate.config.rounds }) : debate.round }}</dd>
      <dt class="label text-secondary">{{ t('report.counts') }}</dt>
      <dd class="m-0">{{ t('report.counts_text', counts) }}</dd>
      <template v-if="result?.method">
        <dt class="label text-secondary">{{ t('setup.stages') }}</dt>
        <dd class="m-0" data-testid="method-stages">{{ result.method.stages.map(stageLabel).join(t('common.list_separator')) || '-' }}</dd>
        <dt class="label text-secondary">{{ t('report.method_footers') }}</dt>
        <dd class="m-0">{{ methodFooters ? t('report.method_footers_text', methodFooters) : '-' }}</dd>
        <dt class="label text-secondary">{{ t('setup.web_research') }}</dt>
        <dd class="m-0">{{ result.method.webSearch ? t('common.yes') : t('common.no') }}</dd>
        <dt class="label text-secondary">{{ t('report.method_early_stop') }}</dt>
        <dd class="m-0">{{ result.method.earlyStop ? t('common.yes') : t('common.no') }}</dd>
      </template>
      <dt class="label text-secondary">{{ t('setup.roster') }}</dt>
      <dd class="m-0 flex flex-col gap-1">
        <SeatLine v-for="seat in debate.seats" :key="seat.id" :seat="seat" :letter="letters.get(seat.id)" />
      </dd>
      <template v-if="debate.imported">
        <dt class="label text-secondary">{{ t('debate.imported') }}</dt>
        <dd class="m-0">{{ t('report.imported_text') }}</dd>
      </template>
    </dl>
  </section>

  <section class="border-t-2 border-line pt-4" aria-labelledby="inline-transcript-heading">
    <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
      <h2 id="inline-transcript-heading" class="label">
        {{ t('report.tab_transcript', { n: counts.speeches }) }}
      </h2>
      <div class="flex flex-wrap gap-2">
        <button
          type="button"
          class="btn btn-small"
          :aria-expanded="showTranscript"
          data-testid="toggle-transcript"
          @click="showTranscript = !showTranscript"
        >
          <component :is="showTranscript ? meaning.expand : meaning.collapse" :size="14" aria-hidden="true" />
          {{ showTranscript ? t('report.hide_transcript') : t('report.show_transcript') }}
        </button>
        <button type="button" class="btn btn-small" @click="emit('openTab', 'transcript')">
          {{ t('report.open_transcript_tab') }}
        </button>
      </div>
    </div>
    <Transcript v-if="showTranscript" :entries="entries" :letters="letters" :seats="debate.seats" :lang="debate.language" />
  </section>
</template>

<style scoped>
.statement { font: 700 20px/28px var(--ds-font-heading); overflow-wrap: anywhere; margin: 0; }
.square { display: inline-block; width: 12px; height: 12px; border: 2px solid var(--ds-text-primary); }
.square.on { background: var(--ds-text-primary); }
.warning { display: flex; gap: 12px; padding: 12px 16px; border: 2px solid var(--ds-warning); }
.count-strip { display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); }
.count-cell {
  display: flex; flex-direction: column; gap: 4px; text-align: left; padding: 12px 16px;
  border: 2px solid var(--ds-border-strong); background: var(--ds-bg-surface); color: var(--ds-text-primary); cursor: pointer;
}
.count-cell:hover { background: var(--ds-bg-tertiary); }
.method { display: grid; grid-template-columns: 180px 1fr; gap: 8px 16px; margin: 0; }
@media (max-width: 768px) { .method { grid-template-columns: 1fr; } }
</style>
