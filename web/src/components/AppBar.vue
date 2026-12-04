<script setup lang="ts">
// The top app bar (design 30 section 6.3): wordmark and workspace switcher, the destinations that
// exist in this build, then language, theme and the account menu. Signed-out pages keep only the
// two switches. Below 1024px the destinations sit in the bottom bar: with five of them this bar is
// wider than a 768px window in English (877px), which pushed the account button off-screen and
// squeezed the workspace switcher to an empty box (K:WEB-1). Below 768px the switches go into the
// account menu too.
import { storeToRefs } from 'pinia'
import { computed, watchEffect } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { useSession } from '../stores/session'
import AccountMenu from './AccountMenu.vue'
import LangSwitch from './LangSwitch.vue'
import ThemeSwitch from './ThemeSwitch.vue'
import WorkspaceSwitcher from './WorkspaceSwitcher.vue'
import { useCurrentWorkspace } from './workspace'

defineProps<{ bare: boolean }>()
const { t } = useI18n()
const route = useRoute()
const session = useSession()
const { me } = storeToRefs(session)
const ws = useCurrentWorkspace()
const destinations = computed(() => {
  if (!ws.value) return []
  const home = `/w/${encodeURIComponent(ws.value)}`
  return [
    { to: home, key: 'nav.debates' },
    { to: `${home}/archive`, key: 'nav.archive' },
    { to: `${home}/memory`, key: 'nav.memory' },
    { to: `${home}/agents`, key: 'nav.agents' },
    { to: `${home}/members`, key: 'nav.members' },
  ]
})
watchEffect(() => {
  if (me.value) session.loadWorkspaces().catch(() => undefined)  // the switcher shows what it has
})
</script>

<template>
  <header class="bar">
    <!-- Below 640px the bar's wordmark gives way: on a bare page the page card carries it, signed in
         or out; signed out on any other page the bar keeps only the two switches, which fill it. -->
    <RouterLink :to="me ? '/' : '/signin'" class="wordmark" :class="{ 'hidden sm:inline': bare || !me }">AGENTS DEBATE</RouterLink>
    <WorkspaceSwitcher v-if="me && !bare" />
    <nav v-if="me && !bare" class="hidden lg:flex" :aria-label="t('nav.label')">
      <RouterLink
        v-for="item in destinations"
        :key="item.key"
        :to="item.to"
        class="dest"
        :aria-current="route.path === item.to ? 'page' : undefined"
      >
        {{ t(item.key) }}
      </RouterLink>
    </nav>
    <!-- Signed in at phone width the switches are in the account menu, on a bare page too: with
         them the bar (wordmark, two switches, the account button) is wider than a phone. -->
    <div class="ml-auto flex items-center gap-2">
      <LangSwitch :class="me ? 'hidden md:inline-flex' : ''" />
      <ThemeSwitch :class="me ? 'hidden md:inline-flex' : ''" />
      <AccountMenu v-if="me" />
    </div>
  </header>
</template>

<style scoped>
.bar {
  display: flex;
  align-items: center;
  gap: 16px;
  min-height: 56px;
  padding: 0 16px;
  background: var(--ds-bg-secondary);
  border-bottom: 2px solid var(--ds-border);
}
.wordmark {
  color: var(--ds-accent-text);
  font: 700 16px/24px var(--ds-font-heading);
  letter-spacing: 0.5px;
  text-decoration: none;
  white-space: nowrap;
}
.dest {
  display: inline-flex;
  align-items: center;
  min-height: 54px;
  padding: 0 12px;
  color: var(--ds-text-secondary);
  font: 700 14px/20px var(--ds-font-heading);
  text-decoration: none;
  border-bottom: 4px solid transparent;
}
.dest[aria-current='page'] {
  color: var(--ds-text-primary);
  border-bottom-color: var(--ds-accent);
}
</style>
