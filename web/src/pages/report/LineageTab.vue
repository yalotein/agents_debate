<script setup lang="ts">
// The report's Lineage tab (design 33 section 7.7; I-039): the line of debates with this one
// marked, each row saying in short what its record holds; then, for a follow-up, what memory
// recalled into it from its parent's published result (`carried[]`, which the tab calls carried)
// and what became of each item here, with a link to where it was settled. What the host ticked in
// the follow-up dialog is not that list: it went into the brief, and the tab says so (K:WEB-10).
// The line is read from `debates.list`, every page of it, because the list alone says which debate
// continues which; the carried items come from the debate's own result (`carried[]`) and its events
// (`lineage.ts`). The host's "Start a follow-up debate" is the report's dialog (I-040); the page
// header leaves its own out on this tab, so one is on the page, in the line's heading whatever the
// list is doing: loading, failed or empty (design 33 section 7.7 keeps the action in every state).
// Loading: skeleton rows. A list that fails shows the error block with a retry: the rest of the
// report does not depend on it.
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { debates_all, ENDED, type Debate, type DebateEvent, type ListedDebate, type Result } from '../../api/debates'
import { ApiError } from '../../api/client'
import EmptyState from '../../components/EmptyState.vue'
import ErrorBlock from '../../components/ErrorBlock.vue'
import Skeleton from '../../components/Skeleton.vue'
import StatusBadge from '../../components/StatusBadge.vue'
import { absolute } from '../../format'
import { online } from '../../online'
import { meaning } from '../../ui/meaning'
import { confidenceLevel } from './record'
import { counted, lineOf, settled, type LineRow, type Settled } from './lineage'

const props = defineProps<{
  ws: string
  debate: Debate
  /** The debate's own result; null while it is on its way, or when none was written. */
  result: Result | null
  events: DebateEvent[]
  /** The host's: "Start a follow-up debate". */
  host?: boolean
}>()
const emit = defineEmits<{ followUp: [] }>()
const { t, te } = useI18n()

const items = ref<ListedDebate[] | null>(null)
const error = ref<ApiError | null>(null)
let ticket = 0 // only the newest load() fills the line

