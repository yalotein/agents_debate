// Test support. Vue reports a prop or lifecycle mistake as "[Vue warn]" on the console and keeps
// going, so a test can pass while a page prints warnings on every mount. The dialog library does
// the same for a dialog opened with neither a description nor `aria-describedby` (I-057): its line
// is not a "[Vue warn]" one. A test calls this before the mount and the returned check after: it
// fails on any such line printed in between, and leaves the console as it was.
import { expect, vi } from 'vitest'

/** The start of each line a test fails on: Vue's own, and the dialog library's. */
const WARNED = ['[Vue warn]', 'Missing `Description` or `aria-describedby']

export function failOnVueWarn(): () => void {
  const spy = vi.spyOn(console, 'warn').mockClear()
  return () => {
    const printed = spy.mock.calls.flat().map(String)
    spy.mockRestore()
    const warnings = printed.filter((line) => WARNED.some((start) => line.includes(start)))
    // One string, so a failure prints the lines themselves, each cut to its first 200 characters.
    expect(warnings.map((line) => line.slice(0, 200)).join('\n'), 'the console was warned').toBe('')
  }
}
