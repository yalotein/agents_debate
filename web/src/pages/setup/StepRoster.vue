<script setup lang="ts">
// Step 2, the roster: the seat builder (design 32 section 7.4; NEW-086, ruling F24: the agent CLI is
// chosen per seat). Seats are added by kind, a remote (endpoint) agent among them (I-051), and edited
// in a drawer; the judge is a local CLI seat or none. Rules are checked live: 2 to 8 debaters and
// unique names block; one side only, one model only and no judge warn. Every change saves the roster.
import { storeToRefs } from 'pinia'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import SeatLine from '../../components/SeatLine.vue'
import { online } from '../../online'
import { useSession } from '../../stores/session'
import { meaning } from '../../ui/meaning'
import { useDraft } from './draft'
import { debaters, defaultSeats, judgeOf, letter, limits, problems, type DraftSeat, type Kind } from './plan'
import SeatDrawer from './SeatDrawer.vue'

const { t } = useI18n()
const draft = useDraft()
const { me } = storeToRefs(useSession())
const { seats, topic } = storeToRefs(draft)
const editing = ref<{ seat: DraftSeat; index: number | null } | null>(null)
const people = computed(() => debaters(seats.value))
const found = computed(() => problems(seats.value, topic.value, draft.codexOffered))
/** "Codex CLI", or the line that says the kind is not enabled, as the seat drawer words it. */
const codexLine = computed(() =>
  t('debate.product_codex') + (draft.codexOffered ? '' : ` - ${t('setup.not_enabled')}`),
)
const judge = computed({
  get: () => {
    const found = judgeOf(seats.value)
    return !found ? 'none' : found.kind === 'codex' ? 'codex' : 'claude_code'
  },
  set: (value: string) => {
    const rest = debaters(seats.value)
    seats.value = value === 'none' ? rest : [...rest, { name: t('setup.judge_name'), stance: 'judge', kind: value as Kind, role: '' }]
    save()
  },
})

function save() {
  draft.saveSeats(me.value?.userId ?? '').catch(() => undefined)
}

function add(kind: Kind) {
  const n = people.value.length
  const seat: DraftSeat = {
    name: kind === 'human' ? '' : t('setup.default_name', { letter: letter(n) }),
    stance: (['support', 'oppose', 'neutral'] as const)[n % 3], kind, role: '', model: null, agent: null,
    holder: kind === 'human' ? (me.value?.userId ?? null) : null,
  }
  editing.value = { seat, index: null }
}

function put(seat: DraftSeat) {
  const index = editing.value?.index
  const rest = [...people.value]
  if (index === null || index === undefined) rest.push(seat)
  else rest[index] = seat
  const found = judgeOf(seats.value)
  seats.value = found ? [...rest, found] : rest
  editing.value = null
  save()
}

function remove(index: number) {
  const rest = people.value.filter((_, i) => i !== index)
  const found = judgeOf(seats.value)
  seats.value = found ? [...rest, found] : rest
  save()
}

function three() {
  const named = defaultSeats((l) => t('setup.default_name', { letter: l }), t('setup.judge_name'))
  seats.value = judgeOf(seats.value) ? named : named.slice(0, 3)
  save()
}
</script>

<template>
  <div class="flex flex-col gap-5">
    <h2 class="label">{{ t('setup.debaters', { n: people.length, max: limits.debatersMax }) }}</h2>
    <p v-if="!people.length" class="text-secondary">{{ t('setup.no_seats') }}</p>
    <ul v-else class="rows">
      <li v-for="(seat, i) in people" :key="`${i}-${seat.name}`" class="row">
        <!-- Below 768px the seat line has the row to itself and the two buttons sit under it: beside
             two buttons named after the seat, it was squeezed into some 45px and the name broke in
             the middle of the word (K:WEB-3). -->
        <SeatLine :seat="seat" :letter="letter(i)" :holder="seat.kind === 'human' ? draft.nameOf(seat.holder) : null" class="w-full md:min-w-0 md:w-auto md:flex-1" />
        <span class="flex w-full justify-end gap-2 md:w-auto">
          <button type="button" class="btn btn-small" :disabled="!online" @click="editing = { seat: { ...seat }, index: i }">
            <component :is="meaning.edit" :size="14" aria-hidden="true" />{{ t('setup.edit_seat', { name: seat.name }) }}
          </button>
          <button type="button" class="btn btn-small btn-danger" :disabled="!online" @click="remove(i)">
            <component :is="meaning.remove" :size="14" aria-hidden="true" />{{ t('setup.remove_seat', { name: seat.name }) }}
          </button>
        </span>
      </li>
    </ul>
    <div class="flex flex-wrap gap-2">
      <button type="button" class="btn" :disabled="!online || people.length >= limits.debatersMax" @click="add('claude_code')">
        <component :is="meaning.add" :size="16" aria-hidden="true" />{{ t('setup.add_local') }}
      </button>
      <button type="button" class="btn" data-testid="add-seat-a2a" :disabled="!online || people.length >= limits.debatersMax" @click="add('a2a')">
        <component :is="meaning.add" :size="16" aria-hidden="true" />{{ t('setup.add_remote') }}
      </button>
      <button type="button" class="btn" :disabled="!online || people.length >= limits.debatersMax" @click="add('connected')">
        <component :is="meaning.add" :size="16" aria-hidden="true" />{{ t('setup.add_connected') }}
      </button>
      <button type="button" class="btn" :disabled="!online || people.length >= limits.debatersMax" @click="add('human')">
        <component :is="meaning.add" :size="16" aria-hidden="true" />{{ t('setup.add_human') }}
      </button>
      <button type="button" class="btn" :class="{ 'btn-primary': !people.length }" :disabled="!online" @click="three">{{ t('setup.default_three') }}</button>
    </div>
    <label class="flex flex-col gap-2 sm:max-w-sm">
      <span class="label">{{ t('setup.judge') }}</span>
      <select v-model="judge" class="input" :disabled="!online">
        <option value="claude_code">{{ t('debate.product_claude_code') }}</option>
        <!-- As the seat drawer lists it (ruling F103): offered while a live runner offers the kind. -->
        <option value="codex" :disabled="!draft.codexOffered">{{ codexLine }}</option>
        <option value="none">{{ t('setup.no_judge') }}</option>
      </select>
      <span class="small text-secondary">{{ t('setup.judge_help') }}</span>
    </label>
    <p class="small"><span class="label mr-2">{{ t('setup.host') }}</span>{{ t('setup.host_text') }}</p>
    <p class="small"><span class="label mr-2">{{ t('setup.observers') }}</span>{{ t('setup.observers_text') }}</p>
    <ul v-if="found.errors.length || found.warnings.length" class="flex flex-col gap-1" aria-live="polite">
      <li v-for="key in found.errors.filter((e) => e !== 'topic')" :key="key" class="flex items-center gap-2 text-error">
        <component :is="meaning.error" :size="16" aria-hidden="true" />{{ t(`setup.check_${key}`, { min: limits.debatersMin, max: limits.debatersMax }) }}
      </li>
      <li v-for="key in found.warnings" :key="key" class="flex items-center gap-2">
        <component :is="meaning.warning" :size="16" aria-hidden="true" />{{ t(`setup.warn_${key}`) }}
      </li>
    </ul>
  </div>
  <SeatDrawer
    v-if="editing"
    :seat="editing.seat"
    :taken="seats.filter((_, i) => i !== editing?.index).map((s) => s.name)"
    @save="put"
    @close="editing = null"
  />
</template>
