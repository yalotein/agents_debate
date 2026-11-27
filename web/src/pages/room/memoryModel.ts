// Pure parsing & grouping helpers for memory.recalled, memory.published, and Debate Record v1
// publish groups (design 12 section 9; rulings F7, F71, B22). Linear-time parsing only (no nested
// quantifiers on untrusted recalled text).
import type { DebateEvent, Publication, PublishInclude, Result } from '../../api/debates'

export type ContentGroup = Exclude<PublishInclude, 'human_text'>

/** The 8 publish content groups in ruling F7 order; `human_text` is gated separately (A13, F71). */
export const PUBLISH_GROUPS: readonly ContentGroup[] = [
  'agreed',
  'contested',
  'unanswered',
  'conceded',
  'open_questions',
  'blind_spots',
  'evidence',
  'verdict',
]

export type TrustKind = 'settled' | 'ruled_out' | 'unsettled' | 'unlabelled'
export type RecalledClaimStatus = 'agreed' | 'contested' | 'unanswered' | 'conceded' | 'open'
export type RecalledStance = 'support' | 'oppose' | 'neutral' | 'judge'
export type RecalledItemKind = 'claim' | 'ruled_out' | 'question' | 'blind_spot' | 'verdict' | 'unlabelled'
/** Why a still-open line is still open, as the server codes it beside the line (I-048 a, I18N-10):
 * no source recorded yet, or only uncertain or contradicting ones. The tab words the code itself. */
export type RecalledGap = 'no_provenance' | 'weak_evidence'
const GAPS: readonly RecalledGap[] = ['no_provenance', 'weak_evidence']

export interface RecalledInvestigation {
  id: string
  title: string
}

export interface RecalledLine {
  raw: string
  trust: TrustKind
  sourceTitle: string
  sourceDate: string
  sourceDebateId: string | null
  kind: RecalledItemKind
  label: string | null
  speaker: string | null
  stance: RecalledStance | null
  status: RecalledClaimStatus | null
  text: string
  gap: RecalledGap | null
}

export interface RecalledGroup {
  key: string
  title: string
  date: string
  debateId: string | null
  items: RecalledLine[]
}

export interface RecalledEventState {
  status: 'ok' | 'none' | 'failed'
  reason: string | null
  method: 'title' | 'semantic' | null
  investigations: RecalledInvestigation[]
  lines: string[]
  /** One entry a line: the gap code of a still-open line, else null. Absent in an event stored before the codes existed. */
  gaps: (RecalledGap | null)[]
  sharedWithRemote: boolean
}

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
const CLAIM_PREFIX_RE = /^\[([A-H][1-9][0-9]?) (agreed|contested|unanswered|conceded|open)\] /
const RULED_OUT_PREFIX_RE = /^Ruled out: \[([A-H][1-9][0-9]?)\] /
const QUESTION_PREFIX_RE = /^\[(Q[1-9][0-9]*) unanswered question\] /
const BLIND_SPOT_PREFIX_RE = /^\[blind spot: ([a-z_]+)\] /
const VERDICT_PREFIX = '[verdict, judge seat] '
const DATE_DELIM_RE = /" \(([0-9-]{0,10})\): /
const STANCES: readonly RecalledStance[] = ['support', 'oppose', 'neutral', 'judge']

/** The trust words the server writes into a recalled line, by language; tied to the server's own
 * catalogue (`agents_debate/locales`), never typed again by hand: reviewMemory.test.ts compares them. */
export const TRUST_MAP: Record<string, TrustKind> = {
  'agreed earlier': 'settled',
  '早先已达成一致': 'settled',
  'conceded earlier': 'ruled_out',
  '早先已被放弃': 'ruled_out',
  'not settled': 'unsettled',
  '未有定论': 'unsettled',
  unlabelled: 'unlabelled',
  无标注: 'unlabelled',
}

export function isDebateUuid(id: string | null | undefined): id is string {
  return Boolean(id && UUID_RE.test(id))
}

/** What a ticked publish group writes, as the service's publish record counts it. For `contested`
 * that is every claim in the contested state and every open claim another seat replied to (the
 * server writes those with the contested group); the claim lists hold a person's text too, which
 * is written only with `human_text`. */
