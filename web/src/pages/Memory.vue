<script setup lang="ts">
// The workspace memory page (design 30 line 197, design 33 section 7.9; I-039): one row per debate
// of the workspace with what it was told from the past (how many earlier debates memory recalled
// into it when it started) and what it added for later ones (who published it, when, and the
// counts), or that it is not in memory yet. It comes from `debates.list`, a page at a time by its
// cursor: each row says its recall and its publication, so no result document is read. The page
// shows and links. It edits nothing (the Memory Workbench does) and publishes nothing (the
// debate's report does).
import { storeToRefs } from 'pinia'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { debates_list, ENDED, type ListedDebate } from '../api/debates'
import { ApiError } from '../api/client'
import EmptyState from '../components/EmptyState.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import { loadMemberNames, resolveName, workspaceName } from '../components/names'
import PageHeader from '../components/PageHeader.vue'
import Skeleton from '../components/Skeleton.vue'
import WorkbenchLink from '../components/WorkbenchLink.vue'
import { absolute } from '../format'
import { useSession } from '../stores/session'
import { meaning } from '../ui/meaning'

const PAGE = 25
const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const session = useSession()
const { me, workspaces } = storeToRefs(session)
const ws = computed(() => String(route.params.ws))
const workspace = computed(() => workspaces.value?.find((item) => item.workspaceId === ws.value))
const items = ref<ListedDebate[] | null>(null)
const next = ref<string | null>(null)
const seen = ref<string[]>([]) // the cursors of the pages before this one, for Previous
const cursor = ref<string | undefined>()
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
    const page = await debates_list(ws.value, { limit: PAGE, cursor: cursor.value })
    if (asked !== ticket) return
    items.value = page.items
    next.value = page.nextCursor
    // Who published is read only when a row says someone did.
    if (page.items.some((item) => item.published) && !names.value.size) {
      const loaded = await loadMemberNames(ws.value, me.value, workspace.value?.kind === 'personal')
      if (asked === ticket) names.value = loaded
    }
  } catch (caught) {
    if (asked === ticket) error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
}

function page(forward: boolean) {
  if (forward) {
    seen.value.push(cursor.value ?? '')
    cursor.value = next.value ?? undefined
  } else cursor.value = seen.value.pop() || undefined
  load()
}

const one = (item: ListedDebate) => `/w/${encodeURIComponent(ws.value)}/debates/${item.id}`
/** The debate's Memory tab: the report's once it has ended, the room's while it runs. */
const memoryTab = (item: ListedDebate) =>
  ENDED.includes(item.status) ? `${one(item)}/memory` : { path: `${one(item)}/room`, query: { view: 'memory' } }
const publisher = (item: ListedDebate) => (item.published ? resolveName(names.value, me.value, item.published.by) : '')

watch(ws, () => {
  items.value = null
  seen.value = []
  cursor.value = undefined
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
  <EmptyState
    v-else-if="!items.length"
    :icon="meaning.memory"
    :title="t('debates.empty_title')"
    :text="t('page.memory.empty_text')"
    data-testid="memory-empty"
  />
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
        <tr v-for="item in items" :key="item.id" :data-testid="`memory-row-${item.id}`">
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
            <span v-else-if="ENDED.includes(item.status)" class="text-secondary">{{ t('memory.not_published') }}</span>
            <span v-else class="text-secondary">{{ t('ledger.memory_publish_later') }}</span>
          </td>
          <td :data-label="t('debates.col_actions')">
            <RouterLink v-if="item.status !== 'draft'" :to="memoryTab(item)" data-testid="memory-open">{{ t('memory.open_memory_tab') }}</RouterLink>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
  <div v-if="items && (next || seen.length)" class="mt-4 flex flex-wrap items-center justify-between gap-2">
    <span class="small text-secondary">{{ t('debates.rows', { from: seen.length * PAGE + 1, to: seen.length * PAGE + items.length }) }}</span>
    <span class="flex gap-2">
      <button type="button" class="btn" :disabled="!seen.length" @click="page(false)">{{ t('debates.previous') }}</button>
      <button type="button" class="btn" :disabled="!next" @click="page(true)">{{ t('debates.next') }}</button>
    </span>
  </div>
</template>
