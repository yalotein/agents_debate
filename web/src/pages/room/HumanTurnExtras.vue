<script setup lang="ts">
// Optional structured fields of the human turn form (ruling F53 / NEW-224): new claims with
// source URLs, replies to claims not in a final state (each with the moves the ledger allows this
// seat for it), open questions, attached source URLs, and "what would change my mind". Kept
// separate from HumanTurnForm.vue to keep both files small.
import { useI18n } from 'vue-i18n'
import type { LedgerClaim } from '../../api/debates'
import type { SeatInfo } from '../../components/ledgerModel'
import { meaning } from '../../ui/meaning'
import {
  ITEM_TEXT_MAX,
  MAX_CLAIMS,
  MAX_QUESTIONS,
  MAX_REPLIES,
  MAX_SOURCES,
  TITLE_MAX,
  type ExtraReplyDraft,
  type FieldError,
  type NewClaimDraft,
  type NewQuestionDraft,
  type ReplyMove,
  type SourceDraft,
} from './buildHumanFooter'

defineProps<{
  locked: boolean
  isClosing: boolean
  isOpening: boolean
  dutyClaimCount: number
  otherClaims: LedgerClaim[]
  allClaims: LedgerClaim[]
  otherSeats: SeatInfo[]
  /** What a reply to the claim may do, by claim label: the ledger drops any other move. */
  replyMoves: (claim: string) => ReplyMove[]
  wouldChangeMyMind: string
  showChangeMind: boolean
  shownError: (field: string) => FieldError | null
  errorText: (err: FieldError | null) => string
}>()

const newClaims = defineModel<NewClaimDraft[]>('newClaims', { required: true })
const extraReplies = defineModel<ExtraReplyDraft[]>('extraReplies', { required: true })
const openQuestions = defineModel<NewQuestionDraft[]>('openQuestions', { required: true })
const sources = defineModel<SourceDraft[]>('sources', { required: true })

const emit = defineEmits<{
  'update:wouldChangeMyMind': [value: string]
  'update:showChangeMind': [value: boolean]
  touch: [field: string]
}>()

const { t } = useI18n()
/** A claim picked under a move it does not allow takes the first move it does. */
const keepMoveAllowed = (item: ExtraReplyDraft, moves: (claim: string) => ReplyMove[]) => {
  if (!moves(item.claim).includes(item.move)) item.move = moves(item.claim)[0]
}
const addClaim = () => {
  newClaims.value = [...newClaims.value, { text: '', sourceUrls: '' }]
}
const addReply = () => {
  extraReplies.value = [...extraReplies.value, { claim: '', move: 'rebut', text: '' }]
}
const addQuestion = () => {
  openQuestions.value = [...openQuestions.value, { text: '', to: '', claim: '' }]
}
const addSource = () => {
  sources.value = [...sources.value, { url: '', title: '' }]
}
const removeAt = <T,>(list: T[], i: number) => list.filter((_, idx) => idx !== i)
</script>

