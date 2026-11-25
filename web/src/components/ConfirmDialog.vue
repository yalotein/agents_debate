<script setup lang="ts">
// Every destructive action asks first and names the object; revoking a key also needs its name typed.
// Cancel has the first focus, never the destructive button (design 31 section 2.4). The default
// slot is what the dialog is about, under its sentence: the cards an owner compares (I-041).
import { computed, nextTick, ref, watch, type Component } from 'vue'
import { useI18n } from 'vue-i18n'
import { ApiError } from '../api/client'
import { meaning } from '../ui/meaning'
import ErrorBlock from './ErrorBlock.vue'
import Modal from './Modal.vue'

const open = defineModel<boolean>('open', { required: true })
const props = defineProps<{
  title: string
  /** An icon of `meaning`: a Lucide v1 icon is a functional component, a function, not an object. */
  icon?: Component
  text: string
  action: string
  typed?: string
  /** The action waits, and `text` says why (design 34 section 9.4: the stop dialog when the state changed under it). */
  disabled?: boolean
  run: () => Promise<void>
}>()
const { t } = useI18n()
const name = ref('')
const busy = ref(false)
const error = ref<ApiError | null>(null)
const cancel = ref<HTMLButtonElement>()
const ready = computed(() => !props.typed || name.value === props.typed)

watch(open, (value) => {
  if (value) {
    name.value = ''
    error.value = null
  }
})

function focusCancel(event: Event) {
  event.preventDefault()
  nextTick(() => cancel.value?.focus())
}

async function confirm() {
  busy.value = true
  error.value = null
  try {
    await props.run()
    open.value = false
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <!-- `text` says what the action does: it is the dialog's description, read for it (I-057). -->
  <Modal v-model:open="open" :title="title" :description="text" @opened="focusCancel">
    <!-- What the dialog is about (the two cards an owner compares, I-041): under its sentence. -->
    <slot />
    <ErrorBlock v-if="error" :error="error">
      <slot name="error" :error="error" />
    </ErrorBlock>
    <label v-if="typed" class="mb-4 flex flex-col gap-2">
      <span class="label text-secondary">{{ t('common.type_to_confirm', { name: typed }) }}</span>
      <input v-model="name" class="input" autocomplete="off" />
    </label>
    <div class="flex flex-wrap justify-end gap-2">
      <button ref="cancel" type="button" class="btn" @click="open = false">{{ t('common.cancel') }}</button>
      <button type="button" class="btn btn-danger" :disabled="disabled || !ready || busy" @click="confirm">
        <component :is="icon ?? meaning.remove" :size="16" aria-hidden="true" />
        {{ action }}
      </button>
    </div>
  </Modal>
</template>
