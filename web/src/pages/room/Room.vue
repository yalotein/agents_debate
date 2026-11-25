<script setup lang="ts">
// The debate room (design 32 section 7.5): many people in different places watch one debate, see who
// has the turn and step in by their role. The room bar, the turn strip, the stream with round
// dividers, a claim filter, "Messages only" and speech permalinks, the catch-up card of a late
// joiner, the live Ledger panel (Claims, Evidence, Questions, People, Memory), and the composer or
// the human seat's editor. Controls are confirmed by their event, never optimistic. What the room
// has open and has selected is in its link (design 30 line 183): `?view=` names the open panel,
// `?claim=`, `?source=` and `?question=` the selected claim, source and question.
//
// Two layouts (columnLayout.ts, which says where each holds). In the column layout the room is a
// column as high as the viewport under the app bar: the bar, the turn strip and the composer stay
// where they are, and the band between them is the one that scrolls (issue I-046). Below that the
// page scrolls, with the strip and the composer sticky. The room opens at the live end and follows it in whichever scrolls (follow.ts).
import { storeToRefs } from 'pinia'
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { debates_pause, debates_resume, debates_stop, type Status } from '../../api/debates'
import ConfirmDialog from '../../components/ConfirmDialog.vue'
import CopyButton from '../../components/CopyButton.vue'
import ErrorBlock from '../../components/ErrorBlock.vue'
import Skeleton from '../../components/Skeleton.vue'
import StatusBadge from '../../components/StatusBadge.vue'
import { roomObligations, viewFromLedger } from '../../components/ledgerLive'
import type { ViewClaim } from '../../components/ledgerModel'
import { online } from '../../online'
import { prefs } from '../../prefs'
import { named, reportTab } from '../../sharedLink'
import { useRoom } from '../../stores/room'
import { useSession } from '../../stores/session'
import { meaning } from '../../ui/meaning'
import { fileName, toMarkdown, transcript } from '../report/record'
import Transcript from '../report/Transcript.vue'
import { letter } from '../setup/plan'
import CatchUpCard from './CatchUpCard.vue'
import { catchUp } from './catchUp'
import Composer, { type ComposerPrefill } from './Composer.vue'
import LedgerPanel from './LedgerPanel.vue'
import { useBandFloor, useColumnHeight, useColumnLayout } from './columnLayout'
import { useFollowing } from './follow'
import { duration, messageStates, nextSpeakers, openTurn, roundsOf, runSeconds, stageRail } from './live'
import MemoryTab from './MemoryTab.vue'
import People from './People.vue'
import HumanTurnForm from './HumanTurnForm.vue'
import { useRoomLink } from './roomLink'
import RoomMenu from './RoomMenu.vue'
import RoomSignInDialog from './RoomSignInDialog.vue'
import TurnStrip from './TurnStrip.vue'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const room = useRoom()
const session = useSession()
const {
  debate, parentDebate, events, ledger, presence, connection, attempt, restored, full, signedOut,
  error, denied, pending, asked, joinedHistory, joinedElapsed, ended,
} = storeToRefs(room)
const { me, workspaces } = storeToRefs(session)
const ws = computed(() => String(route.params.ws))
const id = computed(() => String(route.params.id))
const base = computed(() => `/w/${encodeURIComponent(ws.value)}/debates/${id.value}`)
// The debate's one link (design 30 section 1), with what the room's link names: it opens the room,
// or the report once the debate has ended, as this reader sees it.
const link = computed(() => `${window.location.origin}${base.value}${route.fullPath.slice(route.path.length)}`)
const now = ref(Date.now())
const tick = setInterval(() => (now.value = Date.now()), 1000)
const prefill = ref<ComposerPrefill | null>(null)
const catchUpDismissed = ref(false)
// The room's column and its bands; the band between the turn strip and the composer is the one that
// scrolls in the column layout.
const column = ref<HTMLElement | null>(null)
const band = ref<HTMLElement | null>(null)
const strip = ref<HTMLElement | null>(null)
const dock = ref<HTMLElement | null>(null)
const inColumn = useColumnLayout()
useColumnHeight(column, inColumn, online)
useBandFloor(column, inColumn)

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

