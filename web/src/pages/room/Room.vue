<script setup lang="ts">
// The debate room (design 32 section 7.5): many people in different places watch one debate, see who
// has the turn and step in by their role. The room bar, the current-speaker card, the stream with
// round dividers and claim filtering, the live Ledger panel (Claims, Evidence, Questions, People,
// Memory slot), and the composer or the human seat's editor.
import { storeToRefs } from 'pinia'
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { debates_pause, debates_resume, debates_stop } from '../../api/debates'
import ConfirmDialog from '../../components/ConfirmDialog.vue'
import CopyButton from '../../components/CopyButton.vue'
import ErrorBlock from '../../components/ErrorBlock.vue'
import Skeleton from '../../components/Skeleton.vue'
import StatusBadge from '../../components/StatusBadge.vue'
import { roomObligations } from '../../components/ledgerLive'
import { speechesForClaim, type ViewClaim } from '../../components/ledgerModel'
import { online } from '../../online'
import { prefs } from '../../prefs'
import { useRoom } from '../../stores/room'
import { useSession } from '../../stores/session'
import { meaning } from '../../ui/meaning'
import { transcript } from '../report/record'
import Transcript from '../report/Transcript.vue'
import { letter } from '../setup/plan'
import Composer, { type ComposerPrefill } from './Composer.vue'
import LedgerPanel, { type SideTab } from './LedgerPanel.vue'
import { duration, messageStates, nextSpeakers, openTurn, roundsOf, runSeconds, stageRail } from './live'
import MemoryTab from './MemoryTab.vue'
import People from './People.vue'
import HumanTurnForm from './HumanTurnForm.vue'
import TurnStrip from './TurnStrip.vue'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const room = useRoom()
const session = useSession()
const { debate, parentDebate, events, ledger, presence, connection, attempt, full, signedOut, error, pending, asked, ended } = storeToRefs(room)
const { me, workspaces } = storeToRefs(session)
const ws = computed(() => String(route.params.ws))
const id = computed(() => String(route.params.id))
const base = computed(() => `/w/${encodeURIComponent(ws.value)}/debates/${id.value}`)
const link = computed(() => `${window.location.origin}${base.value}`)
const now = ref(Date.now())
const tick = setInterval(() => (now.value = Date.now()), 1000)
const panel = ref<'stream' | 'ledger'>('stream')
const sideTab = ref<SideTab>('claims')
const selectedClaim = ref<ViewClaim | null>(null)
const prefill = ref<ComposerPrefill | null>(null)
const stopping = ref(false)
const unseen = ref(0)

const host = computed(() => {
  const role = workspaces.value?.find((item) => item.workspaceId === ws.value)?.role
  return Boolean(debate.value && (debate.value.createdBy === me.value?.userId || role === 'owner'))
})
const locked = computed(() => connection.value !== 'connected' || !online.value)
const canAsk = computed(() => {
  if (ended.value || locked.value) return false
  const policy = (debate.value?.config as { interventions?: string } | undefined)?.interventions
  return policy !== 'hosts' || host.value
})
const letters = computed(() => {
  const debaters = (debate.value?.seats ?? []).filter((seat) => seat.stance !== 'judge')
  return new Map(debaters.map((seat, i) => [seat.id, letter(i)]))
})
const seatIdByLetter = computed(() => new Map([...letters.value.entries()].map(([sid, l]) => [l, sid])))
const entries = computed(() => (debate.value ? transcript(debate.value, events.value) : []))
const states = computed(() => messageStates(events.value))
const turn = computed(() => (debate.value && !ended.value ? openTurn(debate.value, events.value) : null))
const next = computed(() => (debate.value ? nextSpeakers(debate.value, events.value, turn.value) : []))
const obligations = computed(() => roomObligations(turn.value, next.value, ledger.value, events.value, letters.value))
const currentDuties = computed(() => obligations.value.find((o) => o.current)?.items ?? [])
const claimFilter = computed(() =>
  selectedClaim.value
    ? { label: selectedClaim.value.label, seqs: speechesForClaim(entries.value, selectedClaim.value, seatIdByLetter.value) }
    : null,
)
const judging = computed(() => debate.value?.status === 'running' && !turn.value && next.value[0]?.stance === 'judge' && events.value.some((e) => e.type === 'round.started' && e.round === roundsOf(debate.value!)))
const rail = computed(() => (debate.value ? stageRail(debate.value, events.value, judging.value) : []))
const elapsed = computed(() => (debate.value ? runSeconds(debate.value, events.value, now.value) : 0))
const pausedBy = computed(() => {
  const last = [...events.value].reverse().find((e) => e.type === 'control.paused')
  return last?.actor.kind === 'user' ? room.nameOf(last.actor.id) : ''
})
const mine = computed(() => turn.value?.seat.kind === 'human' && turn.value.seat.userId === me.value?.userId)
const asking = computed(() => (asked.value && !asked.value.error ? asked.value.verb : null))
const askedError = computed(() => (asked.value?.error?.code === 'NO_CONFIRMATION' ? t('room.no_confirmation') : (asked.value?.error ?? null)))

