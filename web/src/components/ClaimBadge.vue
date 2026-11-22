<script setup lang="ts">
// Claim state badge (design 31 section 2.5, ruling 35 A1, ruling F62): icon + word + border style.
// Never green (green would read as "fact-checked"). Agreed uses check-check + solid border + 4px left bar.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { meaning } from '../ui/meaning'
import type { ClaimBadgeKey } from './ledgerModel'

const props = defineProps<{ badge: ClaimBadgeKey }>()
const { t } = useI18n()
const icon = computed(() => meaning[`claim_${props.badge}`])
const cls = computed(() => {
  if (props.badge === 'open' || props.badge === 'unanswered') return 'badge-warn'
  if (props.badge === 'agreed') return 'badge-agreed'
  if (props.badge === 'conceded') return 'badge-conceded'
  return 'badge-contested'
})
</script>

<template>
  <span
    class="badge label claim-badge"
    :class="cls"
    :title="t(`claim.help_${badge}`)"
    :data-claim-badge="badge"
  >
    <component :is="icon" :size="14" aria-hidden="true" />
    <span>{{ t(`claim.state_${badge}`) }}</span>
  </span>
</template>

<style scoped>
.claim-badge { white-space: nowrap; }
</style>
