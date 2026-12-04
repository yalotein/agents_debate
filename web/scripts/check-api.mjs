// The web client's API types come from the server's own OpenAPI document (design 20 section 7, B8).
// `pnpm check:api` dumps create_app().openapi() with the repo's Python (no server needed), regenerates
// src/api/schema.d.ts and fails when it differs from the committed file; `pnpm gen:api` writes it.
// The same goes for src/api/limits.json: the numbers pages show (field lengths, rounds, seats, speech
// time limits) and the stored event types, read from the schema, the runner and the catalogue, never typed into a component (design 32 7.4).
import { execFileSync } from 'node:child_process'
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import openapiTS, { astToString } from 'openapi-typescript'

const repo = fileURLToPath(new URL('../../', import.meta.url))
const target = fileURLToPath(new URL('../src/api/schema.d.ts', import.meta.url))
const limitsFile = fileURLToPath(new URL('../src/api/limits.json', import.meta.url))
const venv = `${repo}.venv/bin/python`
const py = process.env.PY || (existsSync(venv) ? venv : 'python3')
const dump = [
  'import json',
  'from agents_debate.faces.http import create_app',
  'from agents_debate.runner.seats import OFFER_SECONDS, SPEECH_SECONDS',
  'from agents_debate.service.events import EVENT_TYPES',
  'from agents_debate.service.turns import HUMAN_MAX',
  'print(json.dumps({"doc": create_app().openapi(), "speech": SPEECH_SECONDS, "offer": OFFER_SECONDS,'
    + ' "events": EVENT_TYPES, "human": HUMAN_MAX}))',
].join('; ')
const { doc, speech, offer, events, human } = JSON.parse(execFileSync(py, ['-c', dump], { cwd: repo, encoding: 'utf8' }))
const header = '// Generated from /openapi.json by `pnpm gen:api` (web/scripts/check-api.mjs). Do not edit.\n'
const fresh = header + astToString(await openapiTS(doc))
const schemas = doc.components.schemas
const field = (schema, name) => schemas[schema].properties[name]
const limits = {
  topic: field('CreateRequestBody', 'topic').maxLength,
  title: field('CreateRequestBody', 'title').maxLength,
  brief: field('CreateRequestBody', 'brief').maxLength,
  // 'Seat-Input' is the service's seat; the result document's Seat (debate-result/1) is 'Seat-Output'.
  seatName: field('Seat-Input', 'name').maxLength,
  seatRole: field('Seat-Input', 'role').maxLength,
  agentName: field('AgentRequestBody', 'name').maxLength,
  debatersMin: field('CreateRequestBody', 'seats').minItems,
  debatersMax: field('CreateRequestBody', 'seats').maxItems - 1, // the last place is the judge's
  roundsMin: field('Settings', 'rounds').minimum,
  roundsMax: field('Settings', 'rounds').maximum,
  roundsDefault: field('Settings', 'rounds').default,
  durationMinutes: field('Limits', 'max_duration_minutes').default,
  speechSeconds: { local: speech, connected: offer.connected, human: offer.human },
  message: field('InterventionRequestBody', 'text').maxLength,
  humanSpeech: human,
  // The room listens for every stored type: one it did not listen for would leave a gap in seq.
  eventTypes: events,
}
const files = [
  [target, fresh],
  [limitsFile, `${JSON.stringify(limits, null, 2)}\n`],
]

for (const [file, text] of files) {
  const name = file.slice(file.indexOf('src/'))
  if (process.argv.includes('--write')) {
    writeFileSync(file, text)
    console.log(`wrote ${name}`)
  } else if (!existsSync(file) || readFileSync(file, 'utf8') !== text) {
    console.error(`${name} is not what /openapi.json gives now: run \`pnpm -C web gen:api\` and commit it`)
    process.exitCode = 1
  } else {
    console.log(`${name} matches /openapi.json`)
  }
}
