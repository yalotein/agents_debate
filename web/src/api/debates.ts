// The debate capabilities the pages of row 6.2 use (design 20 section 3.2): one function per
// capability, named after its id. Shapes come from the generated schema, in camelCase.
import { call, seg, type Camel } from './client'
import type { components } from './schema'

type Schemas = components['schemas']
export type Debate = Camel<Schemas['Debate']>
export type DebateSummary = Camel<Schemas['DebateSummary']>
export type Status = Debate['status']
export type SeatOut = Camel<Schemas['SeatOut']>
export type Seat = Camel<Schemas['Seat']>
export type Settings = Camel<Schemas['Settings']>
export type DebateEvent = Camel<Schemas['Event']>
export type Result = Camel<Schemas['Result']>
export type Agent = Camel<Schemas['Agent']>
export type CreateBody = Camel<Schemas['CreateRequestBody']>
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
  call<{ items: DebateSummary[]; nextCursor: string | null }>('GET', debates(ws), {
    query: { ...query, mine: query.mine ? 'true' : undefined },
  })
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
export const agents_list = (ws: string) =>
  call<{ items: Agent[]; nextCursor: string | null }>('GET', `/ad/v1/w/${seg(ws)}/agents`, {
    query: { limit: 200 },
  })
