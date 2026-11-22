// The draft the guided flow edits (design 32 section 7.4). It is saved on the server from the first
// "Next" (`debates.create`), then field by field (`debates.update`), so the flow resumes on another
// device and `agents-debate debates show` reads the same object. A human seat's holder is not part of
// the request: after the seats are saved, `seats.assign` gives each seat to its member.
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { ApiError } from '../../api/client'
import {
  debates_create,
  debates_get,
  debates_update,
  seats_assign,
  type Debate,
  type Settings,
  type UpdateBody,
} from '../../api/debates'
import { limits, toRequest, type DraftSeat } from './plan'

export type Language = 'auto' | 'en' | 'zh'

const settings = (): Settings => ({
  rounds: limits.roundsDefault,
  earlyStop: true, // the service default: skip to closing once the claim ledger settles
  webSearch: true,
  interventions: 'hosts', // the create flow preselects "the host only" (design 30 section 6.4)
  limits: { maxDurationMinutes: limits.durationMinutes, maxPauseMinutes: 1440 },
})

export const useDraft = defineStore('draft', () => {
  const ws = ref('')
  const debate = ref<Debate | null>(null)
  const topic = ref('')
  const title = ref('')
  const brief = ref('')
  const language = ref<Language>('auto')
  const seats = ref<DraftSeat[]>([])
  const config = ref<Settings>(settings())
  const savedAt = ref<Date | null>(null)
  const saveError = ref<ApiError | null>(null)
  const id = computed(() => debate.value?.id ?? null)

  /** A new debate starts from the default seats, which the roster step then edits. */
  function begin(workspace: string, question: string, start: DraftSeat[]) {
    ws.value = workspace
    debate.value = null
    topic.value = question
    title.value = ''
    brief.value = ''
    language.value = 'auto'
    seats.value = start
    config.value = settings()
    savedAt.value = null
    saveError.value = null
  }

  function fillSeats(found: Debate) {
    seats.value = found.seats.map((seat) => ({
      name: seat.name, stance: seat.stance, kind: seat.kind, role: seat.role ?? '', model: seat.model ?? null,
      agent: seat.agent ?? null, holder: seat.userId ?? null,
    }))
  }

  function fill(found: Debate) {
    debate.value = found
    topic.value = found.topic
    title.value = found.title
    brief.value = found.brief
    language.value = (found.language as Language | null) ?? 'auto'
    config.value = { ...settings(), ...(found.config as Partial<Settings>) }
    fillSeats(found)
  }

  async function load(workspace: string, debateId: string) {
    ws.value = workspace
    fill(await debates_get(workspace, debateId))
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
      })
      fill(made)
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

  return { ws, debate, id, topic, title, brief, language, seats, config, savedAt, saveError, begin, load, create, save, saveSeats }
})
