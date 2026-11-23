// The room store (design 34 section 9): the debate summary plus its stored events, applied in seq
// order, fed by the server-sent stream. An event already applied is ignored; a gap stops the
// reducer and reloads from the last good seq. The browser resumes a dropped stream by itself with
// `Last-Event-ID`; when it gives up, the store reopens it after 1, 2, 4, 8, then every 15 seconds
// (20 percent jitter), and at once when the browser is back online or the tab is shown again. A
// reload loads what is stored and follows on from the last event. Nothing is queued while the
// stream is down: the composer and the controls lock (section 9.6).
import { defineStore } from 'pinia'
import { computed, ref, shallowRef } from 'vue'
import { ApiError } from '../api/client'
import {
  agents_list, debates_get, ENDED, events_list, events_stream, interventions_post, ledger_get,
  type Debate, type DebateEvent, type Ledger, type LiveFrame, type MessageBody,
} from '../api/debates'
import { applyLedgerEvent, obligationsForSeat } from '../components/ledgerLive'
import type { Obligation } from '../components/ledgerModel'
import { loadMemberNames, recordName, resolveName } from '../components/names'
import { openTurn, runSeconds, type Progress } from '../pages/room/live'
import { letter } from '../pages/setup/plan'
import { BACKOFF, gate } from '../pages/room/reconnect'
import { useSession } from './session'

export type Connection = 'connecting' | 'connected' | 'reconnecting' | 'offline'
export interface Pending {
  key: string
  body: MessageBody
  /** Set once the server stored it: the block goes when this seq is applied. */
  seq: number | null
  error: ApiError | null
}
/** A control waiting for its event: the button shows the verb in progress. */
export interface Asked {
  verb: 'pause' | 'resume' | 'stop'
  error: ApiError | null
}

/** The stream's line after a drop or a `reset` (design 34 section 9.6): how long, and how much came back. */
export interface RestoredNotice {
  /** The last event that came back: the line follows it in the stream. */
  seq: number
  count: number
  durationS: number
}

const SILENT_MS = 30000 // no frame for this long during a live debate: reopen (pings come every 15 s)
const SNAPSHOT_MS = 15000 // a full room refreshes its snapshot this often
const CONFIRM_MS = 10000
const SUMMARY = /^(debate\.|control\.|seat\.|round\.started|result\.ready)/
const LEDGER_EVENTS = new Set([
  'claim.added',
  'reply.added',
  'claim.status_changed',
  'question.added',
  'question.answered',
  'blind_spot.added',
])
const CONFIRMS: Record<Asked['verb'], string> = { pause: 'control.paused', resume: 'control.resumed', stop: 'control.stop_requested' }
/** What makes a reader a late joiner: a speech or a claim was already stored (design 34 section 9.3). */
const HISTORY = new Set(['speech.accepted', 'claim.added'])

