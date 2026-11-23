<script setup lang="ts">
// Room Ledger Panel (design 32 section 7.5; rulings 35 A1, A12; F62): live side/drawer panel with
// Claims, Evidence, Questions, People, and a Memory tab slot ready for J.6. Shows all 5 claim
// states including `agreed` plus the "Must answer" obligations list for current and next seats.
import { storeToRefs } from 'pinia'
import { computed, nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { SeatOut } from '../../api/debates'
import ClaimList from '../../components/ClaimList.vue'
import ErrorBlock from '../../components/ErrorBlock.vue'
import EvidenceTable from '../../components/EvidenceTable.vue'
import { roomObligations, viewFromLedger } from '../../components/ledgerLive'
import { seatsByLetterFromDebate, type Obligation, type ViewClaim } from '../../components/ledgerModel'
import { useRoom } from '../../stores/room'
import { meaning } from '../../ui/meaning'
import type { Turn } from './live'

export type SideTab = 'claims' | 'evidence' | 'questions' | 'people' | 'memory'

const props = defineProps<{
  tab: SideTab
  turn: Turn | null
  next: SeatOut[]
  letters: Map<string, string>
  selectedClaim: string | null
  canAsk: boolean
  /** The state the Claims tab opens on ("attacked", from the catch-up card's "Show what is under attack"). */
  claimFilter?: 'attacked' | null
}>()
const emit = defineEmits<{
  'update:tab': [tab: SideTab]
  selectClaim: [claim: ViewClaim]
  askClaim: [claim: ViewClaim]
}>()

const { t, te } = useI18n()
const room = useRoom()
const { debate, events, ledger, ledgerError, presence } = storeToRefs(room)

const TABS: SideTab[] = ['claims', 'evidence', 'questions', 'people', 'memory']
const tabButtons = ref<HTMLButtonElement[]>([])

const seatMap = computed(() => seatsByLetterFromDebate(debate.value?.seats ?? [], props.letters))
const view = computed(() => viewFromLedger(ledger.value, debate.value?.seats ?? [], props.letters))
const obligations = computed(() =>
  roomObligations(props.turn, props.next, ledger.value, events.value, props.letters),
)
const recalledCount = computed(() => {
  const last = [...events.value].reverse().find((e) => e.type === 'memory.recalled')
  const items = last?.payload?.investigations
  return Array.isArray(items) ? items.length : 0
})

const tabCount = (name: SideTab): number | null => {
  if (name === 'claims') return view.value.claims.length
  if (name === 'evidence') return view.value.evidence.length
  if (name === 'questions') return view.value.questions.length + view.value.blindSpots.length
  if (name === 'people') return presence.value.length
  return recalledCount.value || null
}

const seatName = (letter: string) => {
  if (letter === 'room') return t('report.room_actor')
  const info = seatMap.value.get(letter)
  return info ? `${letter} ${info.name}` : letter
}
const spotSourceLabel = (source: string) => (te(`report.spot_${source}`) ? t(`report.spot_${source}`) : source)
const questionStatusLabel = (status: string) => (te(`question.status_${status}`) ? t(`question.status_${status}`) : status)

function selectTab(nextTab: SideTab) {
  emit('update:tab', nextTab)
}

function onTabKey(event: KeyboardEvent, index: number) {
  let target = index
  if (event.key === 'ArrowRight') target = (index + 1) % TABS.length
  else if (event.key === 'ArrowLeft') target = (index - 1 + TABS.length) % TABS.length
  else if (event.key === 'Home') target = 0
  else if (event.key === 'End') target = TABS.length - 1
  else return
  event.preventDefault()
  selectTab(TABS[target])
  nextTick(() => tabButtons.value[target]?.focus())
}

function clickObligation(item: Obligation) {
  if (item.label.startsWith('Q')) {
    selectTab('questions')
    return
  }
  const found = view.value.claims.find((c) => c.label === item.label)
  selectTab('claims')
  if (found) emit('selectClaim', found)
}

watch(
  () => props.tab,
  (active) => {
    const idx = TABS.indexOf(active)
    if (idx >= 0) tabButtons.value[idx]?.scrollIntoView?.({ block: 'nearest', inline: 'nearest' })
  },
)
</script>

<template>
  <section class="ledger-panel" :aria-label="t('ledger.panel_label')">
    <div v-if="obligations.length" class="obligations mb-4" data-testid="must-answer">
      <h2 class="label mb-2">{{ t('ledger.must_answer') }}</h2>
      <ul class="ob-list">
        <li v-for="entry in obligations" :key="entry.seat.id ?? entry.seat.letter" class="ob-row">
          <div class="mb-1 flex flex-wrap items-center gap-2">
            <span class="mono font-bold">{{ entry.seat.letter }}</span>
            <span class="font-bold small">{{ entry.seat.name }}</span>
            <span class="badge label">{{ entry.current ? t('ledger.seat_current') : t('ledger.seat_next') }}</span>
          </div>
          <div class="flex flex-wrap gap-1">
            <button
              v-for="item in entry.items"
              :key="`${item.label}-${item.by}`"
              type="button"
              class="ob-chip small"
              @click="clickObligation(item)"
            >
              <span class="mono font-bold">{{ item.label }}</span>
              <span>
                {{
                  item.label.startsWith('Q')
                    ? t('ledger.duty_asked', { by: seatName(item.by) })
                    : t('ledger.duty_attacked', { by: seatName(item.by) })
                }}
              </span>
            </button>
          </div>
        </li>
      </ul>
    </div>

    <div class="panel-tabs" role="tablist" :aria-label="t('ledger.tabs_label')">
      <button
        v-for="(name, i) in TABS"
        :id="`ledger-tab-${name}`"
        :key="name"
        ref="tabButtons"
        type="button"
        role="tab"
        class="panel-tab"
        :aria-selected="tab === name"
        :tabindex="tab === name ? 0 : -1"
        @click="selectTab(name)"
        @keydown="onTabKey($event, i)"
      >
        <span>{{ t(`ledger.tab_${name}`) }}</span>
        <span v-if="tabCount(name) !== null" class="mono small">{{ tabCount(name) }}</span>
      </button>
    </div>

    <ErrorBlock v-if="ledgerError" class="mb-3" :error="ledgerError" retry @retry="room.loadLedger()" />

    <div
      id="ledger-panel-claims"
      role="tabpanel"
      aria-labelledby="ledger-tab-claims"
      :hidden="tab !== 'claims'"
    >
      <div v-if="tab === 'claims'" class="panel-body">
        <ClaimList
          :claims="view.claims"
          :selected="selectedClaim"
          :initial-filter="claimFilter ?? undefined"
          :can-ask="canAsk"
          :lang="debate?.language"
          show-stream-link
          @select="(c) => emit('selectClaim', c)"
          @ask="(c) => emit('askClaim', c)"
        />
      </div>
    </div>

    <div
      id="ledger-panel-evidence"
      role="tabpanel"
      aria-labelledby="ledger-tab-evidence"
      :hidden="tab !== 'evidence'"
    >
      <div v-if="tab === 'evidence'" class="panel-body">
        <EvidenceTable :sources="view.evidence" :seat-map="seatMap" filterable />
      </div>
    </div>

    <div
      id="ledger-panel-questions"
      role="tabpanel"
      aria-labelledby="ledger-tab-questions"
      :hidden="tab !== 'questions'"
    >
      <div v-if="tab === 'questions'" class="panel-body">
        <h3 class="label mb-2 flex items-center gap-2">
          <component :is="meaning.question" :size="14" aria-hidden="true" />
          {{ t('report.open_questions', { n: view.questions.length }) }}
        </h3>
        <p v-if="!view.questions.length" class="small mb-4 text-secondary">{{ t('report.questions_empty') }}</p>
        <ul v-else class="rows mb-4">
          <li v-for="q in view.questions" :key="q.label" class="row" :data-testid="`question-${q.label}`">
            <div class="flex min-w-0 flex-1 flex-col gap-1">
              <div class="flex flex-wrap items-center gap-2">
                <span class="mono font-bold">{{ q.label }}</span>
                <span class="badge label" :class="q.status === 'unanswered' ? 'badge-warn' : ''">
                  {{ questionStatusLabel(q.status) }}
                </span>
                <span class="small text-secondary">
                  {{ t('question.asked_by', { from: seatName(q.from), to: q.to ? seatName(q.to) : t('room.everyone') }) }}
                </span>
                <span v-if="q.claim" class="badge mono small">{{ q.claim }}</span>
              </div>
              <p class="prose m-0 small" :lang="debate?.language ?? undefined">{{ q.text }}</p>
            </div>
          </li>
        </ul>

        <h3 class="label mb-2 flex items-center gap-2">
          <component :is="meaning.blindSpot" :size="14" aria-hidden="true" />
          {{ t('report.blind_spots', { n: view.blindSpots.length }) }}
        </h3>
        <p v-if="!view.blindSpots.length" class="small text-secondary">{{ t('report.blind_spots_empty') }}</p>
        <ul v-else class="rows">
          <li v-for="(spot, i) in view.blindSpots" :key="i" class="row">
            <div class="flex min-w-0 flex-1 flex-col gap-1">
              <div class="flex flex-wrap items-center gap-2">
                <span class="badge label">{{ spotSourceLabel(spot.source) }}</span>
                <span v-for="b in spot.basis" :key="b" class="badge mono small">{{ b }}</span>
              </div>
              <p class="prose m-0 small" :lang="debate?.language ?? undefined">{{ spot.text }}</p>
            </div>
          </li>
        </ul>
      </div>
    </div>

    <div
      id="ledger-panel-people"
      role="tabpanel"
      aria-labelledby="ledger-tab-people"
      :hidden="tab !== 'people'"
    >
      <div v-if="tab === 'people'" class="panel-body">
        <slot name="people" />
      </div>
    </div>

    <div
      id="ledger-panel-memory"
      role="tabpanel"
      aria-labelledby="ledger-tab-memory"
      :hidden="tab !== 'memory'"
    >
      <div v-if="tab === 'memory'" class="panel-body" data-testid="memory-tab-shell">
        <slot name="memory">
          <div class="memory-shell">
            <p class="label mb-2 flex items-center gap-2">
              <component :is="meaning.memory" :size="14" aria-hidden="true" />
              {{ t('ledger.memory_title') }}
            </p>
            <p class="small m-0 text-secondary">
              {{ recalledCount ? t('ledger.memory_recalled_count', { n: recalledCount }) : t('ledger.memory_empty') }}
            </p>
            <p class="small m-0 mt-2 text-secondary">{{ t('ledger.memory_publish_later') }}</p>
          </div>
        </slot>
      </div>
    </div>
  </section>
</template>

<style scoped>
.ledger-panel { min-width: 0; }
.obligations { padding: 12px; border: 2px solid var(--ds-warning); background: var(--ds-bg-surface); }
.ob-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 10px; }
.ob-chip {
  display: inline-flex; align-items: center; gap: 6px; min-height: 32px; padding: 2px 8px;
  border: 2px solid var(--ds-border-strong); background: var(--ds-bg-tertiary); color: var(--ds-text-primary);
  cursor: pointer; text-align: left;
}
.ob-chip:hover { border-color: var(--ds-accent); }
.panel-tabs {
  display: flex; overflow-x: auto; gap: 2px; margin-bottom: 12px;
  border-bottom: 2px solid var(--ds-border); scroll-snap-type: inline proximity;
}
.panel-tab {
  position: relative; flex: none; display: inline-flex; align-items: center; gap: 6px;
  min-height: 40px; padding: 0 10px; border: 0; background: transparent;
  color: var(--ds-text-secondary); font: 700 13px/20px var(--ds-font-heading); cursor: pointer;
  scroll-snap-align: start;
}
.panel-tab[aria-selected='true'] { color: var(--ds-text-primary); }
.panel-tab[aria-selected='true']::after {
  content: ""; position: absolute; inset: auto 0 0; border-block-end: 4px solid var(--ds-accent);
}
.panel-body { min-width: 0; }
.memory-shell { padding: 12px 16px; border: 2px dotted var(--ds-border-strong); background: var(--ds-bg-surface); }
@media (max-width: 768px) {
  .ob-chip, .panel-tab { min-height: 44px; }
}
</style>