function openPeople() {
  sideTab.value = 'people'
  panel.value = 'ledger'
}

function selectClaim(claim: ViewClaim) {
  if (selectedClaim.value?.label === claim.label) {
    selectedClaim.value = null
    return
  }
  selectedClaim.value = claim
  panel.value = 'stream'
  const seqs = speechesForClaim(entries.value, claim, seatIdByLetter.value)
  const first = [...seqs].sort((a, b) => a - b)[0]
  if (first != null) nextTick(() => document.getElementById(`s${first}`)?.scrollIntoView?.({ block: 'nearest' }))
}

function askClaim(claim: ViewClaim) {
  const target = claim.seatId ?? seatIdByLetter.value.get(claim.seat) ?? ''
  prefill.value = {
    kind: target ? 'question' : 'comment',
    target,
    text: `${claim.label}: `,
    nonce: Date.now(),
  }
}

async function open() {
  selectedClaim.value = null
  const known = await session.loadWorkspaces().catch(() => null)
  if (known && !known.some((item) => item.workspaceId === ws.value)) return router.replace('/not-found')
  await room.open(ws.value, id.value)
  const found = debate.value
  if (error.value?.code === 'NOT_FOUND') return router.replace('/not-found')
  if (found?.status === 'draft') return router.replace(`${base.value}/setup/review`)
  if (found && ended.value) return router.replace(`${base.value}/report`)
  await nextTick()
  if (prefs.follow) window.scrollTo({ top: document.body.scrollHeight }) // open at the live end, following it
}

const atBottom = () => window.innerHeight + window.scrollY >= document.body.scrollHeight - 120
watch(() => entries.value.length + pending.value.length, async (count, before) => {
  if (!before) return
  if (!atBottom()) {
    unseen.value += Math.max(0, count - before) // the follow rule: nothing moves a reader who scrolled up
    return
  }
  await nextTick()
  window.scrollTo({ top: document.body.scrollHeight })
})
function jump() {
  unseen.value = 0
  window.scrollTo({ top: document.body.scrollHeight })
}
const seen = () => atBottom() && (unseen.value = 0)
window.addEventListener('scroll', seen, { passive: true })

watch(id, open, { immediate: true })
watch(signedOut, (value) => value && router.replace({ path: '/signin', query: { next: route.fullPath } }))
onBeforeUnmount(() => {
  clearInterval(tick)
  window.removeEventListener('scroll', seen)
  room.leave()
})

const pause = () => room.control('pause', () => debates_pause(ws.value, id.value))
const resume = () => room.control('resume', () => debates_resume(ws.value, id.value))
const stop = () => room.control('stop', () => debates_stop(ws.value, id.value))
</script>

