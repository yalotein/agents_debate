<script setup lang="ts">
// A debate's status: icon, word and badge shape (design 31 section 2.5). Live is the one filled red
// badge; paused is the warning fill; stopped is dashed; failed uses the error colour, never red.
import { useI18n } from 'vue-i18n'
import type { Status } from '../api/debates'
import { meaning } from '../ui/meaning'

defineProps<{ status: Status }>()
const { t } = useI18n()
</script>

<template>
  <span class="badge label status" :class="`status-${status}`">
    <component :is="meaning[`status_${status}`]" :size="14" aria-hidden="true" />{{ t(`debate.status_${status}`) }}
  </span>
</template>

<style scoped>
.status { white-space: nowrap; }
.status-draft { color: var(--ds-text-muted); border-color: var(--ds-text-muted); }
.status-queued { color: var(--ds-text-secondary); }
.status-running { background: var(--ds-accent); border-color: var(--ds-accent); color: var(--ds-on-accent); }
.status-paused { background: var(--ds-warning-fill); border-color: var(--ds-warning-fill); color: var(--ds-on-warning-fill); }
.status-completed { color: var(--ds-text-primary); }
.status-stopped { color: var(--ds-text-secondary); border-style: dashed; }
.status-failed { color: var(--ds-error); border-color: var(--ds-error); }
</style>
