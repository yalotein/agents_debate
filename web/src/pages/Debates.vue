<script setup lang="ts">
// The workspace home (design 32 section 7.3) and the archive (design 33 section 7.8): one list of
// `debates.list`, 25 rows a page by cursor, one status chip at a time, the topic search `q` and
// Mine or All, all kept in the query string so a filtered list can be shared. The home adds the
// LIVE NOW band and the question box; the archive is the same list for the ended debates only, one
// status at a time and finished first. A debate made from an old JSON archive is marked "Imported"
// (ruling F30).
import { storeToRefs } from 'pinia'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '../api/client'
import { debates_delete, debates_list, ENDED, type ListedDebate, type Status } from '../api/debates'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import EmptyState from '../components/EmptyState.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import { workspaceName } from '../components/names'
import PageHeader from '../components/PageHeader.vue'
import Skeleton from '../components/Skeleton.vue'
import StatusBadge from '../components/StatusBadge.vue'
import { absolute, when } from '../format'
import { online } from '../online'
import { useSession } from '../stores/session'
import { toast } from '../toast'
import { meaning } from '../ui/meaning'
import LiveNow from './LiveNow.vue'

const PAGE = 25
const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const session = useSession()
const { me, workspaces } = storeToRefs(session)
const archive = computed(() => route.meta.archive === true)
const ws = computed(() => String(route.params.ws))
const workspace = computed(() => workspaces.value?.find((item) => item.workspaceId === ws.value))
const chips = computed<(Status | '')[]>(() =>
  archive.value ? [...ENDED] : ['', 'running', 'paused', 'draft', 'completed', 'stopped', 'failed'],
)
// The archive is ended-only (design 33 section 7.8): whatever the address asks for, it lists one
// ended status at a time, FINISHED first, and never a draft or a live debate.
const status = computed<Status | ''>(() => {
  const asked = route.query.status as Status | undefined
  if (archive.value) return asked && ENDED.includes(asked) ? asked : 'completed'
  return asked ?? ''
})
const q = computed(() => (typeof route.query.q === 'string' ? route.query.q : ''))
const mine = computed(() => route.query.mine === '1')
// A status the archive always asks for is no filter: only the search, Mine or a later page can leave
// its list empty by the reader's own choice.
const filtered = computed(() => Boolean(q.value || mine.value || (!archive.value && route.query.status)))
const items = ref<ListedDebate[] | null>(null)
const next = ref<string | null>(null)
const seen = ref<string[]>([]) // the cursors of the pages before this one, for Previous
const cursor = ref<string | undefined>()
const error = ref<ApiError | null>(null)
const search = ref(q.value)
const question = ref('')
const removing = ref<ListedDebate | null>(null)
const live = ref<InstanceType<typeof LiveNow>>()

const host = (item: ListedDebate) => item.createdBy === me.value?.userId || workspace.value?.role === 'owner'
const deletable = (item: ListedDebate) => host(item) && (item.status === 'draft' || ENDED.includes(item.status))
const open = (item: ListedDebate) => `/w/${encodeURIComponent(ws.value)}/debates/${item.id}`
/** Seats by kind in the design's words (design 32 section 7.3, "1 LOCAL 1 REMOTE 1 HUMAN"); the judge,
 * which `seats_by_kind` counts too, is left out. */
const seats = (item: ListedDebate) => {
  // The map's keys are the server's words (`claude_code`), which the client may also have camel-cased.
  const kinds: Record<string, number> = item.seatsByKind ?? {}
  const count = (kind: string) => kinds[kind] ?? kinds[kind.replace(/_([a-z0-9])/g, (_, c: string) => c.toUpperCase())] ?? 0
  const groups = [
    ['local', count('claude_code') + count('codex')],
    ['remote', count('connected') + count('a2a')],
    ['human', count('human')],
  ] as const
  return groups
    .filter(([, n]) => n)
    .map(([kind, n]) => t(`debates.seat_${kind}`, { n }))
    .join(' ')
}
// A draft has planned rounds and none played: no round to show.
const round = (item: ListedDebate) => (item.rounds && item.round ? t('debates.round_of', { n: item.round, max: item.rounds }) : '-')
/** The time the list's column prints. The list carries no updated time, where the design's column says
 * UPDATED (design 32 section 7.3), so the header names what is printed: the archive's ended time, else
 * when the debate was created. */
const dated = (item: ListedDebate) => (archive.value && item.endedAt) || item.createdAt

let ticket = 0 // only the newest load() fills the list: an older answer can arrive last

