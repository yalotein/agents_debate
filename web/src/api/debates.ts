// The debate capabilities the pages use (design 20 section 3.2): one function per capability, named
// after its id. Shapes come from the generated schema, in camelCase. The room's live feed is the
// server-sent form of `events.list` (design 34 section 9.1), opened here and nowhere else.
import { call, convert, seg, toCamel, type Camel } from './client'
import limits from './limits.json'
import type { components } from './schema'

type Schemas = components['schemas']
export type Debate = Camel<Schemas['Debate']>
/** A row of `debates.list`: the summary with what its record says in short (the verdict, the claims by
 * final state, the labels carried from the parent). */
export type ListedDebate = Camel<Schemas['ListedDebate']>
export type Status = Debate['status']
export type SeatOut = Camel<Schemas['SeatOut']>
export type Seat = Camel<Schemas['Seat-Input']> // the result document's Seat is 'Seat-Output'
export type Settings = Camel<Schemas['Settings']>
export type DebateEvent = Camel<Schemas['Event']>
export type Result = Camel<Schemas['Result']>
export type ResultSeat = Camel<Schemas['Seat-Output']>
export type Position = Camel<Schemas['Position']>
export type ClaimItem = Camel<Schemas['ClaimItem']>
export type ReplyItem = Camel<Schemas['ReplyItem']>
export type OpenQuestion = Camel<Schemas['OpenQuestion']>
export type BlindSpot = Camel<Schemas['BlindSpot']>
export type Dissent = Camel<Schemas['Dissent']>
export type EvidenceSource = Camel<Schemas['Source']>
export type Carried = Camel<Schemas['Carried']>
export type Publication = Camel<Schemas['Publication']>
export type PublishedCounts = Camel<Schemas['PublishedCounts']>
export type PublishInclude = NonNullable<Schemas['PublishRequestBody']['include']>[number]
export type PublishBody = Camel<Schemas['PublishRequestBody']>
export type Ledger = Camel<Schemas['Ledger']>
export type LedgerClaim = Camel<Schemas['Claim']>
export type LedgerReply = Camel<Schemas['Reply']>
export type LedgerQuestion = Camel<Schemas['Question']>
export type LedgerBlindSpot = Camel<Schemas['BlindSpot']>
export type Agent = Camel<Schemas['Agent']>
export type CreateBody = Camel<Schemas['CreateRequestBody']>
export type MessageBody = Camel<Omit<Schemas['InterventionRequestBody'], 'kind'>> & { kind: 'comment' | 'question' | 'flag' }
export type Intervention = Camel<Schemas['Intervention']>
export type Offered = Camel<Schemas['Offered']>
export type UpdateBody = Camel<Schemas['UpdateRequestBody']>

export const ENDED: readonly Status[] = ['completed', 'stopped', 'failed']
export const LIVE: readonly Status[] = ['queued', 'running', 'paused']

const debates = (ws: string) => `/ad/v1/w/${seg(ws)}/debates`
const one = (ws: string, id: string) => `${debates(ws)}/${seg(id)}`

export interface ListQuery {
  status?: Status
  mine?: boolean
  q?: string
  limit?: number
  cursor?: string
}

export const debates_list = (ws: string, query: ListQuery) =>
  call<{ items: ListedDebate[]; nextCursor: string | null }>('GET', debates(ws), {
    query: { ...query, mine: query.mine ? 'true' : undefined },
  })
/** Every debate of the workspace: `debates.list` 200 rows at a time, as its cursor leads. The list
 * counts nothing, so a page that needs them all (the workspace memory page, the line of debates)
 * reads them all. `gone` ends the reading early, when a newer one has superseded it. */
export async function debates_all(ws: string, gone: () => boolean = () => false): Promise<ListedDebate[]> {
  const all: ListedDebate[] = []
  let cursor: string | undefined
  for (;;) {
    const page = await debates_list(ws, { limit: 200, cursor })
    if (gone()) return all
    all.push(...page.items)
    if (!page.nextCursor || page.nextCursor === cursor) break // the end, or a cursor that leads in a circle
    cursor = page.nextCursor
  }
  return all
}
export const debates_create = (ws: string, body: CreateBody) => call<Debate>('POST', debates(ws), { body })
export const debates_get = (ws: string, id: string) => call<Debate>('GET', one(ws, id))
export const debates_update = (ws: string, id: string, body: UpdateBody) =>
  call<Debate>('PATCH', one(ws, id), { body })
