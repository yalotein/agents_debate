<script setup lang="ts">
import { ToastDescription, ToastProvider, ToastRoot, ToastViewport } from 'reka-ui'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { appError } from './appError'
import AppBar from './components/AppBar.vue'
import BottomNav from './components/BottomNav.vue'
import { online, since } from './online'
import { clock } from './format'
import ErrorPage from './pages/ErrorPage.vue'
import { toasts } from './toast'
import { meaning } from './ui/meaning'

const { t } = useI18n()
const route = useRoute()
const bare = computed(() => route.meta.bare === true)
// A room hides the bottom tab bar (design 30 section 6.3): its sticky composer needs that band.
const chrome = computed(() => !bare.value && route.meta.room !== true)

function drop(id: number, open: boolean) {
  if (!open) toasts.value = toasts.value.filter((item) => item.id !== id)
}
</script>

<template>
  <ToastProvider :duration="5000">
    <a href="#content" class="skip-link">{{ t('shell.skip_to_content') }}</a>
    <AppBar :bare="bare" />
    <div v-if="!online" class="banner" role="status">
      <component :is="meaning.warning" :size="20" aria-hidden="true" />
      <span>{{ since ? t('state.offline_since', { time: clock(since) }) : t('state.offline') }}</span>
    </div>
    <main id="content" tabindex="-1" class="mx-auto w-full max-w-[1200px] px-4 py-8 md:px-8" :class="{ 'pb-24 md:pb-8': chrome }">
      <ErrorPage v-if="appError" :error="appError" />
      <RouterView v-else />
    </main>
    <BottomNav v-if="chrome" />
    <ToastRoot v-for="item in toasts" :key="item.id" class="toast" @update:open="drop(item.id, $event)">
      <ToastDescription>{{ item.text }}</ToastDescription>
    </ToastRoot>
    <ToastViewport class="toast-viewport" :label="t('shell.notifications')" />
  </ToastProvider>
</template>

<style scoped>
.skip-link {
  position: absolute;
  left: 8px;
  top: -64px;
  z-index: 50;
  padding: 8px 16px;
  background: var(--ds-bg-surface);
  border: 2px solid var(--ds-border-strong);
}
.skip-link:focus {
  top: 8px;
}
.banner {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 8px 16px;
  background: var(--ds-warning-fill);
  color: var(--ds-on-warning-fill);
  border-bottom: 2px solid var(--ds-warning);
}
.toast-viewport {
  position: fixed;
  top: 64px;
  right: 16px;
  z-index: 60;
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-width: 360px;
  list-style: none;
  margin: 0;
  padding: 0;
}
.toast {
  padding: 12px 16px;
  background: var(--ds-bg-surface);
  border: 2px solid var(--ds-border-strong);
  box-shadow: var(--ds-shadow-small);
}
</style>
