<script setup lang="ts">
// Structured findings of debate-result/1 (design 32 section 7.6; ruling 35 B8):
// carried-over items (follow-up), concessions, unanswered attacks, open questions, blind spots, dissent.
// Empty sections say so in one sentence and are never hidden, except carried-over (follow-ups only).
import { useI18n } from 'vue-i18n'
import type { BlindSpot, Carried, Dissent, OpenQuestion } from '../../api/debates'
import ClaimBadge from '../../components/ClaimBadge.vue'
import type { SeatInfo, ViewClaim } from '../../components/ledgerModel'
import { meaning } from '../../ui/meaning'

const props = defineProps<{
  ws: string
  carried: Carried[]
  conceded: ViewClaim[]
  unanswered: ViewClaim[]
  questions: OpenQuestion[]
  blindSpots: BlindSpot[]
  legacyBlindSpots?: string[]
  dissent: Dissent[]
  seatMap: Map<string, SeatInfo>
  lang?: string | null
}>()
const { t, te } = useI18n()

const carriedStateLabel = (state: string) =>
  te(`memory.status_${state}`) ? t(`memory.status_${state}`) : state
const carriedBadgeClass = (state: string) =>
  state === 'contested' ? 'badge-contested' : state === 'unanswered' ? 'badge-warn' : ''
const seatName = (letter: string) => {
  if (letter === 'room') return t('report.room_actor')
  const info = props.seatMap.get(letter)
  return info ? `${letter} ${info.name}` : letter
}
const spotSourceLabel = (source: string) => (te(`report.spot_${source}`) ? t(`report.spot_${source}`) : source)
const questionStatusLabel = (status: string) => (te(`question.status_${status}`) ? t(`question.status_${status}`) : status)
</script>

