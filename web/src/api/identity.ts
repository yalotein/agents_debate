// The identity capabilities (design 20 section 3.2, ruling B1): pass-throughs to agents_memory.
// One function per capability, named after its operationId. Request shapes come from the generated
// schema; agents_memory's answers pass through AD as they came, so their shapes are written here.
// The optional fields are ones a page shows when agents_memory sends them: an invitee's `email`
// on a team's invites, the inviter's `invitedByEmail` on the caller's own (I-048 b), a key's
// `keyPrefix`, `keyLast4` and `lastUsedAt` (I-055). Each is null when its row has none, and a page
// falls back to what it drew before the field came: the account id, the role alone, no masked key.
import { call, seg, type Camel } from './client'
import type { components } from './schema'

type Schemas = components['schemas']
export type Role = 'owner' | 'member'

export interface Me {
  userId: string
  email: string | null
  authMethod: string
  keyKind: string | null
}
export interface Session {
  userId: string
  email: string
  expiresAt: string
}
export interface Workspace {
  workspaceId: string
  name: string | null
  kind: 'personal' | 'team'
  role: Role
}
export interface Member {
  userId: string
  email: string | null
  status: string | null
  role: Role
  addedAt: string
}
export interface Invite {
  inviteId: string
  userId: string
  /** The invitee's address, shown in place of the account id; null when their account has none. */
  email?: string | null
  role: Role
  invitedBy: string
  status: string
  createdAt: string
  expiresAt: string
}
/** `invites.mine`: the caller's pending invites. */
export interface MyInvite {
  inviteId: string
  teamId: string
  teamName: string | null
  role: Role
  /** The inviter's account id: never shown (ruling F40 names a person by the email part, else not at all). */
  invitedBy: string
  /** The inviter's address, by which the accept page names them; null when their account has none. */
  invitedByEmail?: string | null
  expiresAt: string
}
export interface ServiceMeta {
  service: string
  version: string
  minCli: string
  memoryPublicUrl: string | null
}
export interface Key {
  keyId: string
  label: string
  /** The key's shape and when it was last used: null for a key minted before agents_memory kept them, and until it is used. */
  keyPrefix?: string | null
  keyLast4?: string | null
  status: string
  createdAt: string | null
  lastUsedAt?: string | null
  expiresAt: string | null
  pinnedWorkspaceId: string | null
}
export interface NewKey extends Key {
  apiKey: string
}
/** `members.add`: a new account joins at once (pending); an existing one gets an invite. */
export interface Added {
  userId: string
  role: Role
  inviteId?: string
  accountStatus?: string
}

const V = '/ad/v1'
const team = (ws: string) => `${V}/w/${seg(ws)}`

export const auth_login = (body: Camel<Schemas['LoginBody']>) =>
  call<Session>('POST', `${V}/auth/session`, { body })
export const auth_logout = () => call<null>('DELETE', `${V}/auth/session`)
export const auth_whoami = () => call<Me>('GET', `${V}/me`)
export const auth_reset_request = (body: Camel<Schemas['EmailBody']>) =>
  call<null>('POST', `${V}/auth/password-reset`, { body })
export const auth_magic_request = (body: Camel<Schemas['EmailBody']>) =>
  call<null>('POST', `${V}/auth/magic-link`, { body })
export const auth_password_set = (body: Camel<Schemas['TokenPasswordBody']>) =>
  call<null>('POST', `${V}/auth/password`, { body })
export const auth_reset_confirm = (body: Camel<Schemas['TokenPasswordBody']>) =>
  call<Session>('POST', `${V}/auth/password-reset/confirm`, { body })
export const auth_magic_redeem = (body: Camel<Schemas['TokenBody']>) =>
  call<Session>('POST', `${V}/auth/magic-link/redeem`, { body })

export const workspaces_list = () =>
  call<{ workspaces: Workspace[] }>('GET', `${V}/workspaces`)
export const workspaces_create = (body: Camel<Schemas['WorkspaceNameBody']>) =>
  call<{ teamId: string }>('POST', `${V}/workspaces`, { body })

export const members_list = (ws: string, cursor?: string) =>
  call<{ members: Member[]; nextCursor: string | null }>('GET', `${team(ws)}/members`, { query: { cursor } })
export const members_add = (ws: string, body: Camel<Schemas['AccountBody']>) =>
  call<Added>('POST', `${team(ws)}/members`, { body })
export const members_remove = (ws: string, userId: string) =>
  call<null>('DELETE', `${team(ws)}/members/${seg(userId)}`)

export const invites_create = (ws: string, body: Camel<Schemas['AccountBody']>) =>
  call<{ inviteId: string; expiresAt: string; mailSent: boolean }>('POST', `${team(ws)}/invites`, { body })
export const invites_list = (ws: string) => call<{ invites: Invite[] }>('GET', `${team(ws)}/invites`)
export const invites_mine = () => call<{ invites: MyInvite[] }>('GET', `${V}/invites`)
export const invites_revoke = (ws: string, inviteId: string) =>
  call<null>('DELETE', `${team(ws)}/invites/${seg(inviteId)}`)
export const invites_accept = (inviteId: string) =>
  call<{ teamId: string; status: string }>('POST', `${V}/invites/${seg(inviteId)}/accept`)
export const service_meta = () => call<ServiceMeta>('GET', `${V}/meta`)

export const keys_list = (cursor?: string) =>
  call<{ keys: Key[]; nextCursor: string | null }>('GET', `${V}/keys`, { query: { cursor } })
export const keys_create = (body: Camel<Schemas['KeyCreateBody']>) =>
  call<NewKey>('POST', `${V}/keys`, { body })
export const keys_revoke = (keyId: string) => call<null>('DELETE', `${V}/keys/${seg(keyId)}`)
