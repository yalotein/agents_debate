<script setup lang="ts">
// Structured human turn form (ruling F53 / NEW-224, design 32 section 7.5): shows the human seat's
// "Must answer" duties (from `turns.next` and the room store), collects main prose plus optional
// structured duty replies/answers, new claims, open questions, and sources, and serializes filled
// fields into a valid fenced json `speech-footer/2` footer appended on submit (plain prose if none).
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ApiError } from '../../api/client'
import { turns_decline, turns_next, turns_submit, type Offered } from '../../api/debates'
import limits from '../../api/limits.json'
import ErrorBlock from '../../components/ErrorBlock.vue'
import { seatsByLetterFromDebate, type Obligation } from '../../components/ledgerModel'
import { useRoom } from '../../stores/room'
import { meaning } from '../../ui/meaning'
import {
  composeHumanSpeech,
  hasStructuredFields,
  ITEM_TEXT_MAX,
  MAX_ANSWERS,
  REPLY_MOVES,
  replyMovesFor,
  validateHumanTurn,
  type ExtraReplyDraft,
  type FieldError,
  type HumanTurnStructured,
  type NewClaimDraft,
  type NewQuestionDraft,
  type ReplyMove,
  type SourceDraft,
} from './buildHumanFooter'
import HumanTurnExtras from './HumanTurnExtras.vue'
import type { Turn } from './live'

const props = defineProps<{ turn: Turn; locked: boolean; letters: Map<string, string> }>()
const { t } = useI18n()
const room = useRoom()

const formEl = ref<HTMLFormElement | null>(null)
const offered = ref<Offered | null>(null)
const busy = ref(false)
const sent = ref(false)
const error = ref<ApiError | null>(null)
const submittedOnce = ref(false)
const touched = reactive<Record<string, boolean>>({})
const liveAnnouncement = ref('')

const draftKey = computed(() => `ad.draft.${room.id}.${props.turn.seat.id}`)
const prose = ref('')
const dutyClaims = reactive<Record<string, { move: ReplyMove; text: string }>>({})
const dutyQuestions = reactive<Record<string, string>>({})
const extraReplies = ref<ExtraReplyDraft[]>([])
const newClaims = ref<NewClaimDraft[]>([])
const openQuestions = ref<NewQuestionDraft[]>([])
const sources = ref<SourceDraft[]>([])
const wouldChangeMyMind = ref('')
const showChangeMind = ref(false)

function loadDraft() {
  const raw = localStorage.getItem(draftKey.value)
  if (!raw) return
  try {
    const parsed = JSON.parse(raw) as Record<string, unknown>
    if (parsed && typeof parsed === 'object' && typeof parsed.prose === 'string') {
      prose.value = parsed.prose
      if (parsed.dutyClaims && typeof parsed.dutyClaims === 'object') Object.assign(dutyClaims, parsed.dutyClaims)
      if (parsed.dutyQuestions && typeof parsed.dutyQuestions === 'object') Object.assign(dutyQuestions, parsed.dutyQuestions)
      if (Array.isArray(parsed.extraReplies)) extraReplies.value = parsed.extraReplies as ExtraReplyDraft[]
      if (Array.isArray(parsed.newClaims)) newClaims.value = parsed.newClaims as NewClaimDraft[]
      if (Array.isArray(parsed.openQuestions)) openQuestions.value = parsed.openQuestions as NewQuestionDraft[]
      if (Array.isArray(parsed.sources)) sources.value = parsed.sources as SourceDraft[]
      if (typeof parsed.wouldChangeMyMind === 'string') {
        wouldChangeMyMind.value = parsed.wouldChangeMyMind
        if (parsed.wouldChangeMyMind.trim()) showChangeMind.value = true
      }
      return
    }
  } catch {
    // Legacy plain-text draft stored before structured form existed.
  }
  prose.value = raw
}
loadDraft()