async function load(quiet = false) {
  const asked = ++ticket
  if (!quiet) error.value = null
  try {
    const known = await session.loadWorkspaces()
    if (!known.some((item) => item.workspaceId === ws.value)) {
      await router.replace({ path: '/not-found' })
      return
    }
    session.remember(ws.value)
    const query = { status: status.value || undefined, q: q.value || undefined, mine: mine.value, limit: PAGE, cursor: cursor.value }
    const [page] = await Promise.all([debates_list(ws.value, query), archive.value ? null : live.value?.load()])
    if (asked !== ticket) return
    items.value = page.items
    next.value = page.nextCursor
  } catch (caught) {
    if (!quiet && asked === ticket) error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
}

function filter(change: Record<string, string | undefined>) {
  router.replace({ query: { ...route.query, ...change } })
}

function page(forward: boolean) {
  if (forward) {
    seen.value.push(cursor.value ?? '')
    cursor.value = next.value ?? undefined
  } else cursor.value = seen.value.pop() || undefined
  load()
}

function start() {
  const topic = question.value.trim()
  router.push({ path: `/w/${encodeURIComponent(ws.value)}/debates/new`, query: topic ? { topic } : {} })
}

async function remove() {
  const item = removing.value as ListedDebate
  await debates_delete(ws.value, item.id)
  toast(t('debates.deleted', { topic: item.title || item.topic }))
  await load()
}

watch([ws, () => route.query, archive], () => {
  items.value = null
  seen.value = []
  cursor.value = undefined
  search.value = q.value
  load()
}, { immediate: true })

// Live rows and the band refresh every 15 seconds while the page is seen, and on focus (7.3).
// shortcut: this is polling; move to a workspace event stream if polling becomes a cost.
const refresh = () => document.visibilityState === 'visible' && online.value && load(true)
const timer = setInterval(refresh, 15000)
window.addEventListener('focus', refresh)
onBeforeUnmount(() => {
  clearInterval(timer)
  window.removeEventListener('focus', refresh)
})
</script>

<template>
  <PageHeader
    :title="archive ? t('page.archive.title') : t('page.debates.title')"
    :purpose="archive ? t('page.archive.purpose') : t('page.debates.purpose')"
    :workspace="workspace ? workspaceName(workspace, t) : undefined"
  />
  <form v-if="!archive" class="mb-8 flex flex-col gap-2 sm:flex-row" @submit.prevent="start">
    <label class="sr-only" for="question">{{ t('debates.question') }}</label>
    <input id="question" v-model="question" class="input flex-1" :maxlength="2000" :placeholder="t('debates.question')" />
    <button type="submit" class="btn btn-primary" :disabled="!online">
      <component :is="meaning.add" :size="16" aria-hidden="true" />{{ t('debates.new') }}
    </button>
  </form>
  <LiveNow v-if="!archive" ref="live" :ws="ws" />

  <h2 v-if="!archive" class="label mb-3">{{ t('page.debates.title') }}</h2>
  <div class="mb-4 flex flex-wrap items-center gap-2">
    <div class="flex max-w-full gap-2 overflow-x-auto pb-1" role="group" :aria-label="t('debates.status_filter')">
      <button
        v-for="chip in chips"
        :key="chip"
        type="button"
        class="btn btn-small label shrink-0 whitespace-nowrap"
        :aria-pressed="status === chip"
        :class="{ chosen: status === chip }"
        @click="filter({ status: chip || undefined })"
      >
        {{ chip ? t(`debate.status_${chip}`) : t('debates.all') }}
      </button>
    </div>
    <form class="ml-auto flex gap-2" role="search" @submit.prevent="filter({ q: search.trim() || undefined })">
      <label class="sr-only" for="search">{{ t('debates.search') }}</label>
      <input id="search" v-model="search" class="input" type="search" :maxlength="200" :placeholder="t('debates.search')" />
      <button type="submit" class="btn" :aria-label="t('debates.search')">
        <component :is="meaning.search" :size="16" aria-hidden="true" />
      </button>
    </form>
    <div class="segmented" role="group" :aria-label="t('debates.whose')">
      <button type="button" :aria-pressed="!mine" @click="filter({ mine: undefined })">{{ t('debates.all') }}</button>
      <button type="button" :aria-pressed="mine" @click="filter({ mine: '1' })">{{ t('debates.mine') }}</button>
    </div>
  </div>

  <ErrorBlock v-if="error" :error="error" retry @retry="load()" />
  <Skeleton v-if="!items && !error" :rows="8" @retry="load()" />
  <!-- The archive says which of its statuses it found nothing under: with only a stopped debate in
       the workspace, "No finished debates yet" is true and "No ended debates yet" is not. -->
  <EmptyState
    v-else-if="items && !items.length && (filtered || cursor)"
    :icon="meaning.search"
    :title="archive ? t(`debates.archive_no_match_${status}`) : t('debates.no_match')"
    :text="q ? t('debates.no_match_q', { q }) : t('debates.no_match_text')"
  >
    <button type="button" class="btn" @click="router.replace({ query: {} })">{{ t('debates.clear') }}</button>
  </EmptyState>
  <EmptyState
    v-else-if="items && !items.length"
    :icon="meaning.debates"
    :title="archive ? t(`debates.archive_empty_${status}`) : t('debates.empty_title')"
    :text="archive ? t(`debates.archive_empty_text_${status}`) : t('debates.empty_text')"
  >
    <button v-if="!archive" type="button" class="btn btn-primary" :disabled="!online" @click="start">{{ t('debates.new') }}</button>
  </EmptyState>
  <table v-else-if="items" class="table">
    <thead>
      <tr>
        <th class="label">{{ t('debates.col_status') }}</th>
        <th class="label">{{ t('debates.col_topic') }}</th>
        <th class="label">{{ t('debates.col_seats') }}</th>
        <th class="label">{{ t('debates.col_round') }}</th>
        <th class="label">{{ t('debates.col_language') }}</th>
        <th class="label">{{ archive ? t('debates.col_ended') : t('debates.col_created') }}</th>
        <th><span class="sr-only">{{ t('debates.col_actions') }}</span></th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="item in items" :key="item.id">
        <td><StatusBadge :status="item.status" /></td>
        <td class="topic">
          <RouterLink :to="open(item)">{{ item.title || item.topic }}</RouterLink>
          <span v-if="item.fromDebateId" class="badge label ml-2" data-testid="followup-badge">
            <component :is="meaning.followUp" :size="14" aria-hidden="true" />{{ t('debate.follow_up') }}
          </span>
          <span v-if="item.imported" class="badge label ml-2">
            <component :is="meaning.imported" :size="14" aria-hidden="true" />{{ t('debate.imported') }}
          </span>
          <p v-if="item.title" class="small text-secondary">{{ item.topic }}</p>
        </td>
        <td class="label" data-testid="seats">{{ seats(item) || '-' }}</td>
        <td class="label" data-testid="round">{{ round(item) }}</td>
        <td class="label">{{ item.language ? t(`debate.language_${item.language}`) : '-' }}</td>
        <!-- The cell's time as the other pages draw one (design 31 section 4.14 rule 14): the server's
             timestamp in `datetime`, the formatted absolute time in the tooltip, relative under 24 hours.
             It is drawn again each time the list is read (every 15 seconds while the page is seen). -->
        <td class="small">
          <time :datetime="dated(item)" :title="absolute(dated(item))">{{ when(dated(item)) }}</time>
        </td>
        <td class="text-right">
          <button v-if="deletable(item)" type="button" class="btn btn-small btn-danger" :disabled="!online" @click="removing = item">
            <component :is="meaning.remove" :size="14" aria-hidden="true" />{{ t('debates.delete') }}
          </button>
        </td>
      </tr>
    </tbody>
  </table>
  <div v-if="items && (next || seen.length)" class="mt-4 flex items-center justify-between gap-2">
    <span class="small text-secondary">{{ t('debates.rows', { from: seen.length * PAGE + 1, to: seen.length * PAGE + items.length }) }}</span>
    <span class="flex gap-2">
      <button type="button" class="btn" :disabled="!seen.length" @click="page(false)">{{ t('debates.previous') }}</button>
      <button type="button" class="btn" :disabled="!next" @click="page(true)">{{ t('debates.next') }}</button>
    </span>
  </div>

  <ConfirmDialog
    :open="removing !== null"
    :title="t('debates.delete_title', { topic: removing?.title || removing?.topic })"
    :text="t('debates.delete_text')"
    :action="t('debates.delete')"
    :run="remove"
    @update:open="(value: boolean) => { if (!value) removing = null }"
  />
</template>

<style scoped>
.chosen { background: var(--ds-text-primary); color: var(--ds-bg); border-color: var(--ds-text-primary); }
.table { width: 100%; border-collapse: collapse; background: var(--ds-bg-surface); border: 2px solid var(--ds-border); }
.table th { text-align: left; padding: 8px 12px; color: var(--ds-text-secondary); border-bottom: 2px solid var(--ds-border); }
.table td { padding: 12px; vertical-align: top; border-top: 2px solid var(--ds-border); }
.topic { overflow-wrap: anywhere; max-width: 60ch; }
@media (max-width: 768px) {
  .table thead { display: none; }
  .table, .table tbody, .table tr, .table td { display: block; }
  .table tr + tr { border-top: 2px solid var(--ds-border); }
  .table td { border: 0; padding: 4px 12px; }
  .table td:first-child { padding-top: 12px; }
  .table td:last-child { padding-bottom: 12px; text-align: left; }
}
</style>
