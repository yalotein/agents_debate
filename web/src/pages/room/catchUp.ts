// The late joiner's summary (design 34 section 9.3): what stands in the room when a reader opens
// it. Counts only; the ledger's own states decide where a claim stands.
import type { ViewClaim } from '../../components/ledgerModel'
import type { Entry } from '../report/record'

export interface CatchUp {
  rounds: number
  speeches: number
  claims: number
  /** The claims still in play, by ledger state; conceded and agreed ones are only in `claims`. */
  open: number
  contested: number
  unanswered: number
  messages: number
}

/** `claimEvents` is the number of `claim.added` events, for a ledger that has not loaded (or failed). */
export function catchUp(round: number, claims: ViewClaim[], claimEvents: number, entries: Entry[]): CatchUp {
  // Without the ledger every claim event is a claim that opened, and nothing else is known about it.
  const unledgered = claims.length === 0 && claimEvents > 0
  const byState = (state: ViewClaim['state']) => claims.filter((claim) => claim.state === state).length
  return {
    rounds: round,
    speeches: entries.filter((entry) => entry.kind === 'speech').length,
    claims: unledgered ? claimEvents : claims.length,
    open: unledgered ? claimEvents : byState('open'),
    contested: byState('contested'),
    unanswered: byState('unanswered'),
    messages: entries.filter((entry) => entry.kind === 'message').length,
  }
}
