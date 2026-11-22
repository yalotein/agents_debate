/** `?next=` only ever leads inside the app: one leading slash, no scheme, no host, no backslash. */
export function safeNext(value: unknown, fallback = '/'): string {
  if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//')) return fallback
  return /[\\\s]/.test(value) || value.startsWith('/ad/') ? fallback : value
}
