<script setup lang="ts">
// Shared Evidence Table used by both the Result screen and the Room Ledger panel (design 31
// section 2.5; design 32 sections 7.5 and 7.6; ruling 35 A12). Every URL is validated against
// http/https before linking; "not checked" is never displayed as false. A row's label is a toggle
// that names the row in a shared link (`?source=<label>`): the row a link names is outlined, and
// brought into view once the table shows it.
import { computed, ref, withDefaults } from 'vue'
import { useI18n } from 'vue-i18n'
import { revealIn } from '../sharedLink'
import { meaning } from '../ui/meaning'
import { safeHref, type SeatInfo, type ViewSource } from './ledgerModel'

const props = withDefaults(defineProps<{
  sources: ViewSource[]
  seatMap: Map<string, SeatInfo>
  filterable?: boolean
  /** The source a link names: its row is outlined. */
  selected?: string | null
  /** Whether to bring that row into view: false on a page that brings an item above it into view instead. */
  reveal?: boolean
}>(), { reveal: true, selected: null })
const emit = defineEmits<{ select: [id: string] }>()
const { t } = useI18n()
const statusFilter = ref<'all' | 'ok' | 'bad' | 'unchecked'>('all')
const seatFilter = ref('')

const seatLetters = computed(() => {
  const letters = new Set<string>()
  for (const s of props.sources) for (const l of s.citedBy) letters.add(l)
  return [...letters].sort()
})

const shown = computed(() =>
  props.sources.filter((s) => {
    if (statusFilter.value === 'ok' && s.reachable !== true) return false
    if (statusFilter.value === 'bad' && s.reachable !== false) return false
    if (statusFilter.value === 'unchecked' && s.reachable !== null) return false
    if (seatFilter.value && !s.citedBy.includes(seatFilter.value)) return false
    return true
  }),
)

// The row a link names is brought into view the first time the table shows it.
revealIn(() => {
  const id = props.selected
  if (!props.reveal || !id || !shown.value.some((s) => s.id === id)) return null
  return `source-${id}`
})

const reachableKey = (v: boolean | null) => (v === true ? 'ok' : v === false ? 'bad' : 'unchecked')
const groundedKey = (v: boolean | null) => (v === true ? 'grounded' : v === false ? 'ungrounded' : 'unchecked')
const seatLabel = (letter: string) => {
  const info = props.seatMap.get(letter)
  return info ? `${letter} ${info.name}` : letter
}
</script>

