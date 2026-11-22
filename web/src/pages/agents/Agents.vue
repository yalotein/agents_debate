<script setup lang="ts">
// Agents (design 33 section 7.10): make an agent seatable and see whether it answers now. The agent
// CLIs the debate server runs, then the workspace's connected agents: an agent CLI on someone's own
// machine that dials in with a seat token and pulls its turns (ruling B5). Any member registers one.
// Endpoint (A2A) agents and the Check buttons arrive with Wave 9. Refreshed on window focus (34 9).
import { storeToRefs } from 'pinia'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { agents_list, type Agent } from '../../api/debates'
import { ApiError } from '../../api/client'
import { members_list } from '../../api/identity'
import EmptyState from '../../components/EmptyState.vue'
import ErrorBlock from '../../components/ErrorBlock.vue'
import { workspaceName } from '../../components/names'
import PageHeader from '../../components/PageHeader.vue'
import Skeleton from '../../components/Skeleton.vue'
import { absolute, when } from '../../format'
import { online } from '../../online'
import { useSession } from '../../stores/session'
import { meaning } from '../../ui/meaning'
import { health } from './agent'
import RegisterAgent from './RegisterAgent.vue'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const session = useSession()
const { me, workspaces } = storeToRefs(session)
const ws = computed(() => String(route.params.ws))
const workspace = computed(() => workspaces.value?.find((item) => item.workspaceId === ws.value))
const agents = ref<Agent[] | null>(null)
const emails = ref(new Map<string, string>())
const error = ref<ApiError | null>(null)
const registering = ref(false)

async function load() {
  error.value = null
  try {
    const known = await session.loadWorkspaces()
    if (!known.some((item) => item.workspaceId === ws.value)) {
      await router.replace({ path: '/not-found' })
      return
    }
    session.remember(ws.value)
    // shortcut: the first 200 agents by name (agents_list); page with next_cursor when a workspace has more.
    agents.value = (await agents_list(ws.value)).items
    if (workspace.value?.kind === 'team' && !emails.value.size) {
      const page = await members_list(ws.value).catch(() => ({ members: [] })) // names only; ids stand in
      emails.value = new Map(page.members.map((m) => [m.userId, m.email ?? m.userId]))
    }
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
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
  load()
}, { immediate: true })
</script>

<template>
  <PageHeader :title="t('page.agents.title')" :purpose="t('page.agents.purpose')" :workspace="workspace ? workspaceName(workspace, t) : undefined">
    <button type="button" class="btn btn-primary w-full sm:w-auto" :disabled="!online" @click="registering = true">
      <component :is="meaning.add" :size="16" aria-hidden="true" />{{ t('agents.register') }}
    </button>
  </PageHeader>

  <h2 class="mb-2">{{ t('agents.local_title') }}</h2>
  <p class="mb-4 text-secondary">{{ t('agents.local_purpose') }}</p>
  <div class="mb-10 grid gap-4 md:grid-cols-2">
    <div class="card flex flex-col gap-2">
      <p class="flex items-center gap-2">
        <component :is="meaning.localAgent" :size="20" aria-hidden="true" />
        <strong>{{ t('debate.product_claude_code') }}</strong>
        <span class="badge label ml-auto">{{ t('agents.offered') }}</span>
      </p>
      <p class="small text-secondary">{{ t('agents.claude_text') }}</p>
    </div>
    <div class="card flex flex-col gap-2">
      <p class="flex items-center gap-2">
        <component :is="meaning.localAgent" :size="20" aria-hidden="true" />
        <strong>{{ t('debate.product_codex') }}</strong>
        <span class="badge label ml-auto">{{ t('agents.not_enabled') }}</span>
      </p>
      <p class="small text-secondary">{{ t('setup.not_enabled') }}</p>
    </div>
  </div>

  <h2 class="mb-2">{{ t('agents.remote_title') }}</h2>
  <p class="mb-4 text-secondary">{{ t('agents.remote_purpose') }}</p>
  <ErrorBlock v-if="error" :error="error" retry @retry="load()" />
  <Skeleton v-if="!agents && !error" @retry="load()" />
  <EmptyState v-if="agents && agents.length === 0" :icon="meaning.connectedAgent" :title="t('agents.none_title')" :text="t('agents.none_text')">
    <button type="button" class="btn btn-primary" :disabled="!online" @click="registering = true">{{ t('agents.register') }}</button>
  </EmptyState>
  <ul v-if="agents?.length" class="rows">
    <li v-for="agent in agents" :key="agent.id" class="row">
      <component :is="meaning.connectedAgent" :size="20" aria-hidden="true" />
      <div class="min-w-0 flex-1">
        <RouterLink :to="`/w/${encodeURIComponent(ws)}/agents/${encodeURIComponent(agent.id)}`" class="break-all">{{ agent.name }}</RouterLink>
        <p class="small text-secondary">
          {{ t('agents.connected_mode') }} · {{ t('agents.registered_by', { name: by(agent) }) }}
        </p>
      </div>
      <span class="badge label" :data-health="health(agent)">{{ t(`agents.health_${health(agent)}`) }}</span>
      <span class="small text-secondary">
        <time v-if="agent.lastSeenAt" :datetime="agent.lastSeenAt" :title="absolute(agent.lastSeenAt)">{{ t('agents.seen', { when: when(agent.lastSeenAt) }) }}</time>
        <template v-else>{{ t('agents.waiting') }}</template>
      </span>
    </li>
  </ul>

  <RegisterAgent v-model:open="registering" :ws="ws" @registered="load()" />
</template>
