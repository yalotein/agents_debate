import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useSession } from '../stores/session'

/** The workspace in the address, else the last one this browser opened. */
export function useCurrentWorkspace() {
  const route = useRoute()
  const session = useSession()
  return computed(() => (typeof route.params.ws === 'string' ? route.params.ws : session.last()))
}
