// Test support, loaded before every unit test file (vitest's `setupFiles`): a unit test reaches no
// server. The page stands at http://localhost:3000 (jsdom's page, where `api/client.ts` sends), and
// a page still at work once its case is over asks again after the case's `vi.unstubAllGlobals()`:
// the real `fetch` came back for that one request, and where something listens on that port its
// answer is real. Found on 2026-11-29: the answer's `Date` header, the real clock, was measured
// into the server's clock (`serverClock.ts`) in the next case, and `j7Web.test.ts` failed one run in
// eight and passed alone every time. So the page's `fetch` is one that refuses, as a browser refuses
// a connection (the client's answer is then `OFFLINE`, as to no server at all). A case stands its
// own in with `vi.stubGlobal('fetch', ...)`: vitest keeps the first descriptor it met as the one to
// give back, which is this one, so unstubbing never gives the real one back. `noNetwork.test.ts`.

type Fetch = (input: string | URL | Request, init?: RequestInit) => Promise<Response>

const refused: Fetch = () => Promise.reject(new TypeError('a unit test reaches no server'))

Object.defineProperty(globalThis, 'fetch', {
  value: refused,
  writable: true,
  configurable: true,
  enumerable: true,
})
