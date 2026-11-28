<script setup lang="ts">
// New debate: the four guided steps with the question first, and the lobby (design 32 section 7.4,
// ruling 35 A7). Routes `/w/:ws/debates/new` (nothing saved yet) and `/w/:ws/debates/:id/setup/:step`.
// The host edits; every other member sees the review step read-only. A debate that left the draft
// state opens its own page instead.
import { storeToRefs } from 'pinia'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '../../api/client'
import ErrorBlock from '../../components/ErrorBlock.vue'
import { workspaceName } from '../../components/names'
import PageHeader from '../../components/PageHeader.vue'
import Skeleton from '../../components/Skeleton.vue'
import { clock } from '../../format'
import { online } from '../../online'
import { useSession } from '../../stores/session'
import { meaning } from '../../ui/meaning'
import { useDraft } from './draft'
import { defaults, estimate, problems, STEPS, type Step } from './plan'
import StepProtocol from './StepProtocol.vue'
import StepReview from './StepReview.vue'
import StepRoster from './StepRoster.vue'
import StepTopic from './StepTopic.vue'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const session = useSession()
const { me, workspaces } = storeToRefs(session)
const draft = useDraft()
const { debate, fromDebateId, parentDebate, topic, language, seats, config, savedAt, saveError } = storeToRefs(draft)
const ws = computed(() => String(route.params.ws))
const debateId = computed(() => (typeof route.params.id === 'string' ? route.params.id : null))
const fromQuery = computed(() => (typeof route.query.from === 'string' && route.query.from.trim() ? route.query.from.trim() : null))
const workspace = computed(() => workspaces.value?.find((item) => item.workspaceId === ws.value))
const host = computed(() => !debate.value || debate.value.createdBy === me.value?.userId || workspace.value?.role === 'owner')
const step = computed<Step>(() => (host.value ? ((route.params.step as Step) ?? 'topic') : 'review'))
const index = computed(() => STEPS.indexOf(step.value))
const found = computed(() => problems(seats.value, topic.value, draft.codexOffered))
const sum = computed(() => estimate(seats.value, config.value.rounds))
const error = ref<ApiError | null>(null)
const loadingParent = ref(false)
const busy = ref(false)
const base = computed(() => `/w/${encodeURIComponent(ws.value)}/debates`)
const starting = () => defaults((key, values) => t(key, values ?? {}))

