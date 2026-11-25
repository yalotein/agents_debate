<script setup lang="ts">
// The follow-up dialog (design 32 section 7.6; I-040): three checklists of what the follow-up may
// take up from this debate's result, each item with its label and text. The ticked items are
// written into the new debate's brief, each under its heading. "Same roster and protocol" creates
// the draft through `debates.create` with `from_debate_id` and the brief, and opens its review
// step; "Edit before starting" opens the create flow with the brief filled. Cancel changes
// nothing. The follow-up recalls this debate's result through memory at its start, as any
// follow-up does (F70), and is the host's (F86): a human seat of it is the starter's (F87).
import { computed, ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { ApiError } from '../../api/client'
import type { Debate, Result } from '../../api/debates'
import ClaimBadge from '../../components/ClaimBadge.vue'
import type { SeatInfo, ViewClaim } from '../../components/ledgerModel'
import ErrorBlock from '../../components/ErrorBlock.vue'
import Modal from '../../components/Modal.vue'
import { inLang, pickLang } from '../../i18n'
import { online } from '../../online'
import { useDraft } from '../setup/draft'
import { defaultSeats, limits } from '../setup/plan'
import { followUpBrief, followUpItems, type CarriedItem, type CarriedLists } from './followUp'

const open = defineModel<boolean>('open', { required: true })
const props = defineProps<{
  ws: string
  debate: Debate
  result: Result | null
  claims: ViewClaim[]
  seatMap: Map<string, SeatInfo>
  /** "Follow up on the selected": the questions ticked on the report are ticked here, and nothing else. */
  picked?: string[] | null
}>()

const { t, te } = useI18n()
const router = useRouter()
const draft = useDraft()
const uid = useId()

const lists = computed<CarriedLists>(() => followUpItems(props.result, props.claims))
const everything = computed(() => [...lists.value.questions, ...lists.value.claims, ...lists.value.attacks])
/** "Follow up on the selected": the report's ticked questions, and nothing else, are ticked. */
const selected = computed(() => new Set((props.picked ?? []).map((label) => `question:${label}`)))
/** The items the host has changed by hand. Every other item is as the dialog opened it: ticked
 * ("Start follow-up debate" ticks everything there is to take up), or ticked only where the report
 * was. An item that arrives after the dialog opened (a result still being written) takes the same. */
const changed = ref(new Set<string>())
const isTicked = (item: CarriedItem) =>
  changed.value.has(item.key) !== (props.picked?.length ? selected.value.has(item.key) : true)
const busy = ref(false)
const error = ref<ApiError | null>(null)
/** The dialog left for the create flow: the brief it wrote stays kept for the form. */
let kept = false

watch(open, (visible) => {
  if (!visible) {
    if (!kept) draft.uncarry(props.debate.id)
    return
  }
  kept = false
  error.value = null
  changed.value = new Set()
})

/** A seat as the report names it ("B Lin"), or the room. */
const seatName = (letter: string) =>
  letter === 'room' ? t('report.room_actor') : `${letter} ${props.seatMap.get(letter)?.name ?? ''}`.trim()
/** A seat by its name alone, as the brief names it. */
const nameOf = (letter: string) => props.seatMap.get(letter)?.name ?? letter
const statusLabel = (status?: string) => (status && te(`question.status_${status}`) ? t(`question.status_${status}`) : status)
/** The brief is a document of the follow-up, so it is in the debate's language, whoever reads it. */
const lang = computed(() => pickLang(props.debate.language) ?? pickLang(props.result?.language) ?? 'en')
const brief = computed(() =>
  followUpBrief(props.debate.brief, everything.value.filter(isTicked), nameOf, (key, params) => inLang(lang.value, key, params)),
)
const over = computed(() => brief.value.length - limits.brief)
const blocked = computed(() => !online.value || busy.value || over.value > 0)

function toggle(item: CarriedItem, on: boolean) {
  if (on === isTicked(item)) return
  const next = new Set(changed.value)
  if (!next.delete(item.key)) next.add(item.key)
  changed.value = next
}

function edit() {
  draft.carry(props.debate.id, brief.value)
  kept = true
  open.value = false
  void router.push({ path: `/w/${encodeURIComponent(props.ws)}/debates/new`, query: { from: props.debate.id } })
}

/** The draft is made from the parent as the create flow fills it, with the brief written here. */
async function same() {
  busy.value = true
  error.value = null
  try {
    draft.carry(props.debate.id, brief.value)
    await draft.beginFromParent(props.ws, props.debate.id, defaultSeats((l) => t('setup.default_name', { letter: l }), t('setup.judge_name')))
    const made = await draft.create()
    open.value = false
    await router.push(`/w/${encodeURIComponent(props.ws)}/debates/${made}/setup/review`)
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
    draft.saveError = null // said here; no setup page is opened to say it again
    draft.uncarry(props.debate.id)
  } finally {
    busy.value = false
  }
}

const checked = (event: Event) => (event.target as HTMLInputElement).checked
</script>

<template>
  <Modal v-model:open="open" :title="t('report.start_followup')" :description="t('report.followup_description')" wide>
    <div class="flex flex-col gap-4">
      <fieldset class="carry-group" data-testid="followup-questions">
        <legend class="label">{{ t('report.open_questions', { n: lists.questions.length }) }}</legend>
        <p v-if="!lists.questions.length" class="small m-0 text-secondary">{{ t('report.questions_empty') }}</p>
        <ul v-else class="m-0 list-none p-0">
          <li v-for="item in lists.questions" :key="item.key" class="check-row">
            <input
              :id="`${uid}-${item.key}`"
              type="checkbox"
              :checked="isTicked(item)"
              :disabled="busy"
              :aria-label="t('report.followup_carry', { label: item.label })"
              :data-testid="`followup-${item.kind}-${item.label}`"
              @change="toggle(item, checked($event))"
            />
            <label :for="`${uid}-${item.key}`" class="carry-label">
              <span class="flex flex-wrap items-center gap-2">
                <span class="mono font-bold">{{ item.label }}</span>
                <span class="badge label" :class="item.status === 'unanswered' ? 'badge-warn' : ''">{{ statusLabel(item.status) }}</span>
                <span class="small text-secondary">
                  {{ t('question.asked_by', { from: seatName(item.from ?? 'room'), to: item.to ? seatName(item.to) : t('room.everyone') }) }}
                </span>
              </span>
              <span class="prose small" :lang="debate.language ?? undefined">{{ item.text }}</span>
            </label>
          </li>
        </ul>
      </fieldset>

      <fieldset class="carry-group" data-testid="followup-claims">
        <legend class="label">{{ t('report.followup_claims', { n: lists.claims.length }) }}</legend>
        <p v-if="!lists.claims.length" class="small m-0 text-secondary">{{ t('report.followup_claims_empty') }}</p>
        <ul v-else class="m-0 list-none p-0">
          <li v-for="item in lists.claims" :key="item.key" class="check-row">
            <input
              :id="`${uid}-${item.key}`"
              type="checkbox"
              :checked="isTicked(item)"
              :disabled="busy"
              :aria-label="t('report.followup_carry', { label: item.label })"
              :data-testid="`followup-${item.kind}-${item.label}`"
              @change="toggle(item, checked($event))"
            />
            <label :for="`${uid}-${item.key}`" class="carry-label">
              <span class="flex flex-wrap items-center gap-2">
                <span class="mono font-bold">{{ item.label }}</span>
                <ClaimBadge v-if="item.state" :badge="item.state" />
                <span class="font-bold">{{ seatName(item.seat ?? '') }}</span>
              </span>
              <span class="prose small" :lang="debate.language ?? undefined">{{ item.text }}</span>
            </label>
          </li>
        </ul>
      </fieldset>

      <fieldset class="carry-group" data-testid="followup-attacks">
        <legend class="label">{{ t('report.followup_attacks', { n: lists.attacks.length }) }}</legend>
        <p v-if="!lists.attacks.length" class="small m-0 text-secondary">{{ t('report.unanswered_empty') }}</p>
        <ul v-else class="m-0 list-none p-0">
          <li v-for="item in lists.attacks" :key="item.key" class="check-row">
            <input
              :id="`${uid}-${item.key}`"
              type="checkbox"
              :checked="isTicked(item)"
              :disabled="busy"
              :aria-label="t('report.followup_carry', { label: item.label })"
              :data-testid="`followup-${item.kind}-${item.label}`"
              @change="toggle(item, checked($event))"
            />
            <label :for="`${uid}-${item.key}`" class="carry-label">
              <span class="flex flex-wrap items-center gap-2">
                <span class="mono font-bold">{{ item.label }}</span>
                <ClaimBadge badge="unanswered" />
                <span class="font-bold">{{ seatName(item.seat ?? '') }}</span>
              </span>
              <span class="prose small" :lang="debate.language ?? undefined">{{ item.text }}</span>
              <span v-for="attack in item.attacks" :key="`${attack.by}-${attack.round}`" class="small text-secondary" :lang="debate.language ?? undefined">
                {{ seatName(attack.by) }} ({{ t('claim.round_short', { n: attack.round }) }}): {{ attack.text }}
              </span>
            </label>
          </li>
        </ul>
      </fieldset>
    </div>
    <ErrorBlock v-if="error" :error="error" />
    <!-- In the dialog's fixed footer, so its three buttons stay in view on a phone (design 34 section 2). -->
    <template #footer>
      <p class="small m-0 mb-2 text-secondary">{{ t('report.followup_ways') }}</p>
      <p v-if="over > 0" class="small m-0 mb-3 text-error" role="alert" data-testid="followup-too-long">
        {{ t('report.followup_too_long', { n: over }) }}
      </p>
      <p v-else class="small m-0 mb-3" data-testid="followup-length">{{ t('report.followup_brief_length', { n: brief.length, max: limits.brief }) }}</p>
      <div class="flex flex-wrap justify-end gap-2">
        <button type="button" class="btn" :disabled="busy" data-testid="followup-cancel" @click="open = false">{{ t('common.cancel') }}</button>
        <button type="button" class="btn" :disabled="blocked" data-testid="followup-edit" @click="edit">{{ t('report.followup_edit') }}</button>
        <button type="button" class="btn btn-primary" :disabled="blocked" data-testid="followup-same" @click="same">
          {{ busy ? t('report.followup_creating') : t('report.followup_same') }}
        </button>
      </div>
    </template>
  </Modal>
</template>

<style scoped>
.carry-group { border: 2px solid var(--ds-border); padding: 12px 16px; margin-inline: 0; min-width: 0; }
.carry-group legend { padding: 0 6px; color: var(--ds-text-secondary); }
.check-row { display: flex; align-items: flex-start; gap: 8px; padding-block: 6px; }
.check-row + .check-row { border-top: 2px solid var(--ds-border); }
.check-row input[type='checkbox'] {
  flex: none; width: 18px; height: 18px; margin: 2px 0 0; cursor: pointer;
  accent-color: var(--ds-accent);
}
.carry-label { display: flex; flex: 1; min-width: 0; flex-direction: column; gap: 4px; cursor: pointer; }
@media (max-width: 768px) { .check-row input[type='checkbox'] { width: 24px; height: 24px; margin: 0; } }
</style>
