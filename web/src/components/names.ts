import { members_list, type Me, type Workspace } from '../api/identity'

/** A personal workspace has no name of its own: it reads "Personal" in the reader's language. */
export function workspaceName(ws: Workspace, t: (key: string) => string): string {
  return ws.kind === 'personal' ? t('workspace.personal') : (ws.name ?? ws.workspaceId)
}

/** What the room calls a person (ruling F40): the email part before `@`, else the user id. */
export function senderName(emailOrName: string | null | undefined, userId = ''): string {
  const trimmed = (emailOrName ?? '').trim()
  const at = trimmed.indexOf('@')
  const head = (at >= 0 ? trimmed.slice(0, at) : trimmed).trim()
  return head || userId
}

/** Record a candidate name for `userId` without letting a raw id clobber a resolved name. */
export function recordName(map: Map<string, string>, userId: string, candidate: string | null | undefined): void {
  if (!userId) return
  const resolved = senderName(candidate, userId)
  if (resolved !== userId || !map.has(userId)) map.set(userId, resolved)
}

/** Resolve a person's F40 room name from cached members, the signed-in user, or an optional hint. */
export function resolveName(
  map: Map<string, string>,
  me: Me | null | undefined,
  userId: string | null | undefined,
  hint?: string | null,
): string {
  if (!userId) return ''
  const known = map.get(userId)
  if (known && known !== userId) return known
  if (me && me.userId === userId) {
    const mine = senderName(me.email, userId)
    if (mine !== userId) return mine
  }
  if (hint) {
    const fromHint = senderName(hint, userId)
    if (fromHint !== userId) return fromHint
  }
  return known ?? userId
}

/** Load workspace members (paginated) and `me` into a fresh `userId -> F40 name` map. */
export async function loadMemberNames(
  ws: string,
  me: Me | null | undefined,
  isPersonal = false,
): Promise<Map<string, string>> {
  const out = new Map<string, string>()
  if (me) recordName(out, me.userId, me.email)
  if (!ws || isPersonal) return out
  try {
    let cursor: string | undefined
    for (let i = 0; i < 20; i++) {
      const page = await members_list(ws, cursor)
      for (const member of page.members) recordName(out, member.userId, member.email)
      if (!page.nextCursor || page.nextCursor === cursor) break
      cursor = page.nextCursor
    }
  } catch {
    // a personal workspace has no member list to read: names come from `me` and presence
  }
  return out
}