<template>
  <nav class="small mb-2" :aria-label="t('report.breadcrumb')">
    <RouterLink :to="`/w/${encodeURIComponent(ws)}`" class="inline-flex items-center gap-1">
      <component :is="meaning.back" :size="14" aria-hidden="true" />{{ t('page.debates.title') }}
    </RouterLink>
  </nav>
  <ErrorBlock v-if="error" :error="error" retry @retry="open" />
  <Skeleton v-if="!debate && !error" :rows="6" @retry="open" />
  <template v-else-if="debate">
    <header class="bar">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <h1 class="topic w-full min-w-0 md:w-auto md:flex-1" :title="debate.topic">{{ debate.title || debate.topic }}</h1>
        <div class="flex flex-wrap items-center gap-2">
          <CopyButton :text="link" small />
          <template v-if="host && !ended">
            <button v-if="debate.status === 'paused'" type="button" class="btn" :disabled="locked || Boolean(asking)" @click="resume">
              {{ asking === 'resume' ? t('room.resuming') : t('room.resume') }}
            </button>
            <button v-else type="button" class="btn" :disabled="locked || Boolean(asking)" @click="pause">
              <component :is="meaning.status_paused" :size="16" aria-hidden="true" />{{ asking === 'pause' ? t('room.pausing') : t('room.pause') }}
            </button>
            <button type="button" class="btn btn-danger" :disabled="locked || Boolean(asking)" @click="stopping = true">
              <component :is="meaning.status_stopped" :size="16" aria-hidden="true" />{{ asking === 'stop' ? t('room.stopping') : t('room.stop') }}
            </button>
          </template>
        </div>
      </div>
      <div class="mt-2 flex flex-wrap items-center gap-x-4 gap-y-2">
        <StatusBadge :status="debate.status" />
        <span class="label">{{ t('room.language', { lang: t(`debate.language_${debate.language ?? 'en'}`) }) }}</span>
        <ol class="rail" :aria-label="t('room.stages')">
          <li v-for="step in rail" :key="step.stage" class="label" :class="step.state" :aria-current="step.state === 'current' ? 'step' : undefined">
            <component :is="meaning.success" v-if="step.state === 'done'" :size="12" aria-hidden="true" />
            {{ step.stage === 'judge' ? t('debate.stance_judge') : t(`debate.stage_${step.stage}`) }}
          </li>
        </ol>
        <span class="label">{{ t('room.round', { n: debate.round || 0, max: roundsOf(debate) }) }}</span>
        <span class="mono" :title="t('room.elapsed')">{{ duration(elapsed, true) }}</span>
        <span class="label inline-flex items-center gap-1" data-testid="connection">
          <component :is="connection === 'offline' ? meaning.offline : meaning.status_running" :size="14" aria-hidden="true" />
          {{ connection === 'reconnecting' ? t('room.conn_reconnecting', { n: attempt }) : t(`room.conn_${connection}`) }}
        </span>
        <button type="button" class="link label" @click="openPeople">{{ t('room.here', { n: presence.length }) }}</button>
      </div>
      <p v-if="debate.fromDebateId" class="small m-0 mt-2 flex flex-wrap items-center gap-1" data-testid="room-lineage">
        <component :is="meaning.followUp" :size="14" aria-hidden="true" />
        <span class="text-secondary">{{ t('report.follow_up_of') }}</span>
        <RouterLink :to="`/w/${encodeURIComponent(ws)}/debates/${debate.fromDebateId}/report`">
          {{ parentDebate?.title || parentDebate?.topic || debate.fromDebateId }}
        </RouterLink>
      </p>
      <ErrorBlock v-if="askedError" class="mt-2" :error="askedError" />
    </header>
    <div v-if="full" class="notice mb-4" role="status">
      <component :is="meaning.warning" :size="20" aria-hidden="true" />{{ t('room.full') }}
    </div>
    <div v-if="connection !== 'connected' && room.lostAt" class="notice mb-4" role="status">
      <component :is="meaning.offline" :size="20" aria-hidden="true" />{{ t('room.lost', { time: room.lostAt.toLocaleTimeString() }) }}
    </div>
    <div class="sticky-strip mb-4">
      <TurnStrip :turn="turn" :next="next" :judging="judging" :letters="letters" :now="now" :paused-by="pausedBy" />
    </div>
    <div class="segmented switch mb-4" role="group" :aria-label="t('room.panels')">
      <button type="button" :aria-pressed="panel === 'stream'" @click="panel = 'stream'">{{ t('room.stream') }}</button>
      <button type="button" :aria-pressed="panel === 'ledger'" @click="panel = 'ledger'">{{ t('ledger.panel_label') }}</button>
    </div>
    <div class="layout">
      <section class="stream-col" :class="{ hidden_small: panel !== 'stream' }" :aria-label="t('room.stream')">
        <p v-if="!entries.length" class="text-secondary">{{ t('room.waiting_first', { name: next[0]?.name ?? '' }) }}</p>
        <Transcript
          :entries="entries"
          :letters="letters"
          :seats="debate.seats"
          :states="states"
          :claim-filter="claimFilter"
          :lang="debate.language"
          @clear-claim="selectedClaim = null"
        />
        <div v-if="turn" class="turn-block mt-4" :class="`rail-${turn.seat.stance}`">
          <span class="label">{{ t('room.speaking', { name: turn.seat.name }) }}</span>
          <p v-if="currentDuties.length" class="small m-0 mt-1">
            <span class="label mr-1">{{ t('ledger.must_answer') }}:</span>
            <span class="mono">{{ currentDuties.map((d) => `${d.label} (${d.by})`).join(', ') }}</span>
          </p>
        </div>
        <ol class="mt-4 flex flex-col gap-3">
          <li v-for="item in pending" :key="item.key" class="sending">
            <p class="label mb-1">{{ item.error ? t('room.not_sent') : t('room.sending') }}</p>
            <p class="prose">{{ item.body.text }}</p>
            <div v-if="item.error" class="mt-2 flex gap-2">
              <ErrorBlock :error="item.error" />
              <button type="button" class="btn btn-small" :disabled="locked" @click="room.send(item)">{{ t('common.retry') }}</button>
              <button type="button" class="btn btn-small" @click="room.discard(item.key)">{{ t('room.discard') }}</button>
            </div>
          </li>
        </ol>
        <button v-if="unseen" type="button" class="btn jump" @click="jump">{{ t('room.jump', { n: unseen }) }}</button>
      </section>
      <aside class="ledger-col" :class="{ hidden_small: panel !== 'ledger' }">
        <LedgerPanel
          v-model:tab="sideTab"
          :turn="turn"
          :next="next"
          :letters="letters"
          :selected-claim="selectedClaim?.label ?? null"
          :can-ask="canAsk"
          @select-claim="selectClaim"
          @ask-claim="askClaim"
        >
          <template #people>
            <People :turn="turn" :letters="letters" :locked="locked" />
          </template>
          <template #memory>
            <MemoryTab :ws="ws" :debate="debate" :events="events" :names="room.names" :host="host" :ended="ended" />
          </template>
        </LedgerPanel>
      </aside>
    </div>
    <div class="dock">
      <HumanTurnForm v-if="mine && turn" :turn="turn" :locked="locked" :letters="letters" />
      <Composer v-else :host="host" :locked="locked" :letters="letters" :prefill="prefill" />
    </div>
    <ConfirmDialog
      v-model:open="stopping" :title="t('room.stop_title')" :text="t('room.stop_text')"
      :action="t('room.stop')" :icon="meaning.status_stopped" :run="stop"
    />
  </template>
