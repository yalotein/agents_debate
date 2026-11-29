// A unit test reaches no server: the rule `noNetwork.ts` keeps. Found on 2026-11-29 in the gate's
// web step: a page still at work once its case was over (Settings.vue's `load` asks for the doctor
// after the members) asked again after the case's `vi.unstubAllGlobals()`, the request went to the
// page's own origin, http://localhost:3000 (jsdom's page, where `api/client.ts` sends), where a
// server of the owner's was listening, and that answer's `Date` header, the real clock, was measured
// into the server's clock (`serverClock.ts`) in the next case: `j7Web.test.ts` read a last poll of
// six days before and failed one run in eight, and passed alone every time.
import { afterEach, expect, it, vi } from 'vitest'

afterEach(() => vi.unstubAllGlobals())

/** A page's request, as the API client makes it: to the page's own origin. */
const ask = (path: string) => globalThis.fetch(`${window.location.origin}${path}`)

it("a request no case stands in for is refused: it reaches no server, whatever listens at the page's origin", async () => {
  await expect(ask('/ad/v1/workspaces')).rejects.toThrow('a unit test reaches no server')
})

it('a case stands its own answer in, and unstubbing gives the refusing one back, never the real one', async () => {
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(new Response('{}'))))
  expect(await (await ask('/ad/v1/workspaces')).text()).toBe('{}')
  vi.unstubAllGlobals() // what a file's afterEach does while a page's last request may still be in flight
  await expect(ask('/ad/v1/workspaces')).rejects.toThrow('a unit test reaches no server')
})
