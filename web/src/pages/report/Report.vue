<script setup lang="ts">
// One link, one debate (design 30 section 1): `/w/:ws/debates/:id` opens the setup of a draft and the
// room while it is starting, live or paused (design 32 section 7.5), and the report once it has ended
// (section 7.6), with the tabs Report, Claims, Evidence, Transcript, Memory and Lineage
// (`LineageTab.vue`, design 33 section 7.7). Built from `debates.get`,
// `events.list` and `result.get` (`debate-result/1`; `useReportLoad.ts`); imported archives carry
// their verdict in event 1. A link names a speech, a claim, a source or a question in its query
// string, and the report opens on the tab that shows it (design 30 line 183; `reportLink.ts`).
import { DropdownMenuContent, DropdownMenuItem, DropdownMenuPortal, DropdownMenuRoot, DropdownMenuTrigger } from 'reka-ui'
import { storeToRefs } from 'pinia'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { ENDED, type Debate, type Publication } from '../../api/debates'
import ClaimList from '../../components/ClaimList.vue'
import CopyButton from '../../components/CopyButton.vue'
import ErrorBlock from '../../components/ErrorBlock.vue'
import EvidenceTable from '../../components/EvidenceTable.vue'
import { workspaceName } from '../../components/names'
import PageHeader from '../../components/PageHeader.vue'
import SeatLine from '../../components/SeatLine.vue'
import Skeleton from '../../components/Skeleton.vue'
import StatusBadge from '../../components/StatusBadge.vue'
import { claimsFromResult, seatsByLetterFromDebate, seatsByLetterFromResult } from '../../components/ledgerModel'
import { absolute } from '../../format'
import { online } from '../../online'
import { useSession } from '../../stores/session'
import { meaning } from '../../ui/meaning'
import MemoryTab from '../room/MemoryTab.vue'
import { letter } from '../setup/plan'
import FollowUpDialog from './FollowUpDialog.vue'
import LineageTab from './LineageTab.vue'
import PublishDialog from './PublishDialog.vue'
import { fileName, resultMarkdown, transcript, verdict } from './record'
import ReportBody from './ReportBody.vue'
import { type Tab, tabQuery, useReportLink } from './reportLink'
import Transcript from './Transcript.vue'
import { useReportLoad } from './useReportLoad'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { me } = storeToRefs(useSession())
const ws = computed(() => String(route.params.ws))
const id = computed(() => String(route.params.id))
const tab = computed<Tab>(() => {
  const raw = String(route.params.tab || 'report')
  return ['claims', 'evidence', 'transcript', 'memory', 'lineage'].includes(raw) ? (raw as Tab) : 'report'
})
const memberNames = ref(new Map<string, string>())
const publishing = ref(false)
/** The follow-up dialog, and the questions ticked on the report when it is opened on them. */
const following = ref(false)
const picked = ref<string[]>([])
const { debate, parentDebate, events, result, error, workspace, base, load, ensureNames } =
  useReportLoad(ws, id, memberNames)

const ended = computed(() => Boolean(debate.value && ENDED.includes(debate.value.status)))
const host = computed(() =>
  Boolean(debate.value && (debate.value.createdBy === me.value?.userId || workspace.value?.role === 'owner')),
)
const published = computed(() => result.value?.memory?.published ?? null)
/** A debate that failed may have no report to wait for (a runner that never came back). */
const noReport = computed(() => debate.value?.status === 'failed' && !debate.value.imported && !result.value)
const entries = computed(() => (debate.value ? transcript(debate.value, events.value) : []))
const found = computed(() => verdict(result.value, events.value))
const letters = computed(() => {
  const debaters = (debate.value?.seats ?? []).filter((seat) => seat.stance !== 'judge')
  return new Map(debaters.map((seat, i) => [seat.id, letter(i)]))
})
const seatIdByLetter = computed(() => new Map([...letters.value.entries()].map(([sid, l]) => [l, sid])))
const seatMap = computed(() =>
  result.value?.seats?.length
    ? seatsByLetterFromResult(result.value.seats)
    : seatsByLetterFromDebate(debate.value?.seats ?? [], letters.value),
)
const allClaims = computed(() => (result.value ? claimsFromResult(result.value, seatMap.value) : []))
// The claim, the source and the question the link names, and the writes that change them.
const { selectedClaim, selectedSource, selectedQuestion, claimFilter, name, selectSource, selectQuestion, jumpToClaim } =
  useReportLink(router, () => route.query, tab, () => `${base.value}/transcript`, allClaims, entries, seatIdByLetter)
const mdLabel = (key: string) => (key.startsWith('status_') ? t(`debate.${key}`) : t(`report.md_${key}`))
const markdownText = computed(() =>
  debate.value ? resultMarkdown(debate.value, result.value, found.value, entries.value, mdLabel) : '',
)

function openPublish() {
  void ensureNames()
  publishing.value = true
}

