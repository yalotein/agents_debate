<script setup lang="ts">
// The open questions of a ledger (design 32 sections 7.5 and 7.6; ruling 35 B8): one row each with
// who asked whom and its state. A row's label is a toggle that names it in a shared link
// (`?question=<label>`): the row a link names is outlined, and brought into view once it is shown.
// On the result page the host also ticks a question to carry it into a follow-up (`carryable`,
// I-040); the room's panel has no such checkbox.
import { withDefaults } from 'vue'
import { useI18n } from 'vue-i18n'
import { revealIn } from '../sharedLink'
import type { ViewQuestion } from './ledgerModel'

const props = withDefaults(defineProps<{
  questions: ViewQuestion[]
  /** A seat, or the room, in the reader's words: "B Bot", "Room". */
  name: (letter: string) => string
  /** The question a link names: its row is outlined. */
  selected?: string | null
  /** Whether to bring that row into view: false on a page that brings an item above it into view instead. */
  reveal?: boolean
  lang?: string | null
  /** Each question gets its checkbox to carry it into a follow-up: the host's, on the result page. */
  carryable?: boolean
  /** The labels of the questions ticked. */
  carried?: readonly string[]
}>(), { reveal: true, selected: null, lang: null, carryable: false, carried: () => [] })
const emit = defineEmits<{ select: [label: string]; carry: [label: string, on: boolean] }>()

const { t, te } = useI18n()
const statusLabel = (status: string) => (te(`question.status_${status}`) ? t(`question.status_${status}`) : status)

revealIn(() => {
  const label = props.selected
  if (!props.reveal || !label || !props.questions.some((q) => q.label === label)) return null
  return `question-${label}`
})
</script>

<template>
  <div>
    <p v-if="!questions.length" class="small text-secondary">{{ t('report.questions_empty') }}</p>
    <ul v-else class="rows">
      <li
        v-for="q in questions"
        :id="`question-${q.label}`"
        :key="q.label"
        class="row"
        :class="{ picked: selected === q.label }"
        :data-testid="`question-${q.label}`"
      >
        <input
          v-if="carryable"
          type="checkbox"
          class="carry"
          :checked="carried.includes(q.label)"
          :aria-label="t('report.followup_carry', { label: q.label })"
          :data-testid="`carry-${q.label}`"
          @change="emit('carry', q.label, ($event.target as HTMLInputElement).checked)"
        />
        <div class="flex min-w-0 flex-1 flex-col gap-1">
          <div class="flex flex-wrap items-center gap-2">
            <button
              type="button"
              class="pick mono"
              :aria-pressed="selected === q.label"
              :aria-label="t('question.select', { label: q.label })"
              @click="emit('select', q.label)"
            >
              {{ q.label }}
            </button>
            <span class="badge label" :class="q.status === 'unanswered' ? 'badge-warn' : ''">
              {{ statusLabel(q.status) }}
            </span>
            <span class="small text-secondary">
              {{ t('question.asked_by', { from: name(q.from), to: q.to ? name(q.to) : t('room.everyone') }) }}
            </span>
            <span v-if="q.claim" class="badge mono small">{{ q.claim }}</span>
          </div>
          <p class="prose m-0 small" :lang="lang ?? undefined">{{ q.text }}</p>
        </div>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.carry { flex: none; width: 18px; height: 18px; margin: 0; cursor: pointer; accent-color: var(--ds-accent); }
@media (max-width: 768px) { .carry { width: 24px; height: 24px; } }
</style>
