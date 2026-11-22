import { describe, expect, it } from 'vitest'
import { health, ONLINE_S, seatCommands, shellWord } from './pages/agents/agent'
import { readPrefs } from './prefs'

describe('agent health', () => {
  it('waits until the first poll, then is ready while the polls keep coming', () => {
    const now = Date.parse('2026-11-22T12:00:00Z')
    expect(health({ lastSeenAt: null }, now)).toBe('waiting')
    expect(health({ lastSeenAt: new Date(now - ONLINE_S * 1000).toISOString() }, now)).toBe('ready')
    expect(health({ lastSeenAt: new Date(now - ONLINE_S * 1000 - 1).toISOString() }, now)).toBe('offline')
  })
})

describe('seat commands', () => {
  it('quote a name another member chose, so a paste runs nothing else', () => {
    expect(shellWord('lin-laptop')).toBe('lin-laptop')
    expect(shellWord('$(reboot)')).toBe("'$(reboot)'")
    expect(shellWord("a';rm${IFS}x;'")).toBe(`'a'\\'';rm\${IFS}x;'\\'''`)
  })

  it('never put the token in a command', () => {
    const [address, seat] = seatCommands('https://debate.example', 'ws-1', 'lin`id`')
    expect(address).toBe('export AGENTS_DEBATE_URL=https://debate.example')
    expect(seat).toBe("agents-debate --workspace ws-1 seat --agent='lin`id`' --provider claude_code --seat-token-stdin")
    expect(seat).not.toMatch(/sk_ad_seat_/)
  })

  it('print no command for a name holding a terminal escape, and keep a leading dash a value', () => {
    expect(() => shellWord('x\x1b[201~')).toThrow()
    expect(seatCommands('https://debate.example', 'ws-1', "x\x1b[201~';id;'\x0f")).toHaveLength(1)
    expect(seatCommands('https://debate.example', 'ws-1', 'a\u202eb')).toHaveLength(1)
    expect(seatCommands('https://debate.example', 'ws-1', '--once')[1]).toContain(' seat --agent=--once ')
  })
})

describe('room preferences', () => {
  it('keep only values the page offers', () => {
    expect(readPrefs(null)).toEqual({ follow: true, speechSize: 16 })
    expect(readPrefs('{"follow":false,"speechSize":20}')).toEqual({ follow: false, speechSize: 20 })
    expect(readPrefs('{"follow":"no","speechSize":72}')).toEqual({ follow: true, speechSize: 16 })
    expect(readPrefs('not json')).toEqual({ follow: true, speechSize: 16 })
    expect(readPrefs('null')).toEqual({ follow: true, speechSize: 16 })
  })
})
