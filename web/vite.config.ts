import { createReadStream, copyFileSync, mkdirSync } from 'node:fs'
import { dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import vue from '@vitejs/plugin-vue'
import type { Plugin, ViteDevServer } from 'vite'
import { defineConfig } from 'vitest/config'

// `pnpm dev` sends /ad to a running `agents-debate serve` (AD_API, default port 8010): same origin as in production.
const api = process.env.AD_API ?? 'http://127.0.0.1:8010'

// The guide the Feishu page links (design 33 section 7.15) is `docs/usage/feishu-bridge.md` in the repository.
// One copy in git: the build takes it into `dist` at the same path, so the API serves it on the app's own
// origin, and the dev server reads it where it is.
const GUIDE = 'docs/usage/feishu-bridge.md'
const here = fileURLToPath(new URL('.', import.meta.url))
const guide = `${here}../${GUIDE}`

function usageGuide(): Plugin {
  return {
    name: 'agents-debate-usage-guide',
    configureServer(server: ViteDevServer) {
      server.middlewares.use(`/${GUIDE}`, (_request, response) => {
        response.setHeader('Content-Type', 'text/plain; charset=utf-8')
        createReadStream(guide).pipe(response)
      })
    },
    closeBundle() {
      mkdirSync(dirname(`${here}dist/${GUIDE}`), { recursive: true })
      copyFileSync(guide, `${here}dist/${GUIDE}`)
    },
  }
}

export default defineConfig({
  plugins: [vue(), tailwindcss(), usageGuide()],
  server: { proxy: { '/ad': api } },
  build: { outDir: 'dist', emptyOutDir: true },
  // A unit test reaches no server: `src/testSupport/noNetwork.ts` is loaded before every test file
  // and makes the page's `fetch` one that refuses.
  test: { environment: 'jsdom', setupFiles: ['./src/testSupport/noNetwork.ts'] },
})
