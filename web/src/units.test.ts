import { describe, expect, it } from 'vitest'
import { toCamel, toSnake } from './api/client'
import { initialLang, pickLang } from './i18n'
import { safeNext } from './nextPath'
import { dropToken, parseLink } from './pages/mailedLink'

describe('client case conversion', () => {
  it('turns snake_case into camelCase and back', () => {
    expect(toCamel('pinned_workspace_id')).toBe('pinnedWorkspaceId')
    expect(toSnake('expiresDays')).toBe('expires_days')
    expect(toSnake(toCamel('request_id'))).toBe('request_id')
  })
})

describe('reader language', () => {
  it('follows the rule of design 40 section 2.1', () => {
    const table: [string, string | null][] = [
      ['zh-CN', 'zh'], ['zh_CN.UTF-8', 'zh'], ['zh-Hant', 'zh'], ['EN-us', 'en'], ['fr', null], ['', null], ['C', null],
    ]
    for (const [value, lang] of table) expect(pickLang(value), value).toBe(lang)
  })

  it('takes the cookie, then the browser, then en', () => {
    expect(initialLang('a=1; ad_ui_language=zh', ['en-US'])).toBe('zh')
    expect(initialLang('ad_ui_language=en', ['zh-CN'])).toBe('en')
    expect(initialLang('', ['fr', 'zh-TW'])).toBe('zh')
    expect(initialLang('ad_ui_language=xx', ['fr'])).toBe('en')
  })
})

describe('next after sign-in', () => {
  it('only leads inside the app', () => {
    expect(safeNext('/w/team_1/members?tab=invites')).toBe('/w/team_1/members?tab=invites')
    for (const bad of ['//evil.test', 'https://evil.test', '/\\evil.test', 'javascript:alert(1)', '/ad/v1/me', 3, undefined])
      expect(safeNext(bad), String(bad)).toBe('/')
  })
})

describe('mailed links', () => {
  it('reads the purpose and token of every shape agents_memory mails', () => {
    expect(parseLink('#/auth/invite?token=abc')).toEqual({ purpose: 'invite', token: 'abc' })
    expect(parseLink('#/auth/reset?token=r')).toEqual({ purpose: 'reset', token: 'r' })
    expect(parseLink('#/auth/magic?token=m')).toEqual({ purpose: 'magic', token: 'm' })
    expect(parseLink('#/password?token=p')).toEqual({ purpose: 'password', token: 'p' })
    expect(parseLink('#/workspaces')).toEqual({ purpose: 'workspaces', token: null })
    expect(parseLink('#/auth/other?token=x').purpose).toBeNull()
    expect(parseLink('').purpose).toBeNull()
  })

  it('takes the token out of the address and the history entry', () => {
    window.history.replaceState(null, '', '/workbench#/auth/reset?token=secret-value')
    dropToken(window.location, window.history)
    expect(window.location.href).not.toContain('secret-value')
    expect(window.location.pathname + window.location.hash).toBe('/workbench#/auth/reset')
  })
})
