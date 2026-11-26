<script lang="ts">
/** The containers the room's skip links name, by the id Room.vue writes on each. One room is on
 * screen at a time. */
export const SKIP_TARGETS = {
  stream: 'room-stream',
  ledger: 'room-ledger',
  dock: 'room-dock',
} as const
export type SkipPart = keyof typeof SKIP_TARGETS
</script>

<script setup lang="ts">
// The room's skip links: from its first stops to the stream, the ledger and the message box, past
// the controls of a long transcript and of the ledger (ADWEB-5). Each link names the container of
// its part, which takes the focus (tabindex="-1"), so the next Tab starts inside it. Where one
// column is shown at a time (roomLink.ts), a link opens the column it names first: a hidden column
// takes neither the focus nor the eye.
import { nextTick } from 'vue'
import { useI18n } from 'vue-i18n'

const PARTS: SkipPart[] = ['stream', 'ledger', 'dock']

const props = defineProps<{
  /** Whether one column is shown at a time (roomLink.ts): a link then opens the column it names first. */
  oneColumn: boolean
  /** Opens the ledger, on the tab it was last on, and the stream. */
  toLedger: () => void
  toStream: () => void
}>()
const { t } = useI18n()

async function skip(part: SkipPart) {
  if (props.oneColumn) {
    if (part === 'ledger') props.toLedger()
    else props.toStream() // the stream; the message box goes with it
  }
  await nextTick() // the column is shown before it takes the focus
  document.getElementById(SKIP_TARGETS[part])?.focus()
}
</script>

<template>
  <nav class="skip-links" :aria-label="t('room.skip_links')">
    <a
      v-for="part in PARTS"
      :key="part"
      :href="`#${SKIP_TARGETS[part]}`"
      class="skip-link"
      @click.prevent="skip(part)"
    >{{ t(`room.skip_${part}`) }}</a>
  </nav>
</template>
