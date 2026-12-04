// Pure serializer and validator for structured human turn submissions (`speech-footer/2`,
// design 11 section 3, ruling F53 / NEW-224). When no structured field is filled, the submission
// stays plain prose with no footer; when any structured field is filled, it appends one valid
// fenced json block that passes `agents_debate/protocol/footer.py`.
import limits from '../../api/limits.json'

export type ReplyMove = 'rebut' | 'concede' | 'clarify'
export const REPLY_MOVES: readonly ReplyMove[] = ['clarify', 'rebut', 'concede']

/**
 * What a reply to a claim may do, as the ledger applies it (`protocol/ledger.py`, `_reply`): the
 * claim's owner may concede it, and may rebut or clarify it only while it is contested (that
 * answers the attacks on it); any other seat may rebut, concede or clarify. A reply the ledger
 * would drop is not offered.
 */
export function replyMovesFor(
  claim: { seatId: string; status: string } | undefined,
  me: string,
): ReplyMove[] {
  if (!claim || claim.seatId !== me) return [...REPLY_MOVES]
  return claim.status === 'contested' ? ['clarify', 'rebut'] : ['concede']
}

export const FOOTER_MAX_BYTES = 16 * 1024
export const SPEECH_MAX_BYTES = 64 * 1024
export const ITEM_TEXT_MAX = 600
export const POSITION_MAX = 300
export const URL_MAX = 2048
export const TITLE_MAX = 200
export const MAX_CLAIMS = 8
export const MAX_REPLIES = 8
export const MAX_ANSWERS = 5
export const MAX_QUESTIONS = 5
export const MAX_SOURCES = 12
export const MAX_REFS_PER_ITEM = 4

const LABEL_RE = /^[A-H][1-9][0-9]?$/
const QUESTION_RE = /^Q[1-9][0-9]{0,2}$/
const SEAT_RE = /^[A-H]$/
const URL_RE = /^https?:\/\/\S+$/ // as the server writes it: the scheme in lower case (ADWEB-14)

export interface DutyClaimDraft {
  label: string
  move: ReplyMove
  text: string
}

export interface DutyQuestionDraft {
  label: string
  text: string
}

export interface ExtraReplyDraft {
  claim: string
  move: ReplyMove
  text: string
}

export interface NewClaimDraft {
  text: string
  sourceUrls: string
}

export interface NewQuestionDraft {
  text: string
  to: string
  claim: string
}

export interface SourceDraft {
  url: string
  title: string
}

export interface HumanTurnStructured {
  dutyClaims: DutyClaimDraft[]
  dutyQuestions: DutyQuestionDraft[]
  extraReplies: ExtraReplyDraft[]
  newClaims: NewClaimDraft[]
  openQuestions: NewQuestionDraft[]
  sources: SourceDraft[]
  wouldChangeMyMind: string
}

export interface SpeechFooterV2 {
  position: string
  claims: { text: string; sources?: number[] }[]
  replies: { claim: string; move: ReplyMove; text: string; sources?: number[] }[]
  answers?: { question: string; text: string }[]
  open_questions?: { text: string; to?: string | null; claim?: string | null }[]
  would_change_my_mind?: string
  sources?: { url: string; title?: string }[]
}

export interface FieldError {
  field: string
  key: string
  params?: Record<string, string | number>
}

export interface ComposedSpeech {
  text: string
  footer: SpeechFooterV2 | null
  sourceUrls: string[]
}

/** Strip C0/C1 control characters except tab and newline (matches `protocol/footer.py`). */
export function cleanText(value: string): string {
  let out = ''
  for (const ch of value) {
    const code = ch.charCodeAt(0)
    if (code === 9 || code === 10 || (code >= 32 && code !== 127 && (code < 0x80 || code > 0x9f))) out += ch
  }
  return out.trim()
}

export function parseUrlTokens(raw: string): string[] {
  return raw
    .split(/[\s,]+/)
    .map(cleanText)
    .filter(Boolean)
}

export function isValidHttpUrl(url: string): boolean {
  return url.length <= URL_MAX && URL_RE.test(url)
}

/** Derive the required `position` (1..300 chars) from the first non-empty prose line. */
export function derivePosition(prose: string): string {
  const firstLine =
    cleanText(prose)
      .split(/\r?\n/)
      .map((line) => line.trim())
      .find(Boolean) ?? ''
  return firstLine.slice(0, POSITION_MAX)
}

