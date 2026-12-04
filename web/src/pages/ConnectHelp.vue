<script setup lang="ts">
// How to connect (design 33 section 7.13): numbered commands with Copy for the CLI, an MCP client and
// the HTTP API, with the real workspace id and the placeholder <key>, never a real key. A connected
// agent uses a seat token from the Agents page, not an access key.
import { TabsContent, TabsList, TabsRoot, TabsTrigger } from 'reka-ui'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import CopyButton from '../components/CopyButton.vue'
import { useCurrentWorkspace } from '../components/workspace'

const { t } = useI18n()
const tab = ref('cli')
const current = useCurrentWorkspace()
const ws = computed(() => current.value ?? '<workspace-id>')
const origin = window.location.origin
const auth = 'Authorization: Bearer <key>'

const steps = computed<Record<string, { key: string; command: string }[]>>(() => ({
  cli: [
    { key: 'connect.install', command: 'pip install -e <path-to-agents_debate-clone>' },
    { key: 'connect.address', command: `export AGENTS_DEBATE_URL=${origin}` },
    { key: 'connect.sign_in', command: 'agents-debate auth login --email <you@example.com>' },
    { key: 'connect.list', command: `agents-debate --workspace ${ws.value} debates list` },
    { key: 'connect.watch', command: `agents-debate --workspace ${ws.value} debates watch <debate-id>` },
  ],
  mcp: [
    {
      key: 'connect.mcp_entry',
      command: JSON.stringify(
        { mcpServers: { 'agents-debate': { type: 'http', url: `${origin}/ad/v1/mcp`, headers: { Authorization: 'Bearer <key>' } } } },
        null,
        2,
      ),
    },
    { key: 'connect.mcp_workspace', command: `workspace_id: ${ws.value}` },
  ],
  http: [
    { key: 'connect.base_url', command: `${origin}/ad/v1` },
    { key: 'connect.header', command: auth },
    { key: 'connect.list', command: `curl -H "${auth}" ${origin}/ad/v1/w/${ws.value}/debates` },
    { key: 'connect.follow', command: `curl -N -H "${auth}" ${origin}/ad/v1/w/${ws.value}/debates/<debate-id>/events/stream` },
  ],
}))
</script>

<template>
  <section class="mt-10" aria-labelledby="connect-title">
    <h2 id="connect-title" class="mb-2">{{ t('connect.title') }}</h2>
    <p class="mb-4 text-secondary">{{ t('connect.purpose') }}</p>
    <TabsRoot v-model="tab">
      <TabsList class="tabs" :aria-label="t('connect.title')">
        <TabsTrigger v-for="name in ['cli', 'mcp', 'http', 'agent']" :key="name" :value="name" class="tab">
          {{ t(`connect.tab_${name}`) }}
        </TabsTrigger>
      </TabsList>
      <TabsContent v-for="(list, name) in steps" :key="name" :value="name">
        <ol class="rows">
          <li v-for="(step, index) in list" :key="step.key + index" class="row">
            <span class="w-full sm:w-48">{{ index + 1 }}. {{ t(step.key) }}</span>
            <pre class="mono code min-w-0 flex-1">{{ step.command }}</pre>
            <CopyButton :text="step.command" small />
          </li>
        </ol>
      </TabsContent>
      <TabsContent value="agent">
        <div class="card flex flex-col gap-2">
          <p>{{ t('connect.agent_text') }}</p>
          <RouterLink v-if="current" :to="`/w/${encodeURIComponent(current)}/agents`">{{ t('nav.agents') }}</RouterLink>
        </div>
      </TabsContent>
    </TabsRoot>
  </section>
</template>

<style scoped>
.code {
  margin: 0;
  padding: 8px 12px;
  overflow-x: auto;
  white-space: pre;
  background: var(--ds-bg-tertiary);
  overflow-wrap: normal;
}
</style>
