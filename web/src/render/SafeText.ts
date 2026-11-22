// The one renderer for untrusted text (design 12 section 5, design 32 section 7.5): speeches, the
// judge's text, topics and briefs. It builds Vue nodes from a small Markdown subset (paragraphs,
// lists, emphasis, links), never HTML, so a tag in the text stays text. A link is drawn only for an
// http or https address and opens in a new tab without the opener or the referrer. No math: a `$`
// is a dollar sign. A heading line is drawn as a strong paragraph, so speech text cannot add to the
// page's heading outline.
import { defineComponent, h, type VNode } from 'vue'

// A link's text and address are bounded and its text has no `[`, so a long line of `[` costs
// linear time, not quadratic (W6-03: a 64 KB speech of `[` froze the tab for seconds).
const INLINE = /\*\*([^*]+)\*\*|\*([^*\s][^*]*)\*|\[([^[\]\n]{1,500})\]\((https?:\/\/[^\s)]{1,2000})\)/g
const BULLET = /^\s*(?:[-*+]|\d{1,3}[.)])\s+/
const HEADING = /^#{1,6}\s+/

export function inline(text: string): (VNode | string)[] {
  const out: (VNode | string)[] = []
  let last = 0
  for (const match of text.matchAll(INLINE)) {
    if (match.index > last) out.push(text.slice(last, match.index))
    if (match[1] !== undefined) out.push(h('strong', match[1]))
    else if (match[2] !== undefined) out.push(h('em', match[2]))
    else out.push(h('a', { href: match[4], target: '_blank', rel: 'noopener noreferrer nofollow' }, match[3]))
    last = match.index + match[0].length
  }
  if (last < text.length) out.push(text.slice(last))
  return out
}

function lines(block: string[]): (VNode | string)[] {
  return block.flatMap((line, i) => (i ? [h('br'), ...inline(line)] : inline(line)))
}

/** The blocks of a text: paragraphs split by blank lines, runs of list lines as one list. */
export function blocks(text: string): VNode[] {
  const out: VNode[] = []
  let para: string[] = []
  let list: string[] = []
  let ordered = false
  const flush = () => {
    if (para.length) out.push(h('p', lines(para)))
    if (list.length) out.push(h(ordered ? 'ol' : 'ul', list.map((item) => h('li', inline(item)))))
    para = []
    list = []
  }
  for (const line of text.replace(/\r\n?/g, '\n').split('\n')) {
    if (!line.trim()) flush()
    else if (BULLET.test(line)) {
      if (para.length) flush()
      if (!list.length) ordered = /^\s*\d/.test(line)
      list.push(line.replace(BULLET, ''))
    } else if (HEADING.test(line)) {
      flush()
      out.push(h('p', [h('strong', inline(line.replace(HEADING, '')))]))
    } else {
      if (list.length) flush()
      para.push(line)
    }
  }
  flush()
  return out
}

export default defineComponent({
  name: 'SafeText',
  props: { text: { type: String, required: true } },
  setup(props) {
    return () => h('div', { class: 'prose safe-text' }, blocks(props.text))
  },
})
