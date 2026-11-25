<script setup lang="ts">
// Accept an invite (design 33 section 7.12). Signed in, the page finds this invite in `invites.mine`
// and shows the workspace, the role offered and the expiry before Accept; signed out, the card stays
// private and offers "Sign in to accept". The inviter is named by the email `invites.mine` sends
// beside their account id (`invited_by_email`, I-048 b), by the part before the @ (ruling F40);
// when it sends none, the role is named alone. The account id itself is never put on screen.
import { storeToRefs } from 'pinia'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '../api/client'
import { invites_accept, invites_mine, type MyInvite } from '../api/identity'
import AuthCard from '../components/AuthCard.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import { senderName } from '../components/names'
import Skeleton from '../components/Skeleton.vue'
import { absolute } from '../format'
import { online } from '../online'
import { useSession } from '../stores/session'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const session = useSession()
const { me } = storeToRefs(session)
const inviteId = computed(() => String(route.params.inviteId))
const details = ref<MyInvite | null>(null)
const loadingDetails = ref(false)
const busy = ref(false)
const error = ref<ApiError | null>(null)
let ticket = 0

const title = computed(() =>
  details.value ? t('invite.join_team', { name: details.value.teamName ?? details.value.teamId }) : t('page.invite.title'),
)
const roleWord = computed(() => (details.value ? t(`workspace.role_${details.value.role}`) : ''))

/** The inviter's line (7.12: "Invited by Diana Wu as MEMBER"); without their email, the role alone. */
const invitedLine = computed(() => {
  const found = details.value
  if (!found) return ''
  return found.invitedByEmail
    ? t('invite.invited_by_as', { by: senderName(found.invitedByEmail), role: roleWord.value })
    : t('invite.invited_as', { role: roleWord.value })
})

async function loadDetails() {
  const mine = ++ticket
  if (!me.value) {
    details.value = null
    loadingDetails.value = false
    return
  }
  loadingDetails.value = true
  try {
    const found = (await invites_mine()).invites ?? []
    if (mine !== ticket) return
    details.value = found.find((item) => item.inviteId === inviteId.value) ?? null
  } catch {
    if (mine === ticket) details.value = null
  } finally {
    if (mine === ticket) loadingDetails.value = false
  }
}

watch([me, inviteId], loadDetails, { immediate: true })

async function accept() {
  busy.value = true
  error.value = null
  try {
    const joined = await invites_accept(inviteId.value)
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
  <AuthCard :title="title" :purpose="t('page.invite.purpose')">
    <ErrorBlock v-if="error" :error="error">
      <p class="small mt-1">{{ t('auth.ask_owner') }}</p>
      <button v-if="error.code === 'NOT_FOUND'" type="button" class="link small" @click="switchAccount">
        {{ t('invite.switch_account') }}
      </button>
    </ErrorBlock>
    <Skeleton v-if="me && loadingDetails" :rows="3" data-testid="invite-loading" />
    <div v-else-if="me && details" class="mb-4 flex flex-col gap-2" data-testid="invite-details">
      <p class="small m-0 text-secondary">{{ invitedLine }}</p>
      <p class="small m-0 text-secondary">
        <time :datetime="details.expiresAt" :title="absolute(details.expiresAt)">{{ t('invites.expires_on', { when: absolute(details.expiresAt, false) }) }}</time>
      </p>
    </div>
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
