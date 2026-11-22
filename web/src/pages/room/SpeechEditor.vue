<script setup lang="ts">
// A human seat taken from the browser (design 32 section 7.5, design 11 section 9.3): when the
// runner offers this person's seat its turn, the bar reads YOUR TURN; "Start writing" takes the turn
// (`turns.next`, which also gives a fresh one-turn token after a reload, ruling B17) and opens the
// editor: the text (8,000 characters), Submit (`turns.submit`) and Pass (`turns.decline`). The draft
// is kept in this browser until the speech is stored. The token lives in memory only.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ApiError } from '../../api/client'
import { turns_decline, turns_next, turns_submit, type Offered } from '../../api/debates'
import limits from '../../api/limits.json'
import ErrorBlock from '../../components/ErrorBlock.vue'
import { useRoom } from '../../stores/room'
import { meaning } from '../../ui/meaning'
import type { Turn } from './live'

const props = defineProps<{ turn: Turn; locked: boolean }>()
const { t } = useI18n()
const room = useRoom()
const offered = ref<Offered | null>(null)
const busy = ref(false)
const sent = ref(false)
const error = ref<ApiError | null>(null)
const key = computed(() => `ad.draft.${room.id}.${props.turn.seat.id}`)
const text = ref(localStorage.getItem(key.value) ?? '')
const ready = computed(() => text.value.trim() && text.value.length <= limits.humanSpeech && !busy.value && !props.locked)

watch(text, (value) => localStorage.setItem(key.value, value))
watch(() => props.turn.turnId, () => {
  offered.value = null
  sent.value = false
  error.value = null
})

async function act(run: () => Promise<unknown>) {
  busy.value = true
  error.value = null
  try {
    await run()
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  } finally {
    busy.value = false
  }
}

const start = () =>
  act(async () => {
    offered.value = await turns_next(room.ws, room.id, props.turn.seat.id)
    if (!offered.value) error.value = new ApiError('TURN_ALREADY_CLOSED', t('room.turn_gone'))
  })

const submit = () =>
  act(async () => {
    await turns_submit(room.ws, (offered.value as Offered).turnId, (offered.value as Offered).turnToken, text.value)
    localStorage.removeItem(key.value)
    text.value = ''
    sent.value = true
  })

const pass = () =>
  act(async () => {
    await turns_decline(room.ws, (offered.value as Offered).turnId, (offered.value as Offered).turnToken)
    sent.value = true
  })
</script>

<template>
  <section class="editor" :aria-label="t('room.your_turn')">
    <p class="mb-2 flex flex-wrap items-center gap-2">
      <span class="badge label">{{ t('room.your_turn') }}</span>
      <span v-if="turn.stage" class="label text-secondary">{{ t(`debate.stage_${turn.stage}`) }}</span>
      <span v-if="sent" class="flex items-center gap-1"><component :is="meaning.success" :size="16" aria-hidden="true" />{{ t('room.speech_sent') }}</span>
    </p>
    <ErrorBlock v-if="error" :error="error" />
    <button v-if="!offered && !sent" type="button" class="btn btn-primary" :disabled="busy || locked" @click="start">{{ t('room.start_writing') }}</button>
    <form v-else-if="offered && !sent" class="flex flex-col gap-2" @submit.prevent="submit">
      <label class="flex flex-col gap-1">
        <span class="label">{{ t('room.your_speech') }}</span>
        <textarea v-model="text" class="input py-2" rows="8" :maxlength="limits.humanSpeech" :readonly="locked" />
      </label>
      <div class="flex flex-wrap items-center justify-end gap-2">
        <span class="small flex-1 text-secondary">{{ locked ? t('room.locked') : t('room.draft_kept') }}</span>
        <span class="mono text-secondary">{{ text.length }}/{{ limits.humanSpeech }}</span>
        <button type="button" class="btn" :disabled="busy || locked" @click="pass">{{ t('room.pass') }}</button>
        <button type="submit" class="btn btn-primary" :disabled="!ready">{{ t('room.submit') }}</button>
      </div>
    </form>
  </section>
</template>

<style scoped>
.editor { padding: 12px 16px; background: var(--ds-bg-surface); border: 2px solid var(--ds-accent); }
</style>
