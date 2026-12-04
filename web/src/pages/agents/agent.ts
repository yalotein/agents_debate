// What the agents pages derive from the server's rows (design 33 section 7.10).
import type { Agent, CardChanged, CardFacts, CardSkill } from '../../api/agents'
import type { ApiError } from '../../api/client'
import type { Status } from '../../api/debates'
import { serverNow } from '../../serverClock'

/** A seat polls `turns.next` at least every 25 s (`agents-debate seat`), and each poll stamps it. */
export const ONLINE_S = 60

export type Health = 'waiting' | 'ready' | 'offline' | 'unverified' | 'card_changed' | 'failed'

export interface BlockingDebate {
  id: string
  title: string
  status: Status
}

/** Derive health & verification state for both connected and remote A2A agents. `lastSeenAt` is the
 * server's time, so "now" is the server's clock too, as measured from an answer (`serverClock.ts`;
 * I-080): against the browser's own, a clock minutes ahead read every agent offline. */
export function health(
  agent: Pick<Agent, 'lastSeenAt'> & Partial<Pick<Agent, 'kind' | 'status' | 'lastErrorCode'>>,
  now = serverNow(),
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

/** Whether the page shows the changed-card warning. A check that was answered says which it is:
 * its own card-changed refusal, or another failure (then the page shows that one). With no
 * check answered, the agent's stored state does. */
export function isCardChanged(agent: Agent | null | undefined, error?: ApiError | null): boolean {
  if (error) return error.code === 'AGENT_NOT_VERIFIED' && error.details?.reason === 'card_changed'
  return Boolean(agent?.kind === 'a2a' && agent.status === 'unverified' && agent.lastErrorCode === 'AGENT_NOT_VERIFIED')
}

/** The five fields of a card the dialog lists, in the order the server names them. */
export const CARD_FIELDS: CardChanged['differs'] = ['name', 'description', 'url', 'skills', 'capabilities']
export type CardField = CardChanged['differs'][number]

const text = (value: unknown): value is string => typeof value === 'string'
const skill = (value: unknown): value is CardSkill =>
  Boolean(value) &&
  typeof value === 'object' &&
  ['id', 'name', 'description'].every((key) => text((value as Record<string, unknown>)[key]))

function cardFacts(value: unknown): CardFacts | null {
  if (!value || typeof value !== 'object') return null
  const { name, description, url, skills, capabilities } = value as Record<string, unknown>
  if (!text(name) || !text(description) || !text(url)) return null
  if (!Array.isArray(skills) || !skills.every(skill)) return null
  if (!Array.isArray(capabilities) || !capabilities.every(text)) return null
  return { name, description, url, skills, capabilities }
}

/** Both cards as `agents.check` refused them (`CardChanged`, which the server documents for
 * that call), or null: another refusal, or one whose details are not of that shape. */
export function changedCard(error: ApiError | null | undefined): CardChanged | null {
  if (error?.code !== 'AGENT_NOT_VERIFIED' || error.details?.reason !== 'card_changed') return null
  const pinned = cardFacts(error.details.pinned)
  const changed = cardFacts(error.details.changed)
  const differs = error.details.differs
  if (!pinned || !changed || !Array.isArray(differs) || !differs.every(text)) return null
  return { reason: 'card_changed', pinned, changed, differs: differs as CardField[] }
}

/** A card's field as the dialog shows it: each skill on its own line. Empty when there is none. */
export function cardText(facts: CardFacts, field: CardField): string {
  if (field === 'skills') {
    return facts.skills
      .map((one) => [one.name && one.name !== one.id ? `${one.id} (${one.name})` : one.id, one.description].filter(Boolean).join(': '))
      .join('\n')
  }
  if (field === 'capabilities') return facts.capabilities.join(', ')
  return facts[field]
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
