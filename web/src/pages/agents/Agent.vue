<script setup lang="ts">
// One connected agent (design 33 section 7.10): how it connects, whether it answers now, who
// registered it, and its seat tokens (ruling 35 B: list and revoke have a page action here). Only
// the member who registered it or an owner sees the tokens, makes a new one or removes the agent;
// anyone else reads. A new token is shown once, in a dialog that closes only on "I saved it".
import { storeToRefs } from 'pinia'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import {
  agents_get,
  agents_remove,
  seat_tokens_create,
  seat_tokens_list,
  seat_tokens_revoke,
  type Agent,
  type SeatToken,
} from '../../api/agents'
import { ApiError } from '../../api/client'
import { members_list } from '../../api/identity'
import ConfirmDialog from '../../components/ConfirmDialog.vue'
import ErrorBlock from '../../components/ErrorBlock.vue'
import Modal from '../../components/Modal.vue'
import PageHeader from '../../components/PageHeader.vue'
import Skeleton from '../../components/Skeleton.vue'
import { absolute, when } from '../../format'
import { online } from '../../online'
import { useSession } from '../../stores/session'
import { toast } from '../../toast'
import { meaning } from '../../ui/meaning'
import { health } from './agent'
import SeatTokenShown from './SeatTokenShown.vue'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const session = useSession()
const { me, workspaces } = storeToRefs(session)
const ws = computed(() => String(route.params.ws))
const agentRef = computed(() => String(route.params.agentId))
const list = computed(() => `/w/${encodeURIComponent(ws.value)}/agents`)
const agent = ref<Agent | null>(null)
const owner = ref('')
const tokens = ref<SeatToken[] | null>(null)
const error = ref<ApiError | null>(null)
const minting = ref(false)
const minted = ref<string | null>(null)
const revoking = ref<SeatToken | null>(null)
const removing = ref(false)
const manage = computed(() => {
  const role = workspaces.value?.find((item) => item.workspaceId === ws.value)?.role
  return Boolean(agent.value && (agent.value.ownerUserId === me.value?.userId || role === 'owner'))
})

