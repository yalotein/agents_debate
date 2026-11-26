<script setup lang="ts">
// Members and roles (design 33 section 7.11): owners add, invite and remove; every member reads the
// list and may leave (`members.remove` with your own id, 35 B3). Roles, ownership transfer and
// deleting the workspace stay in the memory Workbench (35 B2).
import { storeToRefs } from 'pinia'
import { TabsContent, TabsList, TabsRoot, TabsTrigger } from 'reka-ui'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '../api/client'
import { members_list, members_remove, type Member } from '../api/identity'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import { workspaceName } from '../components/names'
import PageHeader from '../components/PageHeader.vue'
import Skeleton from '../components/Skeleton.vue'
import WorkbenchLink from '../components/WorkbenchLink.vue'
import { online } from '../online'
import { useSession } from '../stores/session'
import { toast } from '../toast'
import { meaning } from '../ui/meaning'
import AddMember from './AddMember.vue'
import InvitesPanel from './InvitesPanel.vue'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const session = useSession()
const { me, workspaces } = storeToRefs(session)
const ws = computed(() => String(route.params.ws))
const workspace = computed(() => workspaces.value?.find((item) => item.workspaceId === ws.value))
const owner = computed(() => workspace.value?.role === 'owner')
const members = ref<Member[] | null>(null)
const cursor = ref<string | null>(null)
const error = ref<ApiError | null>(null)
const tab = ref('members')
const adding = ref(false)
const removing = ref<Member | null>(null)
const leaving = ref(false)
const owners = computed(() => members.value?.filter((m) => m.role === 'owner').length ?? 0)
// Known only from the whole roster; with more pages the server's LAST_OWNER shows in the dialog.
const lastOwner = computed(() => owner.value && !cursor.value && owners.value <= 1)

let ticket = 0 // only the newest load() fills the list: an older answer can arrive last (ADWEB-4)

