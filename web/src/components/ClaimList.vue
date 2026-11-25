<script setup lang="ts">
// Shared Claim Map list used by both the Result screen and the Room Ledger panel (design 32
// sections 7.5 and 7.6; rulings 35 A1 and F62). Filterable by the five ledger states plus
// contested sub-labels (attacked / defended), with reply threads and optional stream/ask actions.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { meaning } from '../ui/meaning'
import ClaimBadge from './ClaimBadge.vue'
import type { ClaimState, ViewClaim } from './ledgerModel'

type Filter = 'all' | ClaimState | 'attacked' | 'defended'

const props = defineProps<{
  claims: ViewClaim[]
  selected?: string | null
  initialFilter?: Filter
  searchable?: boolean
  canAsk?: boolean
  showStreamLink?: boolean
  lang?: string | null
}>()
const emit = defineEmits<{
  select: [claim: ViewClaim]
  ask: [claim: ViewClaim]
}>()

const { t } = useI18n()
const filter = ref<Filter>(props.initialFilter ?? 'all')
const query = ref('')

watch(() => props.initialFilter, (next) => {
  if (next) filter.value = next
})

const counts = computed(() => {
  const c: Record<Filter, number> = {
    all: props.claims.length,
    open: 0,
    contested: 0,
    attacked: 0,
    defended: 0,
    agreed: 0,
    conceded: 0,
    unanswered: 0,
  }
  for (const item of props.claims) {
    c[item.state] += 1
    if (item.badge === 'attacked') c.attacked += 1
    if (item.badge === 'defended') c.defended += 1
  }
  return c
})

const shown = computed(() => {
  const q = query.value.trim().toLowerCase()
  return props.claims.filter((item) => {
    if (filter.value === 'attacked' || filter.value === 'defended') {
      if (item.badge !== filter.value) return false
    } else if (filter.value !== 'all' && item.state !== filter.value) {
      return false
    }
    if (!q) return true
    return (
      item.label.toLowerCase().includes(q) ||
      item.text.toLowerCase().includes(q) ||
      (item.seatInfo?.name.toLowerCase().includes(q) ?? false) ||
      item.replies.some((r) => r.text.toLowerCase().includes(q))
    )
  })
})

const FILTERS: Filter[] = ['all', 'open', 'contested', 'agreed', 'conceded', 'unanswered']
const SUB_FILTERS: ('attacked' | 'defended')[] = ['attacked', 'defended']
const MOVES = new Set(['rebut', 'concede', 'clarify'])
const moveLabel = (move: string) => (MOVES.has(move) ? t(`claim.move_${move}`) : move)
const filterLabel = (f: Filter) => (f === 'all' ? t('debates.all') : t(`claim.filter_${f}`))
</script>

