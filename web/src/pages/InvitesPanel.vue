<script setup lang="ts">
// The invites tab (design 33 section 7.11), owners only: invite people (one address per line or
// comma-separated, a result per address), copy an invite's link, resend (revoke, then invite again:
// a new link and expiry) and revoke. Each invite is named by the invitee's email, which
// `GET /am/v1/teams/{team_id}/invites` sends (I-048 b); when it sends none, the account id shows.
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ApiError } from '../api/client'
import { invites_create, invites_list, invites_revoke, type Invite, type Role } from '../api/identity'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import CopyButton from '../components/CopyButton.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import Modal from '../components/Modal.vue'
import Skeleton from '../components/Skeleton.vue'
import { absolute } from '../format'
import { online } from '../online'
import { toast } from '../toast'
import { inviteLink } from './inviteLink'
import RolePicker from './RolePicker.vue'

const props = defineProps<{ ws: string }>()
const { t } = useI18n()
const invites = ref<Invite[] | null>(null)
const error = ref<ApiError | null>(null)
const inviting = ref(false)
const addresses = ref('')
const role = ref<Role>('member')
const busy = ref(false)
const results = ref<{ address: string; inviteId?: string; error?: ApiError }[]>([])
const revoking = ref<Invite | null>(null)

async function load() {
  error.value = null
  const team = props.ws
  try {
    const page = await invites_list(team)
    if (team === props.ws) invites.value = page.invites // not the workspace the reader left
  } catch (caught) {
    if (team === props.ws) error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
}

function start() {
  addresses.value = ''
  role.value = 'member'
  results.value = []
  inviting.value = true
}

async function send() {
  busy.value = true
  const list = addresses.value.split(/[\n,]/).map((item) => item.trim()).filter(Boolean)
  results.value = []
  for (const address of list) {
    try {
      const made = await invites_create(props.ws, { user: address, role: role.value })
      results.value.push({ address, inviteId: made.inviteId })
    } catch (caught) {
      results.value.push({ address, error: caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '') })
    }
  }
  busy.value = false
  await load()
}

async function resend(invite: Invite) {
  try {
    await invites_revoke(props.ws, invite.inviteId)
    await invites_create(props.ws, { user: invite.email || invite.userId, role: invite.role })
    toast(t('invites.resent'))
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
  await load()
}

async function revoke() {
  await invites_revoke(props.ws, (revoking.value as Invite).inviteId)
  toast(t('invites.revoked'))
  await load()
}

// The tab lives as long as the Members page, and the page's own instance survives a switch to
// another workspace: the invites are read again for the workspace the page is on now (ADWEB-2).
watch(() => props.ws, () => {
  invites.value = null
  void load()
}, { immediate: true })
</script>

<template>
  <div class="mb-4 flex justify-end">
    <button type="button" class="btn w-full sm:w-auto" :disabled="!online" @click="start">{{ t('invites.invite') }}</button>
  </div>
  <ErrorBlock v-if="error" :error="error" retry @retry="load" />
  <Skeleton v-if="!invites && !error" @retry="load" />
  <p v-if="invites && invites.length === 0" class="text-secondary">{{ t('invites.none') }}</p>
  <ul v-if="invites?.length" class="rows">
    <li v-for="invite in invites" :key="invite.inviteId" class="row">
      <div class="min-w-0 flex-1">
        <p :class="invite.email ? 'truncate' : 'mono truncate'" data-testid="invite-recipient">{{ invite.email || invite.userId }}</p>
        <p class="small text-secondary">
          {{ t('invites.sent_expires', { sent: absolute(invite.createdAt, false), expires: absolute(invite.expiresAt, false) }) }}
        </p>
      </div>
      <span class="badge label">{{ t(`workspace.role_${invite.role}`) }}</span>
      <CopyButton :text="inviteLink(invite.inviteId)" />
      <button type="button" class="btn" :disabled="!online" @click="resend(invite)">{{ t('invites.resend') }}</button>
      <button type="button" class="btn btn-danger" :disabled="!online" @click="revoking = invite">{{ t('invites.revoke') }}</button>
    </li>
  </ul>

  <Modal v-model:open="inviting" :title="t('invites.invite')" :description="t('invites.invite_purpose')">
    <ul v-if="results.length" class="rows mb-4" role="status">
      <li v-for="result in results" :key="result.address" class="row">
        <span class="min-w-0 flex-1 truncate">{{ result.address }}</span>
        <template v-if="result.inviteId">
          <span class="small">{{ t('invites.invited') }}</span>
          <CopyButton :text="inviteLink(result.inviteId)" small />
        </template>
        <ErrorBlock v-else-if="result.error" :error="result.error" class="w-full" />
      </li>
    </ul>
    <form class="flex flex-col gap-4" @submit.prevent="send">
      <label class="flex flex-col gap-2">
        <span class="label text-secondary">{{ t('invites.addresses') }}</span>
        <textarea v-model="addresses" class="input py-2" rows="4" required />
      </label>
      <RolePicker v-model="role" />
      <div class="flex justify-end gap-2">
        <button type="button" class="btn" @click="inviting = false">{{ results.length ? t('common.done') : t('common.cancel') }}</button>
        <button type="submit" class="btn btn-primary" :disabled="busy || !online || !addresses.trim()">{{ t('invites.send') }}</button>
      </div>
    </form>
  </Modal>
  <ConfirmDialog
    :open="revoking !== null"
    :title="t('invites.revoke_title', { name: revoking?.email ?? revoking?.userId })"
    :text="t('invites.revoke_text')"
    :action="t('invites.revoke')"
    :run="revoke"
    @update:open="(value: boolean) => { if (!value) revoking = null }"
  />
</template>
