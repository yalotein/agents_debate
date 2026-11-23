<script setup lang="ts">
// The workspace switcher page (design 32 section 7.2): the personal workspace and every team, with
// your role; Open remembers it for this browser; Create a team opens its Members page. Debate and
// live counts arrive with the debate list (plan row 6.2).
import { storeToRefs } from 'pinia'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { ApiError } from '../api/client'
import { invites_accept, invites_mine, workspaces_create, type MyInvite } from '../api/identity'
import ErrorBlock from '../components/ErrorBlock.vue'
import Modal from '../components/Modal.vue'
import { workspaceName } from '../components/names'
import PageHeader from '../components/PageHeader.vue'
import Skeleton from '../components/Skeleton.vue'
import { absolute } from '../format'
import { online } from '../online'
import { useSession } from '../stores/session'
import { toast } from '../toast'
import { meaning } from '../ui/meaning'

const { t } = useI18n()
const router = useRouter()
const session = useSession()
const { workspaces } = storeToRefs(session)
const error = ref<ApiError | null>(null)
const loading = ref(false)
const invites = ref<MyInvite[]>([])
const invitesError = ref<ApiError | null>(null)
const accepting = ref<string | null>(null)
const creating = ref(false)
const name = ref('')
const busy = ref(false)
const createError = ref<ApiError | null>(null)
const hasTeam = computed(() => workspaces.value?.some((ws) => ws.kind === 'team'))

async function loadInvites() {
  invitesError.value = null
  try {
    invites.value = (await invites_mine()).invites ?? []
  } catch (caught) {
    invitesError.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
}

async function load() {
  loading.value = true
  error.value = null
  try {
    await Promise.all([session.loadWorkspaces(true), loadInvites()])
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  } finally {
    loading.value = false
  }
}

async function acceptInvite(invite: MyInvite) {
  accepting.value = invite.inviteId
  invitesError.value = null
  try {
    const joined = await invites_accept(invite.inviteId)
    await Promise.all([session.loadWorkspaces(true), loadInvites()])
    toast(t('workspace.invite_accepted', { name: invite.teamName ?? joined.teamId }))
  } catch (caught) {
    invitesError.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  } finally {
    accepting.value = null
  }
}

function open(id: string) {
  session.remember(id)
  router.push(`/w/${encodeURIComponent(id)}`)
}

async function create() {
  busy.value = true
  createError.value = null
  try {
    const made = await workspaces_create({ name: name.value.trim() })
    await session.loadWorkspaces(true)
    creating.value = false
    toast(t('workspace.created', { name: name.value.trim() }))
    session.remember(made.teamId)
    await router.push(`/w/${encodeURIComponent(made.teamId)}/members`)
  } catch (caught) {
    createError.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<template>
  <PageHeader :title="t('page.workspaces.title')" :purpose="t('page.workspaces.purpose')">
    <button type="button" class="btn btn-primary w-full sm:w-auto" :disabled="!online" :title="online ? undefined : t('state.offline_reason')" @click="name = ''; creating = true">
      {{ t('workspace.create_team') }}
    </button>
  </PageHeader>
  <ErrorBlock v-if="error" :error="error" retry @retry="load" />
  <section v-if="invites.length || invitesError" class="mb-8" aria-labelledby="pending-invites-heading" data-testid="pending-invites">
    <h2 id="pending-invites-heading" class="mb-2">{{ t('workspace.pending_invites', { n: invites.length }) }}</h2>
    <ErrorBlock v-if="invitesError" :error="invitesError" retry @retry="loadInvites" />
    <ul v-if="invites.length" class="rows">
      <li v-for="invite in invites" :key="invite.inviteId" class="row" data-testid="pending-invite-row">
        <div class="min-w-0 flex-1">
          <p class="truncate font-bold">{{ invite.teamName ?? invite.teamId }}</p>
          <p class="small text-secondary">
            {{ t('invites.expires_on', { when: absolute(invite.expiresAt, false) }) }}
          </p>
        </div>
        <span class="badge label">{{ t(`workspace.role_${invite.role}`) }}</span>
        <button
          type="button"
          class="btn btn-primary"
          :disabled="!online || accepting === invite.inviteId"
          data-testid="accept-invite-btn"
          @click="acceptInvite(invite)"
        >
          {{ t('invite.accept') }}
        </button>
      </li>
    </ul>
  </section>
  <Skeleton v-if="loading && !workspaces" @retry="load" />
  <div v-if="workspaces" class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
    <article v-for="ws in workspaces" :key="ws.workspaceId" class="card flex flex-col gap-2">
      <h3>{{ workspaceName(ws, t) }}</h3>
      <p class="flex flex-wrap gap-2">
        <span class="badge label">{{ t(`workspace.kind_${ws.kind}`) }}</span>
        <span class="badge label">{{ t(`workspace.role_${ws.role}`) }}</span>
      </p>
      <button type="button" class="btn mt-2 self-start" @click="open(ws.workspaceId)">{{ t('common.open') }}</button>
    </article>
    <article v-if="!hasTeam" class="card flex flex-col gap-2">
      <component :is="meaning.members" :size="24" aria-hidden="true" />
      <h3>{{ t('workspace.no_team_title') }}</h3>
      <p class="text-secondary">{{ t('workspace.no_team_text') }}</p>
    </article>
  </div>

  <Modal v-model:open="creating" :title="t('workspace.create_team')" :description="t('workspace.create_team_purpose')">
    <ErrorBlock v-if="createError" :error="createError" />
    <form class="flex flex-col gap-4" @submit.prevent="create">
      <label class="flex flex-col gap-2">
        <span class="label text-secondary">{{ t('workspace.team_name') }}</span>
        <input v-model="name" class="input" maxlength="256" required />
      </label>
      <div class="flex justify-end gap-2">
        <button type="button" class="btn" @click="creating = false">{{ t('common.cancel') }}</button>
        <button type="submit" class="btn btn-primary" :disabled="busy || !online || !name.trim()">{{ t('workspace.create') }}</button>
      </div>
    </form>
  </Modal>
</template>
