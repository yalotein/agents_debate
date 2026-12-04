<script setup lang="ts">
// The current-speaker card (design 32 section 7.5, DUI-07, ruling 35 A8): the seat with the turn,
// its phase, the time used of its limit with a bar (the time left in the last minute, ENDING in
// the last 30 seconds, TIME once the time is up), and the next two speakers. Between turns, paused,
// starting and judging it says so, and a queued debate says why it waits; at the end it becomes
// the end strip with the report link.
import { storeToRefs } from 'pinia'
import { computed, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { SeatOut } from '../../api/debates'
import SeatLine from '../../components/SeatLine.vue'
import { useRoom } from '../../stores/room'
import { meaning } from '../../ui/meaning'
import { duration, timeMark, turnClock, type Turn } from './live'
import { SNAPSHOT_MS } from './stream'

const props = defineProps<{ turn: Turn | null; next: SeatOut[]; judging: boolean; letters: Map<string, string>; now: number; pausedBy: string }>()
const { t, te } = useI18n()
const room = useRoom()
const { debate, progress, ended, full, signedOut } = storeToRefs(room)
const clock = computed(() => (props.turn ? turnClock(props.turn, progress.value, props.now) : null))
const left = computed(() => (clock.value ? clock.value.limit - clock.value.used : null))
const ending = computed(() => Boolean(left.value !== null && left.value <= 30))
// The turn's time is up: the clock stops at the limit, so nothing is left of it (I-085). From then
// on the strip reads "Time" in the warning colour, in place of the time left and of "Ending".
const up = computed(() => left.value !== null && left.value <= 0)
/** The mark the timer says of itself: `timeMark`'s, then the end (0), once the time is up. */
const markOf = (left: number | null): number | null => (left !== null && left <= 0 ? 0 : timeMark(left))
// The timer is no live region (design 34): it says of itself once at each mark of the turn's last
// minute, a minute left, ten seconds and the end, and keeps quiet the rest of the time (ADWEB-10,
// I-085). The words are for a mark the strip saw crossed. A turn's first shown time left is no
// news, whatever it is and whether the strip was mounted with the turn or the turn came to it
// later (a stream back after a drop, a catch-up): no turn starts inside its last minute (ADWEB-21,
// ADFIX-2-3). A tick that crosses the ten seconds and the end together says the end alone.
const said = ref<number | null>(null)
const announcement = ref('')
watch([() => props.turn?.turnId, left], ([turn, now], [was, before]) => {
  if (turn !== was) { // another turn, or the timer shown again: it starts unspoken
    said.value = null
    announcement.value = ''
    return
  }
  const mark = markOf(now)
  if (mark === null || mark === markOf(before)) return
  if (said.value !== null && said.value <= mark) return
  said.value = mark
  announcement.value =
    mark === 60 ? t('room.time_left_minute') : mark === 10 ? t('room.time_left_ten') : t('room.time_up')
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
// What a queued debate waits for (design 32 section 7.4, the row "Start the debate"; I-088): the debate's
// own `waitingFor` says it, read with its status. The cap comes first: a debate waiting behind two
// running ones of its workspace is not waiting for a runner.
const waiting = computed(() =>
  debate.value?.waitingFor === 'workspace_running_cap' ? t('room.waiting_cap') : t('room.waiting_runner'),
)
// Why a queued debate waits is the state of its workspace's other debates, and they write no event of
// this one (the claim leaves a debate at its cap with no event, migration 0009): a place freed, or
// taken, changes the line with nothing on the stream to say so. While the debate waits, the strip has
// the store read the debate again as often as a full room refreshes its snapshot, while the page is
// seen; a runner that takes the debate is its own `debate.started`, which the store reads again already.
let again: ReturnType<typeof setInterval> | undefined
watch(
  [() => debate.value?.status, full, signedOut],
  ([status, isFull, signedOutNow]) => {
    clearInterval(again)
    again = status === 'queued' && !isFull && !signedOutNow
      ? setInterval(() => document.visibilityState === 'visible' && void room.refresh(), SNAPSHOT_MS)
      : undefined
  },
  { immediate: true },
)
onUnmounted(() => clearInterval(again))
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
        <span v-if="up" class="label soon" data-testid="time-up">{{ t('room.time_up_label') }}</span>
        <span v-else-if="left !== null && left <= 60" class="label" :class="{ soon: left <= 10 }">{{ t('room.time_left', { time: duration(left) }) }}</span>
        <span v-if="ending && !up" class="label inline-flex items-center gap-1"><component :is="meaning.warning" :size="14" aria-hidden="true" />{{ t('room.ending') }}</span>
      </span>
    </template>
    <template v-else-if="judging">
      <component :is="meaning.judge" :size="20" aria-hidden="true" />
      <span>{{ t('room.judging', { name: next[0]?.name ?? '' }) }}</span>
    </template>
    <span v-else>{{ debate?.status === 'queued' ? waiting : t('room.between_turns') }}</span>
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
