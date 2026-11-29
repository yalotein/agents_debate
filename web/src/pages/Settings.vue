<script setup lang="ts">
// Settings (design 33 section 7.14): /account/settings sets how the product looks and speaks for you;
// /w/:ws/settings shows a workspace's state, the server's own check (`system.doctor`) and the way to the
// Feishu page (design 33 section 7.15). Language, theme and room preferences live in this browser and
// apply at once; there is no Save button.
// Rulings 35 B1, B2, B5: sessions are "Sign out" only, the password changes through the reset link,
// and ownership transfer and deleting a workspace stay in the memory Workbench.
import { storeToRefs } from 'pinia'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { system_doctor, type DoctorReport } from '../api/agents'
import { ApiError } from '../api/client'
import { members_list } from '../api/identity'
import ErrorBlock from '../components/ErrorBlock.vue'
import LangSwitch from '../components/LangSwitch.vue'
import { workspaceName } from '../components/names'
import PageHeader from '../components/PageHeader.vue'
import Skeleton from '../components/Skeleton.vue'
import ThemeSwitch from '../components/ThemeSwitch.vue'
import WorkbenchLink from '../components/WorkbenchLink.vue'
import { useCurrentWorkspace } from '../components/workspace'
import { absolute, when } from '../format'
import { online } from '../online'
import { prefs, SIZES } from '../prefs'
import { serverTime, steadyNow } from '../serverClock'
import { useSession } from '../stores/session'
import { toast } from '../toast'
import { meaning } from '../ui/meaning'

const { t, te } = useI18n()
/** A runner kind in the reader's words (design 31 section 4.3); the raw code only where the catalogue has none. */
const runnerKind = (kind: string) =>
  kind === 'a2a' ? t('debate.kind_a2a') : te(`debate.product_${kind}`) ? t(`debate.product_${kind}`) : kind
const route = useRoute()
const router = useRouter()
const session = useSession()
const { me, workspaces } = storeToRefs(session)
const current = useCurrentWorkspace()
const onWorkspace = computed(() => typeof route.params.ws === 'string')
const ws = computed(() => current.value ?? '')
const workspace = computed(() => workspaces.value?.find((item) => item.workspaceId === ws.value))
const members = ref<string | null>(null)
const doctor = ref<DoctorReport | null>(null)
const error = ref<ApiError | null>(null)
let loadTicket = 0
const tabs = computed(() => [
  { to: '/account/settings', text: t('settings.tab_account'), active: !onWorkspace.value },
  ...(ws.value
    ? [{ to: `/w/${encodeURIComponent(ws.value)}/settings`, text: t('settings.tab_workspace', { name: workspace.value ? workspaceName(workspace.value, t) : ws.value }), active: onWorkspace.value }]
    : []),
])

