<script setup lang="ts">
// One registered agent (design 33 section 7.10): connected agent with its seat tokens, or remote
// A2A 1.0 endpoint agent with pinned card details, Check (`agents.check`), changed-card warning, and
// the dialog an owner accepts a changed card from (both cards listed; `accept_card` leaves only from
// its confirm, I-041), and AGENT_IN_USE blocking-debates display.
import { storeToRefs } from 'pinia'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import {
  agents_check,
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
import StatusBadge from '../../components/StatusBadge.vue'
import { absolute, when } from '../../format'
import { online } from '../../online'
import { serverTime } from '../../serverClock'
import { useSession } from '../../stores/session'
import { toast } from '../../toast'
import { meaning } from '../../ui/meaning'
import { useSteadyNow } from '../../useSteadyNow'
import {
  CARD_FIELDS,
  blockingDebates,
  cardText,
  changedCard,
  health,
  healthBadgeClass,
  isCardChanged,
} from './agent'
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
const checkError = ref<ApiError | null>(null)
const checking = ref(false)
const accepting = ref(false)
const minting = ref(false)
const minted = ref<string | null>(null)
const revoking = ref<SeatToken | null>(null)
const removing = ref(false)
let loadTicket = 0
// The browser's clock as its monotonic one carries it (`useSteadyNow`), ticked each second while the
// page lives: the agent's seen and registered times and its tokens' are drawn again as the clock
// turns, not as first drawn (I-111), and read on the server's as they are drawn, as the health is.
const now = useSteadyNow()

const isA2a = computed(() => agent.value?.kind === 'a2a')
const isOwner = computed(() => workspaces.value?.find((item) => item.workspaceId === ws.value)?.role === 'owner')
const manage = computed(() => Boolean(agent.value && (agent.value.ownerUserId === me.value?.userId || isOwner.value)))
const cardChanged = computed(() => isCardChanged(agent.value, checkError.value))
/** Both cards as the last check refused them, for the dialog. */
const change = computed(() => changedCard(checkError.value))

async function load() {
  const mine = ++loadTicket
  error.value = null
  try {
    const known = await session.loadWorkspaces()
    if (mine !== loadTicket) return
    if (!known.some((item) => item.workspaceId === ws.value)) return router.replace('/not-found')
    const found = await agents_get(ws.value, agentRef.value)
    if (mine !== loadTicket) return
    agent.value = found
    const id = found.ownerUserId
    if (id === me.value?.userId) owner.value = t('agents.by_you')
    else {
      const page = await members_list(ws.value).catch(() => ({ members: [] }))
      if (mine !== loadTicket) return
      owner.value = page.members.find((m) => m.userId === id)?.email ?? id
    }
    if (!isA2a.value && manage.value) {
      const tokenPage = await seat_tokens_list(ws.value, found.id)
      if (mine !== loadTicket) return
      tokens.value = tokenPage.items
    }
  } catch (caught) {
    if (mine !== loadTicket) return
    if (caught instanceof ApiError && caught.code === 'NOT_FOUND') return router.replace('/not-found')
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
}

async function checkAgent(acceptCard = false) {
  if (!agent.value) return
  checking.value = true
  checkError.value = null
  try {
    const updated = await agents_check(ws.value, agent.value.id, acceptCard)
    agent.value = updated
    toast(acceptCard ? t('agents.card_accepted') : t('agents.checked_ok', { name: updated.name }))
  } catch (caught) {
    checkError.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
    const fresh = await agents_get(ws.value, agent.value.id).catch(() => null)
    if (fresh) agent.value = fresh
  } finally {
    checking.value = false
  }
}

/** "Accept changed card" opens the dialog on the cards as they are now, never on a check from
 * minutes ago: one more check, refused with both cards before any probe is sent. A card that no
 * longer differs is checked then and no dialog opens. Nothing is accepted here (I-041). */
async function openAccept() {
  await checkAgent(false)
  if (change.value) accepting.value = true
}

/** The dialog's confirm, the one place that sends `accept_card` (an owner's act). A refusal is
 * the dialog's to show and stays on the page after it, and the agent is read again: the server
 * may have pinned the card before its probe failed. */
async function acceptCard() {
  try {
    agent.value = await agents_check(ws.value, (agent.value as Agent).id, true)
    checkError.value = null
    toast(t('agents.card_accepted'))
  } catch (caught) {
    checkError.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
    agent.value = (await agents_get(ws.value, (agent.value as Agent).id).catch(() => null)) ?? agent.value
    throw caught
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
  checkError.value = null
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
    <PageHeader :title="agent.name" :purpose="isA2a ? t('agents.endpoint_agent_purpose') : t('agents.agent_purpose')">
      <button
        v-if="isA2a"
        type="button"
        class="btn btn-primary w-full sm:w-auto"
        :disabled="!online || checking"
        data-testid="check-agent-btn"
        @click="checkAgent(false)"
      >
        {{ checking ? t('agents.checking') : t('agents.check_now') }}
      </button>
      <template v-if="manage">
        <button
          v-if="!isA2a"
          type="button"
          class="btn btn-primary w-full sm:w-auto"
          :disabled="!online || minting"
          @click="mint"
        >
          <component :is="meaning.accessKey" :size="16" aria-hidden="true" />{{ t('agents.new_token') }}
        </button>
        <button type="button" class="btn btn-danger w-full sm:w-auto" :disabled="!online" data-testid="remove-agent-btn" @click="removing = true">
          <component :is="meaning.remove" :size="16" aria-hidden="true" />{{ t('agents.remove') }}
        </button>
      </template>
    </PageHeader>

    <div v-if="cardChanged" class="card-warning mb-6" role="alert" data-testid="card-changed-warning">
      <component :is="meaning.warning" :size="20" class="shrink-0" aria-hidden="true" />
      <div class="flex flex-1 flex-col gap-2">
        <p class="m-0 font-bold">{{ t('agents.card_changed_title') }}</p>
        <p class="small m-0 text-secondary">{{ t('agents.card_changed_text') }}</p>
        <div v-if="isOwner" class="mt-1">
          <button
            type="button"
            class="btn btn-primary"
            :disabled="!online || checking"
            data-testid="accept-card-btn"
            @click="openAccept"
          >
            {{ t('agents.accept_changed_card') }}
          </button>
        </div>
        <p v-else class="small m-0 text-secondary">{{ t('agents.card_changed_owner_only') }}</p>
      </div>
    </div>
    <ErrorBlock v-else-if="checkError" :error="checkError" />

    <dl class="rows mb-10">
      <div class="row">
        <dt class="label w-full text-secondary sm:w-48">{{ t('agents.connection') }}</dt>
        <dd>{{ isA2a ? t('agents.endpoint_mode') : t('agents.connected_mode') }}</dd>
      </div>
      <div class="row">
        <dt class="label w-full text-secondary sm:w-48">{{ t('agents.health') }}</dt>
        <dd class="flex flex-wrap items-center gap-2">
          <span class="badge label" :class="healthBadgeClass(health(agent))" :data-health="health(agent)">
            {{ t(`agents.health_${health(agent)}`) }}
          </span>
          <time v-if="agent.lastSeenAt" class="small text-secondary" :datetime="agent.lastSeenAt" :title="absolute(agent.lastSeenAt)">
            {{ t('agents.seen', { when: when(agent.lastSeenAt, serverTime(now)) }) }}
          </time>
          <span v-else-if="isA2a" class="small text-secondary">{{ t('agents.unverified_short') }}</span>
          <span v-else class="small text-secondary">{{ t('agents.waiting') }}</span>
          <span v-if="agent.lastErrorCode" class="mono small text-error">{{ agent.lastErrorCode }}</span>
        </dd>
      </div>
      <template v-if="isA2a">
        <div class="row">
          <dt class="label w-full text-secondary sm:w-48">{{ t('agents.card_url') }}</dt>
          <dd class="mono break-all" data-testid="agent-card-url">{{ agent.cardUrl }}</dd>
        </div>
        <div v-if="agent.interfaceUrl" class="row">
          <dt class="label w-full text-secondary sm:w-48">{{ t('agents.interface_url') }}</dt>
          <dd class="mono break-all" data-testid="agent-interface-url">{{ agent.interfaceUrl }}</dd>
        </div>
        <div v-if="agent.cardSha256" class="row">
          <dt class="label w-full text-secondary sm:w-48">{{ t('agents.card_fingerprint') }}</dt>
          <dd class="mono break-all" data-testid="agent-card-sha">{{ agent.cardSha256 }}</dd>
        </div>
      </template>
      <div class="row">
        <dt class="label w-full text-secondary sm:w-48">{{ t('agents.registered') }}</dt>
        <dd>
          {{ t('agents.registered_by', { name: owner }) }} ·
          <time :datetime="agent.createdAt" :title="absolute(agent.createdAt)">{{ when(agent.createdAt, serverTime(now)) }}</time>
        </dd>
      </div>
    </dl>

    <template v-if="!isA2a && manage">
      <h2 class="mb-2">{{ t('agents.tokens_title') }}</h2>
      <p class="mb-4 text-secondary">{{ t('agents.tokens_purpose') }}</p>
      <Skeleton v-if="!tokens && !error" @retry="load()" />
      <p v-if="tokens && tokens.length === 0" class="card">{{ t('agents.tokens_none') }}</p>
      <ul v-if="tokens?.length" class="rows">
        <li v-for="token in tokens" :key="token.id" class="row">
          <div class="min-w-0 flex-1">
            <p class="mono">sk_ad_seat_{{ token.prefix }}…</p>
            <p class="small text-secondary">
              <time :datetime="token.createdAt" :title="absolute(token.createdAt)">{{ t('keys.created', { when: when(token.createdAt, serverTime(now)) }) }}</time>
              ·
              <time v-if="token.lastUsedAt" :datetime="token.lastUsedAt" :title="absolute(token.lastUsedAt)">{{ t('agents.token_used', { when: when(token.lastUsedAt, serverTime(now)) }) }}</time>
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
    <p v-else-if="!manage" class="flex items-center gap-2 text-secondary">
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
    v-model:open="accepting"
    :title="t('agents.accept_title', { name: agent?.name })"
    :text="t('agents.accept_text')"
    :action="t('agents.accept_changed_card')"
    :icon="meaning.warning"
    :run="acceptCard"
  >
    <!-- The card as it was pinned against the card served now, field by field; below 560px the
         table is a list, each value under its own label (design 34 section 8). The list is what
         scrolls (the sentence and the two buttons stay in view), so it takes the focus: a box
         nobody can focus is one a keyboard cannot scroll. -->
    <div
      v-if="change"
      class="table-wrap card-change"
      tabindex="0"
      role="region"
      :aria-label="t('agents.card_comparison')"
      data-testid="card-change"
    >
      <table class="data-table card-table">
        <thead>
          <tr>
            <th scope="col">{{ t('agents.card_field') }}</th>
            <th scope="col">{{ t('agents.card_pinned') }}</th>
            <th scope="col">{{ t('agents.card_changed') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="field in CARD_FIELDS"
            :key="field"
            :data-testid="`card-row-${field}`"
            :data-differs="change.differs.includes(field)"
          >
            <th scope="row">
              {{ t(`agents.card_field_${field}`) }}
              <span v-if="change.differs.includes(field)" class="badge label badge-warn ml-2">
                <component :is="meaning.warning" :size="12" aria-hidden="true" />{{ t('agents.card_differs') }}
              </span>
            </th>
            <td :data-label="t('agents.card_pinned')" :data-testid="`card-pinned-${field}`" :class="{ mono: field === 'url' }">
              {{ cardText(change.pinned, field) || t('agents.card_none') }}
            </td>
            <td :data-label="t('agents.card_changed')" :data-testid="`card-changed-${field}`" :class="{ mono: field === 'url' }">
              {{ cardText(change.changed, field) || t('agents.card_none') }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-if="change && !change.differs.length" class="small mt-2" data-testid="card-differs-none">
      {{ t('agents.card_differs_none') }}
    </p>
  </ConfirmDialog>
  <ConfirmDialog
    v-model:open="removing"
    :title="t('agents.remove_title', { name: agent?.name })"
    :text="isA2a ? t('agents.remove_endpoint_text') : t('agents.remove_text')"
    :action="t('agents.remove')"
    :typed="agent?.name"
    :run="remove"
  >
    <template #error="{ error: removeError }">
      <div v-if="blockingDebates(removeError).length" class="mt-2" data-testid="blocking-debates">
        <p class="small mb-1 font-bold">{{ t('agents.in_use_list') }}</p>
        <ul class="flex flex-col gap-1">
          <li v-for="d in blockingDebates(removeError)" :key="d.id" class="flex flex-wrap items-center gap-2">
            <RouterLink :to="`/w/${encodeURIComponent(ws)}/debates/${d.id}`" @click="removing = false">
              {{ d.title }}
            </RouterLink>
            <StatusBadge :status="d.status" />
          </li>
        </ul>
      </div>
    </template>
  </ConfirmDialog>
</template>

<style scoped>
.card-warning {
  display: flex; align-items: flex-start; gap: 12px; padding: 14px 16px;
  border: 2px solid var(--ds-warning); background: var(--ds-bg-surface);
}
/* A card's text wraps inside its cell and keeps its line breaks: a long address or word never
   widens the dialog (design 34: nothing scrolls sideways at 390px). */
.card-table td { min-width: 0; white-space: pre-line; overflow-wrap: anywhere; }
/* The list scrolls in a box of its own and leaves the frame its room (the dialog's margins, its
   title, its sentence and its two buttons), so neither is pushed out of view at any size. Where
   the card is long its scrollbar stays drawn, so the box says that fields are below (Skills and
   Capabilities are, on a phone): `::-webkit-scrollbar`, the form Chromium and WebKit draw for
   good (the standard properties leave theirs an overlay one, measured); elsewhere the sentence
   above names the five fields. */
.card-change { max-height: max(160px, calc(100vh - 424px)); overflow: auto; }
.card-change::-webkit-scrollbar { width: 8px; }
.card-change::-webkit-scrollbar-thumb { background: var(--ds-border-strong); }
</style>
