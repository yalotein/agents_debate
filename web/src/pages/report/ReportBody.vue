<script setup lang="ts">
// The Report tab of design 32 section 7.6, on what `result.get` returns today: the verdict card, the
// judge's text, an imported archive's blind spots, and the method. Positions, the claim map, evidence,
// open questions and dissent come from the `debate-result/1` document of Wave 7 (row 7.5) and are not
// drawn until then (30 section 0.6: no dead tabs). Nothing is invented where the judge wrote nothing.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { ENDED, type Debate } from '../../api/debates'
import SeatLine from '../../components/SeatLine.vue'
import SafeText from '../../render/SafeText'
import { meaning } from '../../ui/meaning'
import { confidenceLevel, type Entry, type Verdict } from './record'

const props = defineProps<{ debate: Debate; verdict: Verdict | null; entries: Entry[]; letters: Map<string, string> }>()
const { t, te } = useI18n()
const level = computed(() => (props.verdict?.confidence == null ? null : confidenceLevel(props.verdict.confidence)))
const filled = computed(() => ({ low: 1, medium: 2, high: 3 })[level.value ?? 'low'])
const counts = computed(() => ({
  speeches: props.entries.filter((e) => e.kind === 'speech').length,
  messages: props.entries.filter((e) => e.kind === 'message').length,
  failed: props.entries.filter((e) => e.kind === 'failed').length,
}))
const reason = computed(() => {
  const code = props.verdict?.reason
  const key = `report.no_synthesis_${code?.toLowerCase()}`
  return code && te(key) ? t(key) : null
})
const ended = computed(() => {
  const code = props.debate.statusReason
  if (!code) return t(`debate.status_${props.debate.status}`)
  return te(`report.ended_${code}`) ? t(`report.ended_${code}`) : code // a reason this build has no words for
})
</script>

<template>
  <section class="card mb-6" :aria-labelledby="'verdict'">
    <div class="mb-2 flex flex-wrap items-center justify-between gap-2">
      <h2 id="verdict" class="label">{{ t('report.verdict') }}</h2>
      <span v-if="level" class="flex items-center gap-2" :aria-label="t('report.confidence', { level: t(`report.level_${level}`) })">
        <span class="label text-secondary">{{ t('report.confidence_word') }}</span>
        <span v-for="n in 3" :key="n" class="square" :class="{ on: n <= filled }" aria-hidden="true" />
        <span class="label">{{ t(`report.level_${level}`) }}</span>
      </span>
    </div>
    <template v-if="verdict?.decided">
      <p class="statement">{{ verdict.recommendation }}</p>
      <p v-if="verdict.claims.length" class="small mt-2">{{ t('report.rests_on', { claims: verdict.claims.join(' ') }) }}</p>
      <p class="small mt-2 text-secondary">{{ t('report.model_written') }}</p>
    </template>
    <div v-else class="warning">
      <component :is="meaning.warning" :size="20" aria-hidden="true" />
      <div>
        <p class="font-bold">{{ verdict ? t('report.no_synthesis') : t('report.not_ready') }}</p>
        <p v-if="reason" class="small">{{ reason }}</p>
      </div>
    </div>
  </section>

  <section v-if="verdict?.text" class="mb-6">
    <h2 class="label mb-2">{{ verdict.decided || debate.imported ? t('report.judge_text') : t('report.computed_text') }}</h2>
    <SafeText :text="verdict.text" />
  </section>

  <section v-if="verdict?.blindSpots.length" class="mb-6">
    <h2 class="label mb-2">{{ t('report.blind_spots', { n: verdict.blindSpots.length }) }}</h2>
    <ul class="ml-5 list-disc">
      <li v-for="(spot, i) in verdict.blindSpots" :key="i" class="prose">{{ spot }}</li>
    </ul>
  </section>

  <section>
    <h2 class="label mb-2">{{ t('report.method') }}</h2>
    <dl class="method">
      <template v-if="ENDED.includes(debate.status)">
        <dt class="label text-secondary">{{ t('report.how_it_ended') }}</dt>
        <dd>{{ ended }}</dd>
      </template>
      <dt class="label text-secondary">{{ t('report.rounds') }}</dt>
      <dd>{{ debate.config.rounds ? t('report.rounds_of', { n: debate.round, max: debate.config.rounds }) : debate.round }}</dd>
      <dt class="label text-secondary">{{ t('report.counts') }}</dt>
      <dd>{{ t('report.counts_text', counts) }}</dd>
      <dt class="label text-secondary">{{ t('setup.roster') }}</dt>
      <dd class="flex flex-col gap-1">
        <SeatLine v-for="seat in debate.seats" :key="seat.id" :seat="seat" :letter="letters.get(seat.id)" />
      </dd>
      <template v-if="debate.imported">
        <dt class="label text-secondary">{{ t('debate.imported') }}</dt>
        <dd>{{ t('report.imported_text') }}</dd>
      </template>
    </dl>
  </section>
</template>

<style scoped>
.statement { font: 700 20px/28px var(--ds-font-heading); overflow-wrap: anywhere; }
.square { display: inline-block; width: 12px; height: 12px; border: 2px solid var(--ds-text-primary); }
.square.on { background: var(--ds-text-primary); }
.warning { display: flex; gap: 12px; padding: 12px 16px; border: 2px solid var(--ds-warning); }
.method { display: grid; grid-template-columns: 180px 1fr; gap: 8px 16px; }
@media (max-width: 768px) { .method { grid-template-columns: 1fr; } }
</style>
