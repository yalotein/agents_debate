// What to do when the browser gives up on a debate's stream for good (design 34 section 9.6). A
// stream the server refuses at its gate is not retried: the session may have ended (sign in over
// the room), or the reader may have lost the debate or its workspace (the permission block). The
// room store and the review step's lobby share `gaveUp`; each says in its own way what it was told.
import { ApiError } from '../../api/client'
import { debates_get } from '../../api/debates'

/** The back-off steps of a reopen, in seconds; the caller adds up to 20 percent jitter. */
export const BACKOFF = [1, 2, 4, 8, 15]

/** The seconds before the next reopen: the step of this attempt, with up to 20 percent jitter. */
export const backoffSeconds = (attempt: number): number =>
  BACKOFF[Math.min(attempt, BACKOFF.length - 1)] * (1 + (Math.random() - 0.5) * 0.4)

/** The server refused this reader for good: the debate is gone, or the membership was lost. */
export const lostAccess = (caught: ApiError) => caught.status === 403 || caught.status === 404

/** The session ended: a 401, or the server's own word for it. */
export const sessionEnded = (caught: ApiError) => caught.status === 401 || caught.code === 'UNAUTHORIZED'

/**
 * One plain call, made after the stream was refused for good. It answers the refusal when the
 * server refused this reader (401, 403 or 404), and `retry` for anything else: a network that is
 * down, a server that restarts or a rate limit failed the stream, not the reader.
 */
export async function gate(
  ws: string,
  id: string,
): Promise<{ refused: ApiError } | 'retry'> {
  try {
    await debates_get(ws, id)
  } catch (caught) {
    if (caught instanceof ApiError && (caught.status === 401 || lostAccess(caught))) {
      return { refused: caught }
    }
  }
  return 'retry'
}

/** What the owner of a stream the browser gave up on does with the gate's answer (section 9.6). */
export interface GaveUp {
  /** The stream is still the owner's: not reopened, stopped or left while the gate call was out. */
  current: () => boolean
  /** Only the stream failed: reopen after the back-off. */
  retry: () => void
  /** The server refused this reader for good because the session ended: what a 401 on a write does for the same owner. */
  signedOut: (caught: ApiError) => void
  /** The server refused this reader for good for another reason (403, 404). */
  refused: (caught: ApiError) => void
}

/** The browser gave up on a stream for good: one plain call says whether the server refused this
 * reader, and the back-off goes on only when it did not. Nothing happens for a stream that was
 * reopened, stopped or left while the call was out. */
export async function gaveUp(ws: string, id: string, owner: GaveUp): Promise<void> {
  const answer = await gate(ws, id)
  if (!owner.current()) return
  if (answer === 'retry') owner.retry()
  else if (sessionEnded(answer.refused)) owner.signedOut(answer.refused)
  else owner.refused(answer.refused)
}
