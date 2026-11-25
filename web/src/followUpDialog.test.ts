// The follow-up dialog on the report (design 32 section 7.6; I-040; NEW-398): the host's carry
// checkboxes, the dialog's three checklists, and the two ways out of it. What a follow-up can take
// up and the brief the ticked items are written into are in followup.test.ts. The live Check of
// the same screens on real services is tests/web/test_followup_lineage_live.py.
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import limits from './api/limits.json'
import { setLang } from './i18n'
import { online } from './online'
import { useDraft } from './pages/setup/draft'
import {
  CHILD, CONFIG, FULL, INTRO, ONLY_Q2, PARENT, WITHOUT_A3, WITHOUT_Q2_AND_ATTACK,
  click, control, dialog, flush, formBrief, onTheReport, openFromHeader, parent, result, ticked, type Row,
} from './testSupport/followUpKit'
import { FakeSource, ok, resetRoom } from './testSupport/roomKit'
import { failOnVueWarn } from './testSupport/vueWarn'

const words = (id: string) => control(id).textContent?.trim()
const held = (id: string) => control(id).disabled

beforeEach(() => {
  setActivePinia(createPinia())
  setLang('en')
  vi.stubGlobal('EventSource', FakeSource)
})

afterEach(() => {
  document.body.innerHTML = ''
  online.value = true
  resetRoom()
})

