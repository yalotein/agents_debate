// What the agents pages derive from the server's rows (design 33 section 7.10).
import type { Agent } from '../../api/agents'

/** A seat polls `turns.next` at least every 25 s (`agents-debate seat`), and each poll stamps it. */
export const ONLINE_S = 60

export type Health = 'waiting' | 'ready' | 'offline'

/** Never seen: waiting for the agent to connect; seen within ONLINE_S: ready; else offline. */
export function health(agent: Pick<Agent, 'lastSeenAt'>, now = Date.now()): Health {
  if (!agent.lastSeenAt) return 'waiting'
  return now - new Date(agent.lastSeenAt).getTime() <= ONLINE_S * 1000 ? 'ready' : 'offline'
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
