// Lobby presence for a saved draft debate (design 32 section 7.4, design 34 section 9.2): opens
// the debate's stream while the review step is shown, so collaborators see who is here before
// Start, seats refresh live, and everyone on the page moves to the room when the host starts.
// Presence frames carry each reader, this one included (design 34 section 9.7).
import { computed, onBeforeUnmount, ref, watch, type Ref } from 'vue'
import { events_stream } from '../../api/debates'
import { recordName, resolveName } from '../../components/names'
import { useSession } from '../../stores/session'

export interface LobbyPerson {
  userId: string
  name: string
  role: string
}

export function useLobbyPresence(options: {
  ws: Ref<string>
  debateId: Ref<string | null>
  lastSeq: Ref<number>
  names: Ref<Map<string, string>>
  onStarted: () => void
  onUpdated: () => void
}) {
  const session = useSession()
  const raw = ref<{ userId: string; displayName: string; role: string }[]>([])
  const connected = ref(false)
  let close: (() => void) | null = null

  const people = computed<LobbyPerson[]>(() =>
    raw.value.map((user) => ({
      userId: user.userId,
      name: resolveName(options.names.value, session.me, user.userId, user.displayName),
      role: user.role,
    })),
  )

  const hereIds = computed(() => new Set(people.value.map((person) => person.userId)))

  function stop(): void {
    close?.()
    close = null
    connected.value = false
    raw.value = []
  }

  function start(): void {
    stop()
    const targetWs = options.ws.value
    const targetId = options.debateId.value
    if (!targetWs || !targetId) return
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
          for (const user of data.users) recordName(options.names.value, user.userId, user.displayName)
        } else if (data.type === 'reset' && data.reason !== 'slow') {
          stop() // signed out, or the room is full: the lobby then shows no one, and says so
        }
      },
      open: () => {
        connected.value = true
      },
      drop: () => {
        connected.value = false
      },
    })
  }

  watch([options.ws, options.debateId], start, { immediate: true })
  onBeforeUnmount(stop)

  return { people, hereIds, connected, stop }
}
