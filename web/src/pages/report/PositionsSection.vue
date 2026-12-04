<script setup lang="ts">
// Positions summary of debate-result/1 (design 32 section 7.6, ruling 35 B8): one card per seat in
// stance order, showing opening position (when available from accepted speeches) and final position,
// MOVED/HELD indicator, confidence word, would-change-my-mind condition, and the seat's claims.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Position } from '../../api/debates'
import ClaimBadge from '../../components/ClaimBadge.vue'
import type { SeatInfo, ViewClaim } from '../../components/ledgerModel'
import { confidenceLevel } from './record'

const props = defineProps<{
  positions: Position[]
  opening: Map<string, string>
  seatMap: Map<string, SeatInfo>
  claims: ViewClaim[]
  lang?: string | null
}>()
const { t } = useI18n()

const RANK: Record<string, number> = { support: 0, neutral: 1, oppose: 2, judge: 3 }
const sorted = computed(() =>
  [...props.positions].sort((a, b) => (RANK[a.stance] ?? 9) - (RANK[b.stance] ?? 9) || a.seat.localeCompare(b.seat)),
)
const claimsBySeat = (letter: string) => props.claims.filter((c) => c.seat === letter)
const movedState = (letter: string, finalPos: string): 'moved' | 'held' | null => {
  const openPos = props.opening.get(letter)
  if (!openPos) return null
  return openPos.trim() === finalPos.trim() ? 'held' : 'moved'
}
</script>

<template>
  <section class="mb-6" aria-labelledby="positions-heading">
    <h2 id="positions-heading" class="label mb-3">{{ t('report.positions') }}</h2>
    <p v-if="!sorted.length" class="small text-secondary">{{ t('report.positions_empty') }}</p>
    <div v-else class="pos-grid">
      <article
        v-for="pos in sorted"
        :key="pos.seat"
        class="card pos-card"
        :class="`rail-${pos.stance}`"
        :data-testid="`position-${pos.seat}`"
      >
        <header class="mb-3 flex flex-wrap items-center gap-2">
          <span class="mono font-bold">{{ pos.seat }}</span>
          <span v-if="pos.stance !== 'judge'" class="stance-tile" :class="`stance-tile-${pos.stance}`" aria-hidden="true" />
          <span class="label">{{ t(`debate.stance_${pos.stance}`) }}</span>
          <span class="font-bold">{{ seatMap.get(pos.seat)?.name ?? pos.seat }}</span>
          <span v-if="seatMap.get(pos.seat)?.kind" class="badge label ml-auto">
            {{ t(`debate.kind_${seatMap.get(pos.seat)!.kind}`) }}
          </span>
        </header>

        <dl class="pos-dl" :lang="lang ?? undefined">
          <template v-if="opening.get(pos.seat)">
            <dt class="label text-secondary">{{ t('report.pos_opened') }}</dt>
            <dd class="prose m-0 mb-2 small">{{ opening.get(pos.seat) }}</dd>
          </template>
          <dt class="label text-secondary flex items-center gap-2">
            <span>{{ opening.get(pos.seat) ? t('report.pos_ended') : t('report.pos_final') }}</span>
            <span v-if="movedState(pos.seat, pos.position)" class="badge label">
              {{ t(`report.pos_${movedState(pos.seat, pos.position)}`) }}
            </span>
          </dt>
          <dd class="prose m-0 mb-2">{{ pos.position }}</dd>
          <template v-if="pos.confidence != null">
            <dt class="label text-secondary">{{ t('report.confidence_word') }}</dt>
            <dd class="m-0 mb-2 small">{{ t(`report.level_${confidenceLevel(pos.confidence)}`) }}</dd>
          </template>
          <template v-if="pos.wouldChangeMyMind">
            <dt class="label text-secondary">{{ t('report.pos_would_change') }}</dt>
            <dd class="prose m-0 mb-2 small text-secondary">{{ pos.wouldChangeMyMind }}</dd>
          </template>
        </dl>

        <div v-if="claimsBySeat(pos.seat).length" class="mt-3 flex flex-wrap gap-1 border-t-2 border-line pt-2">
          <span v-for="c in claimsBySeat(pos.seat)" :key="c.label" class="inline-flex items-center gap-1">
            <span class="mono small">{{ c.label }}</span>
            <ClaimBadge :badge="c.badge" />
          </span>
        </div>
      </article>
    </div>
  </section>
</template>

<style scoped>
.pos-grid { display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); }
.pos-card { padding: 16px; }
.rail-support { border-left: 6px solid var(--ds-stance-support); }
.rail-oppose { position: relative; padding-right: 22px; }
.rail-oppose::after {
  content: ""; position: absolute; top: 0; right: 0; bottom: 0; width: 6px;
  background: repeating-linear-gradient(45deg, var(--ds-stance-oppose) 0 2px, transparent 2px 4px);
}
.rail-neutral { border-top: 6px double var(--ds-stance-neutral); }
.pos-dl { margin: 0; }
</style>