const stage = computed(() => props.turn.stage || offered.value?.stage || '')
const isClosing = computed(() => stage.value === 'closing')
const isOpening = computed(() => stage.value === 'opening')
const seatMap = computed(() => seatsByLetterFromDebate(room.debate?.seats ?? [], props.letters))
const seatLabel = (code: string) => {
  if (code === 'room') return t('report.room_actor')
  const info = seatMap.value.get(code)
  return info ? `${code} ${info.name}` : code
}

const duties = computed<Obligation[]>(() => {
  if (offered.value?.obligations?.length) return offered.value.obligations
  if (props.turn.obligations.length) return props.turn.obligations
  return room.openDuties
})

const claimDuties = computed(() =>
  duties.value
    .filter((d) => !d.label.startsWith('Q'))
    .map((d) => {
      const found = room.ledger?.claims.find((c) => c.label === d.label)
      const rebut = found?.replies
        .slice()
        .reverse()
        .find((r) => r.move === 'rebut' && r.withdrawnRound == null && r.answeredRound == null)
      return { ...d, claimText: found?.text ?? '', rebutText: rebut?.text ?? '' }
    }),
)

// The footer carries at most MAX_ANSWERS answers (protocol/footer.py): only that many questions
// get a box, and the form says how many wait, so no typed answer is ever dropped unseen.
const allQuestionDuties = computed(() =>
  duties.value
    .filter((d) => d.label.startsWith('Q'))
    .map((d) => {
      const found = room.ledger?.questions.find((q) => q.label === d.label)
      return { ...d, text: found?.text ?? '', claim: found?.claim ?? null }
    }),
)
const questionDuties = computed(() => allQuestionDuties.value.slice(0, MAX_ANSWERS))
const waitingQuestions = computed(() => allQuestionDuties.value.length - questionDuties.value.length)

watch(
  claimDuties,
  (list) => {
    for (const item of list) if (!dutyClaims[item.label]) dutyClaims[item.label] = { move: 'clarify', text: '' }
  },
  { immediate: true },
)
watch(
  questionDuties,
  (list) => {
    for (const item of list) if (dutyQuestions[item.label] === undefined) dutyQuestions[item.label] = ''
  },
  { immediate: true },
)
watch(isClosing, (closing) => closing && (showChangeMind.value = true), { immediate: true })

const otherClaims = computed(() => {
  const dutyLabels = new Set(claimDuties.value.map((d) => d.label))
  const finalStates = new Set(['conceded', 'agreed', 'unanswered'])
  return (room.ledger?.claims ?? []).filter((c) => !dutyLabels.has(c.label) && !finalStates.has(c.status))
})
const allClaims = computed(() => room.ledger?.claims ?? [])
const otherSeats = computed(() => [...seatMap.value.values()].filter((s) => s.id !== props.turn.seat.id))
/** What a reply to this claim may do: the ledger drops any other move of this seat (`replyMovesFor`). */
const replyMoves = (label: string) =>
  replyMovesFor(room.ledger?.claims.find((c) => c.label === label), props.turn.seat.id)

const structured = computed<HumanTurnStructured>(() => ({
  dutyClaims: claimDuties.value.map((d) => ({
    label: d.label,
    move: dutyClaims[d.label]?.move ?? 'clarify',
    text: dutyClaims[d.label]?.text ?? '',
  })),
  dutyQuestions: questionDuties.value.map((q) => ({ label: q.label, text: dutyQuestions[q.label] ?? '' })),
  extraReplies: extraReplies.value,
  newClaims: newClaims.value,
  openQuestions: openQuestions.value,
  sources: sources.value,
  wouldChangeMyMind: wouldChangeMyMind.value,
}))

const willAttachFooter = computed(() => hasStructuredFields(structured.value, stage.value))
const allErrors = computed<FieldError[]>(() => validateHumanTurn(prose.value, structured.value, stage.value))
const errorMap = computed(() => {
  const map = new Map<string, FieldError>()
  for (const item of allErrors.value) if (!map.has(item.field)) map.set(item.field, item)
  return map
})

