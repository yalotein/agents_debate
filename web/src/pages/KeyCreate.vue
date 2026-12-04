<script setup lang="ts">
// Create an access key (design 33 section 7.13): name, workspace, expiry and the password, asked on
// every mint (F1). The key is shown once, in a dialog that closes only on "I saved it".
import { storeToRefs } from 'pinia'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ApiError } from '../api/client'
import { keys_create, type NewKey } from '../api/identity'
import CopyButton from '../components/CopyButton.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import Modal from '../components/Modal.vue'
import { online } from '../online'
import { useSession } from '../stores/session'
import { meaning } from '../ui/meaning'

const open = defineModel<boolean>('open', { required: true })
const emit = defineEmits<{ created: [] }>()
const { t } = useI18n()
const { workspaces } = storeToRefs(useSession())
const teams = computed(() => workspaces.value?.filter((ws) => ws.kind === 'team') ?? [])
const label = ref('')
const pin = ref('')
const days = ref(90)
const password = ref('')
const busy = ref(false)
const error = ref<ApiError | null>(null)
const made = ref<NewKey | null>(null)

watch(open, (value) => {
  if (value) {
    label.value = ''
    pin.value = ''
    days.value = 90
    password.value = ''
    error.value = null
    made.value = null
  }
})

async function submit() {
  busy.value = true
  error.value = null
  try {
    made.value = await keys_create({
      label: label.value.trim(),
      pin: pin.value || null,
      expiresDays: days.value,
      password: password.value,
    })
    emit('created')
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  } finally {
    password.value = ''
    busy.value = false
  }
}
</script>

<template>
  <Modal
    v-model:open="open"
    :title="made ? t('keys.new_key_title') : t('keys.create')"
    :description="made ? t('keys.only_once') : t('keys.create_purpose')"
    :locked="made !== null"
  >
    <div v-if="made" class="flex flex-col gap-4">
      <p class="flex items-start gap-2">
        <component :is="meaning.warning" :size="20" class="shrink-0 text-warning" aria-hidden="true" />
        {{ t('keys.store_it') }}
      </p>
      <p class="mono border-2 border-strong bg-bg-tertiary p-3" data-testid="new-key">{{ made.apiKey }}</p>
      <div class="flex flex-wrap justify-end gap-2">
        <CopyButton :text="made.apiKey" />
        <button type="button" class="btn btn-primary" @click="open = false">{{ t('keys.saved_it') }}</button>
      </div>
    </div>
    <form v-else class="flex flex-col gap-4" @submit.prevent="submit">
      <ErrorBlock v-if="error" :error="error" />
      <label class="flex flex-col gap-2">
        <span class="label text-secondary">{{ t('keys.name') }}</span>
        <input v-model="label" class="input" maxlength="256" required autocomplete="off" />
      </label>
      <fieldset class="flex flex-col gap-1 border-0 p-0">
        <legend class="label mb-2 text-secondary">{{ t('keys.workspace') }}</legend>
        <label class="radio"><input v-model="pin" type="radio" value="" />{{ t('keys.every_workspace') }}</label>
        <label v-for="ws in teams" :key="ws.workspaceId" class="radio">
          <input v-model="pin" type="radio" :value="ws.workspaceId" />{{ t('keys.only_workspace', { name: ws.name ?? ws.workspaceId }) }}
        </label>
      </fieldset>
      <fieldset class="flex flex-col gap-1 border-0 p-0">
        <legend class="label mb-2 text-secondary">{{ t('keys.expiry') }}</legend>
        <div class="flex flex-wrap gap-6">
          <label v-for="value in [30, 90, 365]" :key="value" class="radio">
            <input v-model="days" type="radio" :value="value" />{{ t('keys.days', { count: value }) }}
          </label>
        </div>
      </fieldset>
      <label class="flex flex-col gap-2">
        <span class="label text-secondary">{{ t('keys.password') }}</span>
        <input v-model="password" class="input" type="password" autocomplete="current-password" required aria-describedby="key-password-why" />
        <span id="key-password-why" class="small text-secondary">{{ t('keys.password_why') }}</span>
      </label>
      <div class="flex justify-end gap-2">
        <button type="button" class="btn" @click="open = false">{{ t('common.cancel') }}</button>
        <button type="submit" class="btn btn-primary" :disabled="busy || !online || !label.trim() || !password">{{ t('keys.create') }}</button>
      </div>
    </form>
  </Modal>
</template>