export function hasStructuredFields(input: HumanTurnStructured, stage?: string): boolean {
  if (input.dutyClaims.some((d) => cleanText(d.text))) return true
  if (input.dutyQuestions.some((q) => cleanText(q.text))) return true
  if (input.extraReplies.some((r) => cleanText(r.text) && cleanText(r.claim))) return true
  if (stage !== 'closing' && input.newClaims.some((c) => cleanText(c.text))) return true
  if (input.openQuestions.some((q) => cleanText(q.text))) return true
  if (input.sources.some((s) => cleanText(s.url))) return true
  if (cleanText(input.wouldChangeMyMind)) return true
  return false
}

export function buildHumanFooter(
  prose: string,
  input: HumanTurnStructured,
  stage?: string,
): SpeechFooterV2 | null {
  if (!hasStructuredFields(input, stage)) return null
  const position = derivePosition(prose)
  if (!position) return null

  const sourceList: { url: string; title?: string }[] = []
  const registerSource = (rawUrl: string, rawTitle = ''): number | null => {
    const url = cleanText(rawUrl)
    if (!url || !isValidHttpUrl(url)) return null
    const title = cleanText(rawTitle).slice(0, TITLE_MAX)
    const idx = sourceList.findIndex((s) => s.url === url)
    if (idx >= 0) {
      if (title && !sourceList[idx].title) sourceList[idx].title = title
      return idx + 1
    }
    if (sourceList.length >= MAX_SOURCES) return null
    sourceList.push(title ? { url, title } : { url })
    return sourceList.length
  }

  for (const src of input.sources) registerSource(src.url, src.title)

  const claims: SpeechFooterV2['claims'] = []
  if (stage !== 'closing') {
    for (const item of input.newClaims) {
      if (claims.length >= MAX_CLAIMS) break
      const text = cleanText(item.text).slice(0, ITEM_TEXT_MAX)
      if (!text) continue
      const refs: number[] = []
      for (const token of parseUrlTokens(item.sourceUrls)) {
        const ref = registerSource(token)
        if (ref !== null && !refs.includes(ref) && refs.length < MAX_REFS_PER_ITEM) refs.push(ref)
      }
      claims.push(refs.length ? { text, sources: refs } : { text })
    }
  }

  const replies: SpeechFooterV2['replies'] = []
  for (const duty of input.dutyClaims) {
    if (replies.length >= MAX_REPLIES) break
    const text = cleanText(duty.text).slice(0, ITEM_TEXT_MAX)
    if (!text || !LABEL_RE.test(duty.label)) continue
    replies.push({ claim: duty.label, move: duty.move, text })
  }
  for (const extra of input.extraReplies) {
    if (replies.length >= MAX_REPLIES) break
    const text = cleanText(extra.text).slice(0, ITEM_TEXT_MAX)
    const claim = cleanText(extra.claim)
    if (!text || !LABEL_RE.test(claim)) continue
    replies.push({ claim, move: extra.move, text })
  }

  const answers: NonNullable<SpeechFooterV2['answers']> = []
  for (const q of input.dutyQuestions) {
    if (answers.length >= MAX_ANSWERS) break
    const text = cleanText(q.text).slice(0, ITEM_TEXT_MAX)
    if (!text || !QUESTION_RE.test(q.label)) continue
    answers.push({ question: q.label, text })
  }

  const openQuestions: NonNullable<SpeechFooterV2['open_questions']> = []
  for (const ask of input.openQuestions) {
    if (openQuestions.length >= MAX_QUESTIONS) break
    const text = cleanText(ask.text).slice(0, ITEM_TEXT_MAX)
    if (!text) continue
    const to = cleanText(ask.to)
    const claim = cleanText(ask.claim)
    const entry: { text: string; to?: string | null; claim?: string | null } = { text }
    if (to && SEAT_RE.test(to)) entry.to = to
    if (claim && LABEL_RE.test(claim)) entry.claim = claim
    openQuestions.push(entry)
  }

  const footer: SpeechFooterV2 = { position, claims, replies }
  if (answers.length) footer.answers = answers
  if (openQuestions.length) footer.open_questions = openQuestions
  const change = cleanText(input.wouldChangeMyMind).slice(0, ITEM_TEXT_MAX)
  if (change) footer.would_change_my_mind = change
  if (sourceList.length) footer.sources = sourceList
  return footer
}

export function composeHumanSpeech(
  prose: string,
  input: HumanTurnStructured,
  stage?: string,
): ComposedSpeech {
  const body = cleanText(prose)
  const footer = buildHumanFooter(body, input, stage)
  if (!footer) return { text: body, footer: null, sourceUrls: [] }
  const block = JSON.stringify(footer)
  return {
    text: `${body}\n\n\`\`\`json\n${block}\n\`\`\``,
    footer,
    sourceUrls: (footer.sources ?? []).map((s) => s.url),
  }
}

const utf8Bytes = (value: string) => new TextEncoder().encode(value).length

