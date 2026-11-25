<script setup lang="ts">
// One link, one debate (design 30 section 1): `/w/:ws/debates/:id` opens the setup of a draft and the
// room while it is starting, live or paused (design 32 section 7.5), and the report once it has ended
// (section 7.6), with the tabs Report, Claims, Evidence, Transcript, Memory and Lineage
// (`LineageTab.vue`, design 33 section 7.7). Built from `debates.get`,
// `events.list` and `result.get` (`debate-result/1`); imported archives carry their verdict in
// event 1. A link names a speech, a claim, a source or a question in its query string, and the
// report opens on the tab that shows it (design 30 line 183; `reportLink.ts`).
import { DropdownMenuContent, DropdownMenuItem, DropdownMenuPortal, DropdownMenuRoot, DropdownMenuTrigger } from 'reka-ui'
import { storeToRefs } from 'pinia'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '../../api/client'
import {
  debates_get,
  ENDED,
  events_list,
  events_stream,
  result_get,
  type Debate,
  type DebateEvent,
  type Publication,
  type Result,
} from '../../api/debates'
import ClaimList from '../../components/ClaimList.vue'
import CopyButton from '../../components/CopyButton.vue'
import ErrorBlock from '../../components/ErrorBlock.vue'
import EvidenceTable from '../../components/EvidenceTable.vue'
import { loadMemberNames, workspaceName } from '../../components/names'
import PageHeader from '../../components/PageHeader.vue'
import SeatLine from '../../components/SeatLine.vue'
import Skeleton from '../../components/Skeleton.vue'
import StatusBadge from '../../components/StatusBadge.vue'
import { claimsFromResult, seatsByLetterFromDebate, seatsByLetterFromResult } from '../../components/ledgerModel'
import { absolute } from '../../format'
import { online } from '../../online'
import { BACKOFF, lostAccess } from '../room/reconnect'
import { useSession } from '../../stores/session'
import { meaning } from '../../ui/meaning'
import MemoryTab from '../room/MemoryTab.vue'
import { letter } from '../setup/plan'
import FollowUpDialog from './FollowUpDialog.vue'
import LineageTab from './LineageTab.vue'
import PublishDialog from './PublishDialog.vue'
import { fileName, resultMarkdown, transcript, verdict } from './record'
import ReportBody from './ReportBody.vue'
import { opensOn, type Tab, tabQuery, useReportLink } from './reportLink'
import Transcript from './Transcript.vue'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const session = useSession()
const { me, workspaces } = storeToRefs(session)
const ws = computed(() => String(route.params.ws))
const id = computed(() => String(route.params.id))
const tab = computed<Tab>(() => {
  const raw = String(route.params.tab || 'report')
  return ['claims', 'evidence', 'transcript', 'memory', 'lineage'].includes(raw) ? (raw as Tab) : 'report'
})
const workspace = computed(() => workspaces.value?.find((item) => item.workspaceId === ws.value))
const debate = ref<Debate | null>(null)
const parentDebate = ref<Debate | null>(null)
const events = ref<DebateEvent[]>([])
const result = ref<Result | null>(null)
const error = ref<ApiError | null>(null)
const publishing = ref(false)
/** The follow-up dialog, and the questions ticked on the report when it is opened on them. */
const following = ref(false)
const picked = ref<string[]>([])
const memberNames = ref(new Map<string, string>())
let loadTicket = 0
let stopStream: (() => void) | null = null
let retryTimer: ReturnType<typeof setTimeout> | undefined
let retries = 0
let scheduleRetry: () => void = () => undefined

function stopWatching() {
  clearTimeout(retryTimer)
  retryTimer = undefined
  stopStream?.()
  stopStream = null
}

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
const base = computed(() => `/w/${encodeURIComponent(ws.value)}/debates/${id.value}`)
const mdLabel = (key: string) => (key.startsWith('status_') ? t(`debate.${key}`) : t(`report.md_${key}`))
const markdownText = computed(() =>
  debate.value ? resultMarkdown(debate.value, result.value, found.value, entries.value, mdLabel) : '',
)
// The claim, the source and the question the link names, and the writes that change them.
const { selectedClaim, selectedSource, selectedQuestion, claimFilter, name, selectSource, selectQuestion, jumpToClaim } =
  useReportLink(router, () => route.query, tab, () => `${base.value}/transcript`, allClaims, entries, seatIdByLetter)

async function more(mine: number, targetWs: string, targetId: string) {
  let after = events.value.at(-1)?.seq ?? 0
  for (;;) {
    const page = await events_list(targetWs, targetId, after)
    if (mine !== loadTicket) return // another debate was opened while this page was read
    events.value.push(...page.items)
    after = page.items.at(-1)?.seq ?? after
    if (!page.items.length || after >= page.lastSeq) return
  }
}

async function ensureNames() {
  if (memberNames.value.size > 0) return
  const personal = workspace.value?.kind === 'personal'
  memberNames.value = await loadMemberNames(ws.value, me.value, personal)
}

