<script setup lang="ts">
// The account menu: who is signed in, settings, access keys, the current workspace's settings page
// and Integrations page, workspaces and Sign out. At 768px and below it also holds the language and
// theme switches (design 30 section 6.3).
import { storeToRefs } from 'pinia'
import {
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuPortal,
  DropdownMenuRoot,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from 'reka-ui'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { useSession } from '../stores/session'
import { useCurrentWorkspace } from './workspace'
import { toast } from '../toast'
import { meaning } from '../ui/meaning'
import LangSwitch from './LangSwitch.vue'
import ThemeSwitch from './ThemeSwitch.vue'

const { t } = useI18n()
const router = useRouter()
const session = useSession()
const { me } = storeToRefs(session)
const initials = computed(() => (me.value?.email ?? '?').slice(0, 2).toUpperCase())
const ws = useCurrentWorkspace()
/** A page of the workspace in the address, else of the last one this browser opened. */
const inWorkspace = (page: string) => (ws.value ? `/w/${encodeURIComponent(ws.value)}/${page}` : null)
const workspaceSettings = computed(() => inWorkspace('settings'))
const integrations = computed(() => inWorkspace('integrations/feishu'))

async function signOut() {
  try {
    await session.signOut()
  } finally {
    toast(t('account.signed_out'))
    await router.push('/signin')
  }
}
</script>

<template>
  <DropdownMenuRoot>
    <DropdownMenuTrigger class="avatar" data-testid="account-menu-trigger" :aria-label="t('account.menu')">{{ initials }}</DropdownMenuTrigger>
    <DropdownMenuPortal>
      <DropdownMenuContent class="menu" align="end" :side-offset="4">
        <DropdownMenuLabel class="menu-label small">{{ me?.email }}</DropdownMenuLabel>
        <DropdownMenuSeparator class="menu-sep" />
        <DropdownMenuItem class="menu-item" @select="router.push('/account/settings')">
          {{ t('nav.settings') }}
          <component :is="meaning.settings" :size="16" aria-hidden="true" />
        </DropdownMenuItem>
        <DropdownMenuItem class="menu-item" @select="router.push('/account/keys')">
          {{ t('nav.keys') }}
          <component :is="meaning.accessKey" :size="16" aria-hidden="true" />
        </DropdownMenuItem>
        <DropdownMenuItem
          v-if="workspaceSettings"
          class="menu-item"
          data-testid="menu-workspace-settings"
          @select="router.push(workspaceSettings)"
        >
          {{ t('nav.workspace_settings') }}
          <component :is="meaning.workspaces" :size="16" aria-hidden="true" />
        </DropdownMenuItem>
        <DropdownMenuItem
          v-if="integrations"
          class="menu-item"
          data-testid="menu-integrations"
          @select="router.push(integrations)"
        >
          {{ t('nav.integrations') }}
          <component :is="meaning.integrations" :size="16" aria-hidden="true" />
        </DropdownMenuItem>
        <DropdownMenuItem class="menu-item" @select="router.push('/w')">{{ t('nav.all_workspaces') }}</DropdownMenuItem>
        <div class="flex flex-col items-start gap-2 px-3 py-2 md:hidden">
          <LangSwitch />
          <ThemeSwitch />
        </div>
        <DropdownMenuSeparator class="menu-sep" />
        <DropdownMenuItem class="menu-item" @select="signOut">
          {{ t('account.sign_out') }}
          <component :is="meaning.signOut" :size="16" aria-hidden="true" />
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenuPortal>
  </DropdownMenuRoot>
</template>

<style scoped>
.avatar {
  width: 40px;
  height: 40px;
  border: 2px solid var(--ds-border-strong);
  background: var(--ds-text-primary);
  color: var(--ds-bg);
  font: 700 13px/20px var(--ds-font-heading);
  cursor: pointer;
}
@media (max-width: 768px) {
  .avatar {
    width: 44px;
    height: 44px;
  }
}
</style>