// A late joiner's catch-up card (design 34 section 9.3); "Show what is under attack" opens the
// Claims tab on the attacked claims.
const ledgerView = computed(() => viewFromLedger(ledger.value, debate.value?.seats ?? [], letters.value))
// The open panel and the selected claim, source and question, as the room's link names them.
const {
  panel, sideTab, selectedClaim, selectedSource, selectedQuestion, claimFilter, clearClaim,
  read: readLink, openSideTab, showStream, selectClaim, selectSource, selectQuestion,
} = useRoomLink(router, () => route.query, computed(() => ledgerView.value.claims), entries, seatIdByLetter)
const summary = computed(() =>
  catchUp(debate.value?.round || 0, ledgerView.value.claims, events.value.filter((e) => e.type === 'claim.added').length, entries.value),
)
const showCatchUp = computed(() => joinedHistory.value && !catchUpDismissed.value && !ended.value)
const attackedOnly = ref<'attacked' | null>(null)

// The stop dialog follows the room (design 34 section 9.4): when the debate is paused under it, by
// another host, its text says so and its button waits. Another change under it (a resume, a queued
// debate that starts) leaves the question as it was: the debate is live and can be stopped.
const stopping = ref(false)
const stopStatus = ref<Status | null>(null)
const stopPaused = computed(() => Boolean(debate.value && debate.value.status === 'paused' && debate.value.status !== stopStatus.value))
const stopDisabled = computed(() => ended.value || locked.value || stopPaused.value || Boolean(asking.value))
const stopText = computed(() => {
  if (ended.value) return t('room.stop_already_ended')
  if (stopPaused.value) return t('room.stop_state_changed')
  return locked.value ? t('room.stop_disconnected') : t('room.stop_text')
})
const openStop = () => {
  stopStatus.value = debate.value?.status ?? null
  stopping.value = true
}

// 640px and narrower the bar hides its own controls and the overflow menu carries them (7.5).
const NARROW = '(max-width: 640px)'
const narrowQuery = typeof window.matchMedia === 'function' ? window.matchMedia(NARROW) : null
const narrow = ref(narrowQuery?.matches ?? false)
const onNarrow = (event: MediaQueryListEvent) => (narrow.value = event.matches)
narrowQuery?.addEventListener('change', onNarrow)

// A shared link may name one speech, `?speech=<seq>`: it is highlighted, and the room opens on it
// rather than at the live end. The link keeps naming it wherever in the debate it goes, and after
// the debate has ended: the room then opens the transcript on it.
const namedSpeech = computed(() => (typeof route.query.speech === 'string' && /^\d+$/.test(route.query.speech) ? route.query.speech : null))

// A reconnect the server refused for good (the debate is gone, the membership was lost): the
// permission block, as on open (design 34 section 9.6).
watch(denied, (refused) => {
  if (refused) void router.replace('/not-found')
})

const openPeople = () => openSideTab('people')

function askClaim(claim: ViewClaim) {
  const target = claim.seatId ?? seatIdByLetter.value.get(claim.seat) ?? ''
  prefill.value = {
    kind: target ? 'question' : 'comment',
    target,
    text: `${claim.label}: `,
    nonce: Date.now(),
  }
}

function exportSoFar() {
  if (!debate.value) return
  const mdLabel = (key: string) => (key.startsWith('status_') ? t(`debate.${key}`) : t(`report.md_${key}`))
  const content = toMarkdown(debate.value, null, entries.value, mdLabel)
  const anchor = document.createElement('a')
  anchor.href = URL.createObjectURL(new Blob([content], { type: 'text/markdown' }))
  anchor.download = fileName(debate.value.topic, debate.value.createdAt, 'md')
  anchor.click()
  URL.revokeObjectURL(anchor.href)
}

function readFromStart() {
  catchUpDismissed.value = true
  toStart()
}

function showAttacked() {
  catchUpDismissed.value = true
  attackedOnly.value = 'attacked'
  openSideTab('claims')
}

