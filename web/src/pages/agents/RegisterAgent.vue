<script setup lang="ts">
// Register a connected agent (design 33 section 7.10): a name, then its first seat token, shown once
// in this dialog, which then closes only on "I saved it". Endpoint (A2A) agents arrive with Wave 9.
// A retry after a refused token keeps the agent already registered instead of registering it again.
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { agents_register, seat_tokens_create, type Agent } from '../../api/agents'
import { ApiError } from '../../api/client'
import limits from '../../api/limits.json'
import ErrorBlock from '../../components/ErrorBlock.vue'
import Modal from '../../components/Modal.vue'
import { online } from '../../online'
import SeatTokenShown from './SeatTokenShown.vue'

const open = defineModel<boolean>('open', { required: true })
const props = defineProps<{ ws: string }>()
const emit = defineEmits<{ registered: [] }>()
const { t } = useI18n()
const name = ref('')
const busy = ref(false)
const error = ref<ApiError | null>(null)
const agent = ref<Agent | null>(null)
const token = ref<string | null>(null)

watch(open, (value) => {
  name.value = ''
  error.value = null
  agent.value = null
  token.value = null // not kept once the dialog is gone
  if (!value) busy.value = false
})

async function submit() {
  busy.value = true
  error.value = null
  try {
    agent.value ??= await agents_register(props.ws, name.value.trim())
    emit('registered')
    token.value = (await seat_tokens_create(props.ws, agent.value.id)).token
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <Modal
    v-model:open="open"
    :title="token ? t('agents.token_title', { name: agent?.name }) : t('agents.register')"
    :description="token ? t('agents.token_once') : t('agents.register_purpose')"
    :locked="token !== null"
  >
    <div v-if="token && agent" class="flex flex-col gap-4">
      <SeatTokenShown :token="token" :ws="ws" :name="agent.name" />
      <div class="flex justify-end">
        <button type="button" class="btn btn-primary" @click="open = false">{{ t('keys.saved_it') }}</button>
      </div>
    </div>
    <form v-else class="flex flex-col gap-4" @submit.prevent="submit">
      <ErrorBlock v-if="error" :error="error" />
      <label class="flex flex-col gap-2">
        <span class="label text-secondary">{{ t('agents.name') }}</span>
        <input
          v-model="name"
          class="input"
          :maxlength="limits.agentName"
          :disabled="agent !== null"
          required
          autocomplete="off"
          aria-describedby="agent-name-hint"
        />
        <span id="agent-name-hint" class="small text-secondary">{{ t('agents.name_hint') }}</span>
      </label>
      <div class="flex justify-end gap-2">
        <button type="button" class="btn" @click="open = false">{{ t('common.cancel') }}</button>
        <button type="submit" class="btn btn-primary" :disabled="busy || !online || !name.trim()">
          {{ agent ? t('agents.new_token') : t('agents.register') }}
        </button>
      </div>
    </form>
  </Modal>
</template>