function onPublished(pub: Publication) {
  if (result.value) {
    result.value = {
      ...result.value,
      memory: { ...result.value.memory, published: pub },
    }
  }
  if (pub.by && pub.by !== me.value?.userId) void ensureNames()
}

/** The host's follow-up dialog (design 32 section 7.6; I-040): on everything there is to take up,
 * or on the questions ticked on the report alone ("Follow up on the selected"). */
function startFollowUp(selected: string[] = []) {
  if (!debate.value) return
  picked.value = selected
  following.value = true
}

function save(name: string, type: string, text: string) {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([text], { type }))
  link.download = name
  link.click()
  URL.revokeObjectURL(link.href)
}

const print = () => window.print()

function exportAs(kind: 'md' | 'json') {
  const d = debate.value as Debate
  const name = fileName(d.topic, d.endedAt ?? d.createdAt, kind)
  if (kind === 'json') save(name, 'application/json', JSON.stringify({ debate: d, result: result.value, events: events.value }, null, 2))
  else save(name, 'text/markdown', markdownText.value)
}

/** Another tab of the report: its link carries what that tab shows of what the link names. */
function openTab(next: 'claims' | 'evidence' | 'transcript' | 'memory') {
  router.push({ path: `${base.value}/${next}`, query: tabQuery(next, route.query) })
}

watch(id, () => {
  publishing.value = false // what another debate leaves behind is useReportLoad's to clear
}, { immediate: true })
</script>

