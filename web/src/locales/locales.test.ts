// The two catalogues (design 31 section 4, design 40 sections 3 and 8): the same keys, the same
// placeholders, no key that is the start of another, no emoji, the glossary's bans, and every key
// the code uses exists.
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'
import { describe, expect, it } from 'vitest'
import { CATALOGUE_FILES } from '../i18n'

const en: Record<string, string> = Object.assign({}, ...CATALOGUE_FILES.en)
const zh: Record<string, string> = Object.assign({}, ...CATALOGUE_FILES.zh)
const catalogues: Record<string, Record<string, string>> = { en, zh }
const placeholders = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort()
const EMOJI = /\p{Extended_Pictographic}/u

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name)
    if (statSync(path).isDirectory()) return sources(path)
    return /\.(ts|vue)$/.test(name) && !name.endsWith('.test.ts') ? [path] : []
  })
}

/** Keys built from a code at run time: one per value the code can take. */
const FAMILIES: Record<string, string[]> = {
  'shell.language_': ['en', 'zh'],
  'shell.theme_': ['light', 'dark', 'system'],
  'workspace.kind_': ['personal', 'team'],
  'workspace.role_': ['owner', 'member'],
  'common.copy_': ['idle', 'copied', 'refused'],
  'keys.state_': ['active', 'expired', 'revoked'],
  'connect.tab_': ['cli', 'mcp', 'http', 'agent'],
  'debate.status_': ['draft', 'queued', 'running', 'paused', 'completed', 'stopped', 'failed'],
  'debate.stance_': ['support', 'oppose', 'neutral', 'judge'],
  'debate.kind_': ['claude_code', 'codex', 'connected', 'a2a', 'human'],
  'debate.language_': ['en', 'zh'],
  'debate.stage_': ['opening', 'cross_examination', 'rebuttal', 'closing'],
  'setup.step_': ['topic', 'roster', 'protocol', 'review'],
  'setup.check_': ['topic', 'seat_count', 'names_empty', 'names_reserved', 'names_unique', 'agent_missing', 'codex_off'],
  'setup.warn_': ['one_side', 'same_model', 'no_judge'],
  'setup.seat_title_': ['claude_code', 'codex', 'connected', 'human', 'a2a'],
  'setup.seat_description_': ['claude_code', 'codex', 'connected', 'human', 'a2a'],
  'debates.seat_': ['local', 'remote', 'human'],
  'debates.archive_no_match_': ['completed', 'stopped', 'failed'],
  'debates.archive_empty_': ['completed', 'stopped', 'failed'],
  'debates.archive_empty_text_': ['completed', 'stopped', 'failed'],
  'report.level_': ['low', 'medium', 'high'],
  'report.no_synthesis_': ['stopped', 'judge_absent', 'judge_failed', 'judge_footer', 'no_speeches'],
  'report.ended_': ['max_rounds', 'time_limit', 'pause_limit', 'all_seats_muted', 'stopped_by_host', 'reclaim_limit', 'store_rejected'],
  'report.event_': ['queued', 'started', 'resumed', 'round', 'paused', 'resumed_by_host', 'stop_requested', 'completed', 'memory_recalled', 'memory_recalled_count', 'memory_recalled_none', 'memory_recalled_failed', 'memory_published'],
  'report.md_': ['verdict', 'judge_text', 'transcript', 'round', 'status', 'positions', 'claims', 'evidence', 'open_questions', 'blind_spots', 'dissent'],
  'report.outcome_': [
    'AGENT_AUTH', 'AGENT_CANCELED', 'AGENT_DECLINED', 'AGENT_FAILED', 'AGENT_NEEDS_INPUT', 'AGENT_NOT_VERIFIED', 'AGENT_OFFLINE',
    'AGENT_REJECTED', 'AGENT_TIMEOUT', 'AGENT_UNREACHABLE', 'EMPTY_SPEECH', 'RUNNER_LOST', 'SPEECH_TOO_LONG', 'STOPPED',
  ],
  'report.pos_': ['moved', 'held'],
  'report.spot_': ['unanswered_attack', 'unanswered_question', 'unexamined_claim', 'judge_note', 'room_flag'],
  'claim.state_': ['open', 'attacked', 'defended', 'conceded', 'agreed', 'unanswered'],
  'claim.help_': ['open', 'attacked', 'defended', 'conceded', 'agreed', 'unanswered'],
  'claim.filter_': ['open', 'contested', 'attacked', 'defended', 'agreed', 'conceded', 'unanswered'],
  'claim.move_': ['rebut', 'concede', 'clarify'],
  'evidence.filter_': ['ok', 'bad', 'unchecked'],
  'evidence.reachable_': ['ok', 'bad', 'unchecked'],
  'evidence.grounded_': ['grounded', 'ungrounded', 'unchecked'],
  'question.status_': ['open', 'answered', 'unanswered'],
  'ledger.tab_': ['claims', 'evidence', 'questions', 'people', 'memory'],
  'room.kind_': ['comment', 'question', 'flag'],
  'room.message_': ['queued', 'delivered', 'dropped'],
  'room.conn_': ['connecting', 'connected', 'offline'],
  'room.skip_': ['stream', 'ledger', 'dock'],
  'human.move_': ['clarify', 'rebut', 'concede'],
  'memory.group_': ['agreed', 'contested', 'unanswered', 'conceded', 'open_questions', 'blind_spots', 'evidence', 'verdict', 'human_text'],
  'memory.trust_': ['settled', 'ruled_out', 'unsettled', 'unlabelled'],
  'memory.gap_': ['no_provenance', 'weak_evidence'],
  'memory.method_': ['title', 'semantic'],
  'memory.shared_remote_': ['on', 'enabled', 'off'],
  'memory.filter_': ['all', 'published', 'unpublished'],
  'memory.status_': ['agreed', 'contested', 'unanswered', 'conceded', 'open'],
  'lineage.count_': ['agreed', 'contested', 'conceded', 'unanswered', 'open'],
  'agents.health_': ['waiting', 'ready', 'offline', 'unverified', 'card_changed', 'failed'],
  'agents.card_field_': ['name', 'description', 'url', 'skills', 'capabilities'],
  'settings.check_': ['identity', 'database', 'schema', 'rls', 'memory'],
  'feishu.check_': ['senders_set', 'senders_missing', 'senders_owners'],
  'feishu.step_text_': ['app', 'bot', 'permissions', 'events', 'variables', 'bind', 'run'],
}

