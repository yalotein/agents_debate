<script setup lang="ts">
// Sign in (design 32 section 7.1): email and password, or a mailed sign-in link. There is no
// sign-up: people join by invite. The session becomes an HttpOnly cookie; then `next` or the last
// workspace.
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '../api/client'
import { auth_magic_request } from '../api/identity'
import AuthCard from '../components/AuthCard.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import { safeNext } from '../nextPath'
import { online } from '../online'
import { useSession } from '../stores/session'
import { meaning } from '../ui/meaning'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const session = useSession()
const email = ref('')
const password = ref('')
const reveal = ref(false)
const byLink = ref(false)
const busy = ref(false)
const sent = ref(false)
const error = ref<ApiError | null>(null)
const block = ref<InstanceType<typeof ErrorBlock>>()

function wait(caught: ApiError): string {
  const seconds = Number(caught.details.retryAfter)
  return caught.code === 'RATE_LIMITED' && seconds > 0 ? t('auth.wait', { seconds }) : ''
}

async function submit() {
  busy.value = true
  error.value = null
  try {
    if (byLink.value) {
      await auth_magic_request({ email: email.value })
      sent.value = true
    } else {
      await session.signIn(email.value, password.value)
      await router.replace(safeNext(route.query.next))
    }
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
    password.value = ''
    setTimeout(() => block.value?.focus())
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <AuthCard :title="t('page.signin.title')" :purpose="t('page.signin.purpose')">
    <ErrorBlock v-if="error" ref="block" :error="error">
      <p v-if="wait(error)" class="small">{{ wait(error) }}</p>
    </ErrorBlock>
    <p v-if="sent" class="mb-4 flex gap-2" role="status">
      <component :is="meaning.success" :size="20" class="shrink-0 text-success" aria-hidden="true" />
      {{ t('auth.link_sent') }}
    </p>
    <form class="flex flex-col gap-4" novalidate @submit.prevent="submit">
      <label class="flex flex-col gap-2">
        <span class="label text-secondary">{{ t('auth.email') }}</span>
        <input v-model="email" class="input" type="email" autocomplete="username" required placeholder="you@example.com" />
      </label>
      <label v-if="!byLink" class="flex flex-col gap-2">
        <span class="label text-secondary">{{ t('auth.password') }}</span>
        <span class="flex">
          <input v-model="password" class="input" :type="reveal ? 'text' : 'password'" autocomplete="current-password" required />
          <button
            type="button"
            class="btn"
            :aria-pressed="reveal"
            :aria-label="t('auth.show_password')"
            :title="t('auth.show_password')"
            @click="reveal = !reveal"
          >
            <component :is="reveal ? meaning.hideSecret : meaning.showSecret" :size="16" aria-hidden="true" />
          </button>
        </span>
      </label>
      <button type="submit" class="btn btn-primary" :disabled="busy || !online || !email || (!byLink && !password)">
        {{ busy ? t('auth.signing_in') : byLink ? t('auth.send_link') : t('auth.sign_in') }}
      </button>
    </form>
    <div class="mt-4 flex flex-col gap-2 sm:flex-row sm:justify-between">
      <button type="button" class="link bg-transparent p-0 text-left" @click="byLink = !byLink; sent = false">
        {{ byLink ? t('auth.use_password') : t('auth.use_link') }}
      </button>
      <RouterLink to="/reset-password">{{ t('auth.forgot') }}</RouterLink>
    </div>
    <template #after>
      <p class="text-center text-secondary">{{ t('auth.no_account') }}</p>
    </template>
  </AuthCard>
</template>
