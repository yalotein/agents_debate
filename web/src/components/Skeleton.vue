<script setup lang="ts">
// Loading: static blocks, no shimmer; after 10 seconds "Still loading" and Retry (design 32 section 7.0).
import { onBeforeUnmount, ref } from 'vue'
import { useI18n } from 'vue-i18n'

withDefaults(defineProps<{ rows?: number }>(), { rows: 3 })
defineEmits<{ retry: [] }>()
const { t } = useI18n()
const slow = ref(false)
const timer = setTimeout(() => (slow.value = true), 10000)
onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <div aria-busy="true" class="flex flex-col gap-2">
    <span class="sr-only">{{ t('state.loading') }}</span>
    <div v-for="row in rows" :key="row" class="skeleton h-10" />
    <p v-if="slow" class="flex items-center gap-2 text-secondary">
      {{ t('state.still_loading') }}
      <button type="button" class="btn" @click="$emit('retry')">{{ t('common.retry') }}</button>
    </p>
  </div>
</template>
