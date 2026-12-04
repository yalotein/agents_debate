// The draft the guided flow edits (design 32 section 7.4). It is saved on the server from the first
// "Next" (`debates.create`), then field by field (`debates.update`), so the flow resumes on another
// device and `agents-debate debates show` reads the same object. A human seat's holder is not part of
// the request: after the seats are saved, `seats.assign` gives each seat to its member.
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { ApiError } from '../../api/client'
import { system_doctor } from '../../api/agents'
import {
  debates_create,
  debates_get,
  debates_update,
  seats_assign,
  type Debate,
  type Settings,
  type UpdateBody,
} from '../../api/debates'
import type { Member } from '../../api/identity'
import { loadMemberNames, recordName, resolveName } from '../../components/names'
import { useSession } from '../../stores/session'
import { codexOffered as offered, inherited, limits, toRequest, type Defaults, type DraftSeat } from './plan'

export type Language = 'auto' | 'en' | 'zh'

const settings = (): Settings => ({
  rounds: limits.roundsDefault,
  earlyStop: true, // the service default: skip to closing once the claim ledger settles
  webSearch: true,
  interventions: 'all', // matches service default (ruling F63, NEW-243)
  limits: { maxDurationMinutes: limits.durationMinutes, maxPauseMinutes: 1440 },
  memory: { shareWithRemote: false },
})

function mergeSettings(raw: Partial<Settings> | undefined): Settings {
  const base = settings()
  return {
    ...base,
    ...raw,
    limits: { ...base.limits!, ...(raw?.limits ?? {}) },
    memory: { shareWithRemote: raw?.memory?.shareWithRemote === true },
  }
}

