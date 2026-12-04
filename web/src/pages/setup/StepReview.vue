<script setup lang="ts">
// Step 4, review and start (design 32 section 7.4). Blocking checks hold Start back; warnings are
// listed and do not, among them a seated person who is not in the lobby. The lobby is live: who is
// here and the seats taken update over the stream, and everyone on the page moves to the room when
// the host starts the debate (design 34 section 9.2).
import { storeToRefs } from 'pinia'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { ApiError } from '../../api/client'
import { debates_delete, debates_start } from '../../api/debates'
import ConfirmDialog from '../../components/ConfirmDialog.vue'
import CopyButton from '../../components/CopyButton.vue'
import ErrorBlock from '../../components/ErrorBlock.vue'
import SeatLine from '../../components/SeatLine.vue'
import { online } from '../../online'
import { toast } from '../../toast'
import { meaning } from '../../ui/meaning'
import { useDraft } from './draft'
import { debaters, judgeOf, letter, limits, problems, stagesFor, type Step } from './plan'
import { useLobbyPresence } from './useLobbyPresence'

const props = defineProps<{ host: boolean }>()
defineEmits<{ edit: [step: Step] }>()
const { t } = useI18n()
const router = useRouter()
const draft = useDraft()
const { ws, id, topic, brief, seats, config, debate, fromDebateId, parentDebate, names } = storeToRefs(draft)
const found = computed(() => problems(seats.value, topic.value, draft.codexOffered))
const error = ref<ApiError | null>(null)
const busy = ref(false)
const deleting = ref(false)
const link = computed(() => window.location.href.replace(/\/setup\/.*$/, ''))
const home = computed(() => `/w/${encodeURIComponent(draft.ws)}`)
const lastSeq = computed(() => debate.value?.lastSeq ?? 0)

const lobby = useLobbyPresence({
  ws,
  debateId: id,
  lastSeq,
  names,
  onStarted: () => {
    if (draft.id) void router.replace(`${home.value}/debates/${draft.id}/room`)
  },
  onUpdated: () => {
    if (draft.ws && draft.id) void draft.load(draft.ws, draft.id).catch(() => undefined)
  },
  onUnauthorized: (caught) => {
    error.value = caught // the session ended: said as a refused Start is, in the page's error block
  },
})

const awayHolders = computed(() => {
  if (!lobby.connected.value || !lobby.people.value.length) return []
  return debaters(seats.value)
    .filter((seat) => seat.kind === 'human' && seat.holder && !lobby.hereIds.value.has(seat.holder))
    .map((seat) => draft.nameOf(seat.holder))
})

async function start() {
  busy.value = true
  error.value = null
  try {
    // The lobby keeps listening until the server has started the debate: a refused Start must not
    // leave the page without its stream.
    const started = await debates_start(draft.ws, draft.id as string)
    lobby.stop()
    await router.push(`${home.value}/debates/${started.id}`)
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  } finally {
    busy.value = false
  }
}

async function remove() {
  lobby.stop()
  await debates_delete(draft.ws, draft.id as string)
  toast(t('debates.deleted', { topic: topic.value }))
  await router.push(home.value)
}
</script>