describe('the follow-up dialog on the report', () => {
  it('gives the host a carry checkbox on each open question, and opens the dialog on the ticked ones alone', async () => {
    const check = failOnVueWarn()
    const { app, router, made } = await onTheReport()
    const questions = app.get('[data-testid="questions-section"]')
    expect(questions.findAll('input[type="checkbox"]')).toHaveLength(2)
    expect(questions.get('[data-testid="carry-Q1"]').attributes('aria-label')).toBe('Carry Q1 into a follow-up')
    const selected = questions.get('[data-testid="followup-selected"]')
    expect(selected.text()).toBe('Follow up on the selected (0)')
    expect(selected.attributes('disabled')).toBeDefined() // nothing is ticked yet

    await questions.get('[data-testid="carry-Q2"]').setValue(true)
    expect(selected.text()).toBe('Follow up on the selected (1)')
    expect(selected.attributes('disabled')).toBeUndefined()
    await selected.trigger('click')
    await flush()
    expect(ticked()).toEqual({
      'followup-question-Q1': false, 'followup-question-Q2': true,
      'followup-claim-A2': false, 'followup-claim-A3': false, 'followup-attack-A1': false,
    })

    // The brief gets that question and nothing else.
    await click('followup-edit')
    await flush()
    expect(router.currentRoute.value.fullPath).toBe('/w/team_1/debates/new?from=parent-1')
    expect(formBrief(app)).toBe(ONLY_Q2)
    expect(made).toHaveLength(0)
    check()
    app.unmount()
  })

  it('gives a member no carry checkbox and no way to the dialog', async () => {
    const { app } = await onTheReport({ parent: parent({ created_by: 'u-other' }) }, 'member')
    const questions = app.get('[data-testid="questions-section"]')
    expect(questions.findAll('input[type="checkbox"]')).toHaveLength(0)
    expect(questions.find('[data-testid="followup-selected"]').exists()).toBe(false)
    expect(app.find('[data-testid="start-followup-btn"]').exists()).toBe(false)
    app.unmount()
  })

  it('opens from the header with everything ticked, each item with its label and text, and names the brief it writes', async () => {
    const check = failOnVueWarn()
    const { app, router } = await onTheReport()
    await openFromHeader(app)
    const box = dialog()!
    expect(router.currentRoute.value.path).toBe('/w/team_1/debates/parent-1/report') // the report stays under it
    expect(box.querySelector('h2')?.textContent?.trim()).toBe('Start follow-up debate')
    expect(box.textContent).toContain("The follow-up also recalls this debate's result through memory.")
    for (const [legend, items] of [
      ['Open questions (2)', ['Q1', 'Open', 'From B Omar to A Lin', 'What about shifts?', 'Q2', 'Unanswered', 'From Room to Everyone', 'Who pays?']],
      ['Open and attacked claims to test again (2)', ['A2', 'Contested: attacked', 'Lin', 'Morale rose.', 'A3', 'Open', 'Costs are flat.']],
      ['Unanswered attacks to press (1)', ['A1', 'Unanswered', 'Lin', 'Sick leave fell.', 'Omar (R2): Only one team.']],
    ] as [string, string[]][]) {
      const group = [...box.querySelectorAll('fieldset')].find((f) => f.querySelector('legend')?.textContent?.trim() === legend)!
      for (const text of items) expect(group.textContent).toContain(text)
    }
    expect(Object.values(ticked()).every(Boolean)).toBe(true)
    expect(words('followup-length')).toBe(`Brief: ${FULL.length} of ${limits.brief} characters`)
    expect(words('followup-edit')).toBe('Edit before starting')
    expect(words('followup-same')).toBe('Same roster and protocol')
    check()
    app.unmount()
  })

  it('ticks the items of a result that arrives after the dialog opened, as it ticks the rest', async () => {
    // The header's button is there as soon as the debate is read; its result may still be on its way.
    let arrive: (stored: Row) => void = () => undefined
    const { app, made } = await onTheReport({ result: new Promise<Row>((done) => { arrive = done }) })
    await openFromHeader(app)
    expect(dialog()!.querySelectorAll('input[type="checkbox"]')).toHaveLength(0) // nothing to take up yet
    expect(words('followup-length')).toBe(`Brief: ${String(parent().brief).length} of ${limits.brief} characters`)
    arrive(result())
    await flush()
    expect(Object.values(ticked())).toEqual([true, true, true, true, true]) // everything there is to take up
    await click('followup-same')
    expect(made[0].brief).toBe(FULL)
    app.unmount()
  })

  it('says so where the result has nothing to take up, and the brief is the parent brief alone', async () => {
    const { app, made } = await onTheReport({ result: null })
    await openFromHeader(app)
    const box = dialog()!
    for (const text of ['No open questions.', 'No open or attacked claims.', 'No unanswered attacks.']) expect(box.textContent).toContain(text)
    expect(box.querySelectorAll('input[type="checkbox"]')).toHaveLength(0)
    expect(words('followup-length')).toBe(`Brief: ${String(parent().brief).length} of ${limits.brief} characters`)
    await click('followup-same')
    expect(made[0]).toMatchObject({ brief: parent().brief, from_debate_id: PARENT })
    app.unmount()
  })

  it('reads in Chinese with the app\'s own words, and writes the brief of an English debate in English', async () => {
    const { app, made } = await onTheReport()
    setLang('zh')
    await openFromHeader(app)
    const box = dialog()!
    expect(box.querySelector('h2')?.textContent?.trim()).toBe('发起后续辩论')
    expect(box.textContent).toContain('未经质询和受到反驳、需再检验的主张（2）')
    expect(words('followup-edit')).toBe('先编辑再开始')
    expect(words('followup-same')).toBe('沿用相同席位与规则')
    await click('followup-same')
    expect(made[0].brief).toBe(FULL) // the debate's language, not the reader's
    app.unmount()
  })

  it('holds both ways back while the brief is over the limit, and lets go when items are unticked', async () => {
    const brief = 'x'.repeat(limits.brief - 10)
    const { app, made } = await onTheReport({ parent: parent({ brief }) })
    await openFromHeader(app)
    expect(held('followup-edit')).toBe(true)
    expect(held('followup-same')).toBe(true)
    expect(words('followup-too-long')).toMatch(/^The brief is \d+ characters over the limit\. Untick items to shorten it\.$/)
    for (const id of ['followup-question-Q1', 'followup-question-Q2', 'followup-claim-A2', 'followup-claim-A3', 'followup-attack-A1']) await click(id)
    expect(document.body.querySelector('[data-testid="followup-too-long"]')).toBeNull()
    expect(held('followup-edit')).toBe(false)
    await click('followup-same')
    expect(made[0].brief).toBe(brief)
    app.unmount()
  })

  it('holds both ways back offline, as every control that writes is', async () => {
    const { app, made } = await onTheReport()
    await openFromHeader(app)
    online.value = false
    await flush()
    expect(held('followup-edit')).toBe(true)
    expect(held('followup-same')).toBe(true)
    expect(made).toHaveLength(0)
    app.unmount()
  })

  it('changes nothing on Cancel: no draft, no page left, and no brief kept for a later form', async () => {
    const { app, router, made } = await onTheReport()
    await openFromHeader(app)
    await click('followup-question-Q1')
    await click('followup-cancel')
    expect(dialog()).toBeNull()
    expect(router.currentRoute.value.path).toBe('/w/team_1/debates/parent-1/report')
    expect(made).toHaveLength(0)

    // A form opened on the parent with no dialog starts from the parent's brief, not a ticked one.
    await router.push('/w/team_1/debates/new?from=parent-1')
    await flush()
    expect(formBrief(app)).toBe(parent().brief)
    app.unmount()
  })

  it('changes nothing on Escape', async () => {
    const { app, router, made } = await onTheReport()
    await openFromHeader(app)
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    await flush()
    expect(dialog()).toBeNull()
    expect(router.currentRoute.value.path).toBe('/w/team_1/debates/parent-1/report')
    expect(made).toHaveLength(0)
    app.unmount()
  })
})

