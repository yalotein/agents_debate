<script setup lang="ts">
// A new seat token, shown once (design 33 section 7.10, ruling B5): the token in a mono box with
// Copy, and the commands to run on the agent's machine. The token goes in on stdin, so it is in
// neither the commands nor the shell's history. The dialog around it closes only on "I saved it".
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import CopyButton from '../../components/CopyButton.vue'
import { meaning } from '../../ui/meaning'
import { seatCommands } from './agent'

const props = defineProps<{ token: string; ws: string; name: string }>()
const { t } = useI18n()
const steps = computed(() =>
  seatCommands(window.location.origin, props.ws, props.name).map((command, i) => ({
    command,
    text: i ? t('agents.step_seat') : t('agents.step_address'),
  })),
)
</script>

<template>
  <div class="flex flex-col gap-4">
    <p class="flex items-start gap-2">
      <component :is="meaning.warning" :size="20" class="shrink-0 text-warning" aria-hidden="true" />
      {{ t('agents.token_store_it') }}
    </p>
    <p class="mono break-all border-2 border-strong bg-bg-tertiary p-3" data-testid="seat-token">{{ token }}</p>
    <div class="flex justify-end"><CopyButton :text="token" /></div>
    <ol class="rows">
      <li v-for="(step, index) in steps" :key="index" class="row">
        <span class="w-full">{{ index + 1 }}. {{ step.text }}</span>
        <pre class="mono code min-w-0 flex-1">{{ step.command }}</pre>
        <CopyButton :text="step.command" small />
      </li>
    </ol>
  </div>
</template>

<style scoped>
.code {
  margin: 0;
  padding: 8px 12px;
  overflow-x: auto;
  white-space: pre;
  background: var(--ds-bg-tertiary);
  overflow-wrap: normal;
}
</style>
