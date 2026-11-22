// The web client's API types come from the server's own OpenAPI document (design 20 section 7, B8).
// `pnpm check:api` dumps create_app().openapi() with the repo's Python (no server needed), regenerates
// src/api/schema.d.ts and fails when it differs from the committed file; `pnpm gen:api` writes it.
import { execFileSync } from 'node:child_process'
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import openapiTS, { astToString } from 'openapi-typescript'

const repo = fileURLToPath(new URL('../../', import.meta.url))
const target = fileURLToPath(new URL('../src/api/schema.d.ts', import.meta.url))
const venv = `${repo}.venv/bin/python`
const py = process.env.PY || (existsSync(venv) ? venv : 'python3')
const dump = 'import json; from agents_debate.faces.http import create_app; print(json.dumps(create_app().openapi()))'
const doc = JSON.parse(execFileSync(py, ['-c', dump], { cwd: repo, encoding: 'utf8' }))
const header = '// Generated from /openapi.json by `pnpm gen:api` (web/scripts/check-api.mjs). Do not edit.\n'
const fresh = header + astToString(await openapiTS(doc))

if (process.argv.includes('--write')) {
  writeFileSync(target, fresh)
  console.log(`wrote ${target}`)
} else if (!existsSync(target) || readFileSync(target, 'utf8') !== fresh) {
  console.error('src/api/schema.d.ts is not what /openapi.json gives now: run `pnpm -C web gen:api` and commit it')
  process.exit(1)
} else {
  console.log('src/api/schema.d.ts matches /openapi.json')
}
