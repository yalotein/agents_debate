<script setup lang="ts">
// An error is the octagon, the word ERROR in the error colour, the message in textPrimary, a 2px
// error border on a surface block, and the request id with Copy (design 31 section 2.4).
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ApiError, OFFLINE } from '../api/client'
import { meaning } from '../ui/meaning'
import CopyButton from './CopyButton.vue'

const props = defineProps<{ error: ApiError | string; retry?: boolean }>()
defineEmits<{ retry: [] }>()
const { t } = useI18n()
const root = ref<HTMLElement>()
const text = computed(() => {
  if (typeof props.error === 'string') return props.error
  if (props.error.code === OFFLINE) return t('state.offline')
  return props.error.message || t('error.unknown')
})
const requestId = computed(() => (typeof props.error === 'string' ? null : props.error.requestId))
defineExpose({ focus: () => root.value?.focus() })
</script>

<template>
  <div ref="root" class="error-block" role="alert" tabindex="-1">
    <component :is="meaning.error" :size="20" class="shrink-0 text-error" aria-hidden="true" />
    <div class="flex-1">
      <p><span class="label mr-2 text-error">{{ t('error.word') }}</span>{{ text }}</p>
      <slot />
      <p v-if="requestId" class="small mt-1 flex flex-wrap items-center gap-2 text-secondary">
        {{ t('error.request_id') }} <span class="mono">{{ requestId }}</span>
        <CopyButton :text="requestId" small />
      </p>
    </div>
    <button v-if="retry" type="button" class="btn" @click="$emit('retry')">{{ t('common.retry') }}</button>
  </div>
</template>

<style scoped>
.error-block {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  padding: 12px 16px;
  margin-bottom: 16px;
  background: var(--ds-bg-surface);
  border: 2px solid var(--ds-error);
}
</style>