async function open() {
  const opens = readLink() // the panel the link names, before the room is drawn
  catchUpDismissed.value = false
  attackedOnly.value = null
  const known = await session.loadWorkspaces().catch(() => null)
  if (known && !known.some((item) => item.workspaceId === ws.value)) return router.replace('/not-found')
  await room.open(ws.value, id.value)
  const found = debate.value
  if (error.value?.code === 'NOT_FOUND') return router.replace('/not-found')
  if (found?.status === 'draft') return router.replace(`${base.value}/setup/review`)
  // The debate has ended: the report, on the tab that shows what the link names.
  if (found && ended.value) return router.replace({ path: `${base.value}/${reportTab(route.query) ?? 'report'}`, query: route.query })
  await nextTick()
  // Open at the live end, following it. A link that names something opens on that instead.
  const names = namedSpeech.value || opens || named(route.query, 'claim')
  if (prefs.follow && !names) toEnd()
}

/** After the in-room sign-in: back into the room, unless the workspace list the sign-in just
 * reloaded no longer holds this one (the reader lost it meanwhile: the permission block). */
function signedIn() {
  if (workspaces.value && !workspaces.value.some((item) => item.workspaceId === ws.value)) {
    return router.replace('/not-found')
  }
  room.reconnect()
}

// The room's own scrolls, the follow rule and what dismisses the catch-up card are in follow.ts;
// here is what the room gives it: the bands, what grows when a block arrives, and what ends the card.
const { unseen, jump, toStart, toEnd } = useFollowing(band, inColumn, {
  strip,
  dock,
  grows: () => entries.value.length + pending.value.length,
  leave: () => (catchUpDismissed.value = true),
})