describe('locale catalogues', () => {
  it('keep each key in one file of its locale', () => {
    for (const [lang, files] of Object.entries(CATALOGUE_FILES)) {
      const seen = new Set<string>()
      for (const file of files) {
        expect(Object.keys(file).filter((key) => seen.has(key)), lang).toEqual([])
        Object.keys(file).forEach((key) => seen.add(key))
      }
    }
  })

  it('have the same keys and placeholders in en and zh', () => {
    expect(Object.keys(zh).sort()).toEqual(Object.keys(en).sort())
    for (const key of Object.keys(en)) {
      expect(placeholders(zh[key as keyof typeof zh]), key).toEqual(placeholders(en[key as keyof typeof en]))
    }
  })

  it('have no key that starts another key, no empty text, no emoji', () => {
    for (const [lang, catalogue] of Object.entries(catalogues)) {
      const keys = Object.keys(catalogue)
      for (const key of keys) {
        expect(keys.filter((other) => other.startsWith(`${key}.`)), key).toEqual([])
        expect(catalogue[key].trim(), `${lang} ${key}`).not.toBe('')
        expect(EMOJI.test(catalogue[key]), `${lang} ${key}`).toBe(false)
        expect(/[@|]/.test(catalogue[key]), `${lang} ${key}: vue-i18n syntax`).toBe(false)
      }
    }
  })

  it('keep the glossary', () => {
    for (const text of Object.values(zh)) expect(text).not.toMatch(/工作区|工作空间|召回|人为干预|代理人/)
    for (const text of Object.values(en)) expect(text).not.toMatch(/\btenant\b|\bSpace\b|\bAPI key\b/)
  })

  it('name the live feed and the transcript apart in Chinese (I-063)', () => {
    // The room's stream and the report's Transcript tab were both 记录. Each now carries the
    // glossary's word for a speech (发言): the live one, and the record of them. The debate's own
    // record ("Record", "partial record") keeps 记录 and is the only label that is the bare word.
    const STREAM = ['room.stream', 'room.speech_sent', 'claim.show_in_stream']
    const TRANSCRIPT = [
      'report.tab_transcript',
      'report.md_transcript',
      'report.model_written',
      'report.show_transcript',
      'report.hide_transcript',
      'report.open_transcript_tab',
    ]
    for (const key of STREAM) expect(zh[key], key).toContain('实时发言')
    for (const key of TRANSCRIPT) expect(zh[key], key).toContain('发言记录')
    for (const key of [...STREAM, ...TRANSCRIPT]) expect(zh[key], key).not.toMatch(/(^|[^言])记录/)
    expect(Object.entries(zh).filter(([, text]) => text === '记录').map(([key]) => key)).toEqual(['report.counts'])
  })

  it('keep Chinese words in the catalogues, outside a named allow-list (design 40 section 5)', () => {
    // What each listed file may hold: words quoted in a comment, a language's own name, the ends of a
    // regular-expression range, and the server's trust words, which reviewMemory.test.ts ties to the
    // server's own catalogue. Any other file holds none.
    const allowed: Record<string, string[]> = {
      'format.ts': ['年', '月', '日', '分钟前'],
      'components/LangSwitch.vue': ['中'],
      'pages/room/memoryModel.ts': ['早先已达成一致', '早先已被放弃', '未有定论', '无标注'],
      'pages/setup/StepTopic.vue': ['一', '鿿'],
      'pages/report/record.ts': ['一', '鿿'],
    }
    for (const file of sources(join(__dirname, '..'))) {
      const name = relative(join(__dirname, '..'), file)
      const runs = readFileSync(file, 'utf8').match(/[一-鿿]+/g) ?? []
      expect([...new Set(runs)].filter((run) => !(allowed[name] ?? []).includes(run)), name).toEqual([])
    }
  })

  it('word every outcome the server stores for a failed turn as the server words it (ADWEB-6)', () => {
    const server = (lang: string) =>
      JSON.parse(readFileSync(join(__dirname, '..', '..', '..', 'agents_debate', 'locales', `${lang}.json`), 'utf8')) as Record<string, string>
    const codes = Object.keys(server('en')).filter((key) => key.startsWith('speech_outcome.')).map((key) => key.slice('speech_outcome.'.length)).sort()
    expect([...FAMILIES['report.outcome_']].sort()).toEqual(codes)
    for (const lang of ['en', 'zh'])
      for (const code of codes) expect(catalogues[lang][`report.outcome_${code}`], `${lang} ${code}`).toBe(server(lang)[`speech_outcome.${code}`])
  })

  it('put no plural noun after a count of one (ADWEB-15)', () => {
    const said = (text: string, values: Record<string, string>) => text.replace(/\{(\w+)\}/g, (_match, name: string) => values[name])
    const one = { n: '1', counts: 'agreed 1' }
    expect(said(en['memory.recalled_summary'], one)).toBe('Earlier debates recalled: 1.')
    expect(said(en['lineage.claims'], one)).toBe('Claims: 1 (agreed 1)')
    for (const key of ['memory.recalled_summary', 'lineage.claims']) expect(said(en[key], one), key).not.toMatch(/\b1 [a-z]+s\b/)
    // R2 lenses:ADWEB-24: the same shape was left in three more strings ("1 members", "Wait 1 seconds").
    const once: [key: string, values: Record<string, string>, text: string][] = [
      ['settings.members', { n: '1' }, 'Members: 1'],
      ['auth.wait', { seconds: '1' }, 'Try again in 1 s.'],
      ['memory.rate_limited', { done: '1', calls: '1', seconds: '1' }, 'Saved 1 of 1 memory entries before hitting the rate limit. Try again in 1 s and click Publish again to resume.'],
      // R3 lenses:ADWEB-34: two more of the same shape ("1 debaters", "1 characters").
      ['setup.seats_of', { n: '1' }, 'Debaters: 1'],
      ['report.followup_too_long', { n: '1' }, 'The brief is over the limit by 1. Untick items to shorten it.'],
    ]
    for (const [key, values, text] of once) {
      expect(said(en[key], values), key).toBe(text)
      expect(said(en[key], values), key).not.toMatch(/\b1 [a-z]+s\b/)
    }
  })

  it('word an open state as open in Chinese, never as unexamined (ADENG-24)', () => {
    // ADENG-9 was fixed in English alone: the Chinese for "open" said 未经质询, not cross-examined,
    // which is the unexamined blind spot's own word (kept apart in English and by the server).
    for (const key of [
      'claim.state_open',
      'claim.filter_open',
      'report.claims_summary',
      'report.limit_open',
      'memory.status_open',
      'lineage.count_open',
      'report.followup_claims',
      'report.followup_claims_empty',
    ]) {
      expect(en[key], key).toMatch(/\bopen\b/i)
      expect(zh[key], key).toContain('未决')
      expect(zh[key], key).not.toContain('未经质询')
    }
    expect(en['report.spot_unexamined_claim']).toBe('Unexamined claim')
    expect(zh['report.spot_unexamined_claim']).toBe('未经质询的主张')
  })

  it('explain an open claim by its rebuttals, never by nobody having replied (ADFIX-2-6)', () => {
    // An open claim may carry replies: a clarification, or a rebut its maker withdrew (F52).
    // Those are the claims ADENG-21 publishes as [<label> open], beside the reply that shows.
    expect(en['claim.help_open']).toBe('No rebut stands against this claim. It is not agreement.')
    expect(zh['claim.help_open']).toBe('没有成立的反驳，不代表一致认可。')
    expect(en['claim.help_open']).not.toMatch(/replied/i)
    expect(zh['claim.help_open']).not.toContain('回应')
  })

  it('hold every key the code uses', () => {
    const used = new Set<string>()
    for (const file of sources(join(__dirname, '..'))) {
      const text = readFileSync(file, 'utf8')
      for (const match of text.matchAll(/\bt\(\s*'([a-z_.]+)'/g)) used.add(match[1])
      for (const match of text.matchAll(/key: '([a-z_.]+)'/g)) used.add(match[1])
    }
    for (const [prefix, codes] of Object.entries(FAMILIES)) for (const code of codes) used.add(prefix + code)
    for (const page of ['invite', 'reset', 'magic', 'broken', 'workspaces'])
      for (const part of ['title', 'purpose']) used.add(`page.link_${page}.${part}`)
    expect([...used].filter((key) => !(key in en)).sort()).toEqual([])
    expect(Object.keys(en).filter((key) => !used.has(key)).sort()).toEqual([])
  })
})
