// The links agents_memory mails point at `<origin>/workbench#/auth/<purpose>?token=...` (README ruling
// B4): an invite or reset sets a password, a magic link signs in. `#/password` is the operator's
// set-password link and `#/workspaces` is the mail an existing account gets with an invite.

export type Purpose = 'invite' | 'reset' | 'magic' | 'password' | 'workspaces'

export interface MailedLink {
  purpose: Purpose | null
  token: string | null
}

const PURPOSES: Purpose[] = ['invite', 'reset', 'magic', 'password', 'workspaces']

export function parseLink(hash: string): MailedLink {
  const [path, query = ''] = hash.replace(/^#/, '').split('?', 2)
  const name = path.replace(/^\/(auth\/)?/, '')
  const purpose = (PURPOSES as string[]).includes(name) ? (name as Purpose) : null
  return { purpose, token: new URLSearchParams(query).get('token') }
}

/** The token leaves the address bar and the history entry before any call is made. */
export function dropToken(location: Location, history: History): void {
  const [path] = location.hash.split('?', 1)
  history.replaceState(history.state, '', `${location.pathname}${path}`)
}
