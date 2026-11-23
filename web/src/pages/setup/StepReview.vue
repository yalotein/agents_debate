<script setup lang="ts">
// Step 4, review and start (design 32 section 7.4). Blocking checks hold Start back; warnings are
// listed and do not. Start queues the debate (`debates.start`) and opens its room. The lobby does not
// show who is here yet: presence starts in the room (row 6.3).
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

const props = defineProps<{ host: boolean }>()
defineEmits<{ edit: [step: Step] }>()
const { t } = useI18n()
const router = useRouter()
const draft = useDraft()
const { topic, brief, seats, config, debate, fromDebateId, parentDebate } = storeToRefs(draft)
const found = computed(() => problems(seats.value, topic.value))
const error = ref<ApiError | null>(null)
const busy = ref(false)
const deleting = ref(false)
const link = computed(() => window.location.href.replace(/\/setup\/.*$/, ''))
const home = computed(() => `/w/${encodeURIComponent(draft.ws)}`)

async function start() {
  busy.value = true
  error.value = null
  try {
    const started = await debates_start(draft.ws, draft.id as string)
    await router.push(`${home.value}/debates/${started.id}`)
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  } finally {
    busy.value = false
  }
}

async function remove() {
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
      <SeatLine v-for="(seat, i) in debaters(seats)" :key="seat.name" :seat="seat" :letter="letter(i)" :holder="seat.kind === 'human' ? draft.nameOf(seat.holder) : null" />
      <SeatLine v-if="judgeOf(seats)" :seat="judgeOf(seats)!" />
    </dd>
    <dd><button v-if="host" type="button" class="btn btn-small" @click="$emit('edit', 'roster')">{{ t('setup.edit') }}</button></dd>
    <dt class="label">{{ t('setup.protocol') }}</dt>
    <dd>
      {{ t('setup.protocol_line', { rounds: config.rounds, stages: stagesFor(config.rounds).length, seconds: limits.speechSeconds.local }) }}
    </dd>
    <dd><button v-if="host" type="button" class="btn btn-small" @click="$emit('edit', 'protocol')">{{ t('setup.edit') }}</button></dd>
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
  </ul>
  <div class="flex flex-wrap gap-2">
    <CopyButton :text="link" />
    <button v-if="host" type="button" class="btn btn-danger" :disabled="!online || !debate" @click="deleting = true">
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
.review { display: grid; grid-template-columns: 120px 1fr auto; gap: 12px 16px; align-items: start; }
.text { overflow-wrap: anywhere; }
@media (max-width: 768px) {
  .review { grid-template-columns: 1fr auto; }
  .review dt { grid-column: 1 / -1; }
}
</style>