watch(id, open, { immediate: true })
watch(signedOut, (value) => {
  if (value) stopping.value = false // one dialog over the room at a time
})
onBeforeUnmount(() => {
  clearInterval(tick)
  narrowQuery?.removeEventListener('change', onNarrow)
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
  <!-- In the column layout the room is a column as high as the viewport under the app bar
       (columnLayout.ts): the bar, the turn strip and the composer stay where they are, and the band
       between them scrolls. -->
  <div v-else-if="debate" ref="column" class="room" :class="{ 'in-column': inColumn }">
    <header class="bar" :class="{ narrow }">
      <div class="top-row">
        <h1 class="topic" :title="debate.topic">{{ debate.title || debate.topic }}</h1>
        <div class="room-actions">
          <div class="bar-controls">
            <CopyButton :text="link" small />
            <template v-if="host && !ended">
              <button v-if="debate.status === 'paused'" type="button" class="btn" :disabled="locked || Boolean(asking)" @click="resume">
                {{ asking === 'resume' ? t('room.resuming') : t('room.resume') }}
              </button>
              <button v-else type="button" class="btn" :disabled="locked || Boolean(asking)" @click="pause">
                <component :is="meaning.status_paused" :size="16" aria-hidden="true" />{{ asking === 'pause' ? t('room.pausing') : t('room.pause') }}
              </button>
              <button type="button" class="btn btn-danger" :disabled="locked || Boolean(asking)" @click="openStop">
                <component :is="meaning.status_stopped" :size="16" aria-hidden="true" />{{ asking === 'stop' ? t('room.stopping') : t('room.stop') }}
              </button>
            </template>
          </div>
          <RoomMenu
            :compact="narrow"
            :link="link"
            :host="host"
            :ended="ended"
            :paused="debate.status === 'paused'"
            :locked="locked"
            :asking="asking"
            @pause="pause"
            @resume="resume"
            @stop="openStop"
            @export="exportSoFar"
            @open-tab="openSideTab"
          />
        </div>
      </div>
      <div class="mt-2 flex flex-wrap items-center gap-x-4 gap-y-2">
        <StatusBadge :status="debate.status" />
        <span class="label debate-lang">{{ t('room.language', { lang: t(`debate.language_${debate.language ?? 'en'}`) }) }}</span>
        <ol class="rail" :aria-label="t('room.stages')">
          <li v-for="step in rail" :key="step.stage" class="label" :class="step.state" :aria-current="step.state === 'current' ? 'step' : undefined">
            <component :is="meaning.success" v-if="step.state === 'done'" :size="12" aria-hidden="true" />
            {{ step.stage === 'judge' ? t('debate.stance_judge') : t(`debate.stage_${step.stage}`) }}
          </li>
        </ol>
        <span class="label">{{ t('room.round', { n: debate.round || 0, max: roundsOf(debate) }) }}</span>
        <span class="mono" :title="t('room.elapsed')">{{ duration(elapsed, true) }}</span>
        <span class="label inline-flex items-center gap-1" data-testid="connection" :data-connection="connection">
          <component :is="connection === 'offline' ? meaning.offline : meaning.status_running" :size="14" aria-hidden="true" />
          {{ connection === 'reconnecting' ? t('room.conn_reconnecting', { n: attempt }) : t(`room.conn_${connection}`) }}
        </span>
        <button type="button" class="link label" data-testid="room-here" @click="openPeople">{{ t('room.here', { n: presence.length }) }}</button>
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
    <div ref="strip" class="sticky-strip mb-4">
      <TurnStrip :turn="turn" :next="next" :judging="judging" :letters="letters" :now="now" :paused-by="pausedBy" />
      <!-- Pinned with the strip: the room opens at the live end (9.3.2), and the card is on screen there
           until the reader scrolls (9.3.3), in a debate longer than one screen too. -->
      <CatchUpCard
        v-if="showCatchUp"
        class="mt-3"
        :elapsed="joinedElapsed"
        :summary="summary"
        @dismiss="catchUpDismissed = true"
        @read-start="readFromStart"
        @show-attacked="showAttacked"
      />
    </div>
    <div class="segmented switch mb-4" role="group" :aria-label="t('room.panels')">
      <button type="button" :aria-pressed="panel === 'stream'" @click="showStream">{{ t('room.stream') }}</button>
      <button type="button" :aria-pressed="panel === 'ledger'" @click="openSideTab(sideTab)">{{ t('ledger.panel_label') }}</button>
    </div>
    <!-- The one band that scrolls, split into the stream and the ledger. In the column layout it is
         also where the page takes the Tab key: from it the arrow and page keys scroll the room's
         content, as they scrolled the page below the column layout. -->
    <div
      ref="band"
      class="band"
      :tabindex="inColumn ? 0 : undefined"
      :role="inColumn ? 'region' : undefined"
      :aria-label="inColumn ? t('room.band') : undefined"
    >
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
            messages-only
            :speech="namedSpeech"
            :notice="restored && { seq: restored.seq, text: t('room.restored', { duration: duration(restored.durationS, true), n: restored.count }) }"
            @clear-claim="clearClaim"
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
            :in-column="inColumn"
            :tab="sideTab"
            :turn="turn"
            :next="next"
            :letters="letters"
            :selected-claim="selectedClaim?.label ?? null"
            :selected-source="selectedSource"
            :selected-question="selectedQuestion"
            :can-ask="canAsk"
            :claim-filter="attackedOnly"
            @update:tab="openSideTab"
            @select-claim="selectClaim"
            @select-source="selectSource"
            @select-question="selectQuestion"
            @ask-claim="askClaim"
          >
            <template #people>
              <People :turn="turn" :letters="letters" :locked="locked" :now="now" />
            </template>
            <template #memory>
              <MemoryTab :ws="ws" :debate="debate" :events="events" :names="room.names" :host="host" :ended="ended" :publishable="false" />
            </template>
          </LedgerPanel>
        </aside>
      </div>
    </div>
    <!-- Where one column is shown at a time (below 1024px) the composer goes with the stream: a ledger
         tab has the screen to itself, not a composer pinned over its list (design 32 line 324). -->
    <div ref="dock" class="dock" :class="{ hidden_small: panel !== 'stream' }">
      <HumanTurnForm v-if="mine && turn" :turn="turn" :locked="locked" :letters="letters" />
      <Composer v-else :host="host" :locked="locked" :letters="letters" :prefill="prefill" :in-column="inColumn" />
    </div>
    <ConfirmDialog
      v-model:open="stopping" :title="t('room.stop_title')" :text="stopText"
      :action="t('room.stop')" :disabled="stopDisabled" :icon="meaning.status_stopped" :run="stop"
    />
    <RoomSignInDialog v-model:open="signedOut" @authenticated="signedIn" />
  </div>
</template>

<style scoped>
.bar { padding-bottom: 12px; margin-bottom: 12px; border-bottom: 2px solid var(--ds-border); }
.top-row { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; min-width: 0; }
.topic { min-width: 0; flex: 1; font-size: 20px; line-height: 28px; overflow-wrap: anywhere; }
.room-actions { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
.bar-controls { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.rail { display: flex; flex-wrap: wrap; gap: 4px; list-style: none; margin: 0; padding: 0; }
.rail li { display: inline-flex; align-items: center; gap: 4px; padding: 0 6px; border: 2px solid transparent; }
.rail .done { color: var(--ds-text-secondary); }
.rail .later { color: var(--ds-text-muted); }
.rail .current { border-color: var(--ds-text-primary); color: var(--ds-text-primary); }
.notice { display: flex; gap: 8px; align-items: center; padding: 12px 16px; border: 2px solid var(--ds-warning); }
.sticky-strip { position: sticky; top: 0; z-index: 10; background: var(--ds-bg); }
.layout { display: grid; gap: 24px; grid-template-columns: minmax(0, 1fr); }
.switch { display: inline-flex; }
/* `narrow` comes from the same media query the menu reads, so the two never disagree. */
.narrow .bar-controls { display: none; }
@media (max-width: 640px) {
  .rail, .debate-lang { display: none; }
}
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
/* The column layout (the `in-column` class, columnLayout.ts; issue I-046): where the window leaves
   the bands enough height, the room is a column as high as the viewport under the app bar. Every band keeps its height but the
   band, which takes what is left and is the one that scrolls, so the composer never leaves the
   screen; it keeps a floor (`--band-floor`, K:WEB-2) unless the composer's place would be left
   less than its own. Its padding (won back by as much
   margin, so the columns stay under the bands above them) and what it leaves when it scrolls to a
   control (scroll-padding) keep a focus ring clear of its edges. The ledger column stays at the
   band's top and is never taller than the band (the band is its size container, so its list
   scrolls under its tabs: LedgerPanel.vue), so the tabs are on screen at the live end. The
   composer keeps its height and the human seat's editor gives way, scrolling inside itself. */
.room.in-column { display: flex; flex-direction: column; }
.room.in-column > * { flex: none; }
.room.in-column .sticky-strip { position: static; }
.room.in-column .band {
  flex: 1 1 0; min-height: var(--band-floor, 0px); overflow-y: auto; overscroll-behavior: contain;
  container-type: size; margin-inline: -6px; padding: 4px 6px; scroll-padding: 4px;
}
/* The Stream or Ledger switch (below 1024px) keeps its own width, as on a page. */
.room.in-column .switch { align-self: start; }
.room.in-column .layout { align-items: start; }
.room.in-column .ledger-col {
  position: sticky; top: 4px; display: flex; flex-direction: column; min-width: 0; max-height: 100cqh;
}
.room.in-column .jump { bottom: 8px; }
/* At most three fifths of the room: with more the band would be left nothing under a human seat's
   editor, which scrolls inside itself there, Pass and Submit staying at its lower edge. */
.room.in-column .dock {
  position: static; flex: 0 1 auto; min-height: 0; max-height: 60%; display: flex; flex-direction: column;
  margin-top: 12px; padding-bottom: 0;
}
/* Where one column is shown at a time (below 1024px), the other and the composer stay hidden in
   this layout too: after the rules above, and of the same weight, this one wins. */
@media (max-width: 1023px) {
  .room.in-column .hidden_small { display: none; }
}
</style>
