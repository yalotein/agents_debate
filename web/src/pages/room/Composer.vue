<script setup lang="ts">
// The composer by role (design 32 section 7.5): a kind (comment, question, flag a blind spot), a
// target (everyone or one seat; a question needs a seat), the text with its counter, Send, and
// Ctrl or Cmd plus Enter. With config.interventions "hosts" a participant only reads; an ended
// debate links its report; a dropped stream locks the field and keeps the draft (9.6). The message
// shows at once to its sender as SENDING and takes its place when its event arrives (9.5).
//
// In the room's column layout (`inColumn`: Room.vue and columnLayout.ts) the composer is one
// of the bands that stay where they are, so it is two rows there: the kind, the target and the text
// on one line, the help, the count and Send under them. Same controls, same order for the Tab key.
import { storeToRefs } from 'pinia'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { MessageBody } from '../../api/debates'
import limits from '../../api/limits.json'
import { useRoom } from '../../stores/room'
import { meaning } from '../../ui/meaning'

export interface ComposerPrefill {
  kind: MessageBody['kind']
  target: string
  text: string
  nonce: number
}

const props = defineProps<{
  host: boolean
  locked: boolean
  letters: Map<string, string>
  prefill?: ComposerPrefill | null
  /** The room's column layout: two rows, a band that keeps its height. */
  inColumn?: boolean
}>()
const { t } = useI18n()
const room = useRoom()
const { debate, ended } = storeToRefs(room)
const kind = ref<MessageBody['kind']>('comment')
const target = ref('')
const text = ref('')

watch(
  () => props.prefill?.nonce,
  () => {
    if (!props.prefill) return
    kind.value = props.prefill.kind
    target.value = props.prefill.target
    text.value = props.prefill.text
  },
)
const readOnly = computed(() => (debate.value?.config as { interventions?: string }).interventions === 'hosts' && !props.host)
const debaters = computed(() => (debate.value?.seats ?? []).filter((seat) => seat.stance !== 'judge'))
const ready = computed(() => text.value.trim() && text.value.length <= limits.message && !(kind.value === 'question' && !target.value))
const report = computed(() => `/w/${encodeURIComponent(room.ws)}/debates/${room.id}/report`)

function send() {
  if (!ready.value || props.locked) return
  room.send({ key: crypto.randomUUID(), body: { kind: kind.value, text: text.value, targetSeat: target.value || null }, seq: null, error: null })
  text.value = ''
}

function keys(event: KeyboardEvent) {
  if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
    event.preventDefault()
    send()
  }
}
</script>

<template>
  <div class="composer" :class="{ 'in-column': inColumn }">
    <p v-if="ended" class="flex flex-wrap items-center gap-2">
      {{ t('room.ended_line') }} <RouterLink :to="report">{{ t('room.read_report') }}</RouterLink>
    </p>
    <p v-else-if="readOnly" class="flex items-center gap-2" data-testid="observing">
      <component :is="meaning.showSecret" :size="16" aria-hidden="true" />{{ t('room.observing') }}
    </p>
    <form v-else class="flex flex-col gap-2" @submit.prevent="send">
      <div class="flex flex-wrap items-end gap-2">
        <label class="field-kind flex flex-col gap-1">
          <span class="label">{{ t('room.kind') }}</span>
          <select v-model="kind" class="input w-auto">
            <option v-for="k in ['comment', 'question', 'flag']" :key="k" :value="k">{{ t(`room.kind_${k}`) }}</option>
          </select>
        </label>
        <label class="field-to flex flex-col gap-1">
          <span class="label">{{ t('room.to') }}</span>
          <select v-model="target" class="input w-auto">
            <option value="">{{ t('room.everyone') }}</option>
            <option v-for="seat in debaters" :key="seat.id" :value="seat.id">{{ letters.get(seat.id) ?? '' }} {{ seat.name }}</option>
          </select>
        </label>
      </div>
      <label class="field-text flex flex-col gap-1">
        <span class="sr-only">{{ t('room.message') }}</span>
        <textarea
          v-model="text" class="input py-2" rows="2" :readonly="locked" :maxlength="limits.message"
          :placeholder="t('room.placeholder')" :aria-describedby="'composer-help'" @keydown="keys"
        />
      </label>
      <div class="composer-foot flex flex-wrap items-center gap-2">
        <span id="composer-help" class="small flex-1 text-secondary">
          {{ locked ? t('room.locked') : kind === 'question' && !target ? t('room.question_needs_seat') : t('room.delivered_help') }}
        </span>
        <span class="mono text-secondary">{{ text.length }}/{{ limits.message }}</span>
        <button type="submit" class="btn btn-primary" :disabled="!ready || locked">{{ t('room.send') }}</button>
      </div>
    </form>
  </div>
</template>

<style scoped>
.composer { padding: 12px 16px; background: var(--ds-bg-surface); border: 2px solid var(--ds-border-strong); }
/* The column layout: two rows, the same controls in the same order. The composer keeps its height in
   the dock; the human seat's editor is what gives way there. */
.in-column form {
  display: grid; grid-template-columns: auto auto minmax(0, 1fr); grid-template-areas: 'kind to text' 'foot foot foot';
  column-gap: 12px; align-items: end;
}
.in-column .field-kind { grid-area: kind; }
.in-column .field-to { grid-area: to; }
.in-column .field-text { grid-area: text; }
.in-column .composer-foot { grid-area: foot; }
</style>
