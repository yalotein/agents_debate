// Reader language (design 40 section 2.1, 31 section 4): the cookie `ad_ui_language`, else the
// browser's languages, else en. The switch writes the cookie, sets <html lang> and `X-AD-Lang`, and
// takes effect without a reload. One flat catalogue per locale, kept in five files by area, each
// under the size rule's 500 lines: the shell and the workspace pages in *.json, a debate's setup
// in *.setup.json, the room and its ledger in *.room.json, the report, memory and lineage in
// *.report.json, and the keys, connection help, agents and settings in *.access.json; a key
// missing in zh shows the English.
import { createI18n } from 'vue-i18n'
import { setApiLang } from './api/client'
import enAccess from './locales/en.access.json'
import enCore from './locales/en.json'
import enReport from './locales/en.report.json'
import enRoom from './locales/en.room.json'
import enSetup from './locales/en.setup.json'
import zhAccess from './locales/zh.access.json'
import zhCore from './locales/zh.json'
import zhReport from './locales/zh.report.json'
import zhRoom from './locales/zh.room.json'
import zhSetup from './locales/zh.setup.json'

export type Lang = 'en' | 'zh'
export const COOKIE = 'ad_ui_language'
/** The files of each locale's catalogue, merged in this order; a key is in one of them only. */
export const CATALOGUE_FILES: Record<Lang, Record<string, string>[]> = {
  en: [enCore, enSetup, enRoom, enReport, enAccess],
  zh: [zhCore, zhSetup, zhRoom, zhReport, zhAccess],
}
const catalogue = (lang: Lang): Record<string, string> => Object.assign({}, ...CATALOGUE_FILES[lang])

/** Lower-case, cut at the first `-`, `_` or `.`, keep it when it is en or zh (the server's rule). */
export function pickLang(value: string | null | undefined): Lang | null {
  const head = (value ?? '').toLowerCase().split(/[-_.]/)[0]
  return head === 'en' || head === 'zh' ? head : null
}

export function initialLang(cookie = document.cookie, languages = navigator.languages): Lang {
  const stored = cookie.split('; ').find((part) => part.startsWith(`${COOKIE}=`))
  const chosen = pickLang(stored?.slice(COOKIE.length + 1))
  if (chosen) return chosen
  if (languages.some((tag) => pickLang(tag) === 'zh')) return 'zh'
  return 'en'
}

export const i18n = createI18n({
  legacy: false,
  locale: 'en',
  fallbackLocale: 'en',
  flatJson: true,
  messages: { en: catalogue('en'), zh: catalogue('zh') },
  missingWarn: import.meta.env.DEV,
  fallbackWarn: import.meta.env.DEV,
})

function apply(lang: Lang): void {
  i18n.global.locale.value = lang
  document.documentElement.lang = lang === 'zh' ? 'zh-Hans' : 'en'
  setApiLang(lang)
}

/** The language switch: kept one year in this browser, readable by the page (SameSite=Lax). */
export function setLang(lang: Lang): void {
  document.cookie = `${COOKIE}=${lang}; Max-Age=31536000; Path=/; SameSite=Lax`
  apply(lang)
}

/** A line of a document the app stores for a debate (the brief a follow-up starts with, I-040): in
 * the debate's language, whoever reads it (design 40 section 2: a stored document is in the debate
 * language, a live screen in the reader's). */
export function inLang(lang: Lang, key: string, params: Record<string, unknown> = {}): string {
  return i18n.global.t(key, params, { locale: lang })
}

apply(initialLang())
