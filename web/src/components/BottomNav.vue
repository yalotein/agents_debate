<script setup lang="ts">
// Below 1024px the destinations sit in a bottom tab bar (design 30 section 6.3): the top bar has
// room for its five only from 1024px (AppBar.vue), so the two move together (K:WEB-1).
import { storeToRefs } from 'pinia'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { useSession } from '../stores/session'
import { meaning } from '../ui/meaning'
import { useCurrentWorkspace } from './workspace'

const { t } = useI18n()
const route = useRoute()
const { me } = storeToRefs(useSession())
const ws = useCurrentWorkspace()
const items = computed(() => {
  const home = ws.value ? `/w/${encodeURIComponent(ws.value)}` : null
  return [
    ...(home
      ? [
          { to: home, key: 'nav.debates', icon: meaning.debates },
          { to: `${home}/archive`, key: 'nav.archive', icon: meaning.archive },
          { to: `${home}/memory`, key: 'nav.memory', icon: meaning.memory },
          { to: `${home}/agents`, key: 'nav.agents', icon: meaning.connectedAgent },
          { to: `${home}/members`, key: 'nav.members', icon: meaning.members },
        ]
      : [{ to: '/w', key: 'nav.workspaces', icon: meaning.workspaces }]),
    { to: '/account/keys', key: 'nav.keys', icon: meaning.accessKey },
  ]
})
</script>

<template>
  <nav v-if="me" class="bottom" :aria-label="t('nav.label')">
    <RouterLink
      v-for="item in items"
      :key="item.to"
      :to="item.to"
      class="tab"
      :aria-current="route.path === item.to ? 'page' : undefined"
    >
      <component :is="item.icon" :size="20" aria-hidden="true" />
      <span class="label">{{ t(item.key) }}</span>
    </RouterLink>
  </nav>
</template>

<style scoped>
.bottom {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 30;
  display: flex;
  background: var(--ds-bg-secondary);
  border-top: 2px solid var(--ds-border);
}
@media (min-width: 1024px) {
  .bottom {
    display: none;
  }
}
.tab {
  flex: 1;
  /* The page tabs' 12px on each side (base.css, `.tab`) would leave a 390px bar with six tabs
     41px for a label: the Chinese "Access keys" broke in the middle of the word. */
  padding: 0 4px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  min-height: 56px;
  color: var(--ds-text-secondary);
  text-decoration: none;
  border-top: 4px solid transparent;
}
.tab[aria-current='page'] {
  color: var(--ds-text-primary);
  border-top-color: var(--ds-accent);
}
</style>
