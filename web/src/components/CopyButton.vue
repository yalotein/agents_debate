<script setup lang="ts">
// Copy reads "Copied" for 2 seconds; where the browser refuses, it asks for a copy by hand
// (design 33 section 7.13).
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { meaning } from '../ui/meaning'

const props = defineProps<{ text: string; small?: boolean; label?: string }>()
const { t } = useI18n()
const state = ref<'idle' | 'copied' | 'refused'>('idle')

async function copy() {
  try {
    await navigator.clipboard.writeText(props.text)
    state.value = 'copied'
  } catch {
    state.value = 'refused'
  }
  setTimeout(() => (state.value = 'idle'), 2000)
}
</script>

<template>
  <button type="button" class="btn" :class="{ 'btn-small': small }" @click="copy">
    <component :is="meaning.copy" :size="16" aria-hidden="true" />
    <span aria-live="polite">{{ state === 'idle' && label ? label : t(`common.copy_${state}`) }}</span>
  </button>
</template>
