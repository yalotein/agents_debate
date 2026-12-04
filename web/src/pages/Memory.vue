<script setup lang="ts">
// The workspace memory page (design 30 line 197, design 33 section 7.9; I-039, K:WEB-8): one row per
// debate of the workspace with what it was told from the past (how many earlier debates memory
// recalled into it when it started) and what it added for later ones (who published it, when, and
// the counts), or that it is not in memory yet. It comes from `debates.list`, the whole of it: each
// row says its recall and its publication, so no result document is read for the table, and the
// chips count every debate. The chips All, Published and Not published, and the topic search,
// narrow the rows, 25 to a page. The page edits nothing (the Memory Workbench does). On a row that
// has ended, is not in memory yet and has a result, the host has "Publish to memory": the report's
// dialog (`report/PublishDialog.vue`), on that debate's result. A debate that failed has no result:
// its row has no action and says that no report was written, as its report does.
import { storeToRefs } from 'pinia'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { debates_all, debates_get, ENDED, result_get, type Debate, type ListedDebate, type Publication, type Result } from '../api/debates'
import { ApiError } from '../api/client'
import EmptyState from '../components/EmptyState.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import { loadMemberNames, resolveName, workspaceName } from '../components/names'
import PageHeader from '../components/PageHeader.vue'
import Skeleton from '../components/Skeleton.vue'
import WorkbenchLink from '../components/WorkbenchLink.vue'
import { absolute } from '../format'
import { online } from '../online'
import { useSession } from '../stores/session'
import { meaning } from '../ui/meaning'
import PublishDialog from './report/PublishDialog.vue'

const PAGE = 25
/** The chips: every debate, those in memory, and those that have ended and are not in memory yet. */
const FILTERS = ['all', 'published', 'unpublished'] as const
type Filter = (typeof FILTERS)[number]
const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const session = useSession()
const { me, workspaces } = storeToRefs(session)
const ws = computed(() => String(route.params.ws))
const workspace = computed(() => workspaces.value?.find((item) => item.workspaceId === ws.value))
const items = ref<ListedDebate[] | null>(null) // every debate of the workspace; null until read
const filter = ref<Filter>('all')
const search = ref('')
const error = ref<ApiError | null>(null)
const names = ref(new Map<string, string>()) // who published, by name
let ticket = 0 // only the newest load() fills the table: an older answer can arrive last

