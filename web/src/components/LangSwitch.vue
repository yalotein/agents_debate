<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { setLang, type Lang } from '../i18n'

const { t, locale } = useI18n()
const options: { value: Lang; text: string }[] = [
  { value: 'en', text: 'EN' },
  { value: 'zh', text: '中' },
]
</script>

<template>
  <div class="segmented" role="group" :aria-label="t('shell.language')">
    <button
      v-for="option in options"
      :key="option.value"
      type="button"
      :lang="option.value === 'zh' ? 'zh-Hans' : 'en'"
      :aria-pressed="locale === option.value"
      :aria-label="t(`shell.language_${option.value}`)"
      @click="setLang(option.value)"
    >
      {{ option.text }}
    </button>
  </div>
</template>
