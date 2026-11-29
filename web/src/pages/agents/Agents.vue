<script setup lang="ts">
// Agents (design 33 section 7.10): local agent CLIs from `system.doctor` (NEW-260), plus connected
// agents (seat token pull) and remote A2A 1.0 endpoint agents (owner-registered, card pinned, probe
// check). Refreshed on window focus (design 34 section 9).
import { storeToRefs } from 'pinia'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { agents_check, system_doctor, type DoctorReport } from '../../api/agents'
import { ApiError } from '../../api/client'
import { agents_list, type Agent } from '../../api/debates'
import { members_list } from '../../api/identity'
import EmptyState from '../../components/EmptyState.vue'
import ErrorBlock from '../../components/ErrorBlock.vue'
import { workspaceName } from '../../components/names'
import PageHeader from '../../components/PageHeader.vue'
import Skeleton from '../../components/Skeleton.vue'
import { absolute, when } from '../../format'
import { online } from '../../online'
import { serverTime } from '../../serverClock'
import { useSession } from '../../stores/session'
import { toast } from '../../toast'
import { meaning } from '../../ui/meaning'
import { useSteadyNow } from '../../useSteadyNow'
import { agentHost, health, healthBadgeClass } from './agent'
import RegisterAgent from './RegisterAgent.vue'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const session = useSession()
const { me, workspaces } = storeToRefs(session)
const ws = computed(() => String(route.params.ws))
const workspace = computed(() => workspaces.value?.find((item) => item.workspaceId === ws.value))
const isOwner = computed(() => workspace.value?.role === 'owner')
const agents = ref<Agent[] | null>(null)
const doctor = ref<DoctorReport | null>(null)
const emails = ref(new Map<string, string>())
const error = ref<ApiError | null>(null)
const checkError = ref<{ agent: Agent; error: ApiError } | null>(null)
const checking = ref<string | null>(null)
const registering = ref(false)
let loadTicket = 0
// The browser's clock as its monotonic one carries it (`useSteadyNow`), ticked each second while the
// page lives: the runners' and the agents' "Seen" lines are drawn again as the clock turns, not as
// first drawn (I-111), and read on the server's as they are drawn, as the health beside them is.
const now = useSteadyNow()

function runnerOf(kind: string) {
  const byKind = doctor.value?.runners?.byKind
  if (!byKind) return null
  return Object.values(byKind).find((entry) => entry.kind === kind) ?? null
}

const claudeRunner = computed(() => runnerOf('claude_code'))
const codexRunner = computed(() => runnerOf('codex'))