export function groupCount(result: Result, group: ContentGroup): number {
  switch (group) {
    case 'agreed':
      return result.agreed?.length ?? 0
    case 'contested':
      return (
        (result.contested?.length ?? 0) +
        (result.unexamined ?? []).filter((claim) => claim.replies.some((reply) => reply.by !== claim.seat)).length
      )
    case 'unanswered':
      return result.unansweredAttacks?.length ?? 0
    case 'conceded':
      return result.conceded?.length ?? 0
    case 'open_questions':
      return result.openQuestions?.length ?? 0
    case 'blind_spots':
      return result.blindSpots?.length ?? 0
    case 'evidence':
      return result.evidence?.length ?? 0
    case 'verdict':
      return result.synthesis?.decided && result.synthesis?.recommendation ? 1 : 0
  }
}

/** Split `<speaker> (<stance>): <text>` in O(n) without regex backtracking (NEW-318 / NEW-320). */
function splitSpeakerStance(rest: string): { speaker: string | null; stance: RecalledStance | null; text: string } {
  let bestIndex = -1
  let bestStance: RecalledStance | null = null
  let bestMarkerLen = 0
  for (const stance of STANCES) {
    const marker = ` (${stance}): `
    const idx = rest.indexOf(marker)
    if (idx > 0 && (bestIndex === -1 || idx < bestIndex)) {
      bestIndex = idx
      bestStance = stance
      bestMarkerLen = marker.length
    }
  }
  if (bestIndex === -1 || !bestStance) return { speaker: null, stance: null, text: rest }
  return {
    speaker: rest.slice(0, bestIndex),
    stance: bestStance,
    text: rest.slice(bestIndex + bestMarkerLen),
  }
}

/** Parse one `memory.recalled` line (`[label] "title" (date): body`) into structured display fields.
 * `gap` is the code the event holds beside the line, never read from the line's own text. */
export function parseRecalledLine(
  raw: string,
  investigations: readonly RecalledInvestigation[],
  gap: RecalledGap | null = null,
): RecalledLine {
  const byTitle = new Map<string, string>()
  for (const inv of investigations) {
    const norm = inv.title.trim().replace(/\s+/g, ' ')
    if (norm && !byTitle.has(norm)) byTitle.set(norm, inv.id)
  }

  let trust: TrustKind = 'unlabelled'
  let sourceTitle = ''
  let sourceDate = ''
  let body = raw

  if (raw.startsWith('[')) {
    const close = raw.indexOf('] "')
    if (close > 1) {
      const tag = raw.slice(1, close)
      trust = TRUST_MAP[tag] ?? 'unlabelled'
      const afterQuote = raw.slice(close + 3)
      // Match known investigation titles first so titles containing quotes or parentheses still parse cleanly.
      let matched = false
      for (const inv of investigations) {
        const norm = inv.title.trim().replace(/\s+/g, ' ')
        if (norm && afterQuote.startsWith(`${norm}" (`)) {
          const rest = afterQuote.slice(norm.length + 3)
          const endDate = rest.indexOf('): ')
          if (endDate >= 0 && endDate <= 10) {
            sourceTitle = norm
            sourceDate = rest.slice(0, endDate)
            body = rest.slice(endDate + 3)
            matched = true
            break
          }
        }
      }
      if (!matched) {
        const m = DATE_DELIM_RE.exec(afterQuote)
        if (m && m.index !== undefined) {
          sourceTitle = afterQuote.slice(0, m.index)
          sourceDate = m[1] ?? ''
          body = afterQuote.slice(m.index + m[0].length)
        }
      }
    }
  }

  const candidateId = sourceTitle ? (byTitle.get(sourceTitle) ?? null) : null
  const sourceDebateId = isDebateUuid(candidateId) ? candidateId : null
  const base = { raw, trust, sourceTitle, sourceDate, sourceDebateId, gap }

  const claimMatch = CLAIM_PREFIX_RE.exec(body)
  if (claimMatch) {
    const parsed = splitSpeakerStance(body.slice(claimMatch[0].length))
    return {
      ...base,
      kind: 'claim',
      label: claimMatch[1],
      status: claimMatch[2] as RecalledClaimStatus,
      ...parsed,
    }
  }

  const ruledMatch = RULED_OUT_PREFIX_RE.exec(body)
  if (ruledMatch) {
    const parsed = splitSpeakerStance(body.slice(ruledMatch[0].length))
    return {
      ...base,
      kind: 'ruled_out',
      label: ruledMatch[1],
      status: 'conceded',
      ...parsed,
    }
  }

  const qMatch = QUESTION_PREFIX_RE.exec(body)
  if (qMatch) {
    const rest = body.slice(qMatch[0].length)
    const colon = rest.indexOf(': ')
    return {
      ...base,
      kind: 'question',
      label: qMatch[1],
      status: 'unanswered',
      speaker: colon > 0 ? rest.slice(0, colon) : null,
      stance: null,
      text: colon > 0 ? rest.slice(colon + 2) : rest,
    }
  }

  const spotMatch = BLIND_SPOT_PREFIX_RE.exec(body)
  if (spotMatch) {
    return {
      ...base,
      kind: 'blind_spot',
      label: spotMatch[1],
      status: 'open',
      speaker: null,
      stance: null,
      text: body.slice(spotMatch[0].length),
    }
  }

  if (body.startsWith(VERDICT_PREFIX)) {
    return {
      ...base,
      kind: 'verdict',
      label: null,
      status: 'agreed',
      speaker: null,
      stance: 'judge',
      text: body.slice(VERDICT_PREFIX.length),
    }
  }

  return { ...base, kind: 'unlabelled', label: null, status: null, speaker: null, stance: null, text: body }
}

