<script setup lang="ts">
// The transcript (design 32 sections 7.5 and 7.6): every speech, message and system line in order,
// read-only, with a seat filter and optional claim filter/highlight. Speech and message text is
// untrusted: it reaches the page only through SafeText. A source link opens in a new tab without
// the opener or the referrer.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { SeatOut } from '../../api/debates'
import SeatLine from '../../components/SeatLine.vue'
import { prefs } from '../../prefs'
import SafeText from '../../render/SafeText'
import { meaning } from '../../ui/meaning'
import type { Entry } from './record'

const props = defineProps<{
  entries: Entry[]
  letters: Map<string, string>
  seats: SeatOut[]
  states?: Map<string, string>
  claimFilter?: { label: string; seqs: Set<number> } | null
  lang?: string | null
}>()
const emit = defineEmits<{ clearClaim: [] }>()

const { t } = useI18n()
const only = ref('')
const KINDS = ['comment', 'question', 'flag']
const shown = computed(() =>
  props.entries.filter((entry) => {
    if (only.value && !(entry.kind === 'speech' || entry.kind === 'failed' ? entry.seat?.id === only.value : false)) {
      return false
    }
    if (props.claimFilter) {
      return entry.kind === 'speech' && props.claimFilter.seqs.has(entry.seq)
    }
    return true
  }),
)
/** A round divider before the first entry of each new round. */
const divider = (i: number) => {
  const entry = shown.value[i]
  if (entry.kind !== 'speech' && entry.kind !== 'failed') return null
  const before = shown.value.slice(0, i).reverse().find((e) => e.kind === 'speech' || e.kind === 'failed')
  return entry.round && (before as { round: number | null } | undefined)?.round !== entry.round ? entry.round : null
}
</script>

<template>
  <div class="mb-4 flex flex-wrap items-center gap-2">
    <label class="label" for="seat-filter">{{ t('report.filter') }}</label>
    <select id="seat-filter" v-model="only" class="input w-auto">
      <option value="">{{ t('report.all_seats') }}</option>
      <option v-for="seat in seats" :key="seat.id" :value="seat.id">{{ letters.get(seat.id) ?? '' }} {{ seat.name }}</option>
    </select>
    <span v-if="claimFilter" class="badge label claim-filter-chip" data-testid="claim-stream-filter">
      {{ t('room.filtered_claim', { label: claimFilter.label }) }}
      <button type="button" class="link label ml-2" @click="emit('clearClaim')">{{ t('room.clear_claim_filter') }}</button>
    </span>
  </div>
  <p v-if="!shown.length" class="text-secondary">
    {{ claimFilter ? t('room.no_speeches_for_claim', { label: claimFilter.label }) : t('report.no_speech') }}
  </p>
  <ol v-else class="stream">
    <li v-for="(entry, i) in shown" :key="entry.seq">
      <h2 v-if="divider(i)" class="divider label">{{ t('report.round', { n: divider(i) }) }}</h2>
      <article
        v-if="entry.kind === 'speech'"
        :id="`s${entry.seq}`"
        class="speech"
        :class="[`rail-${entry.seat?.stance ?? 'neutral'}`, { 'speech-highlighted': Boolean(claimFilter) }]"
        :style="{ fontSize: `${prefs.speechSize}px` }"
        :lang="lang ?? undefined"
      >
        <h3 class="mb-2 flex flex-wrap items-center gap-2 text-base">
          <SeatLine v-if="entry.seat" :seat="entry.seat" :letter="letters.get(entry.seat.id)" />
          <span v-else class="name">{{ entry.speaker }}</span>
          <span v-if="entry.stage" class="label text-secondary">{{ t(`debate.stage_${entry.stage}`) }}</span>
          <span v-if="entry.ledgerParse === 'failed'" class="badge label badge-warn">
            <component :is="meaning.warning" :size="12" aria-hidden="true" />{{ t('room.claims_not_read') }}
          </span>
        </h3>
        <SafeText :text="entry.text" />
        <ul v-if="entry.sources.length" class="mt-3 flex flex-col gap-1">
          <li v-for="(source, n) in entry.sources" :key="n" class="small">
            <span class="mono mr-2">[{{ n + 1 }}]</span>
            <a :href="source.url" target="_blank" rel="noopener noreferrer nofollow">{{ source.title }}</a>
          </li>
        </ul>
      </article>
      <div v-else-if="entry.kind === 'failed'" class="failed">
        <component :is="meaning.error" :size="16" class="text-error" aria-hidden="true" />
        <span><span class="label mr-2 text-error">{{ t('error.word') }}</span>{{ t('report.failed', { name: entry.speaker }) }}</span>
        <span class="mono">{{ entry.code }}</span>
      </div>
      <div v-else-if="entry.kind === 'message'" class="message">
        <p class="label mb-1">
          {{ t('report.message', { sender: entry.sender, kind: KINDS.includes(entry.messageKind) ? t(`room.kind_${entry.messageKind}`) : entry.messageKind }) }}<template v-if="entry.target"> - {{ t('report.to', { name: entry.target.name }) }}</template>
          <span v-if="states?.get(entry.id)" class="badge ml-2" :class="`msg-${states.get(entry.id)}`">{{ t(`room.message_${states.get(entry.id)}`) }}</span>
        </p>
        <SafeText :text="entry.text" />
      </div>
      <p v-else class="system label">{{ t(`report.event_${entry.key}`, { n: entry.round ?? '' }) }}</p>
    </li>
  </ol>
</template>

<style scoped>
.stream { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 16px; }
.stream > li { content-visibility: auto; contain-intrinsic-size: auto 120px; }
.divider { padding: 8px 0; border-bottom: 2px solid var(--ds-border); }
.speech { padding: 16px; background: var(--ds-bg-surface); border: 2px solid var(--ds-border); }
.speech-highlighted { background: var(--ds-accent-muted); border-color: var(--ds-accent); }
.claim-filter-chip { background: var(--ds-accent-muted); border-color: var(--ds-accent); }
.rail-support { border-left: 6px solid var(--ds-stance-support); }
.rail-oppose { position: relative; padding-right: 22px; }
.rail-oppose::after {
  content: ""; position: absolute; top: 0; right: 0; bottom: 0; width: 6px;
  background: repeating-linear-gradient(45deg, var(--ds-stance-oppose) 0 2px, transparent 2px 4px);
}
.rail-neutral { border-top: 6px double var(--ds-stance-neutral); }
.failed { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; padding: 12px 16px; border: 2px solid var(--ds-error); }
.message { padding: 12px 0; border-top: 2px solid var(--ds-text-primary); border-bottom: 2px solid var(--ds-text-primary); }
.msg-dropped { border-color: var(--ds-error); color: var(--ds-error); }
.system { text-align: center; color: var(--ds-text-secondary); }
.name { font-weight: 700; overflow-wrap: anywhere; }
</style>