async function load() {
  error.value = null
  loadingParent.value = false
  try {
    const known = await session.loadWorkspaces()
    if (!known.some((item) => item.workspaceId === ws.value)) return router.replace('/not-found')
    session.remember(ws.value)
    if (!debateId.value) {
      if (fromQuery.value) {
        loadingParent.value = true
        try {
          // It reads the doctor's report itself: a parent's Codex seat is kept or put right by it.
          await draft.beginFromParent(ws.value, fromQuery.value, starting())
        } finally {
          loadingParent.value = false
        }
        return
      }
      void draft.readOffered() // whether a live runner offers `codex` (F103): the roster reads it
      return draft.begin(ws.value, typeof route.query.topic === 'string' ? route.query.topic : '', starting().seats)
    }
    void draft.readOffered()
    await draft.load(ws.value, debateId.value)
    if (debate.value?.status !== 'draft') await router.replace(`${base.value}/${debateId.value}`)
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
}

async function go(to: Step) {
  if (busy.value) return
  busy.value = true
  try {
    if (!draft.id) {
      if (!topic.value.trim()) return
      const made = await draft.create()
      await router.replace(`${base.value}/${made}/setup/${to}`)
    } else await router.push(`${base.value}/${draft.id}/setup/${to}`)
  } catch {
    // the error shows beside the "Saved" stamp; the typed text stays
  } finally {
    busy.value = false
  }
}

const stepIssue = (name: Step) =>
  (name === 'topic' && found.value.errors.includes('topic')) || (name === 'roster' && found.value.errors.some((e) => e !== 'topic'))

watch([debateId, fromQuery], load, { immediate: true })
</script>

<template>
  <PageHeader
    :title="t('page.setup.title')"
    :purpose="t('page.setup.purpose')"
    :workspace="workspace ? workspaceName(workspace, t) : undefined"
  >
    <span v-if="saveError" class="flex items-center gap-2 text-error" role="alert">
      <component :is="meaning.error" :size="16" aria-hidden="true" />{{ t('setup.not_saved') }}
    </span>
    <span v-else-if="savedAt" class="small self-center text-secondary" aria-live="polite">{{ t('setup.saved', { time: clock(savedAt) }) }}</span>
    <RouterLink v-if="draft.id" :to="`/w/${encodeURIComponent(ws)}`" class="btn">{{ t('setup.save_close') }}</RouterLink>
  </PageHeader>
  <ErrorBlock v-if="error" :error="error" retry @retry="load" />
  <ErrorBlock v-if="saveError" :error="saveError" />
  <Skeleton v-if="((debateId && !debate) || loadingParent) && !error" :rows="6" @retry="load" />
  <template v-else-if="!error">
    <div v-if="fromDebateId" class="followup-banner mb-4" role="status" data-testid="followup-banner">
      <component :is="meaning.followUp" :size="18" class="shrink-0" aria-hidden="true" />
      <div class="flex flex-col gap-1">
        <p class="m-0 font-bold">
          {{ t('setup.followup_banner') }}
          <RouterLink :to="`${base}/${fromDebateId}/report`">
            {{ parentDebate?.title || parentDebate?.topic || fromDebateId }}
          </RouterLink>
        </p>
        <p class="small m-0 text-secondary">{{ t('setup.followup_hint') }}</p>
      </div>
    </div>
    <ol v-if="host" class="stepper mb-6" :aria-label="t('setup.steps')">
      <li v-for="(name, i) in STEPS" :key="name">
        <button
          type="button"
          class="step"
          :aria-current="name === step ? 'step' : undefined"
          :disabled="!draft.id && name !== 'topic'"
          @click="go(name)"
        >
          <component :is="meaning.warning" v-if="draft.id && stepIssue(name)" :size="14" :aria-label="t('setup.has_problem')" />
          {{ i + 1 }} {{ t(`setup.step_${name}`) }}
        </button>
      </li>
    </ol>
    <p v-if="host" class="small mb-4 md:hidden">{{ t('setup.step_of', { n: index + 1, total: STEPS.length, name: t(`setup.step_${step}`) }) }}</p>
    <div class="flex flex-col gap-6 lg:flex-row">
      <section class="min-w-0 flex-1" :aria-label="t(`setup.step_${step}`)">
        <StepTopic v-if="step === 'topic'" />
        <StepRoster v-else-if="step === 'roster'" />
        <StepProtocol v-else-if="step === 'protocol'" />
        <StepReview v-else :host="host" @edit="go" />
      </section>
      <aside class="card summary lg:w-[300px]" :aria-label="t('setup.summary')">
        <h2 class="label mb-2">{{ t('setup.summary') }}</h2>
        <dl class="small flex flex-col gap-1">
          <dt class="label text-secondary">{{ t('setup.topic') }}</dt>
          <dd class="clip">{{ topic || '-' }}</dd>
          <dt class="label text-secondary">{{ t('setup.language') }}</dt>
          <dd>{{ language === 'auto' ? t('setup.language_auto') : t(`debate.language_${language}`) }}</dd>
          <dt class="label text-secondary">{{ t('setup.seats') }}</dt>
          <dd>{{ t('setup.seats_of', { n: sum.seats }) }}</dd>
          <dt class="label text-secondary">{{ t('setup.rounds') }}</dt>
          <dd>{{ t('setup.estimate', { speeches: sum.speeches, seats: sum.seats, rounds: config.rounds, minutes: sum.longest }) }}</dd>
        </dl>
      </aside>
    </div>
    <div v-if="host && step !== 'review'" class="bar mt-6">
      <button v-if="index > 0" type="button" class="btn" @click="go(STEPS[index - 1])">{{ t('setup.back') }}</button>
      <button
        type="button"
        class="btn btn-primary ml-auto"
        :disabled="!online || busy || !topic.trim()"
        @click="go(STEPS[index + 1])"
      >
        {{ t('setup.next', { name: t(`setup.step_${STEPS[index + 1]}`) }) }}
      </button>
    </div>
  </template>
</template>

<style scoped>
.stepper { display: flex; flex-wrap: wrap; gap: 0; list-style: none; padding: 0; border: 2px solid var(--ds-border); }
.stepper li + li { border-left: 2px solid var(--ds-border); }
.step {
  display: inline-flex; align-items: center; gap: 6px; min-height: 40px; padding: 0 16px; background: transparent;
  border: 0; border-bottom: 4px solid transparent; color: var(--ds-text-secondary); cursor: pointer;
  font: 700 14px/20px var(--ds-font-heading);
}
.step[aria-current='step'] { color: var(--ds-text-primary); border-bottom-color: var(--ds-accent); }
.step:disabled { color: var(--ds-text-muted); cursor: not-allowed; }
.clip { overflow-wrap: anywhere; display: -webkit-box; -webkit-line-clamp: 3; line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.summary { align-self: flex-start; }
.bar { display: flex; gap: 8px; }
.followup-banner {
  display: flex; align-items: flex-start; gap: 10px; padding: 12px 16px;
  border: 2px solid var(--ds-border-strong); background: var(--ds-bg-surface);
}
@media (max-width: 768px) {
  .stepper { display: none; }
  .bar { position: sticky; bottom: 64px; padding: 8px 0; background: var(--ds-bg); }
}
a.btn { text-decoration: none; }
</style>
