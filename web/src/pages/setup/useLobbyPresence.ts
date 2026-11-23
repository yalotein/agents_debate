// Lobby presence for a saved draft debate (design 32 section 7.4, design 34 section 9.2): opens
// the debate's stream while the review step is shown, so collaborators see who is here before
// Start, seats refresh live, and everyone on the page moves to the room when the host starts.
// Presence frames carry each reader, this one included (design 34 section 9.7). A stream the
// browser gives up on is reopened on the room's back-off; one the server refuses is not retried:
// the room's `reconnect.gaveUp` asks the server once which of the two it was, and the page then
// says that the list is unavailable instead of "Checking" for good.
import { computed, onBeforeUnmount, ref, watch, type Ref } from 'vue'
import { ApiError } from '../../api/client'
import { events_stream } from '../../api/debates'
import { recordName, resolveName } from '../../components/names'
import { backoffSeconds, gaveUp } from '../room/reconnect'
import { useSession } from '../../stores/session'

export interface LobbyPerson {
  userId: string
  name: string
  role: string
}

/** Why the server refused the lobby's stream: the session ended, or the room is full. */
export type LobbyRefusal = 'auth' | 'limit'

export function useLobbyPresence(options: {
  ws: Ref<string>
  debateId: Ref<string | null>
  lastSeq: Ref<number>
  names: Ref<Map<string, string>>
  onStarted: () => void
  onUpdated: () => void
  /** The session ended (a 401 at the gate behind a closed stream): the page says so its own way. */
  onUnauthorized: (caught: ApiError) => void
}) {
  const session = useSession()
  const raw = ref<{ userId: string; displayName: string; role: string }[]>([])
  const connected = ref(false)
  const unavailable = ref<LobbyRefusal | null>(null)
  let close: (() => void) | null = null
  let retry: ReturnType<typeof setTimeout> | undefined
  let attempt = 0
  let opened = 0 // which stream is current: an answer about an earlier one changes nothing

  const people = computed<LobbyPerson[]>(() =>
    raw.value.map((user) => ({
      userId: user.userId,
      name: resolveName(options.names.value, session.me, user.userId, user.displayName),
      role: user.role,
    })),
  )

  const hereIds = computed(() => new Set(people.value.map((person) => person.userId)))

  function stop(): void {
    opened += 1 // a stream that was stopped is asked about no more
    clearTimeout(retry)
    close?.()
    close = null
    connected.value = false
    raw.value = []
  }

  /** The server refused this reader for good: the stream stays closed and the lobby says why. */
  function refuse(): void {
    stop()
    unavailable.value = 'auth'
  }

  /** Reopen after the next back-off step, with up to 20 percent jitter. */
  function later(): void {
    clearTimeout(retry)
    retry = setTimeout(start, backoffSeconds(attempt++) * 1000)
  }

  function start(): void {
    stop()
    unavailable.value = null
    const targetWs = options.ws.value
    const targetId = options.debateId.value
    if (!targetWs || !targetId) return
    const mine = opened
    close = events_stream(targetWs, targetId, options.lastSeq.value, {
      event: (event) => {
        if (event.type === 'debate.queued' || event.type === 'debate.started') {
          stop()
          options.onStarted()
        } else if (event.type === 'seat.assigned' || event.type === 'debate.updated') {
          options.onUpdated()
        }
      },
      frame: (data) => {
        if (data.type === 'presence') {
          raw.value = data.users
          connected.value = true
          attempt = 0
          for (const user of data.users) recordName(options.names.value, user.userId, user.displayName)
        } else if (data.type === 'reset' && data.reason !== 'slow') {
          stop() // signed out, or the room is full: the lobby then shows no one, and says why
          unavailable.value = data.reason === 'auth' ? 'auth' : 'limit'
        }
      },
      open: () => {
        connected.value = true
      },
      drop: (closed) => {
        connected.value = false
        // The browser will not retry a closed stream by itself: the back-off goes on only when the
        // server did not refuse this reader.
        if (closed && mine === opened) {
          void gaveUp(targetWs, targetId, {
            current: () => mine === opened,
            retry: later,
            signedOut: (caught) => {
              refuse()
              options.onUnauthorized(caught)
            },
            refused: refuse,
          })
        }
      },
    })
  }

  watch([options.ws, options.debateId], start, { immediate: true })
  onBeforeUnmount(stop)

  return { people, hereIds, connected, unavailable, stop, start }
}
