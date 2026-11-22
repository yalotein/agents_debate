<script setup lang="ts">
// Accept an invite (design 33 section 7.12). There is no capability that reads an invite before it
// is accepted, so the page shows no team name or inviter; Decline waits for Wave 10 (35 B4).
import { storeToRefs } from 'pinia'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '../api/client'
import { invites_accept } from '../api/identity'
import AuthCard from '../components/AuthCard.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import { online } from '../online'
import { useSession } from '../stores/session'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const session = useSession()
const { me } = storeToRefs(session)
const inviteId = String(route.params.inviteId)
const busy = ref(false)
const error = ref<ApiError | null>(null)

async function accept() {
  busy.value = true
  error.value = null
  try {
    const joined = await invites_accept(inviteId)
    await session.loadWorkspaces(true)
    session.remember(joined.teamId)
    await router.push(`/w/${encodeURIComponent(joined.teamId)}`)
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  } finally {
    busy.value = false
  }
}

async function switchAccount() {
  await session.signOut()
  await router.push({ path: '/signin', query: { next: route.fullPath } })
}
</script>

<template>
  <AuthCard :title="t('page.invite.title')" :purpose="t('page.invite.purpose')">
    <ErrorBlock v-if="error" :error="error">
      <p class="small mt-1">{{ t('auth.ask_owner') }}</p>
      <button v-if="error.code === 'NOT_FOUND'" type="button" class="link small" @click="switchAccount">
        {{ t('invite.switch_account') }}
      </button>
    </ErrorBlock>
    <p v-if="me" class="mb-4 text-secondary">{{ t('invite.signed_in_as', { email: me.email }) }}</p>
    <button v-if="me" type="button" class="btn btn-primary w-full" :disabled="busy || !online" @click="accept">
      {{ t('invite.accept') }}
    </button>
    <RouterLink
      v-else
      :to="{ path: '/signin', query: { next: route.fullPath } }"
      class="btn btn-primary w-full no-underline"
    >
      {{ t('invite.sign_in_to_accept') }}
    </RouterLink>
  </AuthCard>
</template>
