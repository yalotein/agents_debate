<script setup lang="ts">
// Settings (design 33 section 7.14): /account/settings sets how the product looks and speaks for you;
// /w/:ws/settings shows a workspace's state and the server's own check (`system.doctor`). Language,
// theme and room preferences live in this browser and apply at once; there is no Save button.
// Rulings 35 B1, B2, B5: sessions are "Sign out" only, the password changes through the reset link,
// and ownership transfer and deleting a workspace stay in the memory Workbench.
import { storeToRefs } from 'pinia'
import { computed, ref, watch } from 'vue'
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
import { useCurrentWorkspace } from '../components/workspace'
import { online } from '../online'
import { prefs, SIZES } from '../prefs'
import { useSession } from '../stores/session'
import { toast } from '../toast'
import { meaning } from '../ui/meaning'

const { t } = useI18n()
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
const tabs = computed(() => [
  { to: '/account/settings', text: t('settings.tab_account'), active: !onWorkspace.value },
  ...(ws.value
    ? [{ to: `/w/${encodeURIComponent(ws.value)}/settings`, text: t('settings.tab_workspace', { name: workspace.value ? workspaceName(workspace.value, t) : ws.value }), active: onWorkspace.value }]
    : []),
])

async function load() {
  error.value = null
  members.value = null
  doctor.value = null
  try {
    const known = await session.loadWorkspaces()
    if (!onWorkspace.value) return
    if (!known.some((item) => item.workspaceId === ws.value)) return router.replace('/not-found')
    session.remember(ws.value)
    if (workspace.value?.kind === 'team') {
      const page = await members_list(ws.value)
      members.value = `${page.members.length}${page.nextCursor ? '+' : ''}`
    }
    doctor.value = await system_doctor()
  } catch (caught) {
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
        <dd class="flex flex-col gap-1">
          <Skeleton v-if="!doctor && !error" @retry="load" />
          <template v-if="doctor">
            <p v-for="check in doctor.checks" :key="check.name" class="flex items-center gap-2">
              <component :is="check.ok ? meaning.success : meaning.error" :size="16" :class="check.ok ? '' : 'text-error'" aria-hidden="true" />
              <span>{{ t(`settings.check_${check.name}`) }}</span>
              <span class="label" :class="check.ok ? 'text-secondary' : 'text-error'">{{ check.ok ? t('settings.check_ok') : t('error.word') }}</span>
              <span v-if="check.cause" class="mono small">{{ check.cause }}</span>
            </p>
            <p class="small text-secondary">{{ t('settings.version', { version: doctor.version }) }}</p>
          </template>
        </dd>
      </div>
    </dl>
    <p class="mt-6 flex items-center gap-2 text-secondary">
      <component :is="meaning.noAccess" v-if="workspace.role !== 'owner'" :size="16" aria-hidden="true" />
      {{ workspace.role === 'owner' ? t('members.roles_elsewhere') : t('settings.owners_only') }}
    </p>
  </template>
  <p v-if="!online" class="small mt-4 text-secondary">{{ t('state.offline') }}</p>
</template>