export const useDraft = defineStore('draft', () => {
  const ws = ref('')
  const debate = ref<Debate | null>(null)
  const fromDebateId = ref<string | null>(null)
  const parentDebate = ref<Debate | null>(null)
  const topic = ref('')
  const title = ref('')
  const brief = ref('')
  const language = ref<Language>('auto')
  const seats = ref<DraftSeat[]>([])
  const config = ref<Settings>(settings())
  const savedAt = ref<Date | null>(null)
  const saveError = ref<ApiError | null>(null)
  const names = ref(new Map<string, string>())
  /** The brief a follow-up starts from when its host ticked what to carry (I-040): the parent's
   * brief and the ticked items. Kept for that parent until a draft is created from it. */
  const carried = ref<{ parentId: string; brief: string } | null>(null)
  /** One key for every create of this draft: one asked for again after its answer was lost
   * returns the debate that exists and makes no second draft (ruling B9, ADWEB-12). */
  const createKey = ref('')
  const id = computed(() => debate.value?.id ?? null)
  let namesTicket = 0
  let parentTicket = 0

  function carry(parentId: string, brief: string) {
    carried.value = { parentId, brief }
  }

  function uncarry(parentId: string) {
    if (carried.value?.parentId === parentId) carried.value = null
  }

  async function loadNames(workspace: string): Promise<void> {
    const mine = ++namesTicket
    const session = useSession()
    if (session.me) recordName(names.value, session.me.userId, session.me.email)
    const personal = session.workspaces?.find((w) => w.workspaceId === workspace)?.kind === 'personal'
    const loaded = await loadMemberNames(workspace, session.me, personal)
    if (mine !== namesTicket) return
    for (const [uid, name] of loaded) recordName(names.value, uid, name)
  }

  function rememberMembers(list: Member[]) {
    for (const member of list) recordName(names.value, member.userId, member.email)
  }

  /** Whether a live runner offers `codex` now, as the Agents page reads it (`system.doctor`; ruling
   * F103): false until the report says so, and when the report cannot be read. The roster offers the
   * kind exactly while this is true; the service refuses the seat when the draft is created or its
   * roster is saved and no runner offers the kind, whatever this was when the roster was read. */
  const codexOffered = ref(false)

  async function readOffered(): Promise<void> {
    try {
      codexOffered.value = offered(await system_doctor())
    } catch {
      codexOffered.value = false // not read: the kind stays listed disabled, as with no runner
    }
  }

  const nameOf = (userId: string | null | undefined) => resolveName(names.value, useSession().me, userId)

  /** A new debate starts from the default seats, which the roster step then edits. */
  function begin(workspace: string, question: string, start: DraftSeat[]) {
    parentTicket++
    createKey.value = crypto.randomUUID()
    if (ws.value !== workspace) names.value = new Map()
    ws.value = workspace
    debate.value = null
    fromDebateId.value = null
    parentDebate.value = null
    topic.value = question
    title.value = ''
    brief.value = ''
    language.value = 'auto'
    seats.value = start
    config.value = settings()
    savedAt.value = null
    saveError.value = null
    void loadNames(workspace)
  }

  /** A follow-up draft (`?from=<id>`, F70 / 35 B7): prefill editable topic, brief, seats and config from parent.
   * The brief is the one the follow-up dialog wrote for this parent, when it kept one (I-040). */
  async function beginFromParent(workspace: string, parentId: string, defaults: Defaults) {
    const mine = ++parentTicket
    // The dialog's button runs this before each create, so the key stays while the same parent's
    // earlier attempt made no draft: a press made again after its create's answer was lost
    // returns that draft, not a second one (B9, ADWEB-12; read before the store is reset).
    const again =
      fromDebateId.value === parentId && ws.value === workspace && debate.value === null && createKey.value !== ''
    if (!again) createKey.value = crypto.randomUUID()
    if (ws.value !== workspace) names.value = new Map()
    ws.value = workspace
    debate.value = null
    fromDebateId.value = parentId
    parentDebate.value = null
    savedAt.value = null
    saveError.value = null
    const [parent] = await Promise.all([debates_get(workspace, parentId), loadNames(workspace), readOffered()])
    if (mine !== parentTicket) return
    parentDebate.value = parent
    fromDebateId.value = parent.id
    topic.value = parent.topic
    title.value = parent.title
    brief.value = carried.value?.parentId === parentId ? carried.value.brief : parent.brief
    language.value = (parent.language as Language | null) ?? 'auto'
    config.value = mergeSettings(parent.config as Partial<Settings>)
    if (parent.seats.length) fillSeats(parent)
    else seats.value = defaults.seats
    // A follow-up's human seats are the starter's: the service gives a new human seat to whoever
    // creates the debate, so the roster never shows the parent's holder as if they would hold it
    // (I-056).
    const me = useSession().me?.userId ?? null
    seats.value = seats.value.map((seat) => (seat.kind === 'human' ? { ...seat, holder: me } : seat))
    // What the service refuses (a reserved name, a Codex seat while no live runner offers the kind)
    // is put right before the first create: the draft is made, and the roster step shows the seat
    // to rename (ADWEB-20). A parent's Codex seat is kept while the kind is offered (F103).
    seats.value = inherited(seats.value, defaults, codexOffered.value)
  }

  function fillSeats(found: Debate) {
    seats.value = found.seats.map((seat) => ({
      name: seat.name, stance: seat.stance, kind: seat.kind, role: seat.role ?? '', model: seat.model ?? null,
      agent: seat.agent ?? null, holder: seat.userId ?? null,
    }))
  }

  function fill(found: Debate) {
    debate.value = found
    fromDebateId.value = found.fromDebateId ?? null
    if (!found.fromDebateId) parentDebate.value = null
    topic.value = found.topic
    title.value = found.title
    brief.value = found.brief
    language.value = (found.language as Language | null) ?? 'auto'
    config.value = mergeSettings(found.config as Partial<Settings>)
    fillSeats(found)
  }

  async function load(workspace: string, debateId: string) {
    const mine = ++parentTicket
    if (ws.value !== workspace) names.value = new Map()
    ws.value = workspace
    const [found] = await Promise.all([debates_get(workspace, debateId), loadNames(workspace)])
    if (mine !== parentTicket) return
    fill(found)
    if (found.fromDebateId && parentDebate.value?.id !== found.fromDebateId) {
      void debates_get(workspace, found.fromDebateId)
        .then((parent) => {
          if (mine === parentTicket) parentDebate.value = parent
        })
        .catch(() => undefined)
    }
  }

  // Saves run one after another, each sending the state as it is when its turn comes, so a slow
  // answer can never put back an older roster over a newer one.
  let queue: Promise<unknown> = Promise.resolve()

  function guard<T>(work: () => Promise<T>): Promise<T> {
    const run = async () => {
      saveError.value = null
      try {
        const done = await work()
        savedAt.value = new Date()
        return done
      } catch (caught) {
        saveError.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
        throw saveError.value
      }
    }
    const next = queue.then(run, run)
    queue = next.catch(() => undefined)
    return next
  }

  async function create(): Promise<string> {
    return guard(async () => {
      const made = await debates_create(ws.value, {
        topic: topic.value.trim(), title: title.value.trim(), brief: brief.value.trim(),
        language: language.value === 'auto' ? null : language.value,
        seats: toRequest(seats.value), config: config.value, start: false,
        idempotencyKey: createKey.value,
        ...(fromDebateId.value ? { fromDebateId: fromDebateId.value } : {}),
      })
      fill(made)
      carried.value = null // the draft holds the brief now
      return made.id
    })
  }

  async function save(body: UpdateBody) {
    const done = await guard(() => debates_update(ws.value, id.value as string, body))
    debate.value = done
  }

  async function saveSeats(me: string) {
    await guard(async () => {
      const sent = seats.value.map((seat) => ({ ...seat })) // the roster stays editable during the await
      let done = await debates_update(ws.value, id.value as string, { seats: toRequest(sent) })
      for (const [i, seat] of sent.entries()) {
        const stored = done.seats[i]
        if (seat.kind === 'human' && seat.holder && seat.holder !== me && stored?.userId !== seat.holder)
          done = await seats_assign(ws.value, done.id, stored.id, seat.holder)
      }
      debate.value = done // the builder's own seats stay: they may already hold a newer change
    })
  }

  return {
    ws, debate, id, fromDebateId, parentDebate, topic, title, brief, language, seats, config, savedAt, saveError, names,
    carried, carry, uncarry, begin, beginFromParent, load, create, save, saveSeats, rememberMembers, nameOf,
    codexOffered, readOffered,
  }
})
