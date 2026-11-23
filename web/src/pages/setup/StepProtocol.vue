<script setup lang="ts">
// Step 3, protocol and limits (design 32 section 7.4). Stages follow from the round count and are
// read-only (35 A3); the first speaker moves each round, so there is no order control (35 A5); the
// speech limits are read-only (35 A9). Early stop and the memory switches have no request field yet,
// so they are not drawn (7.0). `config` is replaced whole on every change.
import { storeToRefs } from 'pinia'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { online } from '../../online'
import { useDraft } from './draft'
import { limits, stagesFor } from './plan'

const { t } = useI18n()
const draft = useDraft()
const { config } = storeToRefs(draft)
const stages = computed(() => stagesFor(config.value.rounds))
const shareWithRemote = computed({
  get: () => config.value.memory?.shareWithRemote === true,
  set: (value: boolean) => {
    config.value = { ...config.value, memory: { shareWithRemote: value } }
    save()
  },
})

function save() {
  if (!draft.id) return
  draft.save({ config: config.value }).catch(() => undefined)
}

function rounds(change: number) {
  const next = Math.min(limits.roundsMax, Math.max(limits.roundsMin, config.value.rounds + change))
  if (next === config.value.rounds) return
  config.value = { ...config.value, rounds: next }
  save()
}
</script>

<template>
  <dl class="grid gap-5">
    <div>
      <dt class="label">{{ t('setup.stages') }}</dt>
      <dd>
        <ol class="stages">
          <li v-for="stage in stages" :key="stage">{{ t(`debate.stage_${stage}`) }}</li>
          <li>{{ t('debate.stance_judge') }}</li>
        </ol>
        <p class="small text-secondary">{{ t('setup.stages_help') }}</p>
      </dd>
    </div>
    <div>
      <dt id="rounds-label" class="label">{{ t('setup.max_rounds') }}</dt>
      <dd class="flex items-center gap-2" role="group" aria-labelledby="rounds-label">
        <button type="button" class="btn btn-small" :aria-label="t('setup.fewer_rounds')" :disabled="!online || config.rounds <= limits.roundsMin" @click="rounds(-1)">-</button>
        <span class="mono w-8 text-center" aria-live="polite">{{ config.rounds }}</span>
        <button type="button" class="btn btn-small" :aria-label="t('setup.more_rounds')" :disabled="!online || config.rounds >= limits.roundsMax" @click="rounds(1)">+</button>
        <span class="small text-secondary">{{ t('setup.rounds_range', { min: limits.roundsMin, max: limits.roundsMax }) }}</span>
      </dd>
    </div>
    <div>
      <dt class="label">{{ t('setup.speech_limits') }}</dt>
      <dd>{{ t('setup.speech_limits_text', limits.speechSeconds) }}</dd>
    </div>
    <div>
      <dt class="label">{{ t('setup.speakers') }}</dt>
      <dd>{{ t('setup.speakers_text') }}</dd>
    </div>
    <div>
      <dt class="label">{{ t('setup.web_research') }}</dt>
      <dd>
        <label class="radio">
          <input v-model="config.webSearch" type="checkbox" :disabled="!online" @change="save" />{{ t('setup.web_research_on') }}
        </label>
        <p class="small text-secondary">{{ t('setup.web_research_help') }}</p>
      </dd>
    </div>
    <div>
      <dt class="label">{{ t('setup.messages') }}</dt>
      <dd class="flex flex-col">
        <label class="radio"><input v-model="config.interventions" type="radio" value="hosts" :disabled="!online" @change="save" />{{ t('setup.messages_hosts') }}</label>
        <label class="radio"><input v-model="config.interventions" type="radio" value="all" :disabled="!online" @change="save" />{{ t('setup.messages_all') }}</label>
        <p class="small text-secondary">{{ t('setup.messages_help') }}</p>
      </dd>
    </div>
    <div>
      <dt class="label">{{ t('setup.memory') }}</dt>
      <dd>
        <label class="radio">
          <input v-model="shareWithRemote" type="checkbox" :disabled="!online" />{{ t('setup.memory_share_remote') }}
        </label>
        <p class="small text-secondary">{{ t('setup.memory_share_remote_help') }}</p>
      </dd>
    </div>
    <div>
      <dt class="label">{{ t('setup.time_limit') }}</dt>
      <dd>{{ t('setup.time_limit_text', { minutes: config.limits?.maxDurationMinutes ?? limits.durationMinutes }) }}</dd>
    </div>
  </dl>
</template>

<style scoped>
.stages { display: flex; flex-wrap: wrap; gap: 4px; list-style: none; margin: 0 0 4px; padding: 0; }
.stages li { padding: 0 8px; border: 2px solid var(--ds-border-strong); }
.stages li + li::before { content: ">"; margin-right: 8px; color: var(--ds-text-muted); }
</style>