export function groupRecalledLines(
  lines: readonly string[],
  investigations: readonly RecalledInvestigation[],
  gaps: readonly (RecalledGap | null)[] = [],
): RecalledGroup[] {
  const groups = new Map<string, RecalledGroup>()
  for (const [index, raw] of lines.entries()) {
    if (!raw.trim()) continue
    const parsed = parseRecalledLine(raw, investigations, gaps[index] ?? null)
    const key = parsed.sourceDebateId ?? `${parsed.sourceTitle}::${parsed.sourceDate}`
    let group = groups.get(key)
    if (!group) {
      group = {
        key,
        title: parsed.sourceTitle,
        date: parsed.sourceDate,
        debateId: parsed.sourceDebateId,
        items: [],
      }
      groups.set(key, group)
    }
    group.items.push(parsed)
  }
  return [...groups.values()]
}

export function extractMemoryRecalled(events: readonly DebateEvent[]): RecalledEventState | null {
  const ev = [...events].reverse().find((item) => item.type === 'memory.recalled')
  if (!ev) return null
  const p = ev.payload ?? {}
  const rawStatus = typeof p.status === 'string' ? p.status : 'none'
  const status: RecalledEventState['status'] =
    rawStatus === 'ok' || rawStatus === 'failed' || rawStatus === 'none' ? rawStatus : 'none'
  const method = p.method === 'title' || p.method === 'semantic' ? p.method : null
  const reason = typeof p.reason === 'string' ? p.reason : null
  const investigations: RecalledInvestigation[] = Array.isArray(p.investigations)
    ? (p.investigations as Record<string, unknown>[])
        .filter((item) => item && typeof item.id === 'string')
        .map((item) => ({ id: String(item.id), title: typeof item.title === 'string' ? item.title : '' }))
    : []
  // A line and its code stay together; only a code the tab knows is one (an older event has none,
  // and a newer server may send one it does not).
  const lines: string[] = []
  const gaps: (RecalledGap | null)[] = []
  const codes = Array.isArray(p.gaps) ? p.gaps : []
  ;(Array.isArray(p.lines) ? p.lines : []).forEach((line, index) => {
    if (typeof line !== 'string') return
    const code = codes[index]
    lines.push(line)
    gaps.push(GAPS.includes(code as RecalledGap) ? (code as RecalledGap) : null)
  })
  return {
    status,
    reason,
    method,
    investigations,
    lines,
    gaps,
    sharedWithRemote: p.sharedWithRemote === true,
  }
}

export function extractMemoryPublished(events: readonly DebateEvent[]): Publication | null {
  const ev = [...events].reverse().find((item) => item.type === 'memory.published')
  if (!ev) return null
  const p = ev.payload ?? {}
  const counts = p.counts as Record<string, unknown> | undefined
  if (typeof p.investigationId !== 'string' || typeof p.by !== 'string' || typeof p.at !== 'string' || !counts) {
    return null
  }
  return {
    investigationId: p.investigationId,
    by: p.by,
    at: p.at,
    include: Array.isArray(p.include) ? p.include.filter((item): item is string => typeof item === 'string') : [],
    counts: {
      findings: Number(counts.findings ?? 0),
      open: Number(counts.open ?? 0),
      ruledOut: Number(counts.ruledOut ?? 0),
      sources: Number(counts.sources ?? 0),
    },
  }
}