async function load() {
  const asked = ++ticket
  const team = ws.value
  error.value = null
  try {
    const known = await session.loadWorkspaces()
    if (asked !== ticket) return
    if (!known.some((item) => item.workspaceId === team)) {
      await router.replace({ path: '/not-found' })
      return
    }
    session.remember(team)
    if (workspace.value?.kind === 'team') {
      const page = await members_list(team)
      if (asked !== ticket) return
      members.value = page.members
      cursor.value = page.nextCursor
    }
  } catch (caught) {
    if (asked === ticket) error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
}

async function more() {
  const asked = ticket // a page of the list as it stood: dropped once the list is loaded again
  const team = ws.value
  try {
    const page = await members_list(team, cursor.value ?? undefined)
    if (asked !== ticket) return
    members.value = [...(members.value ?? []), ...page.members]
    cursor.value = page.nextCursor
  } catch (caught) {
    if (asked === ticket) error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
}

async function remove() {
  const member = removing.value as Member
  await members_remove(ws.value, member.userId)
  toast(t('members.removed', { name: member.email ?? member.userId }))
  await load()
}

async function leave() {
  const name = workspace.value?.name ?? ws.value
  await members_remove(ws.value, me.value?.userId as string)
  localStorage.removeItem('ad.last_workspace')
  await session.loadWorkspaces(true)
  toast(t('members.left', { name }))
  await router.push('/w')
}

watch(ws, () => {
  members.value = null
  tab.value = 'members' // the invites tab belongs to the workspace the reader left (ADWEB-2)
  load()
}, { immediate: true })
</script>

<template>
  <PageHeader
    :title="t('page.members.title')"
    :purpose="t('page.members.purpose')"
    :workspace="workspace ? workspaceName(workspace, t) : undefined"
  >
    <template v-if="owner && workspace?.kind === 'team'">
      <button type="button" class="btn btn-primary w-full sm:w-auto" :disabled="!online" @click="adding = true">{{ t('members.add') }}</button>
    </template>
  </PageHeader>
  <ErrorBlock v-if="error" :error="error" retry @retry="load" />
  <div v-if="workspace?.kind === 'personal'" class="card flex flex-col gap-2">
    <component :is="meaning.members" :size="24" aria-hidden="true" />
    <p>{{ t('members.personal') }}</p>
    <RouterLink to="/w">{{ t('workspace.create_team') }}</RouterLink>
  </div>
  <template v-else-if="workspace">
    <p v-if="!owner" class="mb-4 flex items-center gap-2 text-secondary">
      <component :is="meaning.noAccess" :size="16" aria-hidden="true" />{{ t('members.owners_only') }}
    </p>
    <TabsRoot v-model="tab">
      <TabsList class="tabs" :aria-label="t('page.members.title')">
        <TabsTrigger value="members" class="tab">{{ t('members.tab_members') }}</TabsTrigger>
        <TabsTrigger v-if="owner" value="invites" class="tab">{{ t('members.tab_invites') }}</TabsTrigger>
      </TabsList>
      <TabsContent value="members">
        <Skeleton v-if="!members && !error" @retry="load" />
        <p v-if="members && members.length === 1" class="mb-4 text-secondary">{{ t('members.only_you') }}</p>
        <ul v-if="members" class="rows">
          <li v-for="member in members" :key="member.userId" class="row">
            <div class="min-w-0 flex-1">
              <!-- Only the address truncates: the reader's own marker stays whole (390px). -->
              <p class="flex min-w-0 items-baseline gap-1">
                <span class="truncate">{{ member.email ?? member.userId }}</span>
                <span v-if="member.userId === me?.userId" class="shrink-0 text-secondary" data-testid="members-you">{{ t('members.you') }}</span>
              </p>
              <p v-if="member.status === 'pending'" class="small text-secondary">{{ t('members.pending') }}</p>
            </div>
            <span class="badge label">{{ t(`workspace.role_${member.role}`) }}</span>
            <button
              v-if="member.userId === me?.userId"
              type="button"
              class="btn btn-danger"
              :disabled="!online || lastOwner"
              :title="lastOwner ? t('members.last_owner') : undefined"
              :aria-describedby="lastOwner ? 'last-owner' : undefined"
              @click="leaving = true"
            >
              <component :is="meaning.signOut" :size="16" aria-hidden="true" />{{ t('members.leave') }}
            </button>
            <button v-else-if="owner" type="button" class="btn btn-danger" :disabled="!online" @click="removing = member">
              <component :is="meaning.remove" :size="16" aria-hidden="true" />{{ t('members.remove') }}
            </button>
          </li>
        </ul>
        <button v-if="cursor" type="button" class="btn mt-4" @click="more">{{ t('common.show_more') }}</button>
        <p v-if="lastOwner" id="last-owner" class="small mt-2 text-secondary">{{ t('members.last_owner') }}</p>
      </TabsContent>
      <TabsContent v-if="owner" value="invites">
        <InvitesPanel :ws="ws" />
      </TabsContent>
    </TabsRoot>
    <p class="small mt-6 flex flex-wrap items-center gap-2 text-secondary">
      <span>{{ t('members.roles_elsewhere') }}</span>
      <WorkbenchLink
        :hash="`/w/${encodeURIComponent(ws)}/members`"
        :cli="`am teams members role ${ws} <user> <role>`"
      />
    </p>
  </template>

  <AddMember v-model:open="adding" :ws="ws" @added="load" />
  <ConfirmDialog
    :open="removing !== null"
    :title="t('members.remove_title', { name: removing?.email ?? removing?.userId })"
    :text="t('members.remove_text')"
    :action="t('members.remove')"
    :run="remove"
    @update:open="(value: boolean) => { if (!value) removing = null }"
  />
  <ConfirmDialog
    v-model:open="leaving"
    :title="t('members.leave_title', { name: workspace ? workspaceName(workspace, t) : ws })"
    :text="t('members.leave_text')"
    :action="t('members.leave')"
    :icon="meaning.signOut"
    :run="leave"
  />
</template>