const shownError = (field: string): FieldError | null =>
  submittedOnce.value || touched[field] ? (errorMap.value.get(field) ?? null) : null
const errorText = (err: FieldError | null) => (err ? t(err.key, err.params ?? {}) : '')
const touch = (field: string) => {
  touched[field] = true
  const err = errorMap.value.get(field)
  if (err) liveAnnouncement.value = errorText(err)
}

watch(
  [prose, dutyClaims, dutyQuestions, extraReplies, newClaims, openQuestions, sources, wouldChangeMyMind],
  () => {
    localStorage.setItem(
      draftKey.value,
      JSON.stringify({
        prose: prose.value,
        dutyClaims,
        dutyQuestions,
        extraReplies: extraReplies.value,
        newClaims: newClaims.value,
        openQuestions: openQuestions.value,
        sources: sources.value,
        wouldChangeMyMind: wouldChangeMyMind.value,
      }),
    )
  },
  { deep: true },
)

watch(
  () => props.turn.turnId,
  () => {
    offered.value = null
    sent.value = false
    error.value = null
    submittedOnce.value = false
    for (const k of Object.keys(touched)) delete touched[k]
  },
)

function clearDraft() {
  localStorage.removeItem(draftKey.value)
  prose.value = ''
  for (const k of Object.keys(dutyClaims)) dutyClaims[k] = { move: 'clarify', text: '' }
  for (const k of Object.keys(dutyQuestions)) dutyQuestions[k] = ''
  extraReplies.value = []
  newClaims.value = []
  openQuestions.value = []
  sources.value = []
  wouldChangeMyMind.value = ''
  showChangeMind.value = isClosing.value
  submittedOnce.value = false
}