export const debates_delete = (ws: string, id: string) => call<null>('DELETE', one(ws, id))
export const debates_start = (ws: string, id: string) => call<Debate>('POST', `${one(ws, id)}/start`)
export const seats_assign = (ws: string, id: string, seatId: string, userId: string) =>
  call<Debate>('PUT', `${one(ws, id)}/seats/${seg(seatId)}/assignee`, { body: { userId } })
export const events_list = (ws: string, id: string, afterSeq: number) =>
  call<{ items: DebateEvent[]; lastSeq: number }>('GET', `${one(ws, id)}/events`, {
    query: { afterSeq, limit: 200 },
  })
export const result_get = (ws: string, id: string) => call<Result>('GET', `${one(ws, id)}/result`)
export const memory_publish = (ws: string, id: string, include?: PublishInclude[]) =>
  call<Publication>('POST', `${one(ws, id)}/memory-publication`, { body: include ? { include } : {} })
export const ledger_get = (ws: string, id: string) => call<Ledger>('GET', `${one(ws, id)}/ledger`)
export const agents_list = (ws: string) =>
  call<{ items: Agent[]; nextCursor: string | null }>('GET', `/ad/v1/w/${seg(ws)}/agents`, {
    query: { limit: 200 },
  })
export const debates_pause = (ws: string, id: string) => call<Debate>('POST', `${one(ws, id)}/pause`)
export const debates_resume = (ws: string, id: string) => call<Debate>('POST', `${one(ws, id)}/resume`)
export const debates_stop = (ws: string, id: string) => call<Debate>('POST', `${one(ws, id)}/stop`)
export const interventions_post = (ws: string, id: string, body: MessageBody) =>
  call<Intervention>('POST', `${one(ws, id)}/interventions`, { body })
export const seats_release = (ws: string, id: string, seatId: string) =>
  call<Debate>('PUT', `${one(ws, id)}/seats/${seg(seatId)}/assignee`, { body: { release: true } })
/** The caller's offered turn on this seat, with a fresh one-turn token; null (204) when none is open. */
export const turns_next = (ws: string, debateId: string, seatId: string) =>
  call<Offered | null>('POST', `/ad/v1/w/${seg(ws)}/turns/next`, { body: { debateId, seatId } })
export const turns_submit = (ws: string, turnId: string, turnToken: string, text: string, sources?: string[]) =>
  call<unknown>('POST', `/ad/v1/w/${seg(ws)}/turns/${seg(turnId)}/speech`, {
    body: sources?.length ? { turnToken, text, sources } : { turnToken, text },
  })
export const turns_decline = (ws: string, turnId: string, turnToken: string) =>
  call<unknown>('POST', `/ad/v1/w/${seg(ws)}/turns/${seg(turnId)}/decline`, { body: { turnToken } })

/** A frame the stream sends with no seq (design 34 section 9.1): never stored, never replayed. */
export type LiveFrame =
  | { type: 'presence'; users: { userId: string; displayName: string; role: string }[] }
  | { type: 'turn.progress'; turnId: string; phase: string; elapsedS: number }
  | { type: 'reset'; reason: 'slow' | 'auth' | 'limit' }
  | { type: 'ping' }

export interface StreamHandlers {
  event: (event: DebateEvent) => void
  frame: (frame: LiveFrame) => void
  open: () => void
  /** The connection dropped; `closed` when the browser will not retry it by itself. */
  drop: (closed: boolean) => void
}

/**
 * Follow a debate from `afterSeq`. The browser reconnects by itself and sends `Last-Event-ID`, so
 * the server resumes after the last stored event this page received. Returns the close function.
 */
export function events_stream(ws: string, id: string, afterSeq: number, on: StreamHandlers): () => void {
  const source = new EventSource(`${one(ws, id)}/events/stream?after_seq=${afterSeq}`)
  const parse = (message: MessageEvent) => convert(JSON.parse(message.data), toCamel) as Record<string, unknown>
  for (const type of limits.eventTypes) source.addEventListener(type, (m) => on.event(parse(m as MessageEvent) as DebateEvent))
  for (const type of ['presence', 'turn.progress', 'reset', 'ping'])
    source.addEventListener(type, (m) => on.frame({ ...parse(m as MessageEvent), type } as LiveFrame))
  source.onopen = () => on.open()
  source.onerror = () => on.drop(source.readyState === EventSource.CLOSED)
  return () => source.close()
}
