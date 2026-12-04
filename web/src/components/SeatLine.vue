<script setup lang="ts">
// One seat, read the same way everywhere (design 31 section 2.5): letter, stance tile and word, the
// name, then its kind. A judge has the scale icon and no tile. A Codex seat names its product beside
// the kind's word: two local agents read alike otherwise, and the web seats both (ruling F103). An
// imported seat (ruling F30) says which provider the archive named. Names and providers are text from
// other people: interpolated, never HTML.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Seat, SeatOut } from '../api/debates'
import { meaning } from '../ui/meaning'

const props = defineProps<{ seat: Seat | SeatOut; letter?: string; compact?: boolean; holder?: string | null }>()
const { t } = useI18n()
const kindIcon = computed(() => {
  if (props.seat.kind === 'connected') return meaning.connectedAgent
  if (props.seat.kind === 'a2a') return meaning.remoteAgent
  return props.seat.kind === 'human' ? null : meaning.localAgent
})
const provider = computed(() => ('importedProvider' in props.seat ? props.seat.importedProvider : null))
</script>

<template>
  <span class="seat">
    <span v-if="letter" class="mono">{{ letter }}</span>
    <component :is="meaning.judge" v-if="seat.stance === 'judge'" :size="16" aria-hidden="true" />
    <span v-else class="tile" :class="`tile-${seat.stance}`" aria-hidden="true" />
    <span class="label">{{ t(`debate.stance_${seat.stance}`) }}</span>
    <span class="name">{{ seat.name }}</span>
    <span v-if="!compact" class="badge label kind" :class="{ remote: seat.kind === 'connected' || seat.kind === 'a2a' }">
      <component :is="kindIcon" v-if="kindIcon" :size="14" aria-hidden="true" />{{ t(`debate.kind_${seat.kind}`) }}<template v-if="seat.kind === 'codex'"> · {{ t('debate.product_codex') }}</template>
    </span>
    <span v-if="!compact && seat.model" class="small text-secondary">{{ seat.model }}</span>
    <span v-if="!compact && holder" class="small text-secondary holder">{{ holder }}</span>
    <span v-if="!compact && provider" class="small text-secondary">{{ t('debate.imported_provider', { provider }) }}</span>
  </span>
</template>

<style scoped>
.seat { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 6px; min-width: 0; }
.name { font-weight: 700; overflow-wrap: anywhere; }
.holder { overflow-wrap: anywhere; }
.tile { display: inline-block; width: 16px; height: 16px; flex: none; border: 2px solid var(--ds-stance-support); }
.tile-support { background: var(--ds-stance-support); }
.tile-oppose {
  border-color: var(--ds-stance-oppose);
  background: repeating-linear-gradient(45deg, var(--ds-stance-oppose) 0 2px, transparent 2px 4px);
}
.tile-neutral { border-color: var(--ds-stance-neutral); background: transparent; }
.kind { flex: none; white-space: nowrap; } /* one line at 390px, its icon beside the words */
.kind.remote { border-style: double; border-width: 4px; }
</style>