async function act(run: () => Promise<unknown>) {
  busy.value = true
  error.value = null
  try {
    await run()
  } catch (caught) {
    room.handleAuthError(caught)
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

async function submit() {
  if (busy.value || props.locked || !offered.value) return
  submittedOnce.value = true
  if (allErrors.value.length) {
    const first = allErrors.value[0]
    liveAnnouncement.value = errorText(first)
    await nextTick()
    formEl.value?.querySelector<HTMLElement>(`[data-field="${first.field}"]`)?.focus()
    return
  }
  const composed = composeHumanSpeech(prose.value, structured.value, stage.value)
  await act(async () => {
    const active = offered.value as Offered
    await turns_submit(room.ws, active.turnId, active.turnToken, composed.text, composed.sourceUrls)
    clearDraft()
    sent.value = true
  })
}

const pass = () =>
  act(async () => {
    const active = offered.value as Offered
    await turns_decline(room.ws, active.turnId, active.turnToken)
    sent.value = true
  })

function onProseKey(event: KeyboardEvent) {
  if (!event.isComposing && event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
    event.preventDefault()
    void submit()
  }
}
</script>

<template>
  <section class="editor" aria-labelledby="human-turn-heading">
    <div class="mb-2 flex flex-wrap items-center gap-2">
      <h2 id="human-turn-heading" class="badge label">{{ t('room.your_turn') }}</h2>
      <span v-if="turn.stage" class="label text-secondary">{{ t(`debate.stage_${turn.stage}`) }}</span>
      <span v-if="duties.length && !sent" class="badge badge-warn label" data-testid="human-duty-count">
        {{ t('human.must_answer_heading', { n: duties.length }) }}
      </span>
      <span v-if="sent" class="flex items-center gap-1">
        <component :is="meaning.success" :size="16" aria-hidden="true" />{{ t('room.speech_sent') }}
      </span>
    </div>

    <ErrorBlock v-if="error" class="mb-2" :error="error" />

    <div v-if="!offered && !sent" class="flex flex-wrap items-center gap-3">
      <button type="button" class="btn btn-primary" :disabled="busy || locked" @click="start">
        {{ t('room.start_writing') }}
      </button>
      <p v-if="duties.length" class="small m-0 text-secondary">
        <span class="label mr-1">{{ t('ledger.must_answer') }}:</span>
        <span class="mono">{{ duties.map((d) => `${d.label} (${seatLabel(d.by)})`).join(', ') }}</span>
      </p>
    </div>

    <form v-else-if="offered && !sent" ref="formEl" aria-labelledby="human-turn-heading" novalidate class="flex flex-col gap-3" @submit.prevent="submit">
      <div class="sr-only" aria-live="polite">{{ liveAnnouncement }}</div>

      <fieldset v-if="claimDuties.length || questionDuties.length" class="group duty-box" data-testid="human-duties">
        <legend class="label">{{ t('human.must_answer_heading', { n: claimDuties.length + questionDuties.length }) }}</legend>
        <p class="small m-0 mb-2 text-secondary">{{ t('human.must_answer_hint') }}</p>
        <p v-if="waitingQuestions" class="small m-0 mb-2" data-testid="waiting-questions">{{ t('human.waiting_questions', { n: waitingQuestions, max: MAX_ANSWERS }) }}</p>

        <div v-for="item in claimDuties" :key="item.label" class="duty-item" :data-testid="`duty-${item.label}`">
          <p class="small m-0 mb-1 flex flex-wrap items-center gap-2">
            <span class="mono font-bold">{{ item.label }}</span>
            <span class="text-secondary">{{ t('ledger.duty_attacked', { by: seatLabel(item.by) }) }}</span>
          </p>
          <p v-if="item.claimText" class="small m-0 mb-1 prose" :lang="room.debate?.language ?? undefined">{{ item.claimText }}</p>
          <p v-if="item.rebutText" class="small m-0 mb-2 text-secondary prose" :lang="room.debate?.language ?? undefined">
            {{ t('human.duty_rebut_quote', { text: item.rebutText }) }}
          </p>
          <fieldset class="move-group mb-2">
            <legend class="sr-only">{{ t('human.move_for', { label: item.label }) }}</legend>
            <div class="flex flex-wrap gap-3">
              <div v-for="move in REPLY_MOVES" :key="move" class="radio">
                <input :id="`duty-move-${item.label}-${move}`" v-model="dutyClaims[item.label].move" type="radio" :name="`duty-move-${item.label}`" :value="move" :disabled="locked" />
                <label :for="`duty-move-${item.label}-${move}`" class="small">{{ t(`human.move_${move}`) }}</label>
              </div>
            </div>
          </fieldset>
          <label :for="`duty-claim-${item.label}`" class="label mb-1 block">{{ t('human.reply_summary', { label: item.label }) }}</label>
          <textarea
            :id="`duty-claim-${item.label}`" v-model="dutyClaims[item.label].text" :name="`duty-claim-${item.label}`"
            :data-field="`duty-claim-${item.label}`" class="input py-2" rows="2" :maxlength="ITEM_TEXT_MAX"
            :readonly="locked" :placeholder="t('human.reply_placeholder')"
            :aria-invalid="shownError(`duty-claim-${item.label}`) ? 'true' : 'false'"
            :aria-describedby="shownError(`duty-claim-${item.label}`) ? `err-duty-claim-${item.label}` : undefined"
            @blur="touch(`duty-claim-${item.label}`)"
          />
          <p v-if="shownError(`duty-claim-${item.label}`)" :id="`err-duty-claim-${item.label}`" class="small m-0 mt-1 text-error">{{ errorText(shownError(`duty-claim-${item.label}`)) }}</p>
        </div>

        <div v-for="item in questionDuties" :key="item.label" class="duty-item" :data-testid="`duty-${item.label}`">
          <p class="small m-0 mb-1 flex flex-wrap items-center gap-2">
            <span class="mono font-bold">{{ item.label }}</span>
            <span class="text-secondary">{{ t('ledger.duty_asked', { by: seatLabel(item.by) }) }}</span>
            <span v-if="item.claim" class="badge mono small">{{ item.claim }}</span>
          </p>
          <p v-if="item.text" class="small m-0 mb-2 prose" :lang="room.debate?.language ?? undefined">{{ item.text }}</p>
          <label :for="`duty-question-${item.label}`" class="label mb-1 block">{{ t('human.answer_label', { label: item.label }) }}</label>
          <textarea
            :id="`duty-question-${item.label}`" v-model="dutyQuestions[item.label]" :name="`duty-question-${item.label}`"
            :data-field="`duty-question-${item.label}`" class="input py-2" rows="2" :maxlength="ITEM_TEXT_MAX"
            :readonly="locked" :placeholder="t('human.answer_placeholder')"
            :aria-invalid="shownError(`duty-question-${item.label}`) ? 'true' : 'false'"
            :aria-describedby="shownError(`duty-question-${item.label}`) ? `err-duty-question-${item.label}` : undefined"
            @blur="touch(`duty-question-${item.label}`)"
          />
          <p v-if="shownError(`duty-question-${item.label}`)" :id="`err-duty-question-${item.label}`" class="small m-0 mt-1 text-error">{{ errorText(shownError(`duty-question-${item.label}`)) }}</p>
        </div>
      </fieldset>

      <div class="flex flex-col gap-1">
        <label for="human-speech-prose" class="label">{{ t('room.your_speech') }}</label>
        <textarea
          id="human-speech-prose" v-model="prose" name="prose" data-field="prose" required class="input py-2"
          rows="5" :maxlength="limits.humanSpeech" :readonly="locked"
          :aria-invalid="shownError('prose') ? 'true' : 'false'"
          :aria-describedby="shownError('prose') ? 'err-human-prose' : 'human-prose-help'"
          @blur="touch('prose')" @keydown="onProseKey"
        />
        <p v-if="shownError('prose')" id="err-human-prose" class="small m-0 text-error">{{ errorText(shownError('prose')) }}</p>
      </div>

      <HumanTurnExtras
        v-model:would-change-my-mind="wouldChangeMyMind"
        v-model:show-change-mind="showChangeMind"
        v-model:new-claims="newClaims"
        v-model:extra-replies="extraReplies"
        v-model:open-questions="openQuestions"
        v-model:sources="sources"
        :locked="locked"
        :is-closing="isClosing"
        :is-opening="isOpening"
        :duty-claim-count="claimDuties.length"
        :other-claims="otherClaims"
        :all-claims="allClaims"
        :other-seats="otherSeats"
        :reply-moves="replyMoves"
        :shown-error="shownError"
        :error-text="errorText"
        @touch="touch"
      />

      <!-- Pinned to the editor's lower edge, so Pass and Submit stay in view in a form that scrolls. -->
      <div class="turn-footer flex flex-wrap items-center justify-end gap-2">
        <span id="human-prose-help" class="small flex-1 text-secondary">
          {{ locked ? t('room.locked') : willAttachFooter ? t('human.structured_will_attach') : t('room.draft_kept') }}
        </span>
        <span class="mono text-secondary">{{ prose.length }}/{{ limits.humanSpeech }}</span>
        <button type="button" class="btn" :disabled="busy || locked" @click="pass">{{ t('room.pass') }}</button>
        <button type="submit" class="btn btn-primary" :disabled="busy || locked">{{ t('room.submit') }}</button>
      </div>
    </form>
  </section>
</template>

<style scoped>
.editor {
  padding: 12px 16px;
  background: var(--ds-bg-surface);
  border: 2px solid var(--ds-accent);
  max-height: min(65vh, 640px);
  overflow-y: auto;
}
.group { border: 2px solid var(--ds-border); padding: 10px 12px; margin: 0; }
.duty-box { border-color: var(--ds-warning); background: var(--ds-bg-secondary); }
.duty-item + .duty-item { margin-top: 12px; padding-top: 12px; border-top: 2px solid var(--ds-border); }
.move-group { border: 0; margin: 0; padding: 0; }
.turn-footer { position: sticky; bottom: 0; padding-top: 8px; background: var(--ds-bg-surface); }
</style>
