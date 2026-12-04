// The room's server-sent stream in the words the room store keeps (design 34 section 9): what its
// states are, which stored events change what, and how long the store waits before it reopens a
// silent stream or refreshes a room it may only watch. What happens when the browser gives up on
// the stream is in `reconnect.ts`, beside this file.

export type Connection = 'connecting' | 'connected' | 'reconnecting' | 'offline'

/** The stream's line after a drop or a `reset` (design 34 section 9.6): how long, and how much came back. */
export interface RestoredNotice {
  /** The last event that came back: the line follows it in the stream. */
  seq: number
  count: number
  durationS: number
}

/** No frame for this long during a live debate: reopen (pings come every 15 s). */
export const SILENT_MS = 30000
/** A full room refreshes its snapshot this often. */
export const SNAPSHOT_MS = 15000
/** Stored events after which the debate summary is read again (9.5). */
export const SUMMARY = /^(debate\.|control\.|seat\.|round\.started|result\.ready)/
/** The stored events the ledger is brought along with, one by one. */
export const LEDGER_EVENTS = new Set([
  'claim.added',
  'reply.added',
  'claim.status_changed',
  'question.added',
  'question.answered',
  'blind_spot.added',
])
/** What makes a reader a late joiner: a speech or a claim was already stored (design 34 section 9.3). */
export const HISTORY = new Set(['speech.accepted', 'claim.added'])
