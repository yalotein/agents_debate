// What the Feishu page derives from the server (design 33 section 7.15; rulings 35 A11, B10 and F65).
// The debate server holds none of the bridge's settings (design 50 section 3.3): the bridge reads them
// where it runs, so nothing the server answers says whether they are present. The one check is whether a
// sender is bound (`bridges.list`, an owner's to read). The page reads no setting and no secret itself.
import type { Binding } from '../../api/bridges'
import { ApiError } from '../../api/client'

/** What a refused call became, as the error block shows it. */
export function refusal(caught: unknown): ApiError {
  return caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
}

export type CheckId = 'senders'

export interface Check {
  id: CheckId
  /**
   * `true` or `false` when the page knows. `null`: the bindings are a workspace owner's to read, so a
   * member's page says so and claims no readiness either way. `undefined`: an owner's read of the bindings
   * has not answered (or failed); the row is not drawn and READY is never claimed without it.
   */
  set: boolean | null | undefined
}

/**
 * The one check. F65: bound senders stand where operator ids were.
 * `bindings`: what an owner's `bridges.list` answered, or null while it has not (a member never asks).
 */
export function checks(bindings: Binding[] | null, owner: boolean): Check[] {
  return [{ id: 'senders', set: !owner ? null : bindings ? bindings.length > 0 : undefined }]
}

/**
 * READY when every check is met. A check that is not this viewer's to read counts for nothing, so READY is
 * never claimed on it; neither is an unread one. Not set up is NOT READY, never an error.
 */
export function ready(list: Check[]): boolean {
  return list.length > 0 && list.every((check) => check.set === true)
}

/** Nothing this viewer could check: the badge then says so, and neither READY nor NOT READY. */
export function unChecked(list: Check[]): boolean {
  return list.length > 0 && list.every((check) => check.set === null)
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
