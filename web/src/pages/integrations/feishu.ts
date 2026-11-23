// What the Feishu page derives from the server (design 33 section 7.15; rulings 35 A11, B10 and F65).
// A check says only whether something is present: a setting in the debate server's own environment
// (`system.doctor`, which never carries a value), or a bound sender (`bridges.list`, an owner's to
// read). The page reads no setting and no secret itself.
import type { DoctorReport } from '../../api/agents'
import type { Binding } from '../../api/bridges'
import { ApiError } from '../../api/client'

/** What a refused call became, as the error block shows it. */
export function refusal(caught: unknown): ApiError {
  return caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
}

export type CheckId = 'client' | 'chat' | 'token' | 'senders'

export interface Check {
  id: CheckId
  /**
   * `true` or `false` when the page knows. `null`: the bindings are a workspace owner's to read, so a
   * member's page says so and the check is not held against the badge. `undefined`: an owner's read of the
   * bindings has not answered (or failed); the row is not drawn and READY is never claimed without it.
   */
  set: boolean | null | undefined
}

function present(report: DoctorReport, names: string[]): boolean {
  const settings = report.bridges?.settings ?? []
  return names.every((name) => settings.find((setting) => setting.name === name)?.set === true)
}

/**
 * The four checks. F65: bound senders stand where operator ids were, and it made the encrypt key required.
 * `bindings`: what an owner's `bridges.list` answered, or null while it has not (a member never asks).
 */
export function checks(report: DoctorReport, bindings: Binding[] | null, owner: boolean): Check[] {
  return [
    { id: 'client', set: present(report, ['FEISHU_APP_ID', 'FEISHU_APP_SECRET']) },
    { id: 'chat', set: present(report, ['FEISHU_GROUP_CHAT_ID']) },
    { id: 'token', set: present(report, ['FEISHU_VERIFICATION_TOKEN', 'FEISHU_ENCRYPT_KEY']) },
    { id: 'senders', set: !owner ? null : bindings ? bindings.length > 0 : undefined },
  ]
}

/**
 * READY when every check is met. A check that is not this viewer's to read is left out of the verdict; an
 * unread one is not, so READY is never claimed without it. Not set up is NOT READY, never an error.
 */
export function ready(list: Check[]): boolean {
  return list.length > 0 && list.every((check) => check.set === true || check.set === null)
}

/** The server-variables drawer: each setting's name and what it is for (`key`). Never a value. */
export const VARIABLES = [
  { name: 'FEISHU_APP_ID', key: 'feishu.var_app_id' },
  { name: 'FEISHU_APP_SECRET', key: 'feishu.var_app_secret' },
  { name: 'FEISHU_VERIFICATION_TOKEN', key: 'feishu.var_verification_token' },
  { name: 'FEISHU_ENCRYPT_KEY', key: 'feishu.var_encrypt_key' },
  { name: 'FEISHU_GROUP_CHAT_ID', key: 'feishu.var_group_chat_id' },
  { name: 'FEISHU_API_BASE', key: 'feishu.var_api_base' },
] as const

/** The set-up steps, in the order of the guide (docs/usage/feishu-bridge.md); the text is `feishu.step_text_<code>`. */
export const STEPS = [
  { key: 'feishu.step_app', code: 'app' },
  { key: 'feishu.step_bot', code: 'bot' },
  { key: 'feishu.step_permissions', code: 'permissions' },
  { key: 'feishu.step_events', code: 'events' },
  { key: 'feishu.step_variables', code: 'variables' },
  { key: 'feishu.step_bind', code: 'bind' },
  { key: 'feishu.step_run', code: 'run' },
] as const

/** Where the guide is served: the build takes `docs/usage/feishu-bridge.md` into the app's origin. */
export const GUIDE = '/docs/usage/feishu-bridge.md'