<template>
  <div class="flex flex-wrap gap-2">
    <button v-if="!isClosing && newClaims.length < MAX_CLAIMS" type="button" class="btn btn-small" :disabled="locked" @click="addClaim">
      <component :is="meaning.add" :size="14" aria-hidden="true" />{{ t('human.add_claim') }}
    </button>
    <button v-if="!isOpening && otherClaims.length && dutyClaimCount + extraReplies.length < MAX_REPLIES" type="button" class="btn btn-small" :disabled="locked" @click="addReply">
      <component :is="meaning.reply" :size="14" aria-hidden="true" />{{ t('human.add_reply') }}
    </button>
    <button v-if="openQuestions.length < MAX_QUESTIONS" type="button" class="btn btn-small" :disabled="locked" @click="addQuestion">
      <component :is="meaning.question" :size="14" aria-hidden="true" />{{ t('human.add_question') }}
    </button>
    <button v-if="sources.length < MAX_SOURCES" type="button" class="btn btn-small" :disabled="locked" @click="addSource">
      <component :is="meaning.link_ok" :size="14" aria-hidden="true" />{{ t('human.add_source') }}
    </button>
    <button v-if="!showChangeMind" type="button" class="btn btn-small" :disabled="locked" @click="emit('update:showChangeMind', true)">
      <component :is="meaning.add" :size="14" aria-hidden="true" />{{ t('human.add_change_mind') }}
    </button>
  </div>

  <!-- Drawn wherever the count comes from (new claims too), so Submit has a visible place to land. -->
  <p v-if="shownError('sources')" data-field="sources" tabindex="-1" class="small m-0 text-error">{{ errorText(shownError('sources')) }}</p>

  <fieldset v-if="!isClosing && newClaims.length" class="group">
    <legend class="label">{{ t('human.section_claims') }}</legend>
    <div v-for="(item, i) in newClaims" :key="i" class="item-row">
      <div class="mb-1 flex items-center justify-between gap-2">
        <label :for="`claim-text-${i}`" class="label">{{ t('human.claim_text', { n: i + 1 }) }}</label>
        <button type="button" class="btn btn-small" :aria-label="t('human.remove_claim', { n: i + 1 })" @click="newClaims = removeAt(newClaims, i)">{{ t('human.remove') }}</button>
      </div>
      <textarea
        :id="`claim-text-${i}`" v-model="item.text" :name="`claim-text-${i}`" :data-field="`claim-text-${i}`"
        class="input mb-2 py-2" rows="2" :maxlength="ITEM_TEXT_MAX" :readonly="locked"
        :aria-invalid="shownError(`claim-text-${i}`) ? 'true' : 'false'"
        :aria-describedby="shownError(`claim-text-${i}`) ? `err-claim-text-${i}` : undefined"
        @blur="emit('touch', `claim-text-${i}`)"
      />
      <p v-if="shownError(`claim-text-${i}`)" :id="`err-claim-text-${i}`" class="small m-0 mb-2 text-error">{{ errorText(shownError(`claim-text-${i}`)) }}</p>
      <label :for="`claim-sources-${i}`" class="label mb-1 block">{{ t('human.claim_sources', { n: i + 1 }) }}</label>
      <input
        :id="`claim-sources-${i}`" v-model="item.sourceUrls" type="text" inputmode="url"
        autocorrect="off" autocapitalize="none" spellcheck="false" :name="`claim-sources-${i}`"
        :data-field="`claim-sources-${i}`" class="input" :readonly="locked"
        :aria-invalid="shownError(`claim-sources-${i}`) ? 'true' : 'false'"
        :aria-describedby="shownError(`claim-sources-${i}`) ? `err-claim-sources-${i}` : `hint-claim-sources-${i}`"
        @blur="emit('touch', `claim-sources-${i}`)"
      />
      <p :id="`hint-claim-sources-${i}`" class="small m-0 mt-1 text-secondary">{{ t('human.claim_sources_hint') }}</p>
      <p v-if="shownError(`claim-sources-${i}`)" :id="`err-claim-sources-${i}`" class="small m-0 mt-1 text-error">{{ errorText(shownError(`claim-sources-${i}`)) }}</p>
    </div>
  </fieldset>

  <fieldset v-if="!isOpening && extraReplies.length" class="group">
    <legend class="label">{{ t('human.section_replies') }}</legend>
    <div v-for="(item, i) in extraReplies" :key="i" class="item-row">
      <div class="mb-2 flex flex-wrap items-end justify-between gap-2">
        <div class="flex flex-1 flex-col gap-1">
          <label :for="`extra-reply-claim-${i}`" class="label">{{ t('human.reply_claim') }}</label>
          <select
            :id="`extra-reply-claim-${i}`" v-model="item.claim" :name="`extra-reply-claim-${i}`"
            :data-field="`extra-reply-claim-${i}`" class="input" :disabled="locked"
            :aria-invalid="shownError(`extra-reply-claim-${i}`) ? 'true' : 'false'"
            @change="keepMoveAllowed(item, replyMoves)"
            @blur="emit('touch', `extra-reply-claim-${i}`)"
          >
            <option value="">{{ t('human.reply_claim_choose') }}</option>
            <option v-for="c in otherClaims" :key="c.label" :value="c.label">{{ c.label }}: {{ c.text.slice(0, 72) }}</option>
          </select>
        </div>
        <button type="button" class="btn btn-small" :aria-label="t('human.remove_reply', { n: i + 1 })" @click="extraReplies = removeAt(extraReplies, i)">{{ t('human.remove') }}</button>
      </div>
      <p v-if="shownError(`extra-reply-claim-${i}`)" class="small m-0 mb-2 text-error">{{ errorText(shownError(`extra-reply-claim-${i}`)) }}</p>
      <fieldset class="move-group mb-2">
        <legend class="sr-only">{{ t('human.move_for', { label: item.claim || String(i + 1) }) }}</legend>
        <div class="flex flex-wrap gap-3">
          <div v-for="move in replyMoves(item.claim)" :key="move" class="radio">
            <input :id="`extra-move-${i}-${move}`" v-model="item.move" type="radio" :name="`extra-move-${i}`" :value="move" :disabled="locked" />
            <label :for="`extra-move-${i}-${move}`" class="small">{{ t(`human.move_${move}`) }}</label>
          </div>
        </div>
      </fieldset>
      <label :for="`extra-reply-text-${i}`" class="label mb-1 block">{{ t('human.reply_text', { n: i + 1 }) }}</label>
      <textarea
        :id="`extra-reply-text-${i}`" v-model="item.text" :name="`extra-reply-text-${i}`"
        :data-field="`extra-reply-text-${i}`" class="input py-2" rows="2" :maxlength="ITEM_TEXT_MAX"
        :readonly="locked" :aria-invalid="shownError(`extra-reply-text-${i}`) ? 'true' : 'false'"
        @blur="emit('touch', `extra-reply-text-${i}`)"
      />
      <p v-if="shownError(`extra-reply-text-${i}`)" class="small m-0 mt-1 text-error">{{ errorText(shownError(`extra-reply-text-${i}`)) }}</p>
    </div>
  </fieldset>

  <fieldset v-if="openQuestions.length" class="group">
    <legend class="label">{{ t('human.section_questions') }}</legend>
    <div v-for="(item, i) in openQuestions" :key="i" class="item-row">
      <div class="mb-1 flex items-center justify-between gap-2">
        <label :for="`question-text-${i}`" class="label">{{ t('human.question_text', { n: i + 1 }) }}</label>
        <button type="button" class="btn btn-small" :aria-label="t('human.remove_question', { n: i + 1 })" @click="openQuestions = removeAt(openQuestions, i)">{{ t('human.remove') }}</button>
      </div>
      <textarea
        :id="`question-text-${i}`" v-model="item.text" :name="`question-text-${i}`"
        :data-field="`question-text-${i}`" class="input mb-2 py-2" rows="2" :maxlength="ITEM_TEXT_MAX"
        :readonly="locked" :aria-invalid="shownError(`question-text-${i}`) ? 'true' : 'false'"
        @blur="emit('touch', `question-text-${i}`)"
      />
      <p v-if="shownError(`question-text-${i}`)" class="small m-0 mb-2 text-error">{{ errorText(shownError(`question-text-${i}`)) }}</p>
      <div class="grid gap-2 sm:grid-cols-2">
        <div class="flex flex-col gap-1">
          <label :for="`question-to-${i}`" class="label">{{ t('human.question_to') }}</label>
          <select :id="`question-to-${i}`" v-model="item.to" :name="`question-to-${i}`" class="input" :disabled="locked">
            <option value="">{{ t('human.question_anyone') }}</option>
            <option v-for="seat in otherSeats" :key="seat.letter" :value="seat.letter">{{ seat.letter }} {{ seat.name }}</option>
          </select>
        </div>
        <div v-if="!isOpening && allClaims.length" class="flex flex-col gap-1">
          <label :for="`question-claim-${i}`" class="label">{{ t('human.question_claim') }}</label>
          <select :id="`question-claim-${i}`" v-model="item.claim" :name="`question-claim-${i}`" class="input" :disabled="locked">
            <option value="">{{ t('human.question_claim_none') }}</option>
            <option v-for="c in allClaims" :key="c.label" :value="c.label">{{ c.label }}: {{ c.text.slice(0, 60) }}</option>
          </select>
        </div>
      </div>
    </div>
  </fieldset>

  <fieldset v-if="sources.length" class="group">
    <legend class="label">{{ t('human.section_sources') }}</legend>
    <div v-for="(item, i) in sources" :key="i" class="item-row">
      <div class="mb-1 flex items-center justify-between gap-2">
        <label :for="`source-url-${i}`" class="label">{{ t('human.source_url', { n: i + 1 }) }}</label>
        <button type="button" class="btn btn-small" :aria-label="t('human.remove_source', { n: i + 1 })" @click="sources = removeAt(sources, i)">{{ t('human.remove') }}</button>
      </div>
      <input
        :id="`source-url-${i}`" v-model="item.url" type="url" inputmode="url"
        autocorrect="off" autocapitalize="none" spellcheck="false" :name="`source-url-${i}`"
        :data-field="`source-url-${i}`" class="input mb-2" placeholder="https://..." :readonly="locked"
        :aria-invalid="shownError(`source-url-${i}`) ? 'true' : 'false'"
        :aria-describedby="shownError(`source-url-${i}`) ? `err-source-url-${i}` : undefined"
        @blur="emit('touch', `source-url-${i}`)"
      />
      <p v-if="shownError(`source-url-${i}`)" :id="`err-source-url-${i}`" class="small m-0 mb-2 text-error">{{ errorText(shownError(`source-url-${i}`)) }}</p>
      <label :for="`source-title-${i}`" class="label mb-1 block">{{ t('human.source_title', { n: i + 1 }) }}</label>
      <input
        :id="`source-title-${i}`" v-model="item.title" type="text" :name="`source-title-${i}`"
        :data-field="`source-title-${i}`" class="input" :maxlength="TITLE_MAX" :readonly="locked"
        :aria-invalid="shownError(`source-title-${i}`) ? 'true' : 'false'"
        @blur="emit('touch', `source-title-${i}`)"
      />
    </div>
  </fieldset>

  <div v-if="showChangeMind" class="flex flex-col gap-1">
    <label for="human-would-change" class="label">{{ t('human.change_mind_label') }}</label>
    <input
      id="human-would-change" :value="wouldChangeMyMind" type="text" name="would_change_my_mind"
      data-field="would-change" class="input" :maxlength="ITEM_TEXT_MAX" :readonly="locked"
      :aria-invalid="shownError('would-change') ? 'true' : 'false'"
      @input="emit('update:wouldChangeMyMind', ($event.target as HTMLInputElement).value)"
      @blur="emit('touch', 'would-change')"
    />
    <p v-if="shownError('would-change')" class="small m-0 text-error">{{ errorText(shownError('would-change')) }}</p>
  </div>
</template>

<style scoped>
.group { border: 2px solid var(--ds-border); padding: 10px 12px; margin: 0; }
.item-row + .item-row { margin-top: 12px; padding-top: 12px; border-top: 2px solid var(--ds-border); }
.move-group { border: 0; margin: 0; padding: 0; }
</style>
