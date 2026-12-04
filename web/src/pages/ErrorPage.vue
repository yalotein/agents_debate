<script setup lang="ts">
// The error boundary (design 33 section 7.16): what happened, the request id, Try again. When the
// network is the cause, the page says "You are offline" and retries when the connection returns.
import { computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ApiError, OFFLINE } from '../api/client'
import { appError } from '../appError'
import CopyButton from '../components/CopyButton.vue'
import PageHeader from '../components/PageHeader.vue'
import { online } from '../online'
import { meaning } from '../ui/meaning'

const props = defineProps<{ error: ApiError }>()
const { t } = useI18n()
const offline = computed(() => props.error.code === OFFLINE)

function retry() {
  appError.value = null
  window.location.reload()
}

watch(online, (value) => {
  if (value && offline.value) retry()
})
</script>

<template>
  <div class="mx-auto flex max-w-[640px] flex-col gap-4 pt-8">
    <component :is="offline ? meaning.offline : meaning.error" :size="32" :class="offline ? '' : 'text-error'" aria-hidden="true" />
    <PageHeader
      :title="offline ? t('page.error.offline_title') : t('page.error.title')"
      :purpose="offline ? t('page.error.offline_purpose') : error.message || t('page.error.purpose')"
    />
    <p v-if="error.requestId" class="flex flex-wrap items-center gap-2 text-secondary">
      {{ t('error.request_id') }} <span class="mono">{{ error.requestId }}</span>
      <CopyButton :text="error.requestId" small />
    </p>
    <div class="flex flex-wrap gap-4">
      <button type="button" class="btn btn-primary" @click="retry">{{ t('common.try_again') }}</button>
      <a href="/" class="btn no-underline">{{ t('page.not_found.home') }}</a>
    </div>
  </div>
</template>
