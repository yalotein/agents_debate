<script setup lang="ts">
// In-room sign-in dialog (design 34 section 9.6): when the stream sends `reset{reason:"auth"}` (the
// caller signed out, was removed, or lost the debate) or a room write gets 401, ask for sign-in
// over the room instead of redirecting, then reconnect the stream once signed in.
import { nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { ApiError } from '../../api/client'
import ErrorBlock from '../../components/ErrorBlock.vue'
import Modal from '../../components/Modal.vue'
import { online } from '../../online'
import { useSession } from '../../stores/session'
import { toast } from '../../toast'
import { meaning } from '../../ui/meaning'

const open = defineModel<boolean>('open', { required: true })
const emit = defineEmits<{ authenticated: [] }>()

const { t } = useI18n()
const route = useRoute()
const session = useSession()
const email = ref('')
const password = ref('')
const reveal = ref(false)
const busy = ref(false)
const error = ref<ApiError | null>(null)
const emailEl = ref<HTMLInputElement>()
const passwordEl = ref<HTMLInputElement>()
const errorEl = ref<InstanceType<typeof ErrorBlock>>()

watch(
  open,
  (isOpen) => {
    if (!isOpen) return
    if (!email.value && session.me?.email) email.value = session.me.email
    password.value = ''
    reveal.value = false
    error.value = null
  },
  { immediate: true },
)

function focusFirst(event: Event) {
  event.preventDefault()
  nextTick(() => (email.value ? passwordEl.value : emailEl.value)?.focus())
}

function wait(caught: ApiError): string {
  const seconds = Number(caught.details.retryAfter)
  return caught.code === 'RATE_LIMITED' && seconds > 0 ? t('auth.wait', { seconds }) : ''
}

async function submit() {
  if (busy.value || !online.value || !email.value || !password.value) return
  busy.value = true
  error.value = null
  try {
    await session.signIn(email.value, password.value)
    // The room reads the viewer's role from the workspace list, which a sign-in clears.
    await session.loadWorkspaces().catch(() => null)
    password.value = ''
    toast(t('room.reauth_success'))
    open.value = false
    emit('authenticated')
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
    password.value = ''
    setTimeout(() => errorEl.value?.focus())
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <Modal v-model:open="open" :title="t('room.reauth_title')" :description="t('room.reauth_purpose')" @opened="focusFirst">
    <ErrorBlock v-if="error" ref="errorEl" :error="error">
      <p v-if="wait(error)" class="small">{{ wait(error) }}</p>
    </ErrorBlock>
    <form class="flex flex-col gap-4" novalidate data-testid="room-signin-form" @submit.prevent="submit">
      <label class="flex flex-col gap-2">
        <span class="label text-secondary">{{ t('auth.email') }}</span>
        <input
          ref="emailEl"
          v-model="email"
          class="input"
          type="email"
          autocomplete="username"
          required
          placeholder="you@example.com"
          data-testid="room-signin-email"
        />
      </label>
      <label class="flex flex-col gap-2">
        <span class="label text-secondary">{{ t('auth.password') }}</span>
        <span class="flex">
          <input
            ref="passwordEl"
            v-model="password"
            class="input"
            :type="reveal ? 'text' : 'password'"
            autocomplete="current-password"
            required
            data-testid="room-signin-password"
          />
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
      <div class="flex flex-wrap items-center justify-between gap-2">
        <RouterLink :to="{ path: '/signin', query: { next: route.fullPath } }" class="small">
          {{ t('auth.go_to_signin') }}
        </RouterLink>
        <div class="flex gap-2">
          <button type="button" class="btn" @click="open = false">{{ t('common.cancel') }}</button>
          <button
            type="submit"
            class="btn btn-primary"
            :disabled="busy || !online || !email || !password"
            data-testid="room-signin-submit"
          >
            {{ busy ? t('auth.signing_in') : t('auth.sign_in') }}
          </button>
        </div>
      </div>
    </form>
  </Modal>
</template>
