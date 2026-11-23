// J.1 FRONTEND-10: the client recognises the trust label of a recalled line only by the server's own
// words, so those words are read here from the server's catalogue (`agents_debate/locales`): a
// rewording there fails this test instead of turning every recalled line "Unlabelled" in silence.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { expect, it } from 'vitest'
import { TRUST_MAP } from './pages/room/memoryModel'

const server = (language: 'en' | 'zh') =>
  JSON.parse(readFileSync(join(__dirname, '../../agents_debate/locales', `${language}.json`), 'utf8')) as Record<string, string>

const KIND: Record<string, string> = { settled: 'settled', ruled_out: 'ruled_out', unsettled: 'unsettled', unlabelled: 'unlabelled' }

it('maps exactly the trust words the server writes, in both languages, to their trust kinds', () => {
  for (const language of ['en', 'zh'] as const) {
    const words = (Object.keys(KIND) as string[]).map((kind) => server(language)[`prompt.recall.${kind}`])
    expect(new Set(words).size).toBe(4) // four distinct words per language
    const mapped = Object.entries(TRUST_MAP).filter(([word]) => words.includes(word))
    expect(mapped.sort()).toEqual(words.map((word, i) => [word, Object.values(KIND)[i]]).sort())
  }
  // and nothing else: the map holds no word of its own
  const all = (['en', 'zh'] as const).flatMap((language) => Object.keys(KIND).map((kind) => server(language)[`prompt.recall.${kind}`]))
  expect(Object.keys(TRUST_MAP).filter((word) => !all.includes(word))).toEqual([])
})
