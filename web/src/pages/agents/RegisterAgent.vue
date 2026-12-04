<script setup lang="ts">
// Register a remote agent (design 33 section 7.10): connected (any member; shows seat token once in
// a locked dialog) or endpoint A2A 1.0 (workspace owners only; card_url + optional credential, then
// runs an initial check). A retry after a refused token or probe keeps the registered agent.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { agents_check, agents_register, seat_tokens_create, type Agent } from '../../api/agents'
import { ApiError } from '../../api/client'
import limits from '../../api/limits.json'
import ErrorBlock from '../../components/ErrorBlock.vue'
import Modal from '../../components/Modal.vue'
import { online } from '../../online'
import { meaning } from '../../ui/meaning'
import SeatTokenShown from './SeatTokenShown.vue'

const open = defineModel<boolean>('open', { required: true })
const props = defineProps<{ ws: string; owner: boolean }>()
const emit = defineEmits<{ registered: [] }>()
const { t } = useI18n()

const kind = ref<'connected' | 'a2a'>('connected')
const name = ref('')
const cardUrl = ref('')
const credential = ref('')
const reveal = ref(false)
const busy = ref(false)
const error = ref<ApiError | null>(null)
const agent = ref<Agent | null>(null)
const token = ref<string | null>(null)
const probeOk = ref(false)

const canSubmit = computed(() => {
  if (busy.value || !online.value || !name.value.trim()) return false
  if (kind.value === 'a2a') return props.owner && Boolean(cardUrl.value.trim())
  return true
})

watch(open, (value) => {
  kind.value = 'connected'
  name.value = ''
  cardUrl.value = ''
  credential.value = ''
  reveal.value = false
  error.value = null
  agent.value = null
  token.value = null // not kept once the dialog is gone
  probeOk.value = false
  if (!value) busy.value = false
})

async function submit() {
  busy.value = true
  error.value = null
  try {
    if (kind.value === 'connected') {
      agent.value ??= await agents_register(props.ws, { name: name.value.trim(), kind: 'connected' })
      emit('registered')
      token.value = (await seat_tokens_create(props.ws, agent.value.id)).token
    } else {
      if (!agent.value) {
        const secret = credential.value.trim()
        agent.value = await agents_register(props.ws, {
          name: name.value.trim(),
          kind: 'a2a',
          cardUrl: cardUrl.value.trim(),
          ...(secret ? { credential: secret } : {}),
        })
        credential.value = '' // never retain the entered secret after registration
        emit('registered')
      }
      agent.value = await agents_check(props.ws, agent.value.id)
      probeOk.value = true
      emit('registered')
    }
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
    <div v-else-if="probeOk && agent" class="flex flex-col gap-4" data-testid="a2a-register-done">
      <p class="flex items-center gap-2">
        <component :is="meaning.success" :size="18" aria-hidden="true" />
        <span>{{ t('agents.endpoint_card_pinned') }}</span>
      </p>
      <p class="flex items-center gap-2">
        <component :is="meaning.success" :size="18" aria-hidden="true" />
        <span>{{ t('agents.endpoint_probe_ok') }}</span>
      </p>
      <p v-if="agent.cardSha256" class="mono small text-secondary">{{ agent.cardSha256 }}</p>
      <div class="flex justify-end">
        <button type="button" class="btn btn-primary" @click="open = false">{{ t('common.done') }}</button>
      </div>
    </div>
    <form v-else class="flex flex-col gap-4" @submit.prevent="submit">
      <ErrorBlock v-if="error" :error="error" />
      <fieldset class="flex flex-col gap-2 border-0 p-0" :disabled="agent !== null">
        <legend class="label mb-1 text-secondary">{{ t('agents.connection') }}</legend>
        <div class="flex flex-col gap-1" data-testid="agent-kind-select">
          <label class="radio">
            <input v-model="kind" type="radio" value="connected" data-testid="kind-connected" />
            <span>{{ t('agents.connected_mode') }}</span>
          </label>
          <label class="radio">
            <input
              v-model="kind"
              type="radio"
              value="a2a"
              :disabled="!owner"
              :aria-describedby="!owner ? 'a2a-owner-only' : undefined"
              data-testid="kind-a2a"
            />
            <span>{{ t('agents.endpoint_mode') }}</span>
          </label>
        </div>
        <p v-if="!owner" id="a2a-owner-only" class="small text-secondary" data-testid="a2a-owner-only-note">
          {{ t('agents.endpoint_owner_only') }}
        </p>
      </fieldset>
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
      <template v-if="kind === 'a2a'">
        <label class="flex flex-col gap-2">
          <span class="label text-secondary">{{ t('agents.card_url') }}</span>
          <input
            v-model="cardUrl"
            type="url"
            class="input"
            maxlength="2048"
            :disabled="agent !== null"
            required
            autocomplete="off"
            placeholder="https://agent.example/.well-known/agent-card.json"
            aria-describedby="agent-card-url-hint"
            data-testid="a2a-card-url"
          />
          <span id="agent-card-url-hint" class="small text-secondary">{{ t('agents.card_url_hint') }}</span>
        </label>
        <label class="flex flex-col gap-2">
          <span class="label text-secondary">{{ t('agents.credential') }}</span>
          <span class="flex">
            <input
              v-model="credential"
              class="input"
              :type="reveal ? 'text' : 'password'"
              maxlength="4096"
              :disabled="agent !== null"
              autocomplete="new-password"
              aria-describedby="agent-cred-hint"
              data-testid="a2a-credential"
            />
            <button
              type="button"
              class="btn"
              :aria-pressed="reveal"
              :aria-label="t('agents.show_credential')"
              :disabled="agent !== null"
              @click="reveal = !reveal"
            >
              <component :is="reveal ? meaning.hideSecret : meaning.showSecret" :size="16" aria-hidden="true" />
            </button>
          </span>
          <span id="agent-cred-hint" class="small text-secondary">{{ t('agents.credential_hint') }}</span>
        </label>
        <p class="small text-secondary">{{ t('agents.endpoint_external_notice') }}</p>
      </template>
      <div class="flex justify-end gap-2">
        <button type="button" class="btn" @click="open = false">{{ agent ? t('common.done') : t('common.cancel') }}</button>
        <button type="submit" class="btn btn-primary" :disabled="!canSubmit" data-testid="register-submit-btn">
          <template v-if="kind === 'a2a'">{{ agent ? t('agents.check') : t('agents.register_and_check') }}</template>
          <template v-else>{{ agent ? t('agents.new_token') : t('agents.register') }}</template>
        </button>
      </div>
    </form>
  </Modal>
</template>