<template>
  <div>
    <div class="mb-3 flex flex-wrap items-center gap-2">
      <div class="flex flex-wrap gap-1" role="group" :aria-label="t('claim.filter_label')">
        <button
          v-for="f in FILTERS"
          :key="f"
          type="button"
          class="chip label"
          :aria-pressed="filter === f"
          @click="filter = f"
        >
          {{ filterLabel(f) }} ({{ counts[f] }})
        </button>
      </div>
      <div v-if="counts.contested > 0" class="flex flex-wrap gap-1" role="group" :aria-label="t('claim.sub_filter_label')">
        <button
          v-for="sub in SUB_FILTERS"
          :key="sub"
          type="button"
          class="chip label"
          :aria-pressed="filter === sub"
          @click="filter = filter === sub ? 'contested' : sub"
        >
          {{ filterLabel(sub) }} ({{ counts[sub] }})
        </button>
      </div>
      <label v-if="searchable" class="ml-auto flex items-center gap-1">
        <span class="sr-only">{{ t('claim.search') }}</span>
        <input v-model="query" type="search" class="input search-input" :placeholder="t('claim.search')" />
      </label>
    </div>

    <p v-if="!claims.length" class="small text-secondary">{{ t('claim.empty') }}</p>
    <p v-else-if="!shown.length" class="small text-secondary">{{ t('claim.no_match') }}</p>

    <ol v-else class="claim-list">
      <li
        v-for="item in shown"
        :id="`claim-${item.label}`"
        :key="item.label"
        class="claim-card"
        :class="[`claim-${item.state}`, { 'claim-selected': selected === item.label }]"
        :data-testid="`claim-${item.label}`"
        :data-claim-state="item.state"
      >
        <div class="mb-2 flex flex-wrap items-center gap-2">
          <button
            type="button"
            class="claim-trigger mono"
            :aria-pressed="selected === item.label"
            :aria-label="t('claim.trigger_name', {
              action: t(selected === item.label ? 'claim.clear_stream' : 'claim.show_in_stream'),
              label: item.label,
              state: t(`claim.state_${item.badge}`),
              author: item.seatInfo?.name ?? item.seat,
              replies: t('claim.replies_count', { n: item.replies.length }),
            })"
            @click="emit('select', item)"
          >
            {{ item.label }}
          </button>
          <span v-if="item.seatInfo" class="inline-flex items-center gap-1">
            <span class="mono small">{{ item.seat }}</span>
            <span
              v-if="item.seatInfo.stance !== 'judge'"
              class="stance-tile"
              :class="`stance-tile-${item.seatInfo.stance}`"
              aria-hidden="true"
            />
            <span class="label">{{ t(`debate.stance_${item.seatInfo.stance}`) }}</span>
            <span class="font-bold">{{ item.seatInfo.name }}</span>
          </span>
          <span v-else class="mono font-bold">{{ item.seat }}</span>
          <span class="mono small text-secondary">{{ t('claim.round_short', { n: item.round }) }}</span>
          <span class="ml-auto"><ClaimBadge :badge="item.badge" /></span>
        </div>

        <p class="prose m-0" :lang="lang ?? undefined">{{ item.text }}</p>

        <div class="mt-2 flex flex-wrap items-center gap-3 small text-secondary">
          <span>{{ t('claim.replies_count', { n: item.replies.length }) }}</span>
          <span v-if="item.evidence.length" class="mono">
            {{ t('claim.sources_list', { ids: item.evidence.join(' ') }) }}
          </span>
          <span v-if="item.concededRound != null">
            {{ t('claim.conceded_round', { n: item.concededRound }) }}
          </span>
        </div>

        <ol v-if="item.replies.length" class="replies mt-3">
          <li v-for="(reply, i) in item.replies" :key="i" class="reply">
            <div class="flex flex-wrap items-center gap-2 small">
              <component :is="meaning.reply" :size="14" aria-hidden="true" />
              <span class="mono font-bold">{{ reply.by }}</span>
              <span v-if="reply.bySeat" class="font-bold">{{ reply.bySeat.name }}</span>
              <span class="badge label">{{ moveLabel(reply.move) }}</span>
              <span class="mono text-secondary">{{ t('claim.round_short', { n: reply.round }) }}</span>
              <span v-if="reply.answeredRound != null" class="small text-secondary">
                {{ t('claim.answered_in', { n: reply.answeredRound }) }}
              </span>
            </div>
            <p class="prose m-0 mt-1 small" :lang="lang ?? undefined">{{ reply.text }}</p>
          </li>
        </ol>

        <div v-if="showStreamLink || canAsk" class="mt-3 flex flex-wrap gap-2">
          <button v-if="showStreamLink" type="button" class="btn btn-small" @click="emit('select', item)">
            {{ selected === item.label ? t('claim.clear_stream') : t('claim.show_in_stream') }}
          </button>
          <button v-if="canAsk" type="button" class="btn btn-small" @click="emit('ask', item)">
            {{ t('claim.ask_about') }}
          </button>
        </div>
      </li>
    </ol>
  </div>
</template>

<style scoped>
.claim-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 12px; }
.chip {
  min-height: 32px; padding: 0 8px; border: 2px solid var(--ds-border-strong);
  background: var(--ds-bg-surface); color: var(--ds-text-secondary); cursor: pointer;
}
.chip[aria-pressed='true'] { background: var(--ds-text-primary); color: var(--ds-bg); border-color: var(--ds-text-primary); }
.claim-trigger {
  min-height: 28px; padding: 0 8px; border: 2px solid var(--ds-border-strong);
  background: var(--ds-bg-tertiary); color: var(--ds-text-primary); font-weight: 700; cursor: pointer;
}
.claim-trigger[aria-pressed='true'] { border-color: var(--ds-accent); background: var(--ds-accent); color: var(--ds-on-accent); }
.search-input { min-height: 32px; width: 200px; }
.replies { list-style: none; margin: 0; padding: 0 0 0 16px; border-left: 2px solid var(--ds-border-strong); display: flex; flex-direction: column; gap: 8px; }
.reply { padding-left: 8px; }
@media (max-width: 768px) {
  .chip { min-height: 44px; }
  .search-input { width: 100%; }
}
</style>