async function fetchResult(mine: number, targetWs: string, targetId: string): Promise<boolean> {
  const ready = await result_get(targetWs, targetId).catch((caught) => {
    if (caught instanceof ApiError && caught.code === 'RESULT_NOT_READY') return null
    throw caught
  })
  if (mine !== loadTicket || !ready) return false
  result.value = ready
  stopWatching()
  const pubBy = ready.memory?.published?.by
  if (pubBy && pubBy !== me.value?.userId) void ensureNames()
  return true
}

function watchResult(mine: number, targetWs: string, targetId: string) {
  stopWatching()
  if (mine !== loadTicket || result.value) return
  scheduleRetry = () => {
    clearTimeout(retryTimer)
    const seconds = BACKOFF[Math.min(retries, BACKOFF.length - 1)]
    retries += 1
    retryTimer = setTimeout(() => {
      if (mine !== loadTicket || result.value) return
      void refreshReady(mine, targetWs, targetId)
    }, seconds * 1000)
  }
  const after = events.value.at(-1)?.seq ?? 0
  stopStream = events_stream(targetWs, targetId, after, {
    event: (ev) => {
      if (mine !== loadTicket) return
      const last = events.value.at(-1)?.seq ?? 0
      if (ev.seq > last) events.value.push(ev)
      if (ev.type === 'result.ready' || ev.type === 'debate.completed') {
        void refreshReady(mine, targetWs, targetId)
      }
    },
    frame: () => undefined,
    open: () => {
      retries = 0 // the server answered: a later drop starts the back-off over
      if (mine === loadTicket && !result.value) void refreshReady(mine, targetWs, targetId)
    },
    drop: () => {
      stopStream = null // gone: with no result yet, the retry listens again (refreshReady)
      if (mine === loadTicket && !result.value) scheduleRetry()
    },
  })
}

/** The result again while it is waited for. With no stream left and still no result, the wait
 * starts again on the back-off; a refusal of the reader ends it at the page's error block. */
async function refreshReady(mine: number, targetWs: string, targetId: string) {
  try {
    const done = await fetchResult(mine, targetWs, targetId)
    if (mine !== loadTicket) return
    if (!done) {
      // not ready yet: the code below listens again when no stream is left
    } else {
      const updated = await debates_get(targetWs, targetId).catch(() => null)
      if (mine === loadTicket && updated) debate.value = updated
      return
    }
  } catch (caught) {
    if (mine !== loadTicket) return
    if (caught instanceof ApiError && (caught.status === 401 || lostAccess(caught))) {
      stopWatching()
      error.value = caught
      return
    }
    // Any other failure while waiting for result.ready: the next attempt picks it up.
  }
  if (mine !== loadTicket || result.value || stopStream) return
  watchResult(mine, targetWs, targetId)
}

async function load() {
  stopWatching()
  const mine = ++loadTicket
  const targetWs = ws.value
  const targetId = id.value
  error.value = null
  try {
    const known = await session.loadWorkspaces()
    if (mine !== loadTicket) return
    if (!known.some((item) => item.workspaceId === targetWs)) return router.replace('/not-found')
    const foundDebate = await debates_get(targetWs, targetId)
    if (mine !== loadTicket) return
    if (foundDebate.status === 'draft') return router.replace(`${base.value}/setup/review`)
    // Not over yet: the room, with what the link names.
    if (!ENDED.includes(foundDebate.status)) return router.replace({ path: `${base.value}/room`, query: route.query })
    // A link that left the tab out opens on the tab that shows what it names (a speech or a claim in
    // the transcript, a source in the evidence table), and the load goes on under the new address.
    const opens = opensOn(route.query, route.params.tab)
    if (opens) await router.replace({ path: `${base.value}/${opens}`, query: route.query })
    if (mine !== loadTicket) return
    debate.value = foundDebate
    if (foundDebate.fromDebateId) {
      void debates_get(targetWs, foundDebate.fromDebateId)
        .then((parent) => {
          if (mine === loadTicket) parentDebate.value = parent
        })
        .catch(() => undefined)
    }
    await more(mine, targetWs, targetId)
    if (mine !== loadTicket) return
    if (ENDED.includes(foundDebate.status) && !foundDebate.imported && !result.value) {
      const done = await fetchResult(mine, targetWs, targetId)
      if (mine !== loadTicket) return
      // A debate that failed may have no report: the page then says so, and holds no stream open.
      if (!done && foundDebate.status !== 'failed') watchResult(mine, targetWs, targetId)
    }
  } catch (caught) {
    if (mine !== loadTicket) return
    if (caught instanceof ApiError && caught.code === 'NOT_FOUND') return router.replace('/not-found')
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
}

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
  stopWatching()
  debate.value = null
  parentDebate.value = null
  events.value = []
  result.value = null
  publishing.value = false
  load()
}, { immediate: true })

onBeforeUnmount(() => {
  loadTicket++
  stopWatching()
})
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