async function load() {
  const mine = ++loadTicket
  error.value = null
  members.value = null
  doctor.value = null
  try {
    const known = await session.loadWorkspaces()
    if (mine !== loadTicket) return
    if (!onWorkspace.value) return
    if (!known.some((item) => item.workspaceId === ws.value)) return router.replace('/not-found')
    session.remember(ws.value)
    if (workspace.value?.kind === 'team') {
      const page = await members_list(ws.value)
      if (mine !== loadTicket) return
      members.value = `${page.members.length}${page.nextCursor ? '+' : ''}`
    }
    const report = await system_doctor()
    if (mine !== loadTicket) return
    doctor.value = report
    session.setMemoryPublicUrl(report.memory?.publicUrl ?? null)
  } catch (caught) {
    if (mine !== loadTicket) return
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
}

async function signOut() {
  try {
    await session.signOut()
  } finally {
    toast(t('account.signed_out'))
    await router.push('/signin')
  }
}

// The browser's clock as its monotonic one carries it (`steadyNow`, `serverClock.ts`), ticked each
// second while the page lives: the runners' "Seen" line is drawn again as the clock turns, not as
// first drawn (I-101), and read on the server's as it is drawn (the offset is measured by the
// answers, after this clock starts). The room keeps its own clock.
const now = ref(steadyNow())
const tick = setInterval(() => (now.value = steadyNow()), 1000)
onBeforeUnmount(() => clearInterval(tick))

watch(() => route.fullPath, load, { immediate: true })
</script>

<template>
  <PageHeader :title="t('page.settings.title')" :purpose="t('page.settings.purpose')" />
  <nav class="tabs" :aria-label="t('page.settings.title')">
    <RouterLink
      v-for="tab in tabs"
      :key="tab.to"
      :to="tab.to"
      class="tab"
      :data-state="tab.active ? 'active' : undefined"
      :aria-current="tab.active ? 'page' : undefined"
    >
      {{ tab.text }}
    </RouterLink>
  </nav>
  <ErrorBlock v-if="error" :error="error" retry @retry="load" />

  <dl v-if="!onWorkspace" class="rows">
    <div class="row">
      <dt class="label w-full text-secondary sm:w-48">{{ t('settings.profile') }}</dt>
      <dd class="break-all">{{ me?.email ?? me?.userId }}</dd>
    </div>
    <div class="row">
      <dt class="label w-full text-secondary sm:w-48">{{ t('shell.language') }}</dt>
      <dd class="flex flex-wrap items-center gap-4"><LangSwitch /><span class="small text-secondary">{{ t('settings.debate_language') }}</span></dd>
    </div>
    <div class="row">
      <dt class="label w-full text-secondary sm:w-48">{{ t('shell.theme') }}</dt>
      <dd><ThemeSwitch /></dd>
    </div>
    <div class="row">
      <dt class="label w-full text-secondary sm:w-48">{{ t('settings.room') }}</dt>
      <dd class="flex flex-col gap-2">
        <label class="radio"><input v-model="prefs.follow" type="checkbox" />{{ t('settings.follow') }}</label>
        <fieldset class="flex flex-wrap items-center gap-4 border-0 p-0">
          <legend class="mb-1">{{ t('settings.speech_size') }}</legend>
          <label v-for="size in SIZES" :key="size" class="radio"><input v-model="prefs.speechSize" type="radio" :value="size" />{{ size }}</label>
        </fieldset>
      </dd>
    </div>
    <div class="row">
      <dt class="label w-full text-secondary sm:w-48">{{ t('settings.password') }}</dt>
      <dd class="flex flex-wrap items-center gap-4">
        <span class="text-secondary">{{ t('settings.password_text') }}</span>
        <RouterLink to="/reset-password">{{ t('settings.password_link') }}</RouterLink>
      </dd>
    </div>
    <div class="row">
      <dt class="label w-full text-secondary sm:w-48">{{ t('settings.sessions') }}</dt>
      <dd class="flex flex-wrap items-center gap-4">
        <span class="text-secondary">{{ t('settings.sessions_text') }}</span>
        <button type="button" class="btn" @click="signOut">
          <component :is="meaning.signOut" :size="16" aria-hidden="true" />{{ t('account.sign_out') }}
        </button>
      </dd>
    </div>
  </dl>

  <template v-else-if="workspace">
    <dl class="rows">
      <div class="row">
        <dt class="label w-full text-secondary sm:w-48">{{ t('settings.workspace') }}</dt>
        <dd class="flex flex-wrap items-center gap-2">
          <span class="break-all">{{ workspaceName(workspace, t) }}</span>
          <span class="badge label">{{ t(`workspace.kind_${workspace.kind}`) }}</span>
          <span>{{ t('settings.your_role', { role: t(`workspace.role_${workspace.role}`) }) }}</span>
          <span v-if="members" class="text-secondary">{{ t('settings.members', { n: members }) }}</span>
        </dd>
      </div>
      <div class="row">
        <dt class="label w-full text-secondary sm:w-48">{{ t('settings.server') }}</dt>
        <dd class="flex flex-col gap-2">
          <Skeleton v-if="!doctor && !error" @retry="load" />
          <template v-if="doctor">
            <p v-for="check in doctor.checks" :key="check.name" class="flex flex-wrap items-center gap-2">
              <component :is="check.ok ? meaning.success : meaning.error" :size="16" :class="check.ok ? '' : 'text-error'" aria-hidden="true" />
              <span>{{ te(`settings.check_${check.name}`) ? t(`settings.check_${check.name}`) : check.name }}</span>
              <span class="label" :class="check.ok ? 'text-secondary' : 'text-error'">{{ check.ok ? t('settings.check_ok') : t('error.word') }}</span>
              <span v-if="check.cause" class="mono small">{{ check.cause }}</span>
            </p>
            <p v-if="doctor.runners" class="flex flex-wrap items-center gap-2" data-testid="doctor-runners">
              <component :is="doctor.runners.online > 0 ? meaning.success : meaning.warning" :size="16" aria-hidden="true" />
              <span v-if="doctor.runners.online > 0">
                {{ t('settings.runners_online', { n: doctor.runners.online, kinds: doctor.runners.kinds.map(runnerKind).join(t('common.list_separator')) }) }}
              </span>
              <span v-else>{{ t('settings.runners_none') }}</span>
              <time
                v-if="doctor.runners.lastSeenAt"
                class="small text-secondary"
                :datetime="doctor.runners.lastSeenAt"
                :title="absolute(doctor.runners.lastSeenAt)"
              >
                {{ t('agents.seen', { when: when(doctor.runners.lastSeenAt, serverTime(now)) }) }}
              </time>
            </p>
            <p v-if="doctor.memory" class="flex flex-wrap items-center gap-2" data-testid="doctor-memory">
              <component :is="doctor.memory.ok ? meaning.success : meaning.error" :size="16" :class="doctor.memory.ok ? '' : 'text-error'" aria-hidden="true" />
              <span>{{ doctor.memory.ok ? t('settings.memory_ok', { n: doctor.memory.contractTools }) : t('settings.memory_down') }}</span>
              <span v-if="doctor.memory.cause" class="mono small">{{ doctor.memory.cause }}</span>
            </p>
            <p v-if="doctor.remoteProtocol" class="flex flex-wrap items-center gap-2" data-testid="doctor-remote-protocol">
              <component :is="meaning.remoteAgent" :size="16" aria-hidden="true" />
              <span>{{ t('settings.remote_protocol', { protocol: doctor.remoteProtocol.protocol, n: doctor.remoteProtocol.runnersOnline }) }}</span>
              <span class="small text-secondary">
                {{ doctor.remoteProtocol.credentialSealingConfigured ? t('settings.sealing_ok') : t('settings.sealing_off') }}
              </span>
            </p>
            <p class="small text-secondary">{{ t('settings.version', { version: doctor.version }) }}</p>
          </template>
        </dd>
      </div>
      <div class="row">
        <dt class="label w-full text-secondary sm:w-48">{{ t('settings.integrations') }}</dt>
        <dd>
          <RouterLink :to="`/w/${encodeURIComponent(ws)}/integrations/feishu`" data-testid="settings-feishu-link">{{ t('settings.feishu') }}</RouterLink>
        </dd>
      </div>
    </dl>
    <p v-if="workspace.role === 'owner'" class="mt-6 flex flex-wrap items-center gap-2 text-secondary">
      <span>{{ t('members.roles_elsewhere') }}</span>
      <WorkbenchLink
        :hash="workspace.kind === 'team' ? `/w/${encodeURIComponent(ws)}/members` : `/w/${encodeURIComponent(ws)}/memory`"
        :cli="workspace.kind === 'team' ? `am teams transfer ${ws} <user> && am teams delete ${ws}` : 'am workspaces list'"
        :url="doctor ? (doctor.memory?.publicUrl ?? null) : undefined"
      />
    </p>
    <p v-else class="mt-6 flex items-center gap-2 text-secondary">
      <component :is="meaning.noAccess" :size="16" aria-hidden="true" />
      {{ t('settings.owners_only') }}
    </p>
  </template>
  <Skeleton v-else-if="!error" :rows="4" data-testid="settings-loading" @retry="load" />
  <p v-if="!online" class="small mt-4 text-secondary">{{ t('state.offline') }}</p>
</template>