<template>
  <nav class="small mb-2" :aria-label="t('report.breadcrumb')">
    <RouterLink :to="`/w/${encodeURIComponent(ws)}${ended ? '/archive' : ''}`" class="inline-flex items-center gap-1">
      <component :is="meaning.back" :size="14" aria-hidden="true" />{{ ended ? t('page.archive.title') : t('page.debates.title') }}
    </RouterLink>
  </nav>
  <ErrorBlock v-if="error" :error="error" retry @retry="load" />
  <Skeleton v-if="!debate && !error" :rows="6" @retry="load" />
  <template v-else-if="debate">
    <PageHeader :title="debate.title || debate.topic" :purpose="t('page.report.purpose')" :workspace="workspace ? workspaceName(workspace, t) : undefined">
      <div class="flex flex-wrap items-center gap-2">
        <CopyButton :text="markdownText" :label="t('report.copy_md')" data-testid="copy-markdown" />
        <DropdownMenuRoot>
          <DropdownMenuTrigger class="btn">
            <component :is="meaning.download" :size="16" aria-hidden="true" />{{ t('report.export') }}
          </DropdownMenuTrigger>
          <DropdownMenuPortal>
            <DropdownMenuContent class="menu" align="end" :side-offset="4">
              <DropdownMenuItem class="menu-item" @select="exportAs('md')">{{ t('report.export_md') }}</DropdownMenuItem>
              <DropdownMenuItem class="menu-item" @select="exportAs('json')">{{ t('report.export_json') }}</DropdownMenuItem>
              <DropdownMenuItem class="menu-item" @select="print">{{ t('report.export_print') }}</DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenuPortal>
        </DropdownMenuRoot>
        <!-- The host's to start (design 30 section 6.4, design 32 section 7.6), as Publish is. On the
             Lineage tab the line's own header holds it, so that one button is on the page. -->
        <button
          v-if="host && tab !== 'lineage'"
          type="button"
          class="btn btn-primary"
          :disabled="!online"
          data-testid="start-followup-btn"
          @click="startFollowUp()"
        >
          <component :is="meaning.followUp" :size="16" aria-hidden="true" />{{ t('report.start_followup') }}
        </button>
      </div>
    </PageHeader>
    <div class="mb-4 flex flex-wrap items-center gap-3">
      <StatusBadge :status="debate.status" />
      <span
        v-if="result"
        class="badge label"
        :class="published ? 'badge-agreed' : ''"
        data-testid="memory-status-badge"
      >
        <component :is="meaning.memory" :size="14" aria-hidden="true" />
        {{ published ? t('memory.published_badge') : t('memory.not_published') }}
      </span>
      <span v-if="debate.imported" class="badge label"><component :is="meaning.imported" :size="14" aria-hidden="true" />{{ t('debate.imported') }}</span>
      <span class="label">{{ t(`debate.language_${debate.language ?? 'en'}`) }}</span>
      <span class="small">{{ absolute(debate.endedAt ?? debate.createdAt) }}</span>
    </div>
    <p v-if="debate.fromDebateId" class="small mb-4 flex flex-wrap items-center gap-1" data-testid="lineage-line">
      <component :is="meaning.followUp" :size="14" aria-hidden="true" />
      <span class="text-secondary">{{ t('report.follow_up_of') }}</span>
      <RouterLink :to="`/w/${encodeURIComponent(ws)}/debates/${debate.fromDebateId}/report`">
        {{ parentDebate?.title || parentDebate?.topic || debate.fromDebateId }}
      </RouterLink>
    </p>
    <p v-if="debate.title" class="prose mb-4">{{ debate.topic }}</p>
    <div class="mb-4 flex flex-wrap gap-x-6 gap-y-2">
      <SeatLine v-for="seat in debate.seats" :key="seat.id" :seat="seat" :letter="letters.get(seat.id)" compact />
    </div>
    <div v-if="debate.status !== 'completed'" class="notice mb-4" role="status">
      <component :is="meaning.warning" :size="20" aria-hidden="true" />{{ debate.round ? t('report.partial', { n: debate.round }) : t('report.partial_start') }}
    </div>
    <nav class="tabs" :aria-label="t('report.tabs')">
      <RouterLink :to="{ path: `${base}/report`, query: tabQuery('report', route.query) }" class="tab" :aria-current="tab === 'report' ? 'page' : undefined">{{ t('report.tab_report') }}</RouterLink>
      <RouterLink v-if="result" :to="{ path: `${base}/claims`, query: tabQuery('claims', route.query) }" class="tab" :aria-current="tab === 'claims' ? 'page' : undefined">
        {{ t('report.tab_claims', { n: allClaims.length }) }}
      </RouterLink>
      <RouterLink v-if="result" :to="{ path: `${base}/evidence`, query: tabQuery('evidence', route.query) }" class="tab" :aria-current="tab === 'evidence' ? 'page' : undefined">
        {{ t('report.tab_evidence', { n: result.evidence?.length ?? 0 }) }}
      </RouterLink>
      <RouterLink :to="{ path: `${base}/transcript`, query: tabQuery('transcript', route.query) }" class="tab" :aria-current="tab === 'transcript' ? 'page' : undefined">
        {{ t('report.tab_transcript', { n: entries.filter((e) => e.kind === 'speech').length }) }}
      </RouterLink>
      <RouterLink v-if="result" :to="{ path: `${base}/memory`, query: tabQuery('memory', route.query) }" class="tab" :aria-current="tab === 'memory' ? 'page' : undefined">
        {{ t('report.tab_memory') }}
      </RouterLink>
      <RouterLink :to="{ path: `${base}/lineage`, query: tabQuery('lineage', route.query) }" class="tab" :aria-current="tab === 'lineage' ? 'page' : undefined">
        {{ t('report.tab_lineage') }}
      </RouterLink>
    </nav>
    <ReportBody
      v-if="tab === 'report'"
      :ws="ws"
      :debate="debate"
      :result="result"
      :verdict="found"
      :entries="entries"
      :events="events"
      :letters="letters"
      :host="host"
      :names="memberNames"
      :no-report="noReport"
      :selected-claim="selectedClaim?.label ?? null"
      :selected-source="selectedSource"
      :selected-question="selectedQuestion"
      @open-tab="openTab"
      @select-claim="jumpToClaim"
      @select-source="selectSource"
      @select-question="selectQuestion"
      @publish="openPublish"
      @follow-up="startFollowUp($event)"
    />
    <ClaimList
      v-else-if="tab === 'claims' && result"
      :claims="allClaims"
      :selected="selectedClaim?.label ?? null"
      :lang="debate.language"
      searchable
      show-stream-link
      @select="jumpToClaim"
    />
    <EvidenceTable
      v-else-if="tab === 'evidence' && result"
      :sources="result.evidence ?? []"
      :seat-map="seatMap"
      :selected="selectedSource"
      filterable
      @select="selectSource"
    />
    <MemoryTab
      v-else-if="tab === 'memory' && result"
      :ws="ws"
      :debate="debate"
      :events="events"
      :publication="published"
      :names="memberNames"
      :host="host"
      ended
      @publish="openPublish"
    />
    <LineageTab
      v-else-if="tab === 'lineage'"
      :ws="ws"
      :debate="debate"
      :result="result"
      :events="events"
      :host="host"
      @follow-up="startFollowUp()"
    />
    <Transcript
      v-else
      :entries="entries"
      :letters="letters"
      :seats="debate.seats"
      :claim-filter="claimFilter"
      :lang="debate.language"
      :speech="route.query.speech"
      @clear-claim="name('claim', null)"
    />
    <PublishDialog
      v-if="result"
      v-model:open="publishing"
      :ws="ws"
      :debate="debate"
      :result="result"
      :names="memberNames"
      @published="onPublished"
    />
    <FollowUpDialog
      v-if="host && debate"
      v-model:open="following"
      :ws="ws"
      :debate="debate"
      :result="result"
      :claims="allClaims"
      :seat-map="seatMap"
      :picked="picked"
    />
  </template>
</template>

<style scoped>
.notice { display: flex; gap: 8px; align-items: center; padding: 12px 16px; border: 2px solid var(--ds-warning); }
.tab { display: inline-flex; align-items: center; text-decoration: none; }
.tab[aria-current='page'] { color: var(--ds-text-primary); border-bottom-color: var(--ds-accent); }
@media print {
  nav, .btn { display: none; }
}
</style>