export const useRoom = defineStore('room', () => {
  const ws = ref('')
  const id = ref('')
  const debate = ref<Debate | null>(null)
  const parentDebate = ref<{ id: string; topic: string; title: string } | null>(null)
  const events = ref<DebateEvent[]>([])
  const ledger = ref<Ledger | null>(null)
  const ledgerError = ref<ApiError | null>(null)
  const rawPresence = ref<{ userId: string; displayName: string; role: string }[]>([])
  const progress = ref<Progress | null>(null)
  const connection = ref<Connection>('connecting')
  const attempt = ref(0)
  const lostAt = ref<Date | null>(null)
  // Shallow: the notice is replaced whole, and the store tells its own notice from a later one by identity.
  const restored = shallowRef<RestoredNotice | null>(null)
  /** Speeches or claims were already stored when this reader opened the room (the catch-up card, 9.3). */
  const joinedHistory = ref(false)
  const joinedElapsed = ref(0)
  /** When each registered agent last polled `turns.next`: a connected seat's "last seen" (7.5). */
  const agentSeen = ref(new Map<string, string | null>())
  const full = ref(false)
  const signedOut = ref(false)
  const error = ref<ApiError | null>(null)
  /** Set when a reconnect is refused for good: the page takes the reader to the permission block. */
  const denied = ref<ApiError | null>(null)
  const pending = ref<Pending[]>([])
  const asked = ref<Asked | null>(null)
  const names = ref(new Map<string, string>())
  const nameOf = (userId: string | null | undefined, hint?: string | null) =>
    resolveName(names.value, useSession().me, userId, hint)
  const presence = computed(() =>
    rawPresence.value.map((user) => ({
      userId: user.userId,
      name: nameOf(user.userId, user.displayName),
      role: user.role,
    })),
  )
  const lastSeq = computed(() => events.value.at(-1)?.seq ?? 0)
  const ended = computed(() => Boolean(debate.value && ENDED.includes(debate.value.status)))
  const seatLetters = computed(() => {
    const debaters = (debate.value?.seats ?? []).filter((seat) => seat.stance !== 'judge')
    return new Map(debaters.map((seat, i) => [seat.id, letter(i)]))
  })
  const openDuties = computed<Obligation[]>(() => {
    const current = debate.value && !ended.value ? openTurn(debate.value, events.value) : null
    if (!current || current.seat.stance === 'judge') return []
    if (current.obligations.length) return current.obligations
    return obligationsForSeat(ledger.value, current.seat.id, seatLetters.value)
  })

  let close: (() => void) | null = null
  let retry: ReturnType<typeof setTimeout> | undefined
  let poll: ReturnType<typeof setInterval> | undefined
  let seen: ReturnType<typeof setInterval> | undefined
  let watchdog: ReturnType<typeof setInterval> | undefined
  let heard = 0
  let summary: Promise<void> | null = null
  let catching: Promise<void> | null = null
  let generation = 0
  let opened = 0 // which open() is current: work an earlier room started drops its result
  let seqAtDrop: number | null = null

  const fail = (caught: unknown) => (caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', ''))

  function markDisconnected(): void {
    lostAt.value ??= new Date()
    seqAtDrop ??= lastSeq.value
    restored.value = null
  }

  /** On a 401 from any room write, pause the stream and prompt in-room sign-in without redirecting. */
  function handleAuthError(caught: unknown): boolean {
    if (caught instanceof ApiError && (caught.status === 401 || caught.code === 'UNAUTHORIZED')) {
      signedOutNow()
      return true
    }
    return false
  }

  /** The stream is closed and nothing reopens it before a sign-in: the room stays locked and shows
   * its lost line, also once the dialog is dismissed (design 34 section 9.6). */
  function signedOutNow(): void {
    markDisconnected()
    disconnect()
    connection.value = 'reconnecting'
    attempt.value = 0
    signedOut.value = true
  }

  /** The browser gave up on the stream for good: one plain call says whether the server refused
   * this reader (``reconnect.gate``) or only the stream failed, and the back-off goes on. */
  async function refused(mine: number): Promise<void> {
    const here = opened
    const answer = await gate(ws.value, id.value)
    if (mine !== generation || here !== opened) return // reconnected, left or reopened meanwhile
    if (answer === 'retry') return later()
    if (answer.refused.status === 401 || answer.refused.code === 'UNAUTHORIZED') {
      handleAuthError(answer.refused)
      return
    }
    denied.value = answer.refused
  }

  function seatByLetter(): Map<string, string> {
    const debaters = (debate.value?.seats ?? []).filter((seat) => seat.stance !== 'judge')
    return new Map(debaters.map((seat, i) => [letter(i), seat.id]))
  }

  function loadLedger(mine = opened, silent = false): Promise<void> {
    const targetWs = ws.value
    const targetId = id.value
    if (!targetWs || !targetId) return Promise.resolve()
    const baseSeq = lastSeq.value
    return ledger_get(targetWs, targetId)
      .then((found) => {
        if (mine !== opened || ws.value !== targetWs || id.value !== targetId || !Array.isArray(found?.claims)) return
        let merged = found
        const map = seatByLetter()
        for (const ev of events.value) {
          if (ev.seq > baseSeq && LEDGER_EVENTS.has(ev.type)) merged = applyLedgerEvent(merged, ev, map)
        }
        ledger.value = merged
        ledgerError.value = null
      })
      .catch((caught) => {
        if (mine === opened && ws.value === targetWs && id.value === targetId && !silent && !ledger.value) {
          ledgerError.value = fail(caught)
        }
      })
  }

  /** The debate summary again: what the server confirms, never a guess (9.5). */
  function refresh(): Promise<void> {
    if (summary) return summary
    const mine = opened
    const run: Promise<void> = debates_get(ws.value, id.value)
      .then((found) => {
        if (mine !== opened) return // another room opened meanwhile
        debate.value = found
        if (ENDED.includes(found.status)) catchUp().catch(() => undefined).finally(() => mine === opened && stop()) // the last events, then no stream
      })
      .catch(() => undefined) // the next event or tick asks again
      .finally(() => summary === run && (summary = null))
    return (summary = run)
  }

  /** Stored events after the last applied one, page by page. */
  function catchUp(): Promise<void> {
    if (catching) return catching
    const mine = opened
    const run: Promise<void> = (async () => {
      for (;;) {
        const page = await events_list(ws.value, id.value, lastSeq.value)
        if (mine !== opened) return // another room opened meanwhile: its events are not this room's
        for (const event of page.items) apply(event, true)
        if (!page.items.length || lastSeq.value >= page.lastSeq) return
      }
    })().finally(() => catching === run && (catching = null))
    return (catching = run)
  }

  function apply(event: DebateEvent, loading = false): void {
    if (event.seq <= lastSeq.value) return
    if (event.seq > lastSeq.value + 1) {
      if (!loading) catchUp().catch(() => undefined) // a gap: reload from the last good seq
      return
    }
    events.value.push(event)
    pending.value = pending.value.filter((item) => item.seq === null || item.seq > event.seq)
    if (asked.value && CONFIRMS[asked.value.verb] === event.type) asked.value = null
    if (LEDGER_EVENTS.has(event.type)) {
      const base: Ledger = ledger.value ?? { debateId: id.value, claims: [], questions: [], blindSpots: [] }
      ledger.value = applyLedgerEvent(base, event, seatByLetter())
    } else if (!loading && event.type === 'speech.accepted') {
      void loadLedger(opened, true)
    }
    if (!loading && SUMMARY.test(event.type)) refresh()
    if (!loading && event.type === 'seat.assigned') {
      const uid = event.payload.userId
      if (typeof uid === 'string' && nameOf(uid) === uid) void loadNames(opened, ws.value, id.value)
    }
    if (!loading && event.type === 'control.paused' && event.actor.kind === 'user' && event.actor.id && nameOf(event.actor.id) === event.actor.id) {
      void loadNames(opened, ws.value, id.value)
    }
  }

  function frame(data: LiveFrame): void {
    if (data.type === 'presence') {
      rawPresence.value = data.users
      for (const user of data.users) recordName(names.value, user.userId, user.displayName)
    } else if (data.type === 'turn.progress') {
      progress.value = { turnId: data.turnId, phase: data.phase, elapsedS: data.elapsedS, received: Date.now() }
    } else if (data.type === 'reset') {
      if (data.reason === 'slow') {
        // slow: the browser reconnects by itself with Last-Event-ID and replays what was missed
        markDisconnected()
        return
      }
      disconnect()
      if (data.reason === 'auth') signedOutNow()
      else snapshot()
    }
  }

  function connect(): void {
    disconnect()
    if (ended.value || full.value || signedOut.value) return
    const mine = ++generation
    connection.value = attempt.value ? 'reconnecting' : 'connecting'
    heard = Date.now()
    close = events_stream(ws.value, id.value, lastSeq.value, {
      event: (event) => {
        heard = Date.now()
        apply(event)
      },
      frame: (data) => {
        heard = Date.now()
        frame(data)
      },
      open: () => {
        if (mine !== generation) return
        const droppedAt = lostAt.value
        const fromSeq = seqAtDrop ?? lastSeq.value
        connection.value = 'connected'
        attempt.value = 0
        lostAt.value = null
        seqAtDrop = null
        if (droppedAt) {
          // What was missed is whatever stands after `fromSeq` once the stored events are loaded.
          const notice: RestoredNotice = { seq: lastSeq.value, count: 0, durationS: Math.max(0, Math.round((Date.now() - droppedAt.getTime()) / 1000)) }
          restored.value = notice
          void catchUp()
            .then(() => {
              if (mine === generation && restored.value === notice) {
                restored.value = { ...notice, seq: lastSeq.value, count: Math.max(0, lastSeq.value - fromSeq) }
              }
            })
            .catch(() => undefined)
        }
        refresh()
      },
      drop: (closed) => {
        if (mine !== generation) return
        markDisconnected()
        connection.value = navigator.onLine ? 'reconnecting' : 'offline'
        if (closed) void refused(mine)
      },
    })
  }

  /** Reopen after the next back-off step, with up to 20 percent jitter. */
  function later(): void {
    disconnect()
    connection.value = navigator.onLine ? 'reconnecting' : 'offline'
    const seconds = BACKOFF[Math.min(attempt.value, BACKOFF.length - 1)] * (1 + (Math.random() - 0.5) * 0.4)
    attempt.value += 1
    retry = setTimeout(connect, seconds * 1000)
  }

  function disconnect(): void {
    clearTimeout(retry)
    close?.()
    close = null
  }

  /** The room is full (50 live readers): a snapshot that refreshes every 15 seconds. */
  function snapshot(): void {
    full.value = true
    connection.value = 'connected'
    clearInterval(poll)
    poll = setInterval(() => {
      if (ended.value) return clearInterval(poll)
      catchUp().then(refresh).catch(() => undefined)
    }, SNAPSHOT_MS)
  }

  function wake(): void {
    if (!close && !ended.value && !full.value && !signedOut.value && document.visibilityState === 'visible') connect()
  }

  async function open(workspace: string, debateId: string): Promise<void> {
    leave()
    const mine = opened
    if (ws.value !== workspace) names.value = new Map()
    ws.value = workspace
    id.value = debateId
    debate.value = null
    parentDebate.value = null
    events.value = []
    ledger.value = null
    ledgerError.value = null
    rawPresence.value = []
    progress.value = null
    pending.value = []
    asked.value = null
    lostAt.value = null
    restored.value = null
    seqAtDrop = null
    joinedHistory.value = false
    joinedElapsed.value = 0
    agentSeen.value = new Map()
    full.value = signedOut.value = false
    error.value = null
    denied.value = null
    attempt.value = 0
    const namesReady = loadNames(mine, workspace, debateId)
    try {
      await catchUp()
      if (mine !== opened) return // left, or another room opened, while loading
      const found = await debates_get(workspace, debateId) // after the events: at least as new as they are
      await namesReady
      if (mine !== opened) return
      debate.value = found
      if (!ENDED.includes(found.status)) {
        joinedHistory.value = events.value.some((event) => HISTORY.has(event.type))
        joinedElapsed.value = runSeconds(found, events.value, Date.now())
      }
      if (found.fromDebateId) {
        void debates_get(workspace, found.fromDebateId)
          .then((parent) => {
            if (mine === opened) parentDebate.value = { id: parent.id, topic: parent.topic, title: parent.title }
          })
          .catch(() => undefined)
      }
      void loadLedger(mine)
    } catch (caught) {
      if (mine === opened) error.value = fail(caught)
      return
    }
    connect()
    watchdog = setInterval(() => {
      if (close && !ended.value && Date.now() - heard > SILENT_MS) later()
    }, 5000)
    if (debate.value.seats.some((seat) => seat.kind === 'connected')) {
      void loadAgents(mine)
      seen = setInterval(() => void loadAgents(), SNAPSHOT_MS)
    }
    window.addEventListener('online', wake)
    document.addEventListener('visibilitychange', wake)
  }

  /** When each registered agent last polled: the heartbeat of a connected seat (`turns.next`). */
  function loadAgents(mine = opened): Promise<void> {
    const targetWs = ws.value
    if (!targetWs) return Promise.resolve()
    return agents_list(targetWs)
      .then((page) => {
        if (mine !== opened || ws.value !== targetWs) return
        agentSeen.value = new Map(page.items.map((agent) => [agent.id, agent.lastSeenAt]))
      })
      .catch(() => undefined) // the seat then shows no "last seen" line
  }

  async function loadNames(mine = opened, targetWs = ws.value, targetId = id.value): Promise<void> {
    if (!targetWs) return
    const session = useSession()
    if (mine === opened && ws.value === targetWs && id.value === targetId && session.me) {
      recordName(names.value, session.me.userId, session.me.email)
    }
    const personal = session.workspaces?.find((w) => w.workspaceId === targetWs)?.kind === 'personal'
    const loaded = await loadMemberNames(targetWs, session.me, personal)
    if (mine !== opened || ws.value !== targetWs || id.value !== targetId) return
    for (const [uid, name] of loaded) recordName(names.value, uid, name)
  }

  function stop(): void {
    disconnect()
    clearInterval(poll)
    clearInterval(seen)
  }

  function leave(): void {
    opened++
    catching = summary = null
    stop()
    clearInterval(watchdog)
    window.removeEventListener('online', wake)
    document.removeEventListener('visibilitychange', wake)
  }

  /** Shown at once to its sender only, as SENDING; it takes its place when its event arrives (9.5). */
  async function send(item: Pending): Promise<void> {
    item.error = null
    if (!pending.value.includes(item)) pending.value.push(item)
    try {
      const done = await interventions_post(ws.value, id.value, { ...item.body, idempotencyKey: item.key })
      const found = pending.value.find((p) => p.key === item.key)
      if (found) found.seq = done.eventSeq
      if (lastSeq.value >= done.eventSeq) pending.value = pending.value.filter((p) => p.key !== item.key)
    } catch (caught) {
      handleAuthError(caught)
      const found = pending.value.find((p) => p.key === item.key)
      if (found) found.error = fail(caught)
    }
  }

  const discard = (key: string) => (pending.value = pending.value.filter((item) => item.key !== key))

  /** Re-establish the live stream after an in-room sign-in (design 34 section 9.6: a dialog, not a redirect). */
  function reconnect(): void {
    signedOut.value = false
    attempt.value = 0
    connect()
  }

  /** A control: confirmed by its event, never optimistic; no event in 10 seconds is an error. */
  async function control(verb: Asked['verb'], run: () => Promise<unknown>): Promise<void> {
    const mine: Asked = { verb, error: null }
    asked.value = mine
    try {
      await run()
    } catch (caught) {
      handleAuthError(caught)
      if (asked.value === mine) asked.value = { verb, error: fail(caught) }
      refresh()
      return
    }
    setTimeout(() => {
      if (asked.value === mine) asked.value = { verb, error: new ApiError('NO_CONFIRMATION', '') }
    }, CONFIRM_MS)
  }

  return {
    ws, id, debate, parentDebate, events, ledger, ledgerError, presence, progress, connection, attempt, lostAt, restored, full, signedOut,
    error, denied, pending, asked, names, lastSeq, joinedHistory, joinedElapsed, agentSeen, ended, openDuties, open, leave, refresh, loadLedger, send, discard, control, nameOf,
    handleAuthError, reconnect,
  }
})
