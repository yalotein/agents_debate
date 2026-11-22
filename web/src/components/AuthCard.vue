<script setup lang="ts">
// The frame of the signed-out pages (design 32 section 7.1): the wordmark and one card.
import PageHeader from './PageHeader.vue'

defineProps<{ title: string; purpose?: string }>()
</script>

<template>
  <div class="mx-auto flex w-full max-w-[440px] flex-col gap-6 pt-8">
    <div class="text-center">
      <p class="display" style="color: var(--ds-accent-text)">AGENTS DEBATE</p>
    </div>
    <div class="card">
      <PageHeader :title="title" :purpose="purpose" />
      <slot />
    </div>
    <slot name="after" />
  </div>
</template>
