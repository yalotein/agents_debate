<script setup lang="ts">
// The late joiner's catch-up card (design 34 section 9.3): pinned with the turn strip, above the
// stream, once, when speeches or claims were already stored, so it is on screen where the room
// opens, at the live end of a debate longer than one screen too (ruling F88). "Read from the
// start" and "Show what is under attack" dismiss it, as do its close button and the reader's
// first scroll (the room listens for that one). Where the strip is wide enough the counts and the
// two buttons share a line: in the room's column layout the card is one of what stands between the
// turn strip and the band, and every line of it is a line less of the stream.
import { useI18n } from 'vue-i18n'
import { meaning } from '../../ui/meaning'
import type { CatchUp } from './catchUp'
import { duration } from './live'

defineProps<{ elapsed: number; summary: CatchUp }>()
const emit = defineEmits<{ dismiss: []; readStart: []; showAttacked: [] }>()
const { t } = useI18n()
</script>

<template>
  <section class="catchup" data-testid="catchup-card" :aria-label="t('room.catchup_label')">
    <div class="flex items-start justify-between gap-2">
      <h2 class="label mb-1">{{ t('room.catchup_joined', { elapsed: duration(elapsed, true) }) }}</h2>
      <button
        type="button"
        class="btn btn-small btn-ghost shrink-0"
        :aria-label="t('room.catchup_dismiss')"
        data-testid="catchup-dismiss"
        @click="emit('dismiss')"
      >
        <component :is="meaning.close" :size="16" aria-hidden="true" />
      </button>
    </div>
    <!-- The counts and the two buttons on one line where they fit, the buttons under them where they
         do not (a phone). One value per language: its separators and parentheses are translated
         with the counts. -->
    <div class="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
      <p class="small m-0 text-secondary" data-testid="catchup-counts">
        {{
          t('room.catchup_counts', {
            rounds: summary.rounds,
            speeches: t('room.speeches', { n: summary.speeches }),
            claims: summary.claims,
            detail: summary.claims
              ? t('room.catchup_claim_states', {
                open: t('claim.filter_open'),
                openN: summary.open,
                contested: t('claim.filter_contested'),
                contestedN: summary.contested,
                unanswered: t('claim.filter_unanswered'),
                unansweredN: summary.unanswered,
              })
              : '',
            messages: t('room.catchup_messages', { n: summary.messages }),
          })
        }}
      </p>
      <div class="flex flex-wrap gap-2">
        <button type="button" class="btn btn-small" data-testid="catchup-read-start" @click="emit('readStart')">
          {{ t('room.catchup_read_start') }}
        </button>
        <button type="button" class="btn btn-small" data-testid="catchup-show-attacked" @click="emit('showAttacked')">
          {{ t('room.catchup_show_attacked') }}
        </button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.catchup {
  padding: 12px 16px;
  background: var(--ds-bg-surface);
  border: 2px solid var(--ds-border-strong);
  box-shadow: var(--ds-shadow-small);
}
</style>