/** Every page of the list, as its cursor leads (`debates_all`). */
async function load() {
  const mine = ++ticket
  error.value = null
  try {
    const all = await debates_all(props.ws, () => mine !== ticket)
    if (mine !== ticket) return
    items.value = all
  } catch (caught) {
    if (mine === ticket) error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
}

const rows = computed(() => (items.value ? lineOf(items.value, props.debate.id) : []))
const carried = computed<Settled[]>(() =>
  props.result ? (props.result.carried ?? []).map((item) => settled(item, props.result as Result, props.events, props.ws)) : [],
)
const open = (row: LineRow) => `/w/${encodeURIComponent(props.ws)}/debates/${row.debate.id}`
const date = (row: LineRow) => absolute(row.debate.endedAt ?? row.debate.createdAt, false)

/** The verdict as the line shows it: its statement, then its confidence word in brackets. */
function verdict(debate: ListedDebate): string | null {
  const found = debate.verdict
  if (!found?.recommendation) return null
  return found.confidence == null
    ? found.recommendation
    : `${found.recommendation} (${t(`report.level_${confidenceLevel(found.confidence)}`)})`
}

const claims = (debate: ListedDebate) => {
  const parts = counted(debate.claims)
  const total = parts.reduce((sum, [, count]) => sum + count, 0)
  return total
    ? t('lineage.claims', {
        n: total,
        counts: parts.map(([state, count]) => t(`lineage.count_${state}`, { n: count })).join(t('common.list_separator')),
      })
    : t('lineage.no_claims')
}
/** What a follow-up took from its parent's record once it has started. A follow-up that has not
 * started has recalled nothing yet (its list row says so: `recalled` is null), so its row says
 * nothing of it: the line would read as "carried nothing" for a draft whose brief holds ticked items. */
const taken = (debate: ListedDebate): string | null =>
  debate.recalled == null
    ? null
    : debate.carried.length
      ? t('lineage.carried_from_parent', { labels: debate.carried.join(t('common.list_separator')) })
      : t('lineage.carried_none')
/** Why the line holds one debate alone: this debate has no parent and no follow-up, or it is a
 * follow-up whose parent was deleted (the list no longer holds it). */
const alone = computed(() =>
  props.debate.fromDebateId
    ? { title: t('lineage.parent_gone_title'), text: t('lineage.parent_gone_text') }
    : { title: t('lineage.empty_title'), text: t('lineage.empty_text') },
)

const question = (label: string) => label.startsWith('Q')
/** A state in the catalogue's words, by the label it belongs to: a question's (a `Q` label) is a
 * question status, a claim's a memory status. A state the catalogue has none for is shown as it came. */
function stateLabel(value: string, label: string): string {
  const key = `${question(label) ? 'question' : 'memory'}.status_${value}`
  return te(key) ? t(key) : value
}
/** How a carried item ended in this debate. */
const ownState = (one: Settled) =>
  one.item.ownState === 'not_examined'
    ? t('lineage.not_examined')
    : t('lineage.own_state', { state: stateLabel(one.item.ownState, one.item.label) })
const badgeOf = (value: string) =>
  value === 'agreed' ? 'badge-agreed' : value === 'contested' ? 'badge-contested' : value === 'conceded' ? 'badge-conceded' : value === 'unanswered' ? 'badge-warn' : ''

onMounted(load)
</script>

<template>
  <div class="flex flex-col gap-6" data-testid="lineage-tab">
    <section aria-labelledby="lineage-heading">
      <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 id="lineage-heading" class="label flex items-center gap-2">
          <component :is="meaning.followUp" :size="14" aria-hidden="true" />{{ t('lineage.title') }}
        </h2>
        <button
          v-if="host"
          type="button"
          class="btn btn-primary"
          :disabled="!online"
          data-testid="lineage-followup"
          @click="emit('followUp')"
        >
          <component :is="meaning.followUp" :size="16" aria-hidden="true" />{{ t('report.start_followup') }}
        </button>
      </div>
      <ErrorBlock v-if="error" :error="error" retry @retry="load" />
      <Skeleton v-else-if="!items" :rows="4" @retry="load" />
      <EmptyState
        v-else-if="rows.length < 2"
        :icon="meaning.followUp"
        :title="alone.title"
        :text="alone.text"
        data-testid="lineage-empty"
      />
      <ol v-else class="line" data-testid="lineage-debates">
        <li
          v-for="(row, i) in rows"
          :key="row.debate.id"
          class="debate"
          :class="{ here: row.depth === 0 }"
          :style="{ '--under': Math.max(row.depth, 0) }"
          :data-testid="`lineage-debate-${i + 1}`"
        >
          <div class="flex min-w-0 flex-1 flex-col gap-1">
            <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
              <span class="mono font-bold">{{ i + 1 }}</span>
              <span class="small text-secondary">{{ date(row) }}</span>
              <StatusBadge :status="row.debate.status" />
              <span v-if="row.depth === 0" class="badge label" data-testid="lineage-here">{{ t('lineage.this_debate') }}</span>
            </div>
            <h3 class="topic m-0">
              <RouterLink :to="open(row)">{{ row.debate.title || row.debate.topic }}</RouterLink>
            </h3>
            <div class="small flex flex-col gap-1">
              <p v-if="ENDED.includes(row.debate.status)" class="prose m-0" data-testid="lineage-record">
                <span v-if="verdict(row.debate)" class="font-bold" :lang="row.debate.language ?? undefined">{{ verdict(row.debate) }}</span>
                <span v-else class="text-secondary">{{ t('lineage.no_verdict') }}</span>
                <span class="text-secondary"> · {{ claims(row.debate) }}</span>
              </p>
              <p v-if="row.debate.fromDebateId && taken(row.debate) !== null" class="prose m-0 text-secondary" data-testid="lineage-taken">{{ taken(row.debate) }}</p>
            </div>
          </div>
        </li>
      </ol>
    </section>

    <section
      v-if="debate.fromDebateId || carried.length"
      class="card"
      aria-labelledby="lineage-settled-heading"
      data-testid="lineage-settled"
    >
      <h2 id="lineage-settled-heading" class="label mb-2">{{ t('lineage.settled_heading') }}</h2>
      <!-- K:WEB-10: the dialog of a follow-up calls its ticked items "carried" into the brief, and this
           list is not that one. It says which of the two it shows. -->
      <p class="small m-0 mb-3 text-secondary" data-testid="lineage-carried-note">{{ t('lineage.settled_note') }}</p>
      <Skeleton v-if="!result" :rows="2" />
      <p v-else-if="!carried.length" class="small m-0 text-secondary">{{ t('lineage.nothing_carried_here') }}</p>
      <ul v-else class="settled">
        <li v-for="one in carried" :key="`${one.item.fromDebateId}-${one.item.label}`" class="item" :data-testid="`lineage-item-${one.item.label}`">
          <div class="flex min-w-0 flex-col gap-1">
            <div class="flex flex-wrap items-center gap-2">
              <span class="mono font-bold">{{ one.item.label }}</span>
              <span class="badge label" :class="badgeOf(one.item.state)">{{ t('report.carried_parent_state', { state: stateLabel(one.item.state, one.item.label) }) }}</span>
            </div>
            <p class="prose m-0" :lang="debate.language ?? undefined">{{ one.item.text }}</p>
          </div>
          <div class="flex min-w-0 flex-col items-start gap-1">
            <span class="badge label" :class="badgeOf(one.item.ownState)" data-testid="lineage-own-state">{{ ownState(one) }}</span>
            <p v-if="one.ownText" class="prose small m-0 text-secondary" :lang="debate.language ?? undefined" data-testid="lineage-own-text">
              {{ t('lineage.own_text', { label: one.ownLabel ?? one.item.label, text: one.ownText }) }}
            </p>
            <RouterLink :to="one.link" class="small" data-testid="lineage-settled-link">
              {{ one.inParent ? t('report.parent_debate') : t('lineage.show') }}
            </RouterLink>
          </div>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.line { list-style: none; margin: 0; padding: 0; background: var(--ds-bg-surface); border: 2px solid var(--ds-border); }
.debate {
  display: flex; gap: 12px; padding: 12px 16px 12px calc(16px + var(--under) * 16px);
  border-left: 4px solid transparent;
}
.debate + .debate { border-top: 2px solid var(--ds-border); }
.debate.here { border-left-color: var(--ds-accent); background: var(--ds-accent-muted); }
.topic { overflow-wrap: anywhere; max-width: 60ch; }
.settled { list-style: none; margin: 0; padding: 0; }
.item { display: grid; grid-template-columns: minmax(0, 4fr) minmax(0, 3fr); gap: 8px 24px; padding: 12px 0; }
.item + .item { border-top: 2px solid var(--ds-border); }
@media (max-width: 768px) {
  .line { border: 0; background: none; }
  .debate { background: var(--ds-bg-surface); border: 2px solid var(--ds-border); border-left-width: 4px; margin-bottom: 12px; padding: 12px 12px 12px calc(12px + var(--under) * 12px); }
  .debate + .debate { border-top: 2px solid var(--ds-border); }
  .item { grid-template-columns: minmax(0, 1fr); }
}
</style>
