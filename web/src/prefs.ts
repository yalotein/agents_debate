// Room preferences (design 33 section 7.14): kept in this browser, applied the moment they are
// chosen, no Save button. Follow: a room opens at the newest speech. Speech text size: 16, 18 or 20.
import { reactive, watch } from 'vue'

export const SIZES = [16, 18, 20] as const
const KEY = 'ad.room_prefs'

/** What localStorage holds, kept only where it is a value the page offers. */
export function readPrefs(raw: string | null): { follow: boolean; speechSize: (typeof SIZES)[number] } {
  let stored: Record<string, unknown> = {}
  try {
    stored = JSON.parse(raw ?? '{}') ?? {}
  } catch {
    stored = {}
  }
  const size = SIZES.find((value) => value === stored.speechSize)
  return { follow: stored.follow !== false, speechSize: size ?? 16 }
}

export const prefs = reactive(readPrefs(localStorage.getItem(KEY)))
watch(prefs, (value) => localStorage.setItem(KEY, JSON.stringify(value)))
