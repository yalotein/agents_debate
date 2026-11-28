<script setup lang="ts">
// The People panel (design 32 section 7.5, design 34 section 9.7): the seats in stance order with
// their state and speeches made, a human seat's holder as here or away and a connected agent's last
// poll, "Take this seat" on an open human seat and "Leave the seat" on one's own (confirmed by
// event, 9.5); then the judge and everyone watching, more than 30 folded. Names are other people's
// text: interpolated, never HTML.
import { storeToRefs } from 'pinia'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ApiError } from '../../api/client'
import { seats_assign, seats_release, type SeatOut } from '../../api/debates'
import ErrorBlock from '../../components/ErrorBlock.vue'
import SeatLine from '../../components/SeatLine.vue'
import { absolute, when } from '../../format'
import { serverTime } from '../../serverClock'
import { useRoom } from '../../stores/room'
import { useSession } from '../../stores/session'
import { mutedSeats, type Turn } from './live'

const props = defineProps<{ turn: Turn | null; letters: Map<string, string>; locked: boolean; now?: number }>()
const { t } = useI18n()
const room = useRoom()
const { debate, events, presence, agentSeen, ended } = storeToRefs(room)
const { me } = storeToRefs(useSession())
const busy = ref('')
const error = ref<ApiError | null>(null)
const RANK = { support: 0, oppose: 1, neutral: 2, judge: 3 }
const seats = computed(() => [...(debate.value?.seats ?? [])].sort((a, b) => RANK[a.stance] - RANK[b.stance] || a.position - b.position))
const here = computed(() => new Set(presence.value.map((p) => p.userId)))
const muted = computed(() => mutedSeats(events.value))
const spoke = computed(() => {
  const count = new Map<string, number>()
  for (const e of events.value) if (e.type === 'speech.accepted' && e.seatId) count.set(e.seatId, (count.get(e.seatId) ?? 0) + 1)
  return count
})
const shown = computed(() => presence.value.slice(0, 30))

/** A connected agent's last poll of `turns.next`, from `agents.list`, by the agent's id (the
 * seat's `agent` is its name); blank until that is known. */
const lastSeen = (seat: SeatOut): string | null => (seat.kind === 'connected' && seat.agentId ? (agentSeen.value.get(seat.agentId) ?? null) : null)
/** That last poll in relative words, against the server's clock: `lastSeenAt` is the server's time,
 * and the browser's own clock may stand minutes from it (`serverClock.ts`; I-080). */
const seenAgo = (at: string) => when(at, serverTime(props.now ?? Date.now()))

function state(seat: SeatOut): string {
  if (props.turn?.seat.id === seat.id) return props.turn.offered ? t('room.state_offered') : t('room.state_turn')
  if (muted.value.has(seat.id)) return t('room.state_muted')
  return t('room.state_waiting')
}

async function take(seat: SeatOut, release: boolean) {
  busy.value = seat.id
  error.value = null
  try {
    if (release) await seats_release(room.ws, room.id, seat.id)
    else await seats_assign(room.ws, room.id, seat.id, me.value?.userId as string)
    await room.refresh()
  } catch (caught) {
    room.handleAuthError(caught)
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  } finally {
    busy.value = ''
  }
}
</script>

<template>
  <section :aria-label="t('room.people')">
    <ErrorBlock v-if="error" :error="error" />
    <h2 class="label mb-2">{{ t('room.seats') }}</h2>
    <ul class="rows mb-6">
      <li v-for="seat in seats" :key="seat.id" class="row" :data-testid="`seat-${seat.name}`">
        <div class="flex min-w-0 flex-1 flex-col gap-1">
          <SeatLine :seat="seat" :letter="letters.get(seat.id)" />
          <span class="small text-secondary">
            <span class="label">{{ state(seat) }}</span>
            <template v-if="seat.stance !== 'judge'"> - {{ t('room.speeches', { n: spoke.get(seat.id) ?? 0 }) }}</template>
            <template v-if="seat.kind === 'human' && seat.userId">
              - {{ room.nameOf(seat.userId) }} ({{ here.has(seat.userId) ? t('room.here_word') : t('room.away') }})
            </template>
            <template v-else-if="seat.kind === 'human'"> - {{ t('room.open_seat') }}</template>
            <template v-else-if="lastSeen(seat)">
              - <time :datetime="lastSeen(seat)!" :title="absolute(lastSeen(seat)!)" data-testid="seat-last-seen">{{ t('room.seat_last_seen', { when: seenAgo(lastSeen(seat)!) }) }}</time>
            </template>
          </span>
        </div>
        <template v-if="seat.kind === 'human' && !ended">
          <button v-if="!seat.userId" type="button" class="btn btn-small" :disabled="locked || busy === seat.id" @click="take(seat, false)">
            {{ t('room.take_seat') }}
          </button>
          <button v-else-if="seat.userId === me?.userId" type="button" class="btn btn-small" :disabled="locked || busy === seat.id" @click="take(seat, true)">
            {{ t('room.leave_seat') }}
          </button>
        </template>
      </li>
    </ul>
    <h2 class="label mb-2">{{ t('room.watching', { n: presence.length }) }}</h2>
    <ul class="flex flex-col gap-1" data-testid="watching">
      <li v-for="person in shown" :key="person.userId" class="flex items-center gap-2">
        <span class="name">{{ person.name }}</span>
        <span v-if="person.role === 'host'" class="badge label">{{ t('room.host') }}</span>
      </li>
      <li v-if="presence.length > shown.length" class="text-secondary">{{ t('room.and_more', { n: presence.length - shown.length }) }}</li>
    </ul>
  </section>
</template>

<style scoped>
.name { font-weight: 700; overflow-wrap: anywhere; }
</style>
