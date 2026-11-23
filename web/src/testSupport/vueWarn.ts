// Test support. Vue reports a prop or lifecycle mistake as "[Vue warn]" on the console and keeps
// going, so a test can pass while a page prints warnings on every mount. A test calls this before
// the mount and the returned check after: it fails on any "[Vue warn]" printed in between, and
// leaves the console as it was.
import { expect, vi } from 'vitest'

export function failOnVueWarn(): () => void {
  const spy = vi.spyOn(console, 'warn').mockClear()
  return () => {
    const warnings = spy.mock.calls.flat().filter((part) => String(part).includes('[Vue warn]'))
    spy.mockRestore()
    expect(warnings).toEqual([])
  }
}
