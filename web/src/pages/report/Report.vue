<script setup lang="ts">
// One link, one debate (design 30 section 1): `/w/:ws/debates/:id` opens the setup of a draft and the
// report otherwise (design 32 section 7.6), with the tabs Report and Transcript. The report is built
// from `debates.get`, `events.list` and `result.get`; an imported archive (rulings F29, F30) carries
// its verdict in its first event. Until the room (row 6.3) exists, a debate that has not ended shows
// its transcript so far and refreshes every 15 seconds.
import { DropdownMenuContent, DropdownMenuItem, DropdownMenuPortal, DropdownMenuRoot, DropdownMenuTrigger } from 'reka-ui'
import { storeToRefs } from 'pinia'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '../../api/client'
import { debates_get, ENDED, events_list, result_get, type Debate, type DebateEvent, type Result } from '../../api/debates'
import ErrorBlock from '../../components/ErrorBlock.vue'
import { workspaceName } from '../../components/names'
import PageHeader from '../../components/PageHeader.vue'
import SeatLine from '../../components/SeatLine.vue'
import Skeleton from '../../components/Skeleton.vue'
import StatusBadge from '../../components/StatusBadge.vue'
import { absolute } from '../../format'
import { useSession } from '../../stores/session'
import { meaning } from '../../ui/meaning'
import { letter } from '../setup/plan'
import { fileName, toMarkdown, transcript, verdict } from './record'
import ReportBody from './ReportBody.vue'
import Transcript from './Transcript.vue'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const session = useSession()
const { workspaces } = storeToRefs(session)
const ws = computed(() => String(route.params.ws))
const id = computed(() => String(route.params.id))
const tab = computed(() => (route.params.tab === 'transcript' ? 'transcript' : 'report'))
const workspace = computed(() => workspaces.value?.find((item) => item.workspaceId === ws.value))
const debate = ref<Debate | null>(null)
const events = ref<DebateEvent[]>([])
const result = ref<Result | null>(null)
const error = ref<ApiError | null>(null)
const ended = computed(() => Boolean(debate.value && ENDED.includes(debate.value.status)))
const entries = computed(() => (debate.value ? transcript(debate.value, events.value) : []))
const found = computed(() => verdict(result.value, events.value))
const letters = computed(() => {
  const debaters = (debate.value?.seats ?? []).filter((seat) => seat.stance !== 'judge')
  return new Map(debaters.map((seat, i) => [seat.id, letter(i)]))
})
const base = computed(() => `/w/${encodeURIComponent(ws.value)}/debates/${id.value}`)

async function more() {
  let after = events.value.at(-1)?.seq ?? 0
  for (;;) {
    const page = await events_list(ws.value, id.value, after)
    events.value.push(...page.items)
    after = page.items.at(-1)?.seq ?? after
    if (!page.items.length || after >= page.lastSeq) return
  }
}

async function load() {
  error.value = null
  try {
    const known = await session.loadWorkspaces()
    if (!known.some((item) => item.workspaceId === ws.value)) return router.replace('/not-found')
    const found = await debates_get(ws.value, id.value)
    if (found.status === 'draft') return router.replace(`${base.value}/setup/review`)
    debate.value = found
    await more()
    if (ENDED.includes(found.status) && !found.imported && !result.value) {
      result.value = await result_get(ws.value, id.value).catch((caught) => {
        if (caught instanceof ApiError && caught.code === 'RESULT_NOT_READY') return null
        throw caught
      })
    }
  } catch (caught) {
    if (caught instanceof ApiError && caught.code === 'NOT_FOUND') return router.replace('/not-found')
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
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
  else save(name, 'text/markdown', toMarkdown(d, found.value, entries.value, (key) => (key.startsWith('status_') ? t(`debate.${key}`) : t(`report.md_${key}`))))
}

watch(id, () => {
  debate.value = null
  events.value = []
  result.value = null
  load()
}, { immediate: true })
const timer = setInterval(() => {
  if (debate.value && !ended.value && document.visibilityState === 'visible') load()
}, 15000)
onBeforeUnmount(() => clearInterval(timer))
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
    </PageHeader>
    <div class="mb-4 flex flex-wrap items-center gap-3">
      <StatusBadge :status="debate.status" />
      <span v-if="debate.imported" class="badge label"><component :is="meaning.imported" :size="14" aria-hidden="true" />{{ t('debate.imported') }}</span>
      <span class="label">{{ t(`debate.language_${debate.language ?? 'en'}`) }}</span>
      <span class="small">{{ absolute(debate.endedAt ?? debate.createdAt) }}</span>
    </div>
    <p v-if="debate.title" class="prose mb-4">{{ debate.topic }}</p>
    <div class="mb-4 flex flex-wrap gap-x-6 gap-y-2">
      <SeatLine v-for="seat in debate.seats" :key="seat.id" :seat="seat" :letter="letters.get(seat.id)" compact />
    </div>
    <div v-if="!ended" class="notice mb-4" role="status">
      <component :is="meaning.status_running" :size="20" aria-hidden="true" />{{ t('report.running') }}
    </div>
    <div v-else-if="debate.status !== 'completed'" class="notice mb-4" role="status">
      <component :is="meaning.warning" :size="20" aria-hidden="true" />{{ debate.round ? t('report.partial', { n: debate.round }) : t('report.partial_start') }}
    </div>
    <nav class="tabs" :aria-label="t('report.tabs')">
      <RouterLink :to="`${base}/report`" class="tab" :aria-current="tab === 'report' ? 'page' : undefined">{{ t('report.tab_report') }}</RouterLink>
      <RouterLink :to="`${base}/transcript`" class="tab" :aria-current="tab === 'transcript' ? 'page' : undefined">
        {{ t('report.tab_transcript', { n: entries.filter((e) => e.kind === 'speech').length }) }}
      </RouterLink>
    </nav>
    <ReportBody v-if="tab === 'report'" :debate="debate" :verdict="ended ? found : null" :entries="entries" :letters="letters" />
    <Transcript v-else :entries="entries" :letters="letters" :seats="debate.seats" />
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