async function load() {
  const asked = ++ticket
  error.value = null
  try {
    const known = await session.loadWorkspaces()
    if (asked !== ticket) return
    if (!known.some((item) => item.workspaceId === ws.value)) {
      await router.replace({ path: '/not-found' })
      return
    }
    session.remember(ws.value)
    const all = await debates_all(ws.value, () => asked !== ticket)
    if (asked !== ticket) return
    items.value = all
    // Who published is read only when a row says someone did.
    if (all.some((item) => item.published) && !names.value.size) {
      const loaded = await loadMemberNames(ws.value, me.value, workspace.value?.kind === 'personal')
      if (asked === ticket) names.value = loaded
    }
  } catch (caught) {
    if (asked === ticket) error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
}

const published = (item: ListedDebate) => Boolean(item.published)
/** A debate that has ended and is not in memory yet: it is waiting to be published. */
const waiting = (item: ListedDebate) => ENDED.includes(item.status) && !item.published
const under = (chip: Filter, item: ListedDebate) => chip === 'all' || (chip === 'published' ? published(item) : waiting(item))
const counts = computed(() => {
  const all = items.value ?? []
  return { all: all.length, published: all.filter(published).length, unpublished: all.filter(waiting).length }
})
/** The rows the chip and the search leave: the debate's topic holds the words, as `debates.list`'s `q` reads them. */
const rows = computed(() => {
  const wanted = search.value.trim().toLowerCase()
  return (items.value ?? []).filter((item) => under(filter.value, item) && item.topic.toLowerCase().includes(wanted))
})
const at = ref(0) // which page of rows was asked for
/** The page shown: the one asked for, or the last that has a row (the rows grow shorter under it
 * when a row is published under the chip that waits). */
const page = computed(() => Math.min(at.value, Math.max(0, Math.ceil(rows.value.length / PAGE) - 1)))
const shown = computed(() => rows.value.slice(page.value * PAGE, (page.value + 1) * PAGE))
watch([filter, search], () => (at.value = 0)) // a narrower list is shown from its first row
const clear = () => {
  filter.value = 'all'
  search.value = ''
}

const one = (item: ListedDebate) => `/w/${encodeURIComponent(ws.value)}/debates/${item.id}`
/** The debate's Memory tab: the report's once it has ended, the room's while it runs. */
const memoryTab = (item: ListedDebate) =>
  ENDED.includes(item.status) ? `${one(item)}/memory` : { path: `${one(item)}/room`, query: { view: 'memory' } }
const publisher = (item: ListedDebate) => (item.published ? resolveName(names.value, me.value, item.published.by) : '')

/** A debate that failed and was not imported has no result document, as its report says: the
 * server writes the result only with a debate that completed or was stopped. The list says it by
 * the status, so no result is read to know it. */
const noReport = (item: ListedDebate) => item.status === 'failed' && !item.imported
// The host's "Publish to memory" on a row that is waiting and has a result to publish: the report's
// dialog, on that debate. An imported archive is left out, as on its report, and so is a row whose
// debate has no report.
const host = (item: ListedDebate) => item.createdBy === me.value?.userId || workspace.value?.role === 'owner'
const publishable = (item: ListedDebate) => host(item) && waiting(item) && !item.imported && !noReport(item)
const toPublish = ref<{ debate: Debate; result: Result } | null>(null)
const publishing = ref(false)
const opening = ref<string | null>(null) // the row whose debate and result are on their way
const publishError = ref<ApiError | null>(null)
let openingTicket = 0 // the row clicked last is the one whose dialog opens

async function publish(item: ListedDebate) {
  const asked = ++openingTicket
  opening.value = item.id
  publishError.value = null
  try {
    const [debate, result] = await Promise.all([debates_get(ws.value, item.id), result_get(ws.value, item.id)])
    if (asked !== openingTicket) return
    toPublish.value = { debate, result }
    publishing.value = true
    // The dialog names a publisher; a failed read of the names leaves it the ids.
    const here = ws.value
    if (!names.value.size) {
      void loadMemberNames(here, me.value, workspace.value?.kind === 'personal')
        .then((loaded) => {
          if (ws.value === here) names.value = loaded
        })
        .catch(() => undefined)
    }
  } catch (caught) {
    if (asked === openingTicket) publishError.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  } finally {
    if (asked === openingTicket) opening.value = null
  }
}

/** The dialog published: the row says so at once, with the publication the server stored. */
function onPublished(publication: Publication) {
  const item = items.value?.find((row) => row.id === toPublish.value?.debate.id)
  if (item) item.published = publication
}

watch(ws, () => {
  items.value = null
  filter.value = 'all'
  search.value = ''
  at.value = 0
  names.value = new Map()
  load()
}, { immediate: true })
</script>

<template>
  <PageHeader
    :title="t('page.memory.title')"
    :purpose="t('page.memory.purpose')"
    :workspace="workspace ? workspaceName(workspace, t) : undefined"
  >
    <p class="small m-0">
      <WorkbenchLink :hash="`/w/${encodeURIComponent(ws)}/memory`" cli="am investigations list" />
    </p>
  </PageHeader>
  <ErrorBlock v-if="error" :error="error" retry @retry="load()" />
  <Skeleton v-else-if="!items" :rows="6" @retry="load()" />
  <template v-else>
    <!-- The chips count every debate of the workspace, whatever the search; with it they narrow the rows. -->
    <div class="mb-4 flex flex-wrap items-center gap-2" data-testid="memory-filters">
      <div class="flex max-w-full gap-2 overflow-x-auto pb-1" role="group" :aria-label="t('memory.publication_filter')">
        <button
          v-for="chip in FILTERS"
          :key="chip"
          type="button"
          class="btn btn-small label shrink-0 whitespace-nowrap"
          :aria-pressed="filter === chip"
          :class="{ chosen: filter === chip }"
          :data-testid="`memory-chip-${chip}`"
          @click="filter = chip"
        >
          {{ t(`memory.filter_${chip}`, { n: counts[chip] }) }}
        </button>
      </div>
      <div class="flex w-full sm:ml-auto sm:w-auto" role="search">
        <label class="sr-only" for="memory-search">{{ t('debates.search') }}</label>
        <input
          id="memory-search"
          v-model="search"
          class="input w-full sm:w-auto"
          type="search"
          :maxlength="200"
          :placeholder="t('debates.search')"
          data-testid="memory-search"
        />
      </div>
    </div>
    <!-- A debate whose result could not be read for the dialog: the list stays, the error says why. -->
    <ErrorBlock v-if="publishError" :error="publishError" data-testid="memory-publish-error" />
    <EmptyState
      v-if="!items.length"
      :icon="meaning.memory"
      :title="t('debates.empty_title')"
      :text="t('page.memory.empty_text')"
      data-testid="memory-empty"
    />
    <EmptyState
      v-else-if="!rows.length"
      :icon="meaning.search"
      :title="t('debates.no_match')"
      :text="search.trim() ? t('debates.no_match_q', { q: search.trim() }) : t('debates.no_match_text')"
      data-testid="memory-no-match"
    >
      <button type="button" class="btn" @click="clear">{{ t('debates.clear') }}</button>
    </EmptyState>
    <div v-else class="table-wrap" tabindex="0" role="region" :aria-label="t('page.memory.title')" data-testid="memory-table">
      <table class="data-table">
        <thead>
          <tr>
            <th scope="col" class="label">{{ t('memory.col_debate') }}</th>
            <th scope="col" class="label">{{ t('debates.col_ended') }}</th>
            <th scope="col" class="label">{{ t('memory.col_recalled') }}</th>
            <th scope="col" class="label">{{ t('memory.col_published') }}</th>
            <th><span class="sr-only">{{ t('debates.col_actions') }}</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in shown" :key="item.id" :data-testid="`memory-row-${item.id}`">
            <th scope="row" :data-label="t('memory.col_debate')">
              <RouterLink :to="one(item)" :lang="item.language ?? undefined">{{ item.title || item.topic }}</RouterLink>
            </th>
            <td :data-label="t('debates.col_ended')">{{ item.endedAt ? absolute(item.endedAt, false) : '-' }}</td>
            <!-- How many earlier debates memory recalled into it: a count, "Nothing" for none, and
                 nothing to say for a debate that never started. -->
            <td :data-label="t('memory.col_recalled')" data-testid="memory-recalled">
              <span v-if="item.recalled" :title="t('memory.recalled_summary', { n: item.recalled })">{{ item.recalled }}</span>
              <span v-else-if="item.recalled === 0">{{ t('memory.recalled_none') }}</span>
              <span v-else>-</span>
            </td>
            <td :data-label="t('memory.col_published')" data-testid="memory-published">
              <template v-if="item.published">
                <div>{{ t('memory.published_counts', item.published.counts) }}</div>
                <div class="small text-secondary">{{ t('memory.published_meta', { name: publisher(item), at: absolute(item.published.at, false) }) }}</div>
              </template>
              <span v-else-if="noReport(item)" class="text-secondary">{{ t('report.no_report') }}</span>
              <span v-else-if="ENDED.includes(item.status)" class="text-secondary">{{ t('memory.not_published') }}</span>
              <span v-else class="text-secondary">{{ t('ledger.memory_publish_later') }}</span>
            </td>
            <td :data-label="t('debates.col_actions')">
              <div class="flex flex-col items-start gap-2">
                <RouterLink v-if="item.status !== 'draft'" :to="memoryTab(item)" data-testid="memory-open">{{ t('memory.open_memory_tab') }}</RouterLink>
                <button
                  v-if="publishable(item)"
                  type="button"
                  class="btn btn-small"
                  :disabled="!online || opening !== null"
                  :aria-busy="opening === item.id"
                  data-testid="memory-publish"
                  @click="publish(item)"
                >
                  <component :is="meaning.memory" :size="14" aria-hidden="true" />{{ t('memory.publish_action') }}
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-if="rows.length > PAGE" class="mt-4 flex flex-wrap items-center justify-between gap-2">
      <span class="small text-secondary">{{ t('debates.rows', { from: page * PAGE + 1, to: page * PAGE + shown.length }) }}</span>
      <span class="flex gap-2">
        <button type="button" class="btn" :disabled="!page" data-testid="memory-previous" @click="at -= 1">{{ t('debates.previous') }}</button>
        <button type="button" class="btn" :disabled="(page + 1) * PAGE >= rows.length" data-testid="memory-next" @click="at += 1">{{ t('debates.next') }}</button>
      </span>
    </div>
    <PublishDialog
      v-if="toPublish"
      v-model:open="publishing"
      :ws="ws"
      :debate="toPublish.debate"
      :result="toPublish.result"
      :names="names"
      @published="onPublished"
    />
  </template>
</template>

<style scoped>
/* The chip that is chosen is inverse, as a switch's chosen segment is (base.css). */
.chosen { background: var(--ds-text-primary); color: var(--ds-bg); border-color: var(--ds-text-primary); }
</style>
