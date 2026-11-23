// What the agents pages derive from the server's rows (design 33 section 7.10).
import type { Agent } from '../../api/agents'
import type { ApiError } from '../../api/client'
import type { Status } from '../../api/debates'

/** A seat polls `turns.next` at least every 25 s (`agents-debate seat`), and each poll stamps it. */
export const ONLINE_S = 60

export type Health = 'waiting' | 'ready' | 'offline' | 'unverified' | 'card_changed' | 'failed'

export interface BlockingDebate {
  id: string
  title: string
  status: Status
}

/** Derive health & verification state for both connected and remote A2A agents. */
export function health(
  agent: Pick<Agent, 'lastSeenAt'> & Partial<Pick<Agent, 'kind' | 'status' | 'lastErrorCode'>>,
  now = Date.now(),
): Health {
  if (agent.kind === 'a2a') {
    if (agent.status === 'healthy') return 'ready'
    if (agent.status === 'unverified' && agent.lastErrorCode === 'AGENT_NOT_VERIFIED') return 'card_changed'
    if (agent.status === 'unverified') return 'unverified'
    return 'failed'
  }
  if (!agent.lastSeenAt) return 'waiting'
  return now - new Date(agent.lastSeenAt).getTime() <= ONLINE_S * 1000 ? 'ready' : 'offline'
}

export function healthBadgeClass(state: Health): string {
  if (state === 'ready') return 'badge-link-ok'
  if (state === 'card_changed') return 'badge-warn'
  if (state === 'failed') return 'badge-link-bad'
  return ''
}

export function agentHost(cardUrl: string | null | undefined): string {
  if (!cardUrl) return ''
  try {
    return new URL(cardUrl).host
  } catch {
    return cardUrl
  }
}

export function isCardChanged(agent: Agent | null | undefined, error?: ApiError | null): boolean {
  if (error?.code === 'AGENT_NOT_VERIFIED' && error.details?.reason === 'card_changed') return true
  return Boolean(agent?.kind === 'a2a' && agent.status === 'unverified' && agent.lastErrorCode === 'AGENT_NOT_VERIFIED')
}

export function blockingDebates(error: ApiError | null | undefined): BlockingDebate[] {
  if (error?.code !== 'AGENT_IN_USE' || !Array.isArray(error.details?.debates)) return []
  return error.details.debates.filter(
    (item): item is BlockingDebate =>
      Boolean(item && typeof item === 'object' && typeof (item as BlockingDebate).id === 'string'),
  )
}

const CONTROL = /[\p{Cc}\p{Cf}]/u // a terminal escape or a bidi override survives quoting

/** A POSIX shell word: a name another member chose is pasted into someone's terminal. */
export function shellWord(value: string): string {
  if (CONTROL.test(value)) throw new Error('a control character cannot be pasted safely')
  return /^[\w.:/@%+=,-]+$/.test(value) ? value : `'${value.replaceAll("'", `'\\''`)}'`
}

/** The commands that seat this agent on its own machine; the token goes in on stdin, not in history. */
/** A name with a control character (registered before the server refused them) gets no command. */
export function seatCommands(origin: string, ws: string, name: string): string[] {
  const address = `export AGENTS_DEBATE_URL=${shellWord(origin)}`
  if (CONTROL.test(name)) return [address]
  // `--agent=NAME`: a name that starts with `-` is still the value, not an option
  return [address, `agents-debate --workspace ${shellWord(ws)} seat --agent=${shellWord(name)} --provider claude_code --seat-token-stdin`]
}