<template>
  <p v-if="!props.host" class="mb-4 flex items-center gap-2">
    <component :is="meaning.noAccess" :size="16" aria-hidden="true" />{{ t('setup.waiting_for_host') }}
  </p>
  <ErrorBlock v-if="error" :error="error" />
  <dl class="review">
    <template v-if="fromDebateId">
      <dt class="label">{{ t('setup.followup_parent') }}</dt>
      <dd class="text">
        <RouterLink :to="`${home}/debates/${fromDebateId}/report`">
          {{ parentDebate?.title || parentDebate?.topic || fromDebateId }}
        </RouterLink>
      </dd>
      <dd />
    </template>
    <dt class="label">{{ t('setup.topic') }}</dt>
    <dd class="text">{{ topic }}</dd>
    <dd><button v-if="host" type="button" class="btn btn-small" @click="$emit('edit', 'topic')">{{ t('setup.edit') }}</button></dd>
    <dt class="label">{{ t('setup.brief') }}</dt>
    <dd class="text whitespace-pre-line">{{ brief || t('setup.no_brief') }}</dd>
    <dd><button v-if="host" type="button" class="btn btn-small" @click="$emit('edit', 'topic')">{{ t('setup.edit') }}</button></dd>
    <dt class="label">{{ t('setup.roster') }}</dt>
    <dd class="flex flex-col gap-1">
      <div v-for="(seat, i) in debaters(seats)" :key="seat.name" class="flex flex-wrap items-center gap-2">
        <SeatLine :seat="seat" :letter="letter(i)" :holder="seat.kind === 'human' ? draft.nameOf(seat.holder) : null" />
        <span
          v-if="seat.kind === 'human' && seat.holder && lobby.people.value.length"
          class="small text-secondary"
          :data-testid="`lobby-seat-status-${seat.name}`"
        >
          ({{ lobby.hereIds.value.has(seat.holder) ? t('setup.lobby_seat_here') : t('setup.lobby_seat_away') }})
        </span>
      </div>
      <SeatLine v-if="judgeOf(seats)" :seat="judgeOf(seats)!" />
    </dd>
    <dd><button v-if="host" type="button" class="btn btn-small" @click="$emit('edit', 'roster')">{{ t('setup.edit') }}</button></dd>
    <dt class="label">{{ t('setup.protocol') }}</dt>
    <dd>
      {{ t('setup.protocol_line', { rounds: config.rounds, stages: stagesFor(config.rounds).length, seconds: limits.speechSeconds.local }) }}
    </dd>
    <dd><button v-if="host" type="button" class="btn btn-small" @click="$emit('edit', 'protocol')">{{ t('setup.edit') }}</button></dd>
    <template v-if="id">
      <dt class="label">{{ t('setup.lobby_here', { n: lobby.people.value.length }) }}</dt>
      <dd data-testid="lobby-presence">
        <ul v-if="lobby.people.value.length" class="m-0 flex list-none flex-wrap items-center gap-2 p-0">
          <li v-for="person in lobby.people.value" :key="person.userId" class="inline-flex items-center gap-1">
            <span class="font-bold">{{ person.name }}</span>
            <span v-if="person.role === 'host'" class="badge label">{{ t('room.host') }}</span>
          </li>
        </ul>
        <span v-else class="small text-secondary" data-testid="lobby-note">{{ lobby.unavailable.value ? t('setup.lobby_unavailable') : t('setup.lobby_connecting') }}</span>
      </dd>
      <dd />
    </template>
  </dl>
  <h2 class="label mb-2 mt-6">{{ t('setup.checks') }}</h2>
  <ul class="mb-6 flex flex-col gap-1">
    <li v-if="!found.errors.length" class="flex items-center gap-2">
      <component :is="meaning.success" :size="16" aria-hidden="true" />{{ t('setup.ready') }}
    </li>
    <li v-for="key in found.errors" :key="key" class="flex items-center gap-2 text-error">
      <component :is="meaning.error" :size="16" aria-hidden="true" />{{ t(`setup.check_${key}`, { min: limits.debatersMin, max: limits.debatersMax }) }}
    </li>
    <li v-for="key in found.warnings" :key="key" class="flex items-center gap-2">
      <component :is="meaning.warning" :size="16" aria-hidden="true" />{{ t(`setup.warn_${key}`) }}
    </li>
    <li v-for="holderName in awayHolders" :key="holderName" class="flex items-center gap-2" data-testid="warn-holder-away">
      <component :is="meaning.warning" :size="16" aria-hidden="true" />{{ t('setup.warn_holder_away', { name: holderName }) }}
    </li>
  </ul>
  <div class="flex flex-wrap gap-2">
    <CopyButton :text="link" />
    <button v-if="host" type="button" class="btn btn-danger" data-testid="delete-draft" :disabled="!online || !debate" @click="deleting = true">
      <component :is="meaning.remove" :size="16" aria-hidden="true" />{{ t('setup.delete_draft') }}
    </button>
    <button
      v-if="host"
      type="button"
      class="btn btn-primary ml-auto"
      :disabled="!online || busy || found.errors.length > 0"
      @click="start"
    >
      {{ t('setup.start') }}
    </button>
  </div>
  <ConfirmDialog
    v-model:open="deleting"
    :title="t('debates.delete_title', { topic })"
    :text="t('debates.delete_text')"
    :action="t('setup.delete_draft')"
    :run="remove"
  />
</template>

<style scoped>
.review { display: grid; grid-template-columns: minmax(180px, 240px) 1fr auto; gap: 12px 16px; align-items: start; }
.text { overflow-wrap: anywhere; }
@media (max-width: 768px) {
  .review { grid-template-columns: 1fr auto; }
  .review dt { grid-column: 1 / -1; }
}
</style>
