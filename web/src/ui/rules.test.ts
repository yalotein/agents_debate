// House rules the linter cannot see (design 31 sections 2 and 3.6): no colour value outside
// tokens.css, no emoji in the app's own files, and every meaning maps to a real icon.
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { meaning } from './meaning'

const SRC = join(__dirname, '..')
const ROOT = join(SRC, '..')

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name)
    if (statSync(path).isDirectory()) return files(path)
    return /\.(ts|vue|css|html|js)$/.test(name) && !name.endsWith('.test.ts') && name !== 'schema.d.ts' ? [path] : []
  })
}

const ours = [...files(SRC), ...files(join(ROOT, 'public')), join(ROOT, 'index.html')]

describe('house rules', () => {
  it('keeps colour values in tokens.css only', () => {
    const offenders = ours
      .filter((file) => !file.endsWith('tokens.css'))
      .filter((file) => /#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(|oklch\(/.test(readFileSync(file, 'utf8').replace(/href="#\w+"/g, '')))
    expect(offenders).toEqual([])
  })

  it('has no emoji in the app', () => {
    const offenders = ours.filter((file) => /\p{Extended_Pictographic}/u.test(readFileSync(file, 'utf8')))
    expect(offenders).toEqual([])
  })

  it('maps every meaning to an installed Lucide icon', () => {
    for (const [name, icon] of Object.entries(meaning)) {
      expect(mount(icon).find('svg.lucide').exists(), name).toBe(true)
    }
  })
})
