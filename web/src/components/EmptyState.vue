<script setup lang="ts">
// The empty state: a 24px icon, a title, one sentence, at most one button (design 32 section 7.0).
import type { Component } from 'vue'

// A Lucide v1 icon is a functional component, a function: the prop is a component, never `object`.
defineProps<{ icon: Component; title: string; text: string }>()
</script>

<template>
  <div class="card flex flex-col items-start gap-2">
    <component :is="icon" :size="24" aria-hidden="true" />
    <h3>{{ title }}</h3>
    <p class="text-secondary">{{ text }}</p>
    <slot />
  </div>
</template>
