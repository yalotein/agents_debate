<script setup lang="ts">
// Step 1, the question and the brief (design 32 section 7.4). Each field saves on blur once the draft
// exists. The language select has Auto first (35 A6); Auto names the language the server will settle
// from the topic. The privacy note is always visible.
import { storeToRefs } from 'pinia'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import Modal from '../../components/Modal.vue'
import { useDraft } from './draft'
import { limits } from './plan'

const { t } = useI18n()
const draft = useDraft()
const { topic, title, brief, language } = storeToRefs(draft)
const example = ref(false)
const han = computed(() => /[一-鿿]/.test(topic.value))
const missing = ref(false)

function blur(field: 'topic' | 'title' | 'brief') {
  if (field === 'topic') missing.value = !topic.value.trim()
  if (!draft.id || missing.value) return
  draft.save({ [field]: { topic, title, brief }[field].value.trim() }).catch(() => undefined)
}

function setLanguage() {
  if (draft.id) draft.save({ language: language.value === 'auto' ? null : language.value }).catch(() => undefined)
}

function useExample() {
  brief.value = t('setup.example_brief')
  example.value = false
  blur('brief')
}
</script>

<template>
  <div class="flex flex-col gap-5">
    <label class="field">
      <span class="flex justify-between"><span class="label">{{ t('setup.question') }}</span><span class="small text-secondary">{{ topic.length }}/{{ limits.topic }}</span></span>
      <textarea
        v-model="topic"
        class="input area"
        rows="2"
        :maxlength="limits.topic"
        :placeholder="t('setup.question_placeholder')"
        :aria-invalid="missing"
        aria-describedby="question-help"
        @blur="blur('topic')"
      />
      <span id="question-help" class="small" :class="missing ? 'text-error' : 'text-secondary'">
        {{ missing ? t('setup.question_required') : t('setup.question_help') }}
      </span>
    </label>
    <label class="field">
      <span class="flex justify-between"><span class="label">{{ t('setup.short_title') }}</span><span class="small text-secondary">{{ title.length }}/{{ limits.title }}</span></span>
      <input v-model="title" class="input" :maxlength="limits.title" @blur="blur('title')" />
    </label>
    <label class="field">
      <span class="flex justify-between"><span class="label">{{ t('setup.brief') }}</span><span class="small text-secondary">{{ brief.length }}/{{ limits.brief }}</span></span>
      <textarea v-model="brief" class="input area" rows="6" :maxlength="limits.brief" :placeholder="t('setup.brief_template')" @blur="blur('brief')" />
    </label>
    <div class="flex flex-wrap gap-2">
      <button type="button" class="btn" @click="brief = t('setup.brief_template'); blur('brief')">{{ t('setup.insert_template') }}</button>
      <button type="button" class="btn" @click="example = true">{{ t('setup.show_example') }}</button>
    </div>
    <label class="field sm:max-w-xs">
      <span class="label">{{ t('setup.language') }}</span>
      <select v-model="language" class="input" @change="setLanguage">
        <option value="auto">{{ t('setup.language_auto_is', { lang: t(`debate.language_${han ? 'zh' : 'en'}`) }) }}</option>
        <option value="en">{{ t('debate.language_en') }}</option>
        <option value="zh">{{ t('debate.language_zh') }}</option>
      </select>
    </label>
    <p class="small text-secondary"><span class="label mr-2">{{ t('setup.privacy') }}</span>{{ t('setup.privacy_text') }}</p>
  </div>
  <Modal v-model:open="example" :title="t('setup.example_title')" :description="t('setup.example_description')">
    <p class="mb-4 whitespace-pre-line">{{ t('setup.example_brief') }}</p>
    <div class="flex justify-end gap-2">
      <button type="button" class="btn" @click="example = false">{{ t('common.cancel') }}</button>
      <button type="button" class="btn btn-primary" @click="useExample">{{ t('setup.use_example') }}</button>
    </div>
  </Modal>
</template>

<style scoped>
.field { display: flex; flex-direction: column; gap: 6px; }
.area { padding: 8px 12px; resize: vertical; }
</style>
