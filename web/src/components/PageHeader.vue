<script setup lang="ts">
// Every page: one h1 and one sentence saying what the page is for (design 32 section 7.0, DUI-14).
// The browser tab reads "<title> - <workspace> - Agents Debate".
import { watchEffect } from 'vue'

const props = defineProps<{ title: string; purpose?: string; workspace?: string }>()
watchEffect(() => {
  document.title = [props.title, props.workspace, 'Agents Debate'].filter(Boolean).join(' - ')
})
</script>

<template>
  <div class="mb-6 flex flex-wrap items-start justify-between gap-4">
    <div>
      <h1>{{ title }}</h1>
      <p v-if="purpose" class="mt-1 text-secondary">{{ purpose }}</p>
    </div>
    <div class="flex w-full flex-wrap gap-2 sm:w-auto"><slot /></div>
  </div>
</template>