<template>
  <section v-if="carried.length" class="mb-6" aria-labelledby="carried-heading" data-testid="carried-section">
    <h2 id="carried-heading" class="label mb-2 flex items-center gap-2">
      <component :is="meaning.followUp" :size="14" aria-hidden="true" />
      {{ t('report.carried', { n: carried.length }) }}
    </h2>
    <ul class="rows">
      <li v-for="(item, i) in carried" :key="`${item.fromDebateId}-${item.label}-${i}`" class="row">
        <span class="mono font-bold">{{ item.label }}</span>
        <span class="badge label" :class="carriedBadgeClass(item.state)">
          {{ t('report.carried_parent_state', { state: carriedStateLabel(item.state) }) }}
        </span>
        <span class="prose flex-1" :lang="lang ?? undefined">{{ item.text }}</span>
        <RouterLink :to="`/w/${encodeURIComponent(ws)}/debates/${item.fromDebateId}/report`" class="small">
          {{ t('report.parent_debate') }}
        </RouterLink>
      </li>
    </ul>
  </section>

  <section class="mb-6" aria-labelledby="concessions-heading" data-testid="concessions-section">
    <h2 id="concessions-heading" class="label mb-2">{{ t('report.concessions', { n: conceded.length }) }}</h2>
    <p v-if="!conceded.length" class="small text-secondary">{{ t('report.concessions_empty') }}</p>
    <ul v-else class="rows">
      <li v-for="c in conceded" :key="c.label" class="row">
        <div class="flex min-w-0 flex-1 flex-col gap-1">
          <div class="flex flex-wrap items-center gap-2">
            <span class="mono font-bold">{{ c.label }}</span>
            <span class="font-bold">{{ seatName(c.seat) }}</span>
            <span v-if="c.concededRound != null" class="small text-secondary">
              {{ t('claim.conceded_round', { n: c.concededRound }) }}
            </span>
          </div>
          <p class="prose m-0" :lang="lang ?? undefined">{{ c.text }}</p>
          <p v-if="c.cause" class="small m-0 text-secondary" :lang="lang ?? undefined">
            {{ t('report.concession_cause', { by: seatName(c.cause.by), n: c.cause.round, text: c.cause.text }) }}
          </p>
        </div>
      </li>
    </ul>
  </section>

  <section class="mb-6" aria-labelledby="unanswered-heading" data-testid="unanswered-section">
    <h2 id="unanswered-heading" class="label mb-2">{{ t('report.unanswered_attacks', { n: unanswered.length }) }}</h2>
    <p v-if="!unanswered.length" class="small text-secondary">{{ t('report.unanswered_empty') }}</p>
    <ul v-else class="rows">
      <li v-for="c in unanswered" :key="c.label" class="row">
        <div class="flex min-w-0 flex-1 flex-col gap-1">
          <div class="flex flex-wrap items-center gap-2">
            <span class="mono font-bold">{{ c.label }}</span>
            <span class="font-bold">{{ seatName(c.seat) }}</span>
            <ClaimBadge badge="unanswered" />
          </div>
          <p class="prose m-0" :lang="lang ?? undefined">{{ c.text }}</p>
          <ul v-if="c.replies.length" class="m-0 ml-4 list-disc">
            <li v-for="(r, i) in c.replies" :key="i" class="small text-secondary" :lang="lang ?? undefined">
              {{ seatName(r.by) }} ({{ t('claim.round_short', { n: r.round }) }}): {{ r.text }}
            </li>
          </ul>
        </div>
      </li>
    </ul>
  </section>

  <section class="mb-6" aria-labelledby="questions-heading" data-testid="questions-section">
    <h2 id="questions-heading" class="label mb-2 flex items-center gap-2">
      <component :is="meaning.question" :size="14" aria-hidden="true" />
      {{ t('report.open_questions', { n: questions.length }) }}
    </h2>
    <p v-if="!questions.length" class="small text-secondary">{{ t('report.questions_empty') }}</p>
    <ul v-else class="rows">
      <li v-for="q in questions" :key="q.label" class="row">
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
          <p class="prose m-0" :lang="lang ?? undefined">{{ q.text }}</p>
        </div>
      </li>
    </ul>
  </section>

  <section class="mb-6" aria-labelledby="spots-heading" data-testid="blind-spots-section">
    <h2 id="spots-heading" class="label mb-2 flex items-center gap-2">
      <component :is="meaning.blindSpot" :size="14" aria-hidden="true" />
      {{ t('report.blind_spots', { n: blindSpots.length || legacyBlindSpots?.length || 0 }) }}
    </h2>
    <p v-if="!blindSpots.length && !legacyBlindSpots?.length" class="small text-secondary">{{ t('report.blind_spots_empty') }}</p>
    <ul v-else-if="blindSpots.length" class="rows">
      <li v-for="(spot, i) in blindSpots" :key="i" class="row">
        <div class="flex min-w-0 flex-1 flex-col gap-1">
          <div class="flex flex-wrap items-center gap-2">
            <span class="badge label">{{ spotSourceLabel(spot.source) }}</span>
            <span v-for="b in spot.basis" :key="b" class="badge mono small">{{ b }}</span>
          </div>
          <p class="prose m-0" :lang="lang ?? undefined">{{ spot.text }}</p>
        </div>
      </li>
    </ul>
    <ul v-else class="ml-5 list-disc">
      <li v-for="(spot, i) in legacyBlindSpots" :key="i" class="prose">{{ spot }}</li>
    </ul>
  </section>

  <section class="mb-6" aria-labelledby="dissent-heading" data-testid="dissent-section">
    <h2 id="dissent-heading" class="label mb-2">{{ t('report.dissent', { n: dissent.length }) }}</h2>
    <p v-if="!dissent.length" class="small text-secondary">{{ t('report.dissent_empty') }}</p>
    <ul v-else class="rows">
      <li v-for="d in dissent" :key="d.seat" class="row">
        <div class="flex min-w-0 flex-1 flex-col gap-1">
          <div class="flex flex-wrap items-center gap-2">
            <span class="mono font-bold">{{ d.seat }}</span>
            <span
              v-if="seatMap.get(d.seat) && seatMap.get(d.seat)!.stance !== 'judge'"
              class="stance-tile"
              :class="`stance-tile-${seatMap.get(d.seat)!.stance}`"
              aria-hidden="true"
            />
            <span class="font-bold">{{ seatMap.get(d.seat)?.name ?? d.seat }}</span>
            <span v-if="d.holds.length" class="small text-secondary mono">
              {{ t('report.dissent_holds', { labels: d.holds.join(' ') }) }}
            </span>
            <span v-if="d.rejects.length" class="small text-secondary mono">
              {{ t('report.dissent_rejects', { labels: d.rejects.join(' ') }) }}
            </span>
          </div>
          <blockquote v-if="d.position" class="quote prose m-0" :lang="lang ?? undefined">{{ d.position }}</blockquote>
        </div>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.quote { padding-left: 12px; border-left: 4px solid var(--ds-border-strong); }
</style>
