// The one door to the server (design 20 section 7). Every call sends `X-AD-Client: web` (the cookie
// session needs it on writes) and `X-AD-Lang`; bodies go out in snake_case and come back in camelCase;
// the error envelope becomes one typed ApiError. The session cookie is HttpOnly: no script reads it.
// Each answer's `Date` header measures the server's clock (serverClock.ts; I-080).
import { noteServerDate } from '../serverClock'

type CamelKey<S extends string> = S extends `${infer H}_${infer T}` ? `${H}${Capitalize<CamelKey<T>>}` : S
/** A server shape with its keys in camelCase, as the client hands it to pages. */
export type Camel<T> = T extends (infer U)[]
  ? Camel<U>[]
  : T extends object
    ? { [K in keyof T as K extends string ? CamelKey<K> : K]: Camel<T[K]> }
    : T

let lang = 'en'
/** The reader language sent as `X-AD-Lang`; set by the language switch. */
export function setApiLang(value: string): void {
  lang = value
}

export function toCamel(key: string): string {
  return key.replace(/_([a-z0-9])/g, (_, c: string) => c.toUpperCase())
}

export function toSnake(key: string): string {
  return key.replace(/[A-Z]/g, (c) => `_${c.toLowerCase()}`)
}

export function convert(value: unknown, name: (key: string) => string): unknown {
  if (Array.isArray(value)) return value.map((item) => convert(item, name))
  if (value === null || typeof value !== 'object') return value
  return Object.fromEntries(Object.entries(value).map(([k, v]) => [name(k), convert(v, name)]))
}

/** A refused call: the server's code, its message (already in the reader language) and request id. */
export class ApiError extends Error {
  readonly code: string
  readonly status: number
  readonly requestId: string | null
  readonly details: Record<string, unknown>

  constructor(code: string, message: string, status = 0, requestId: string | null = null, details = {}) {
    super(message)
    this.code = code
    this.status = status
    this.requestId = requestId
    this.details = details
  }
}

/** The client's own code for a call that never reached the server. */
export const OFFLINE = 'OFFLINE'

export interface CallOptions {
  query?: Record<string, string | number | undefined>
  body?: object
}

export async function call<T>(method: string, path: string, options: CallOptions = {}): Promise<T> {
  const url = new URL(path, window.location.origin)
  for (const [key, value] of Object.entries(options.query ?? {})) {
    if (value !== undefined) url.searchParams.set(toSnake(key), String(value))
  }
  const headers: Record<string, string> = { 'X-AD-Client': 'web', 'X-AD-Lang': lang }
  if (options.body !== undefined) headers['Content-Type'] = 'application/json'
  let response: Response
  try {
    response = await fetch(url, {
      method,
      headers,
      credentials: 'same-origin',
      body: options.body === undefined ? undefined : JSON.stringify(convert(options.body, toSnake)),
    })
  } catch {
    throw new ApiError(OFFLINE, '')
  }
  // Read as the answer's head arrives, against the browser's clock at that moment: at connect, and
  // again on each later answer. A refusal answers too; an answer with no header measures nothing.
  noteServerDate(response.headers.get('Date'))
  const text = await response.text()
  let data: unknown = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = null
  }
  if (!response.ok) {
    const error = (data as { error?: Record<string, unknown> } | null)?.error ?? {}
    throw new ApiError(
      typeof error.code === 'string' ? error.code : 'INTERNAL_ERROR',
      typeof error.message === 'string' ? error.message : '',
      response.status,
      typeof error.request_id === 'string' ? error.request_id : response.headers.get('X-Request-ID'),
      (convert(error.details ?? {}, toCamel) as Record<string, unknown>) ?? {},
    )
  }
  return convert(data, toCamel) as T
}

/** A path segment from a value the user or the server gave. */
export const seg = encodeURIComponent