async function load() {
  const mine = ++loadTicket
  error.value = null
  try {
    const known = await session.loadWorkspaces()
    if (mine !== loadTicket) return
    if (!known.some((item) => item.workspaceId === ws.value)) {
      await router.replace({ path: '/not-found' })
      return
    }
    session.remember(ws.value)
    // shortcut: the first 200 agents by name (agents_list); page with next_cursor when a workspace has more.
    const [page, report] = await Promise.all([
      agents_list(ws.value),
      system_doctor().catch(() => null),
    ])
    if (mine !== loadTicket) return
    agents.value = page.items
    if (report) {
      doctor.value = report
      session.setMemoryPublicUrl(report.memory?.publicUrl ?? null)
    }
    if (workspace.value?.kind === 'team' && !emails.value.size) {
      const mpage = await members_list(ws.value).catch(() => ({ members: [] })) // names only; ids stand in
      if (mine !== loadTicket) return
      emails.value = new Map(mpage.members.map((m) => [m.userId, m.email ?? m.userId]))
    }
  } catch (caught) {
    if (mine !== loadTicket) return
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
}

async function checkOne(agent: Agent) {
  checking.value = agent.id
  checkError.value = null
  try {
    const updated = await agents_check(ws.value, agent.id)
    if (agents.value) {
      agents.value = agents.value.map((item) => (item.id === updated.id ? updated : item))
    }
    toast(t('agents.checked_ok', { name: agent.name }))
  } catch (caught) {
    const err = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
    checkError.value = { agent, error: err }
    await load()
  } finally {
    checking.value = null
  }
}

function by(agent: Agent): string {
  if (agent.ownerUserId === me.value?.userId) return t('agents.by_you')
  return emails.value.get(agent.ownerUserId) ?? agent.ownerUserId
}

const refresh = () => online.value && load()
window.addEventListener('focus', refresh)
onBeforeUnmount(() => window.removeEventListener('focus', refresh))
watch(ws, () => {
  agents.value = null
  emails.value = new Map()
  checkError.value = null
  load()
}, { immediate: true })
</script>

<template>
  <PageHeader :title="t('page.agents.title')" :purpose="t('page.agents.purpose')" :workspace="workspace ? workspaceName(workspace, t) : undefined">
    <button type="button" class="btn btn-primary w-full sm:w-auto" :disabled="!online" data-testid="register-agent-btn" @click="registering = true">
      <component :is="meaning.add" :size="16" aria-hidden="true" />{{ t('agents.register') }}
    </button>
  </PageHeader>

  <h2 class="mb-2">{{ t('agents.local_title') }}</h2>
  <p class="mb-4 text-secondary">{{ t('agents.local_purpose') }}</p>
  <div class="mb-10 grid gap-4 md:grid-cols-2" data-testid="local-runners">
    <div class="card flex flex-col gap-2" data-testid="runner-claude-code">
      <p class="flex items-center gap-2">
        <component :is="meaning.localAgent" :size="20" aria-hidden="true" />
        <strong>{{ t('debate.product_claude_code') }}</strong>
        <span
          v-if="claudeRunner"
          class="badge label ml-auto"
          :class="claudeRunner.online > 0 ? 'badge-link-ok' : ''"
        >
          {{ claudeRunner.online > 0 ? t('agents.health_ready') : claudeRunner.enabled ? t('agents.no_runner') : t('agents.not_enabled') }}
        </span>
        <span v-else class="badge label ml-auto">{{ t('agents.offered') }}</span>
      </p>
      <p v-if="claudeRunner && claudeRunner.online > 0" class="small text-secondary">
        {{ t('agents.runners_online', { n: claudeRunner.online }) }}
        <template v-if="claudeRunner.lastSeenAt">
          ·
          <time :datetime="claudeRunner.lastSeenAt" :title="absolute(claudeRunner.lastSeenAt)">
            {{ t('agents.seen', { when: when(claudeRunner.lastSeenAt, serverTime(now)) }) }}
          </time>
        </template>
      </p>
      <p v-else-if="claudeRunner" class="small text-secondary">{{ t('agents.no_runner_text') }}</p>
      <p v-else class="small text-secondary">{{ t('agents.claude_text') }}</p>
    </div>
    <div class="card flex flex-col gap-2" data-testid="runner-codex">
      <p class="flex items-center gap-2">
        <component :is="meaning.localAgent" :size="20" aria-hidden="true" />
        <strong>{{ t('debate.product_codex') }}</strong>
        <span
          class="badge label ml-auto"
          :class="codexRunner && codexRunner.online > 0 ? 'badge-link-ok' : ''"
        >
          {{ !codexRunner?.enabled ? t('agents.not_enabled') : codexRunner.online > 0 ? t('agents.health_ready') : t('agents.no_runner') }}
        </span>
      </p>
      <p v-if="codexRunner?.enabled && codexRunner.online > 0" class="small text-secondary">
        {{ t('agents.runners_online', { n: codexRunner.online }) }}
      </p>
      <p v-else-if="codexRunner?.enabled" class="small text-secondary">{{ t('agents.no_runner_text') }}</p>
      <p v-else class="small text-secondary">{{ t('setup.not_enabled') }}</p>
    </div>
  </div>

  <h2 class="mb-2">{{ t('agents.remote_title') }}</h2>
  <p class="mb-2 text-secondary">{{ t('agents.remote_purpose') }}</p>
  <p v-if="doctor?.remoteProtocol" class="small mb-4 text-secondary" data-testid="agents-remote-protocol">
    {{ t('settings.remote_protocol', { protocol: doctor.remoteProtocol.protocol, n: doctor.remoteProtocol.runnersOnline }) }}
    · {{ doctor.remoteProtocol.credentialSealingConfigured ? t('settings.sealing_ok') : t('settings.sealing_off') }}
  </p>
  <ErrorBlock v-if="error" :error="error" retry @retry="load()" />
  <ErrorBlock v-if="checkError" :error="checkError.error">
    <p v-if="checkError.error.code === 'AGENT_NOT_VERIFIED'" class="small mt-1">
      <RouterLink :to="`/w/${encodeURIComponent(ws)}/agents/${encodeURIComponent(checkError.agent.id)}`">
        {{ t('agents.open_to_accept_card', { name: checkError.agent.name }) }}
      </RouterLink>
    </p>
  </ErrorBlock>
  <Skeleton v-if="!agents && !error" @retry="load()" />
  <EmptyState v-if="agents && agents.length === 0" :icon="meaning.connectedAgent" :title="t('agents.none_title')" :text="t('agents.none_text')">
    <button type="button" class="btn btn-primary" :disabled="!online" @click="registering = true">{{ t('agents.register') }}</button>
  </EmptyState>
  <ul v-if="agents?.length" class="rows">
    <li v-for="agent in agents" :key="agent.id" class="row" :data-testid="`agent-row-${agent.name}`">
      <component :is="agent.kind === 'a2a' ? meaning.remoteAgent : meaning.connectedAgent" :size="20" aria-hidden="true" />
      <div class="min-w-0 flex-1">
        <RouterLink :to="`/w/${encodeURIComponent(ws)}/agents/${encodeURIComponent(agent.id)}`" class="break-all">{{ agent.name }}</RouterLink>
        <p class="small text-secondary">
          <template v-if="agent.kind === 'a2a'">
            {{ t('agents.endpoint_mode') }}
            <template v-if="agent.cardUrl"> · <span class="mono">{{ agentHost(agent.cardUrl) }}</span></template>
          </template>
          <template v-else>{{ t('agents.connected_mode') }}</template>
          · {{ t('agents.registered_by', { name: by(agent) }) }}
        </p>
      </div>
      <span class="badge label" :class="healthBadgeClass(health(agent))" :data-health="health(agent)">
        {{ t(`agents.health_${health(agent)}`) }}
      </span>
      <span class="small text-secondary">
        <time v-if="agent.lastSeenAt" :datetime="agent.lastSeenAt" :title="absolute(agent.lastSeenAt)">{{ t('agents.seen', { when: when(agent.lastSeenAt, serverTime(now)) }) }}</time>
        <template v-else-if="agent.kind === 'a2a'">{{ t('agents.unverified_short') }}</template>
        <template v-else>{{ t('agents.waiting') }}</template>
      </span>
      <button
        v-if="agent.kind === 'a2a'"
        type="button"
        class="btn btn-small"
        :disabled="!online || checking === agent.id"
        data-testid="check-agent-row-btn"
        @click="checkOne(agent)"
      >
        {{ checking === agent.id ? t('agents.checking') : t('agents.check') }}
      </button>
    </li>
  </ul>

  <RegisterAgent v-model:open="registering" :ws="ws" :owner="isOwner" @registered="load()" />
</template>
