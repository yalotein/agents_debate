// Dates (design 31 section 4.14): the reader language and the browser's time zone, 24-hour.
// English "21 Nov 2026, 15:02", Chinese "2026年11月21日 15:02"; under 24 hours old, relative.
// A time the server sent is read against the server's clock, not the browser's own (I-095).
import { i18n } from './i18n'
import { serverNow } from './serverClock'

const LOCALES = { en: 'en-GB', zh: 'zh-CN' } as const

function locale(): string {
  return LOCALES[i18n.global.locale.value as keyof typeof LOCALES] ?? 'en-GB'
}

export function absolute(value: string | Date, withTime = true): string {
  const options: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'short', year: 'numeric' }
  if (withTime) Object.assign(options, { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
  return new Intl.DateTimeFormat(locale(), options).format(new Date(value))
}

export function clock(value: Date): string {
  return new Intl.DateTimeFormat(locale(), { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(value)
}

/** Relative under 24 hours ("3 min ago", "3 分钟前"), else the date; the tooltip holds `absolute`.
 * A time's age is read on the server's clock (`serverClock.ts`): every timestamp the server sends
 * is on it, and the browser's own may stand minutes from it. Until an answer is measured, the
 * browser's clock stands in. A caller that holds a time of the browser's own passes it as `now`. */
export function when(value: string | Date, now = serverNow()): string {
  const seconds = Math.round((new Date(value).getTime() - now) / 1000)
  if (Math.abs(seconds) >= 86400) return absolute(value, false)
  const format = new Intl.RelativeTimeFormat(locale(), { numeric: 'auto' })
  if (Math.abs(seconds) < 60) return format.format(seconds, 'second')
  if (Math.abs(seconds) < 3600) return format.format(Math.round(seconds / 60), 'minute')
  return format.format(Math.round(seconds / 3600), 'hour')
}
