<script setup lang="ts">
// Forgot password (design 32 section 7.1): one email field; the answer is the same for every address.
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ApiError } from '../api/client'
import { auth_reset_request } from '../api/identity'
import AuthCard from '../components/AuthCard.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import { online } from '../online'
import { meaning } from '../ui/meaning'

const { t } = useI18n()
const email = ref('')
const busy = ref(false)
const sent = ref(false)
const error = ref<ApiError | null>(null)

async function submit() {
  busy.value = true
  error.value = null
  try {
    await auth_reset_request({ email: email.value })
    sent.value = true
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <AuthCard :title="t('page.reset_request.title')" :purpose="t('page.reset_request.purpose')">
    <ErrorBlock v-if="error" :error="error" />
    <p v-if="sent" class="mb-4 flex gap-2" role="status">
      <component :is="meaning.success" :size="20" class="shrink-0 text-success" aria-hidden="true" />
      {{ t('auth.reset_sent') }}
    </p>
    <form class="flex flex-col gap-4" novalidate @submit.prevent="submit">
      <label class="flex flex-col gap-2">
        <span class="label text-secondary">{{ t('auth.email') }}</span>
        <input v-model="email" class="input" type="email" autocomplete="username" required />
      </label>
      <button type="submit" class="btn btn-primary" :disabled="busy || !online || !email">{{ t('auth.send_reset') }}</button>
    </form>
    <p class="mt-4"><RouterLink to="/signin">{{ t('auth.back_to_signin') }}</RouterLink></p>
  </AuthCard>
</template>
