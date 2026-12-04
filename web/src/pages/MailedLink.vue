<script setup lang="ts">
// The landings of the mailed links (design 32 section 7.1, README ruling B4): an invite sets the
// first password (`auth.password_set`), a reset sets a new one and signs in (`auth.reset_confirm`),
// a sign-in link signs in (`auth.magic_redeem`). The token is out of the address before any call.
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { ApiError } from '../api/client'
import { auth_magic_redeem, auth_password_set, auth_reset_confirm } from '../api/identity'
import AuthCard from '../components/AuthCard.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import { online } from '../online'
import { useSession } from '../stores/session'
import { meaning } from '../ui/meaning'
import { dropToken, parseLink } from './mailedLink'

const PASSWORD_MIN = 12 // agents_memory's rule: 12 to 256 characters
const { t } = useI18n()
const router = useRouter()
const session = useSession()
const link = parseLink(window.location.hash)
const password = ref('')
const reveal = ref(false)
const busy = ref(false)
const done = ref(false)
const error = ref<ApiError | null>(null)
const setsPassword = link.purpose === 'invite' || link.purpose === 'password' || link.purpose === 'reset'
const again = computed(() =>
  link.purpose === 'magic' ? '/signin' : link.purpose === 'reset' ? '/reset-password' : null,
)
const title = computed(() => t(`page.link_${link.purpose === 'password' ? 'invite' : (link.purpose ?? 'broken')}.title`))
const purpose = computed(() => t(`page.link_${link.purpose === 'password' ? 'invite' : (link.purpose ?? 'broken')}.purpose`))

function caught(value: unknown) {
  error.value = value instanceof ApiError ? value : new ApiError('INTERNAL_ERROR', '')
}

async function signedIn() {
  await session.reload()
  await router.replace('/')
}

async function submit() {
  if (!link.token) return
  busy.value = true
  error.value = null
  try {
    if (link.purpose === 'reset') {
      await auth_reset_confirm({ token: link.token, password: password.value })
      await signedIn()
    } else {
      await auth_password_set({ token: link.token, password: password.value })
      done.value = true
    }
  } catch (value) {
    caught(value)
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  dropToken(window.location, window.history)
  if (link.purpose === 'workspaces') {
    await router.replace('/w')
  } else if (link.purpose === 'magic' && link.token) {
    busy.value = true
    try {
      await auth_magic_redeem({ token: link.token })
      await signedIn()
    } catch (value) {
      caught(value)
    } finally {
      busy.value = false
    }
  }
})
</script>

<template>
  <AuthCard :title="title" :purpose="purpose">
    <ErrorBlock v-if="!link.purpose || (!link.token && link.purpose !== 'workspaces')" :error="t('auth.link_broken')" />
    <ErrorBlock v-if="error" :error="error">
      <p class="small mt-1">
        <RouterLink v-if="again" :to="again">{{ t('auth.send_new_link') }}</RouterLink>
        <span v-else>{{ t('auth.ask_owner') }}</span>
      </p>
    </ErrorBlock>
    <p v-if="link.purpose === 'magic' && busy" aria-busy="true">{{ t('auth.signing_in') }}</p>
    <div v-if="done" class="flex flex-col gap-4" role="status">
      <p class="flex gap-2">
        <component :is="meaning.success" :size="20" class="shrink-0 text-success" aria-hidden="true" />
        {{ t('auth.password_is_set') }}
      </p>
      <RouterLink to="/signin" class="btn btn-primary no-underline">{{ t('auth.sign_in') }}</RouterLink>
    </div>
    <form v-else-if="setsPassword && link.token" class="flex flex-col gap-4" novalidate @submit.prevent="submit">
      <label class="flex flex-col gap-2">
        <span class="label text-secondary">{{ t('auth.new_password') }}</span>
        <span class="flex">
          <input
            v-model="password"
            class="input"
            :type="reveal ? 'text' : 'password'"
            autocomplete="new-password"
            minlength="12"
            maxlength="256"
            aria-describedby="password-rule"
            required
          />
          <button type="button" class="btn" :aria-pressed="reveal" :aria-label="t('auth.show_password')" @click="reveal = !reveal">
            <component :is="reveal ? meaning.hideSecret : meaning.showSecret" :size="16" aria-hidden="true" />
          </button>
        </span>
        <span id="password-rule" class="small text-secondary">{{ t('auth.password_rule', { min: PASSWORD_MIN }) }}</span>
      </label>
      <button type="submit" class="btn btn-primary" :disabled="busy || !online || password.length < PASSWORD_MIN">
        {{ t('auth.set_password') }}
      </button>
    </form>
    <p class="mt-4"><RouterLink to="/signin">{{ t('auth.back_to_signin') }}</RouterLink></p>
  </AuthCard>
</template>
