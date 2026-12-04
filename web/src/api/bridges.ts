// The Feishu bridge's sender bindings (design 12 section 7, ruling F65): which chat sender a
// bridge account may speak for, as which account of the workspace. One function per capability,
// named after its id. All three are a workspace owner's (`bridges.list` too): the server answers a
// member with OWNER_REQUIRED, so a member's page never calls them.
import { call, seg, type Camel } from './client'
import type { components } from './schema'

type Schemas = components['schemas']
export type Binding = Camel<Schemas['Binding']>
export type BindBody = Camel<Schemas['BindRequestBody']>

const one = (ws: string, externalId?: string) =>
  `/ad/v1/w/${seg(ws)}/bridges/feishu/bindings${externalId === undefined ? '' : `/${seg(externalId)}`}`

export const bridges_list = (ws: string) => call<{ items: Binding[] }>('GET', one(ws))
/** Creates or replaces the binding of one sender: a second call for the same `externalId` wins. */
export const bridges_bind = (ws: string, externalId: string, body: BindBody) =>
  call<Binding>('PUT', one(ws, externalId), { body })
export const bridges_unbind = (ws: string, externalId: string) => call<null>('DELETE', one(ws, externalId))
