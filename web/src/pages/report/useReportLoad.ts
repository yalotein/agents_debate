// What the report page reads and waits for (design 30 section 1; design 32 section 7.6): the ended
// debate, its stored events, its parent and its result, by `load`. A debate whose result is not
// stored yet is waited for: its stream is held open for `result.ready`, and when the stream drops
// the page asks again on a back-off. Kept out of Report.vue, which was a few lines under the size
// rule (ADWEB-7).
import { storeToRefs } from 'pinia'
import { computed, onBeforeUnmount, ref, watch, type ComputedRef, type Ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '../../api/client'
import {
  debates_get,
  ENDED,
  events_list,
  events_stream,
  result_get,
  type Debate,
  type DebateEvent,
  type Result,
} from '../../api/debates'
import { loadMemberNames } from '../../components/names'
import { BACKOFF, lostAccess } from '../room/reconnect'
import { useSession } from '../../stores/session'
import { opensOn } from './reportLink'

export function useReportLoad(
  ws: ComputedRef<string>,
  id: ComputedRef<string>,
  memberNames: Ref<Map<string, string>>,
) {
  const route = useRoute()
  const router = useRouter()
  const session = useSession()
  const { me, workspaces } = storeToRefs(session)
  const workspace = computed(() => workspaces.value?.find((item) => item.workspaceId === ws.value))
  const debate = ref<Debate | null>(null)
  const parentDebate = ref<Debate | null>(null)
  const events = ref<DebateEvent[]>([])
  const result = ref<Result | null>(null)
  const error = ref<ApiError | null>(null)
  const base = computed(() => `/w/${encodeURIComponent(ws.value)}/debates/${id.value}`)
  let loadTicket = 0
  let stopStream: (() => void) | null = null
  let retryTimer: ReturnType<typeof setTimeout> | undefined
  let retries = 0
  let scheduleRetry: () => void = () => undefined

  function stopWatching() {
    clearTimeout(retryTimer)
    retryTimer = undefined
    stopStream?.()
    stopStream = null
  }

  async function more(mine: number, targetWs: string, targetId: string) {
    let after = events.value.at(-1)?.seq ?? 0
    for (;;) {
      const page = await events_list(targetWs, targetId, after)
      if (mine !== loadTicket) return // another debate was opened while this page was read
      events.value.push(...page.items)
      after = page.items.at(-1)?.seq ?? after
      if (!page.items.length || after >= page.lastSeq) return
    }
  }

  async function ensureNames() {
    if (memberNames.value.size > 0) return
    const personal = workspace.value?.kind === 'personal'
    memberNames.value = await loadMemberNames(ws.value, me.value, personal)
  }

  async function fetchResult(mine: number, targetWs: string, targetId: string): Promise<boolean> {
    const ready = await result_get(targetWs, targetId).catch((caught) => {
      if (caught instanceof ApiError && caught.code === 'RESULT_NOT_READY') return null
      throw caught
    })
    if (mine !== loadTicket || !ready) return false
    result.value = ready
    stopWatching()
    const pubBy = ready.memory?.published?.by
    if (pubBy && pubBy !== me.value?.userId) void ensureNames()
    return true
  }

  function watchResult(mine: number, targetWs: string, targetId: string) {
    stopWatching()
    if (mine !== loadTicket || result.value) return
    scheduleRetry = () => {
      clearTimeout(retryTimer)
      const seconds = BACKOFF[Math.min(retries, BACKOFF.length - 1)]
      retries += 1
      retryTimer = setTimeout(() => {
        if (mine !== loadTicket || result.value) return
        void refreshReady(mine, targetWs, targetId)
      }, seconds * 1000)
    }
    const after = events.value.at(-1)?.seq ?? 0
    const stream = events_stream(targetWs, targetId, after, {
      event: (ev) => {
        if (mine !== loadTicket) return
        const last = events.value.at(-1)?.seq ?? 0
        if (ev.seq > last) events.value.push(ev)
        if (ev.type === 'result.ready' || ev.type === 'debate.completed') {
          void refreshReady(mine, targetWs, targetId)
        }
      },
      frame: () => undefined,
      open: () => {
        retries = 0 // the server answered: a later drop starts the back-off over
        if (mine === loadTicket && !result.value) void refreshReady(mine, targetWs, targetId)
      },
      drop: () => {
        // The stream that dropped is over for this wait, whether or not the browser would have
        // connected it again by itself: closed here, so that the retry opens one stream and never
        // a second beside this one (ADWEB-32). One that a newer wait replaced is not this wait's.
        if (stopStream !== stream) return
        stream()
        stopStream = null // gone: with no result yet, the retry listens again (refreshReady)
        if (mine === loadTicket && !result.value) scheduleRetry()
      },
    })
    stopStream = stream
  }

  /** The result again while it is waited for. With no stream left and still no result, the wait
   * starts again on the back-off; a refusal of the reader ends it at the page's error block. */
  async function refreshReady(mine: number, targetWs: string, targetId: string) {
    try {
      const done = await fetchResult(mine, targetWs, targetId)
      if (mine !== loadTicket) return
      if (!done) {
        // not ready yet: the code below listens again when no stream is left
      } else {
        const updated = await debates_get(targetWs, targetId).catch(() => null)
        if (mine === loadTicket && updated) debate.value = updated
        return
      }
    } catch (caught) {
      if (mine !== loadTicket) return
      if (caught instanceof ApiError && (caught.status === 401 || lostAccess(caught))) {
        stopWatching()
        error.value = caught
        return
      }
      // Any other failure while waiting for result.ready: the next attempt picks it up.
    }
    if (mine !== loadTicket || result.value || stopStream) return
    watchResult(mine, targetWs, targetId)
  }

  async function load() {
    stopWatching()
    const mine = ++loadTicket
    const targetWs = ws.value
    const targetId = id.value
    error.value = null
    try {
      const known = await session.loadWorkspaces()
      if (mine !== loadTicket) return
      if (!known.some((item) => item.workspaceId === targetWs)) return router.replace('/not-found')
      const foundDebate = await debates_get(targetWs, targetId)
      if (mine !== loadTicket) return
      if (foundDebate.status === 'draft') return router.replace(`${base.value}/setup/review`)
      // Not over yet: the room, with what the link names.
      if (!ENDED.includes(foundDebate.status)) return router.replace({ path: `${base.value}/room`, query: route.query })
      // A link that left the tab out opens on the tab that shows what it names (a speech or a claim in
      // the transcript, a source in the evidence table), and the load goes on under the new address.
      const opens = opensOn(route.query, route.params.tab)
      if (opens) await router.replace({ path: `${base.value}/${opens}`, query: route.query })
      if (mine !== loadTicket) return
      debate.value = foundDebate
      if (foundDebate.fromDebateId) {
        void debates_get(targetWs, foundDebate.fromDebateId)
          .then((parent) => {
            if (mine === loadTicket) parentDebate.value = parent
          })
          .catch(() => undefined)
      }
      await more(mine, targetWs, targetId)
      if (mine !== loadTicket) return
      if (ENDED.includes(foundDebate.status) && !foundDebate.imported && !result.value) {
        const done = await fetchResult(mine, targetWs, targetId)
        if (mine !== loadTicket) return
        // A debate that failed may have no report: the page then says so, and holds no stream open.
        if (!done && foundDebate.status !== 'failed') watchResult(mine, targetWs, targetId)
      }
    } catch (caught) {
      if (mine !== loadTicket) return
      if (caught instanceof ApiError && caught.code === 'NOT_FOUND') return router.replace('/not-found')
      error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
    }
  }

  watch(id, () => {
    stopWatching()
    debate.value = null
    parentDebate.value = null
    events.value = []
    result.value = null
    load()
  }, { immediate: true })

  onBeforeUnmount(() => {
    loadTicket++
    stopWatching()
  })

  return { debate, parentDebate, events, result, error, workspace, base, load, ensureNames }
}
