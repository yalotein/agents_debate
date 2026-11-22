// The agents directory and the server check (design 33 sections 7.10 and 7.14, design 34 section 10):
// connected agents, their seat tokens and `system.doctor`. One function per capability, named after
// its id; `agents_list` lives in debates.ts beside the seat builder that came first.
import { call, seg, type Camel } from './client'
import type { Agent } from './debates'
import type { components } from './schema'

type Schemas = components['schemas']
export type { Agent }
export type SeatToken = Camel<Schemas['SeatToken']>
export type NewSeatToken = Camel<Schemas['NewSeatToken']>
export type DoctorReport = Camel<Schemas['DoctorReport']>

const one = (ws: string, agent: string) => `/ad/v1/w/${seg(ws)}/agents/${seg(agent)}`

export const agents_register = (ws: string, name: string) =>
  call<Agent>('POST', `/ad/v1/w/${seg(ws)}/agents`, { body: { name, kind: 'connected' } })
export const agents_get = (ws: string, agent: string) => call<Agent>('GET', one(ws, agent))
export const agents_remove = (ws: string, agent: string) => call<null>('DELETE', one(ws, agent))
export const seat_tokens_create = (ws: string, agent: string) =>
  call<NewSeatToken>('POST', `${one(ws, agent)}/tokens`)
export const seat_tokens_list = (ws: string, agent: string) =>
  call<{ items: SeatToken[] }>('GET', `${one(ws, agent)}/tokens`)
export const seat_tokens_revoke = (ws: string, agent: string, tokenId: string) =>
  call<null>('DELETE', `${one(ws, agent)}/tokens/${seg(tokenId)}`)
export const system_doctor = () => call<DoctorReport>('GET', '/ad/v1/doctor')