async function load() {
  error.value = null
  try {
    const known = await session.loadWorkspaces()
    if (!known.some((item) => item.workspaceId === ws.value)) return router.replace('/not-found')
    agent.value = await agents_get(ws.value, agentRef.value)
    const id = agent.value.ownerUserId
    if (id === me.value?.userId) owner.value = t('agents.by_you')
    else {
      const page = await members_list(ws.value).catch(() => ({ members: [] }))
      owner.value = page.members.find((m) => m.userId === id)?.email ?? id
    }
    if (manage.value) tokens.value = (await seat_tokens_list(ws.value, agent.value.id)).items
  } catch (caught) {
    if (caught instanceof ApiError && caught.code === 'NOT_FOUND') return router.replace('/not-found')
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
}

async function mint() {
  minting.value = true
  error.value = null
  try {
    minted.value = (await seat_tokens_create(ws.value, (agent.value as Agent).id)).token
    await load()
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  } finally {
    minting.value = false
  }
}

async function revoke() {
  await seat_tokens_revoke(ws.value, (agent.value as Agent).id, (revoking.value as SeatToken).id)
  toast(t('agents.token_revoked'))
  await load()
}

async function remove() {
  const name = (agent.value as Agent).name
  await agents_remove(ws.value, (agent.value as Agent).id)
  toast(t('agents.removed', { name }))
  await router.push(list.value)
}

const refresh = () => online.value && !minted.value && load()
window.addEventListener('focus', refresh)
onBeforeUnmount(() => window.removeEventListener('focus', refresh))
watch(agentRef, () => {
  agent.value = null
  tokens.value = null
  load()
}, { immediate: true })
</script>

<template>
  <nav class="small mb-2" :aria-label="t('report.breadcrumb')">
    <RouterLink :to="list" class="inline-flex items-center gap-1">
      <component :is="meaning.back" :size="14" aria-hidden="true" />{{ t('page.agents.title') }}
    </RouterLink>
  </nav>
  <ErrorBlock v-if="error" :error="error" retry @retry="load()" />
  <Skeleton v-if="!agent && !error" @retry="load()" />
  <template v-if="agent">
    <PageHeader :title="agent.name" :purpose="t('agents.agent_purpose')">
      <template v-if="manage">
        <button type="button" class="btn btn-primary w-full sm:w-auto" :disabled="!online || minting" @click="mint">
          <component :is="meaning.accessKey" :size="16" aria-hidden="true" />{{ t('agents.new_token') }}
        </button>
        <button type="button" class="btn btn-danger w-full sm:w-auto" :disabled="!online" @click="removing = true">
          <component :is="meaning.remove" :size="16" aria-hidden="true" />{{ t('agents.remove') }}
        </button>
      </template>
    </PageHeader>
    <dl class="rows mb-10">
      <div class="row">
        <dt class="label w-full text-secondary sm:w-48">{{ t('agents.connection') }}</dt>
        <dd>{{ t('agents.connected_mode') }}</dd>
      </div>
      <div class="row">
        <dt class="label w-full text-secondary sm:w-48">{{ t('agents.health') }}</dt>
        <dd class="flex flex-wrap items-center gap-2">
          <span class="badge label">{{ t(`agents.health_${health(agent)}`) }}</span>
          <time v-if="agent.lastSeenAt" class="small text-secondary" :datetime="agent.lastSeenAt" :title="absolute(agent.lastSeenAt)">
            {{ t('agents.seen', { when: when(agent.lastSeenAt) }) }}
          </time>
          <span v-else class="small text-secondary">{{ t('agents.waiting') }}</span>
        </dd>
      </div>
      <div class="row">
        <dt class="label w-full text-secondary sm:w-48">{{ t('agents.registered') }}</dt>
        <dd>
          {{ t('agents.registered_by', { name: owner }) }} ·
          <time :datetime="agent.createdAt" :title="absolute(agent.createdAt)">{{ when(agent.createdAt) }}</time>
        </dd>
      </div>
    </dl>

    <template v-if="manage">
      <h2 class="mb-2">{{ t('agents.tokens_title') }}</h2>
      <p class="mb-4 text-secondary">{{ t('agents.tokens_purpose') }}</p>
      <Skeleton v-if="!tokens && !error" @retry="load()" />
      <p v-if="tokens && tokens.length === 0" class="card">{{ t('agents.tokens_none') }}</p>
      <ul v-if="tokens?.length" class="rows">
        <li v-for="token in tokens" :key="token.id" class="row">
          <div class="min-w-0 flex-1">
            <p class="mono">sk_ad_seat_{{ token.prefix }}…</p>
            <p class="small text-secondary">
              <time :datetime="token.createdAt" :title="absolute(token.createdAt)">{{ t('keys.created', { when: when(token.createdAt) }) }}</time>
              ·
              <time v-if="token.lastUsedAt" :datetime="token.lastUsedAt" :title="absolute(token.lastUsedAt)">{{ t('agents.token_used', { when: when(token.lastUsedAt) }) }}</time>
              <template v-else>{{ t('agents.token_unused') }}</template>
            </p>
          </div>
          <span class="badge label">{{ t(token.revokedAt ? 'keys.state_revoked' : 'keys.state_active') }}</span>
          <button v-if="!token.revokedAt" type="button" class="btn btn-danger" :disabled="!online" @click="revoking = token">
            <component :is="meaning.remove" :size="16" aria-hidden="true" />{{ t('agents.token_revoke') }}
          </button>
        </li>
      </ul>
    </template>
    <p v-else class="flex items-center gap-2 text-secondary">
      <component :is="meaning.noAccess" :size="16" aria-hidden="true" />{{ t('agents.read_only', { name: owner }) }}
    </p>
  </template>

  <Modal
    :open="minted !== null"
    :title="t('agents.token_title', { name: agent?.name })"
    :description="t('agents.token_once')"
    locked
    @update:open="(value: boolean) => { if (!value) minted = null }"
  >
    <div v-if="minted && agent" class="flex flex-col gap-4">
      <SeatTokenShown :token="minted" :ws="ws" :name="agent.name" />
      <div class="flex justify-end">
        <button type="button" class="btn btn-primary" @click="minted = null">{{ t('keys.saved_it') }}</button>
      </div>
    </div>
  </Modal>
  <ConfirmDialog
    :open="revoking !== null"
    :title="t('agents.token_revoke_title', { prefix: revoking?.prefix })"
    :text="t('agents.token_revoke_text')"
    :action="t('agents.token_revoke')"
    :run="revoke"
    @update:open="(value: boolean) => { if (!value) revoking = null }"
  />
  <ConfirmDialog
    v-model:open="removing"
    :title="t('agents.remove_title', { name: agent?.name })"
    :text="t('agents.remove_text')"
    :action="t('agents.remove')"
    :typed="agent?.name"
    :run="remove"
  />
</template>