describe('the two ways out of the follow-up dialog', () => {
  it('"Same roster and protocol" creates the draft with the parent and the brief, and opens its review step', async () => {
    const check = failOnVueWarn()
    const { app, router, made } = await onTheReport()
    await openFromHeader(app)
    await click('followup-question-Q2') // unticked: left out of the brief
    await click('followup-attack-A1') // unticked: its heading goes with it
    await click('followup-same')
    await flush()

    expect(made).toHaveLength(1)
    expect(made[0]).toMatchObject({
      from_debate_id: PARENT,
      topic: 'Should we run a four-day work week trial?',
      title: 'Four-day week trial',
      brief: WITHOUT_Q2_AND_ATTACK,
      language: 'en',
      start: false,
    })
    expect(made[0].config).toEqual(CONFIG) // the parent's protocol
    expect((made[0].seats as { name: string; kind: string }[]).map((s) => [s.name, s.kind])).toEqual([['Lin', 'claude_code'], ['Omar', 'human']])
    expect(router.currentRoute.value.path).toBe(`/w/team_1/debates/${CHILD}/setup/review`)

    // The review step: the parent, the brief as it was written, and under the human seat the
    // member who will hold it: the starter, never the parent's holder (rulings F42, F87).
    const text = app.text()
    expect(text).toContain('Parent debate')
    expect(text).toContain('Four-day week trial')
    expect(text).toContain(INTRO)
    expect(text).toContain('- What about shifts?')
    expect(text).not.toContain('- Who pays?')
    expect(text).not.toMatch(/^- (?:[A-H]\d|Q\d): /m) // no label of the parent on a line (K:SVC-3)
    expect(app.findAll('.review .holder').map((holder) => holder.text())).toEqual(['host'])
    expect(text).not.toContain('lin.chen')
    check()
    app.unmount()
  })

  it('"Edit before starting" opens the create flow with the brief filled, and its Next makes the draft', async () => {
    const check = failOnVueWarn()
    const { app, router, made } = await onTheReport()
    await openFromHeader(app)
    await click('followup-claim-A3') // unticked: left out of the brief
    await click('followup-edit')
    await flush()

    expect(dialog()).toBeNull()
    expect(made).toHaveLength(0) // nothing is made until the form's own Next
    expect(router.currentRoute.value.fullPath).toBe('/w/team_1/debates/new?from=parent-1')
    expect(app.get('[data-testid="followup-banner"]').text()).toContain('Four-day week trial')
    expect(formBrief(app)).toBe(WITHOUT_A3)

    await app.get('.bar .btn-primary').trigger('click')
    await flush()
    expect(made).toHaveLength(1)
    expect(made[0]).toMatchObject({ from_debate_id: PARENT, brief: WITHOUT_A3 })
    expect(router.currentRoute.value.path).toBe(`/w/team_1/debates/${CHILD}/setup/roster`)
    check()
    app.unmount()
  })

  it('keeps a refused draft in the dialog with its reason, and keeps no brief for a later form', async () => {
    const { app, router } = await onTheReport({
      create: () => ok({ error: { code: 'HOST_REQUIRED', message: 'Only a host of this debate can start a follow-up.', request_id: 'req-7' } }, 403),
    })
    await openFromHeader(app)
    await click('followup-same')
    expect(dialog()).not.toBeNull()
    expect(dialog()!.textContent).toContain('Only a host of this debate can start a follow-up.')
    expect(dialog()!.textContent).toContain('req-7')
    expect(router.currentRoute.value.path).toBe('/w/team_1/debates/parent-1/report')
    expect(useDraft().saveError).toBeNull() // said in the dialog, not again on a setup page
    expect(held('followup-same')).toBe(false) // free to try again

    await click('followup-cancel')
    await router.push('/w/team_1/debates/new?from=parent-1')
    await flush()
    expect(formBrief(app)).toBe(parent().brief)
    app.unmount()
  })
})
