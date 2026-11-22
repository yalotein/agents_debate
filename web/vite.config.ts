import tailwindcss from '@tailwindcss/vite'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vitest/config'

// `pnpm dev` sends /ad to a running `agents-debate serve` (AD_API, default port 8010): same origin as in production.
const api = process.env.AD_API ?? 'http://127.0.0.1:8010'

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  server: { proxy: { '/ad': api } },
  build: { outDir: 'dist', emptyOutDir: true },
  test: { environment: 'jsdom' },
})