</template>

<style scoped>
.bar { padding-bottom: 12px; margin-bottom: 12px; border-bottom: 2px solid var(--ds-border); }
.topic { font-size: 20px; line-height: 28px; overflow-wrap: anywhere; }
.rail { display: flex; flex-wrap: wrap; gap: 4px; list-style: none; margin: 0; padding: 0; }
.rail li { display: inline-flex; align-items: center; gap: 4px; padding: 0 6px; border: 2px solid transparent; }
.rail .done { color: var(--ds-text-secondary); }
.rail .later { color: var(--ds-text-muted); }
.rail .current { border-color: var(--ds-text-primary); color: var(--ds-text-primary); }
.notice { display: flex; gap: 8px; align-items: center; padding: 12px 16px; border: 2px solid var(--ds-warning); }
.sticky-strip { position: sticky; top: 0; z-index: 10; background: var(--ds-bg); }
.layout { display: grid; gap: 24px; grid-template-columns: minmax(0, 1fr); }
.switch { display: inline-flex; }
@media (min-width: 1024px) {
  .layout { grid-template-columns: minmax(0, 1fr) 360px; }
  .switch { display: none; }
}
@media (min-width: 1280px) {
  .layout { grid-template-columns: minmax(0, 1fr) 440px; }
}
@media (max-width: 1023px) {
  .hidden_small { display: none; }
}
.turn-block { padding: 12px 16px; border: 2px solid var(--ds-accent); background: var(--ds-accent-muted); }
.rail-support { border-left: 6px solid var(--ds-stance-support); }
.sending { padding: 12px 16px; border: 2px dashed var(--ds-border-strong); }
.jump { position: sticky; bottom: 200px; float: right; }
.dock { position: sticky; bottom: 0; z-index: 10; margin-top: 16px; padding-bottom: 8px; background: var(--ds-bg); }
@media (max-width: 768px) {
  .dock { bottom: 58px; } /* above the bottom bar */
}
</style>
