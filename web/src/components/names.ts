import type { Workspace } from '../api/identity'

/** A personal workspace has no name of its own: it reads "Personal" in the reader's language. */
export function workspaceName(ws: Workspace, t: (key: string) => string): string {
  return ws.kind === 'personal' ? t('workspace.personal') : (ws.name ?? ws.workspaceId)
}