export function validateHumanTurn(
  prose: string,
  input: HumanTurnStructured,
  stage?: string,
): FieldError[] {
  const errors: FieldError[] = []
  const body = cleanText(prose)
  if (!body) errors.push({ field: 'prose', key: 'human.err_prose_required' })
  else if (prose.length > limits.humanSpeech) {
    errors.push({ field: 'prose', key: 'human.err_prose_too_long', params: { max: limits.humanSpeech } })
  }

  let replyCount = 0
  for (const d of input.dutyClaims) {
    const val = cleanText(d.text)
    if (val) replyCount++
    if (val.length > ITEM_TEXT_MAX) {
      errors.push({ field: `duty-claim-${d.label}`, key: 'human.err_item_too_long', params: { max: ITEM_TEXT_MAX } })
    }
  }
  for (const q of input.dutyQuestions) {
    const val = cleanText(q.text)
    if (val.length > ITEM_TEXT_MAX) {
      errors.push({ field: `duty-question-${q.label}`, key: 'human.err_item_too_long', params: { max: ITEM_TEXT_MAX } })
    }
  }
  input.extraReplies.forEach((r, i) => {
    const val = cleanText(r.text)
    if (val) replyCount++
    if (val && !LABEL_RE.test(cleanText(r.claim))) {
      errors.push({ field: `extra-reply-claim-${i}`, key: 'human.err_claim_required' })
    }
    if (val.length > ITEM_TEXT_MAX) {
      errors.push({ field: `extra-reply-text-${i}`, key: 'human.err_item_too_long', params: { max: ITEM_TEXT_MAX } })
    }
  })
  if (replyCount > MAX_REPLIES) {
    errors.push({ field: 'prose', key: 'human.err_too_many_replies', params: { max: MAX_REPLIES } })
  }

  const allUrls = new Set<string>()
  input.sources.forEach((s, i) => {
    const url = cleanText(s.url)
    const title = cleanText(s.title)
    if (url && !isValidHttpUrl(url)) errors.push({ field: `source-url-${i}`, key: 'human.err_bad_url' })
    else if (!url && title) errors.push({ field: `source-url-${i}`, key: 'human.err_bad_url' })
    else if (url) allUrls.add(url)
    if (title.length > TITLE_MAX) {
      errors.push({ field: `source-title-${i}`, key: 'human.err_title_too_long', params: { max: TITLE_MAX } })
    }
  })

  if (stage !== 'closing') {
    input.newClaims.forEach((c, i) => {
      const val = cleanText(c.text)
      const tokens = parseUrlTokens(c.sourceUrls)
      if (!val && tokens.length) errors.push({ field: `claim-text-${i}`, key: 'human.err_claim_text_required' })
      if (val.length > ITEM_TEXT_MAX) {
        errors.push({ field: `claim-text-${i}`, key: 'human.err_item_too_long', params: { max: ITEM_TEXT_MAX } })
      }
      const uniqueClaimUrls = new Set<string>()
      for (const token of tokens) {
        if (!isValidHttpUrl(token)) {
          errors.push({ field: `claim-sources-${i}`, key: 'human.err_bad_url' })
          break
        }
        uniqueClaimUrls.add(token)
        allUrls.add(token)
      }
      if (uniqueClaimUrls.size > MAX_REFS_PER_ITEM) {
        errors.push({ field: `claim-sources-${i}`, key: 'human.err_too_many_item_sources', params: { max: MAX_REFS_PER_ITEM } })
      }
    })
  }

  if (allUrls.size > MAX_SOURCES) {
    errors.push({ field: 'sources', key: 'human.err_too_many_sources', params: { max: MAX_SOURCES } })
  }

  input.openQuestions.forEach((q, i) => {
    const val = cleanText(q.text)
    if (!val && (cleanText(q.to) || cleanText(q.claim))) {
      errors.push({ field: `question-text-${i}`, key: 'human.err_question_text_required' })
    }
    if (val.length > ITEM_TEXT_MAX) {
      errors.push({ field: `question-text-${i}`, key: 'human.err_item_too_long', params: { max: ITEM_TEXT_MAX } })
    }
  })

  if (cleanText(input.wouldChangeMyMind).length > ITEM_TEXT_MAX) {
    errors.push({ field: 'would-change', key: 'human.err_item_too_long', params: { max: ITEM_TEXT_MAX } })
  }

  if (!errors.length) {
    const composed = composeHumanSpeech(prose, input, stage)
    if (composed.footer) {
      const footerBytes = utf8Bytes(JSON.stringify(composed.footer))
      if (footerBytes > FOOTER_MAX_BYTES || utf8Bytes(composed.text) > SPEECH_MAX_BYTES) {
        errors.push({ field: 'prose', key: 'human.err_footer_too_large' })
      }
    }
  }
  return errors
}
