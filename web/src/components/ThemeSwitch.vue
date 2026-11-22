<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { setTheme, theme, type Theme } from '../theme'
import { meaning } from '../ui/meaning'

const { t } = useI18n()
const options: { value: Theme; icon: object }[] = [
  { value: 'light', icon: meaning.themeLight },
  { value: 'dark', icon: meaning.themeDark },
  { value: 'system', icon: meaning.themeSystem },
]
</script>

<template>
  <div class="segmented" role="group" :aria-label="t('shell.theme')">
    <button
      v-for="option in options"
      :key="option.value"
      type="button"
      :aria-pressed="theme === option.value"
      :aria-label="t(`shell.theme_${option.value}`)"
      :title="t(`shell.theme_${option.value}`)"
      @click="setTheme(option.value)"
    >
      <component :is="option.icon" :size="16" aria-hidden="true" />
    </button>
  </div>
</template>
