<script setup lang="ts">
// The current-speaker card (design 32 section 7.5, DUI-07, ruling 35 A8): the seat with the turn,
// its phase, the time used of its limit with a bar (the time left in the last minute, ENDING in
// the last 30 seconds), and the next two speakers. Between turns, paused, starting and judging it
// says so; at the end it becomes the end strip with the report link.
import { storeToRefs } from 'pinia'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { SeatOut } from '../../api/debates'
import SeatLine from '../../components/SeatLine.vue'
import { useRoom } from '../../stores/room'
import { meaning } from '../../ui/meaning'
import { duration, timeMark, turnClock, type Turn } from './live'

const props = defineProps<{ turn: Turn | null; next: SeatOut[]; judging: boolean; letters: Map<string, string>; now: number; pausedBy: string }>()
const { t, te } = useI18n()
const room = useRoom()
const { debate, progress, ended } = storeToRefs(room)
const clock = computed(() => (props.turn ? turnClock(props.turn, progress.value, props.now) : null))
const left = computed(() => (clock.value ? clock.value.limit - clock.value.used : null))
const ending = computed(() => Boolean(left.value !== null && left.value <= 30))
// The timer is no live region (design 34): it says of itself once at each mark of the turn's last
// minute, a minute left and ten seconds, and keeps quiet the rest of the time (ADWEB-10). The words
// are for a mark the strip saw crossed. A turn's first shown time left is no news, whatever it is
// and whether the strip was mounted with the turn or the turn came to it later (a stream back
// after a drop, a catch-up): no turn starts inside its last minute (ADWEB-21, ADFIX-2-3).
const said = ref<60 | 10 | null>(null)
const announcement = ref('')
watch([() => props.turn?.turnId, left], ([turn, now], [was, before]) => {
  if (turn !== was) { // another turn, or the timer shown again: it starts unspoken
    said.value = null
    announcement.value = ''
    return
  }
  const mark = timeMark(now)
  if (mark === null || mark === timeMark(before)) return
  if (said.value !== null && said.value <= mark) return
  said.value = mark
  announcement.value = mark === 60 ? t('room.time_left_minute') : t('room.time_left_ten')
})
const phase = computed(() => {
  const turn = props.turn
  if (!turn) return ''
  if (turn.offered) return turn.seat.kind === 'human' ? t('room.waiting_for', { name: turn.seat.name }) : t('room.phase_offered')
  return progress.value?.turnId === turn.turnId && progress.value.phase === 'searching' ? t('room.phase_searching') : t('room.phase_writing')
})
const outcome = computed(() => {
  const code = debate.value?.statusReason
  return code && te(`report.ended_${code}`) ? t(`report.ended_${code}`) : t(`debate.status_${debate.value?.status ?? 'completed'}`)
})
const base = computed(() => `/w/${encodeURIComponent(room.ws)}/debates/${room.id}`)
</script>

<template>
  <section class="strip" :class="{ live: turn }" :aria-label="t('room.turn')">
    <template v-if="ended">
      <component :is="meaning.status_completed" :size="20" aria-hidden="true" />
      <span class="flex-1">{{ outcome }}</span>
      <RouterLink :to="`${base}/report`" class="btn btn-primary">{{ t('room.read_report') }}</RouterLink>
    </template>
    <template v-else-if="debate?.status === 'paused'">
      <component :is="meaning.status_paused" :size="20" aria-hidden="true" />
      <span>{{ pausedBy ? t('room.paused_by', { name: pausedBy }) : t('debate.status_paused') }}</span>
      <span v-if="next[0]" class="text-secondary">{{ t('room.speaks_next', { name: next[0].name }) }}</span>
    </template>
    <template v-else-if="turn && clock">
      <span class="inline-flex flex-wrap items-center gap-x-4 gap-y-2" aria-live="polite">
        <span class="label">{{ t('room.turn') }}</span>
        <SeatLine :seat="turn.seat" :letter="letters.get(turn.seat.id)" />
        <span class="label">{{ phase }}</span>
      </span>
      <span class="timer">
        <span class="mono">{{ duration(clock.used) }} / {{ duration(clock.limit) }}</span>
        <span class="bar" role="progressbar" :aria-valuenow="clock.used" aria-valuemin="0" :aria-valuemax="clock.limit" :aria-label="t('room.time_used')">
          <span :style="{ width: `${(100 * clock.used) / clock.limit}%` }" />
        </span>
        <span v-if="left !== null && left <= 60" class="label" :class="{ soon: left <= 10 }">{{ t('room.time_left', { time: duration(left) }) }}</span>
        <span v-if="ending" class="label inline-flex items-center gap-1"><component :is="meaning.warning" :size="14" aria-hidden="true" />{{ t('room.ending') }}</span>
      </span>
    </template>
    <template v-else-if="judging">
      <component :is="meaning.judge" :size="20" aria-hidden="true" />
      <span>{{ t('room.judging', { name: next[0]?.name ?? '' }) }}</span>
    </template>
    <span v-else>{{ debate?.status === 'queued' ? t('room.waiting_runner') : t('room.between_turns') }}</span>
    <span class="sr-only" aria-live="polite" data-testid="timer-said">{{ announcement }}</span>
    <span v-if="!ended && next.length && !judging" class="next small" data-testid="next-speakers">
      <span class="label">{{ t('room.next') }}</span>
      <span class="name">{{ next.map((seat) => `${letters.get(seat.id) ?? ''} ${seat.name}`).join(', ') }}</span>
    </span>
  </section>
</template>

<style scoped>
.strip {
  display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px; padding: 12px 16px;
  background: var(--ds-bg-surface); border: 2px solid var(--ds-border);
}
.strip.live { border-color: var(--ds-accent); }
.timer { display: inline-flex; align-items: center; gap: 8px; }
.soon { color: var(--ds-warning); }
.bar { display: inline-block; width: 120px; height: 8px; border: 2px solid var(--ds-border-strong); }
.bar > span { display: block; height: 100%; background: var(--ds-accent); }
.next { margin-left: auto; display: inline-flex; flex-wrap: wrap; gap: 4px; align-items: baseline; }
.name { font-weight: 700; overflow-wrap: anywhere; }
</style>