<template>
  <div>
    <p class="small mb-3 text-secondary">{{ t('evidence.link_note') }}</p>

    <div v-if="filterable && sources.length" class="mb-3 flex flex-wrap items-center gap-2">
      <div class="flex flex-wrap gap-1" role="group" :aria-label="t('evidence.filter_status')">
        <button
          v-for="opt in (['all', 'ok', 'bad', 'unchecked'] as const)"
          :key="opt"
          type="button"
          class="chip label"
          :aria-pressed="statusFilter === opt"
          @click="statusFilter = opt"
        >
          {{ opt === 'all' ? t('debates.all') : t(`evidence.filter_${opt}`) }}
        </button>
      </div>
      <label v-if="seatLetters.length > 1" class="ml-auto flex items-center gap-2">
        <span class="label">{{ t('evidence.col_cited_by') }}</span>
        <select v-model="seatFilter" class="input seat-select">
          <option value="">{{ t('report.all_seats') }}</option>
          <option v-for="l in seatLetters" :key="l" :value="l">{{ seatLabel(l) }}</option>
        </select>
      </label>
    </div>

    <p v-if="!sources.length" class="small text-secondary">{{ t('evidence.empty') }}</p>
    <p v-else-if="!shown.length" class="small text-secondary">{{ t('evidence.no_match') }}</p>

    <div v-else tabindex="0" role="region" :aria-label="t('evidence.title')" class="table-wrap">
      <table class="data-table">
        <caption class="sr-only">{{ t('evidence.title') }}</caption>
        <thead>
          <tr>
            <th scope="col" class="label">{{ t('evidence.col_id') }}</th>
            <th scope="col" class="label">{{ t('evidence.col_source') }}</th>
            <th scope="col" class="label">{{ t('evidence.col_cited_by') }}</th>
            <th scope="col" class="label">{{ t('evidence.col_claims') }}</th>
            <th scope="col" class="label">{{ t('evidence.col_reachable') }}</th>
            <th scope="col" class="label">{{ t('evidence.col_grounded') }}</th>
            <th scope="col" class="label">{{ t('evidence.col_contradicted') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="src in shown"
            :id="`source-${src.id}`"
            :key="src.id"
            :class="{ picked: selected === src.id }"
            :data-testid="`source-${src.id}`"
          >
            <th scope="row" class="mono">
              <button
                type="button"
                class="pick"
                :aria-pressed="selected === src.id"
                :aria-label="t('evidence.select_source', { label: src.id })"
                @click="emit('select', src.id)"
              >
                {{ src.id }}
              </button>
            </th>
            <td :data-label="t('evidence.col_source')">
              <a
                v-if="safeHref(src.url)"
                :href="safeHref(src.url) ?? undefined"
                target="_blank"
                rel="noopener noreferrer nofollow"
                class="source-link"
              >
                {{ src.title || src.url }}
              </a>
              <span v-else class="mono">{{ src.title || src.url }}</span>
              <p v-if="src.title && src.title !== src.url" class="mono small m-0 text-secondary">{{ src.url }}</p>
            </td>
            <td :data-label="t('evidence.col_cited_by')">
              <span v-if="!src.citedBy.length" class="text-secondary">-</span>
              <span v-else class="flex flex-wrap gap-1">
                <span v-for="l in src.citedBy" :key="l" class="badge mono small">{{ seatLabel(l) }}</span>
              </span>
            </td>
            <td :data-label="t('evidence.col_claims')">
              <div class="flex flex-col gap-1 small">
                <span v-if="src.supports.length" class="mono">
                  <span class="label text-secondary">{{ t('evidence.supports') }}</span> {{ src.supports.join(' ') }}
                </span>
                <span v-if="src.against.length" class="mono">
                  <span class="label text-secondary">{{ t('evidence.against') }}</span> {{ src.against.join(' ') }}
                </span>
                <span v-if="!src.supports.length && !src.against.length" class="text-secondary">-</span>
              </div>
            </td>
            <td :data-label="t('evidence.col_reachable')">
              <span class="badge label" :class="`badge-link-${reachableKey(src.reachable)}`">
                <component :is="meaning[`link_${reachableKey(src.reachable)}`]" :size="14" aria-hidden="true" />
                {{ t(`evidence.reachable_${reachableKey(src.reachable)}`) }}
              </span>
            </td>
            <td :data-label="t('evidence.col_grounded')">
              <span
                class="badge label"
                :class="src.grounded === false ? 'badge-ungrounded' : src.grounded === null ? 'badge-link-unchecked' : ''"
              >
                <component :is="meaning[`source_${groundedKey(src.grounded)}`]" :size="14" aria-hidden="true" />
                {{ t(`evidence.grounded_${groundedKey(src.grounded)}`) }}
              </span>
            </td>
            <td :data-label="t('evidence.col_contradicted')">
              <span v-if="src.contradicted" class="badge label badge-contradicted">
                <component :is="meaning.source_contradicted" :size="14" aria-hidden="true" />
                {{ t('evidence.contradicted_yes') }}
              </span>
              <span v-else class="small text-secondary">{{ t('evidence.contradicted_no') }}</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.chip {
  min-height: 32px; padding: 0 8px; border: 2px solid var(--ds-border-strong);
  background: var(--ds-bg-surface); color: var(--ds-text-secondary); cursor: pointer;
}
.chip[aria-pressed='true'] { background: var(--ds-text-primary); color: var(--ds-bg); border-color: var(--ds-text-primary); }
.seat-select { min-height: 32px; width: auto; }
.source-link { overflow-wrap: anywhere; }
@media (max-width: 768px) {
  .chip { min-height: 44px; }
}
</style>
