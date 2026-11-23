// What to do when the browser gives up on a debate's stream for good (design 34 section 9.6). A
// stream the server refuses at its gate is not retried: the session may have ended (sign in over
// the room), or the reader may have lost the debate or its workspace (the permission block).
import { ApiError } from '../../api/client'
import { debates_get } from '../../api/debates'

/** The back-off steps of a reopen, in seconds; the caller adds up to 20 percent jitter. */
export const BACKOFF = [1, 2, 4, 8, 15]

/** The server refused this reader for good: the debate is gone, or the membership was lost. */
export const lostAccess = (caught: ApiError) => caught.status === 403 || caught.status === 404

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
