<script setup lang="ts">
// The switcher in the app bar (design 32 section 7.2): opens a workspace and stays on the same page.
import { storeToRefs } from 'pinia'
import { DropdownMenuContent, DropdownMenuItem, DropdownMenuPortal, DropdownMenuRoot, DropdownMenuTrigger } from 'reka-ui'
import { ChevronDown } from 'lucide-vue-next'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { useSession } from '../stores/session'
import { useCurrentWorkspace } from './workspace'
import { workspaceName } from './names'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const session = useSession()
const { workspaces } = storeToRefs(session)
const ws = useCurrentWorkspace()
const current = computed(() => workspaces.value?.find((item) => item.workspaceId === ws.value))

function open(id: string) {
  session.remember(id)
  const same = /\/(members|archive)$/.exec(route.path)?.[0] ?? '' // a debate exists in one workspace only
  router.push(`/w/${encodeURIComponent(id)}${same}`)
}
</script>

<template>
  <DropdownMenuRoot>
    <DropdownMenuTrigger class="btn min-w-0" :aria-label="t('nav.switch_workspace')">
      <span class="max-w-[200px] truncate">{{ current ? workspaceName(current, t) : t('nav.choose_workspace') }}</span>
      <ChevronDown :size="16" aria-hidden="true" />
    </DropdownMenuTrigger>
    <DropdownMenuPortal>
      <DropdownMenuContent class="menu" align="start" :side-offset="4">
        <DropdownMenuItem
          v-for="item in workspaces ?? []"
          :key="item.workspaceId"
          class="menu-item"
          @select="open(item.workspaceId)"
        >
          {{ workspaceName(item, t) }}
          <span class="label text-secondary">{{ t(`workspace.kind_${item.kind}`) }}</span>
        </DropdownMenuItem>
        <DropdownMenuItem class="menu-item" @select="router.push('/w')">{{ t('nav.all_workspaces') }}</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenuPortal>
  </DropdownMenuRoot>
</template>
