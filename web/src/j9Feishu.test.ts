// Row J.9 tests: the Integrations page for the Feishu bridge (design 33 section 7.15, NEW-282). Not set up
// is NOT READY and neutral, never an error; READY when a sender is bound, whatever a server says about the
// bridge's settings, which the debate server never holds (design 50 section 3.3); an owner against a member
// (the bindings and the drawer are an owner's, and a member's badge claims no readiness); a failed status
// read; bind and unbind with their errors shown where they happened. The route, the guide and the two links
// to the page are in j9FeishuRoute.test.ts; the server they both show is in testSupport/feishuKit.ts.
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { setLang } from './i18n'
import { toasts } from './toast'
import { failOnVueWarn } from './testSupport/vueWarn'
import {
  afterFeishu, api, beforeFeishu, BINDINGS, bindingWire, button, dialog, doctorWire, MEMBERS, membersWire,
  mountPage, NAMES, ok, refused, retry, signedIn,
} from './testSupport/feishuKit'
import { NOW } from './testSupport/roomKit'

beforeEach(beforeFeishu)
afterEach(afterFeishu)

describe("the Feishu page's own clock (I-095)", () => {
  // Both clocks are held: the browser's, and the monotonic one the page's clock is carried on between
  // two answers (`serverClock.ts`), with the interval that reads it. Time passing must move both, as a
  // step of the browser's own alone moves nothing.
  const ownerOnThePage = async () => {
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval', 'performance'] })
    vi.setSystemTime(NOW) // the browser's clock
    const answer = (body: unknown) => ok(body, 200, 90_000) // the `Date` header names the server's clock
    api({
      'GET /ad/v1/doctor': () => answer(doctorWire()),
      [BINDINGS]: () => answer({ items: [] }),
      [MEMBERS]: () => answer(membersWire),
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()
    const checked = () => page.get('[data-testid="feishu-checked-at"] time')
    expect(checked().text()).toBe('Checked now')
    expect(checked().attributes('datetime')).toBe(NOW.toISOString())
    return { page, checked }
  }

  it('dates its check on the browser\'s clock while every answer says the server\'s stands 90 seconds ahead', async () => {
    const warned = failOnVueWarn()
    const { page, checked } = await ownerOnThePage()
    // "Checked" is the moment this browser asked, a time of the browser's own: now by its clock. Read on
    // the server's, as measured, it would be a minute ago.
    // Three minutes on, on both clocks, three minutes ago. On the server's clock, as measured, four.
    await vi.advanceTimersByTimeAsync(3 * 60_000)
    expect(checked().text()).toBe('Checked 3 minutes ago')
    expect(checked().attributes('datetime')).toBe(NOW.toISOString()) // the moment of the check stands
    warned()
    page.unmount()
  })

  it('draws its check again as the clock turns, with no click and no focus, and its clock stops when the page goes', async () => {
    const warned = failOnVueWarn()
    // WS-2: the line was drawn once, with the browser's clock as it stood at the draw, so it kept its
    // first age for as long as nothing else redrew the page, under the bindings' line that ticked.
    const { page, checked } = await ownerOnThePage()
    await vi.advanceTimersByTimeAsync(60_000) // a minute turns, on both clocks
    expect(checked().text()).toBe('Checked 1 minute ago')
    await vi.advanceTimersByTimeAsync(60_000)
    expect(checked().text()).toBe('Checked 2 minutes ago')
    page.unmount()
    expect(vi.getTimerCount()).toBe(0) // the page's own clock and the bindings' are cleared with it
    warned()
  })
})

describe('the bound time of a binding (I-111)', () => {
  it('is drawn again as the clock turns, on the server\'s clock, and the page\'s clock stops when the page goes', async () => {
    const warned = failOnVueWarn()
    // Both clocks are held: the page's clock is carried on the browser's monotonic one between two
    // answers (`serverClock.ts`), so time passing must move both, as a step of the browser's own
    // alone is what moves nothing (WS-2).
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval', 'performance'] })
    vi.setSystemTime(NOW.getTime()) // the browser's clock, 08:03:00
    const answer = (body: unknown) => ok(body, 200, 90_000) // the `Date` header names a server 90 seconds ahead
    api({
      'GET /ad/v1/doctor': () => answer(doctorWire()),
      [BINDINGS]: () => answer({ items: [bindingWire({ created_at: '2026-11-23T08:02:30Z' })] }),
      [MEMBERS]: () => answer(membersWire),
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()
    // The binding was bound at 08:02:30 by the server's clock, which stands on 08:04:30: two minutes
    // ago. The browser's own stands on 08:03:00, where it is half a minute ago.
    const bound = () => page.get('[data-testid="feishu-binding-ou_ann"] time')
    expect(bound().attributes('datetime')).toBe('2026-11-23T08:02:30Z')
    expect(bound().text()).toBe('bound 2 minutes ago by owner')
    await vi.advanceTimersByTimeAsync(60_000) // a minute turns, on both clocks
    expect(bound().text()).toBe('bound 3 minutes ago by owner')
    await vi.advanceTimersByTimeAsync(60_000)
    expect(bound().text()).toBe('bound 4 minutes ago by owner')
    page.unmount()
    expect(vi.getTimerCount()).toBe(0) // the page's clock is cleared with it
    warned()
  })
})

describe('the Feishu page: not set up, ready, and the owner-only drawer', () => {
  it('shows an integration that is not set up as NOT READY in a neutral badge, unticked checks and the steps expanded', async () => {
    const warned = failOnVueWarn()
    api({
      'GET /ad/v1/doctor': () => ok(doctorWire()),
      [BINDINGS]: () => ok({ items: [] }),
      [MEMBERS]: () => ok(membersWire),
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()

    const badge = page.get('[data-testid="feishu-badge"]')
    expect(badge.text()).toBe('Not ready')
    expect(badge.attributes('data-state')).toBe('not-ready')
    expect(badge.classes()).toContain('text-secondary') // neutral outlined: no success, no error
    for (const id of ['client', 'chat', 'token']) {
      expect(page.find(`[data-testid="feishu-check-${id}"]`).exists(), id).toBe(false) // never judged from a server that holds no setting
    }
    expect(page.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('missing')
    expect(page.get('[data-testid="feishu-check-senders"]').text()).toContain('No sender is bound')
    expect(page.get('[data-testid="feishu-scope"]').text()).toContain('The debate server holds none of the Feishu settings')
    // It is not an error: no error colour or word anywhere on the page.
    expect(page.html()).not.toMatch(/text-error|badge-link-bad|badge-warn/)
    expect(page.text()).not.toContain('Error')
    // Nothing configured: the steps are expanded, and the empty state names no sender.
    expect(page.findAll('[data-testid="feishu-step-text"]')).toHaveLength(7)
    expect(page.get('[data-testid="feishu-bindings-none"]').text()).toBe('No sender is bound yet.')
    expect(page.get('[data-testid="feishu-guide-link"]').attributes('href')).toBe('/docs/usage/feishu-bridge.md')
    warned()
    page.unmount()
  })

  it('names each server variable and what it is for, and no value, in the owners-only drawer', async () => {
    const warned = failOnVueWarn()
    api({
      'GET /ad/v1/doctor': () => ok(doctorWire()),
      [BINDINGS]: () => ok({ items: [] }),
      [MEMBERS]: () => ok(membersWire),
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()
    expect(dialog()).toBeNull()
    await page.get('[data-testid="feishu-variables-btn"]').trigger('click')
    await flushPromises()

    const names = [...dialog().querySelectorAll('[data-testid="feishu-variables"] dt')].map((dt) => dt.textContent)
    expect(names).toEqual([...NAMES, 'FEISHU_API_BASE'])
    expect(dialog().textContent).toContain('Values are never displayed')
    expect(dialog().textContent).toContain('The app\'s App Secret (a secret)')
    expect(dialog().textContent).toContain('Nothing on this page edits a secret')
    dialog().querySelector('[data-testid="feishu-variables-close"]')?.dispatchEvent(new Event('click'))
    await flushPromises()
    expect(dialog()).toBeNull()
    warned()
    page.unmount()
  })

  it('shows READY when a sender is bound, whatever a server says of settings it never holds, with the steps open', async () => {
    const warned = failOnVueWarn()
    const calls = api({
      // An older API started as documented, with no FEISHU setting in its environment, while the bridge runs
      // with them elsewhere: that is the deployment the page must call ready.
      'GET /ad/v1/doctor': () => ok(doctorWire([])),
      [BINDINGS]: () => ok({ items: [bindingWire()] }),
      [MEMBERS]: () => ok(membersWire),
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()

    expect(page.get('[data-testid="feishu-badge"]').text()).toBe('Ready')
    expect(page.get('[data-testid="feishu-badge"]').attributes('data-state')).toBe('ready')
    expect(page.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('set')
    expect(page.get('[data-testid="feishu-binding-ou_ann"]').text()).toContain('Ann')
    expect(page.get('[data-testid="feishu-binding-ou_ann"]').text()).toContain('ou_ann')
    expect(page.findAll('[data-testid="feishu-step-text"]')).toHaveLength(7) // what is configured is not this page's to know
    await page.get('[data-testid="feishu-steps-toggle"]').trigger('click')
    expect(page.find('[data-testid="feishu-step-text"]').exists()).toBe(false)
    expect(page.get('[data-testid="feishu-steps-toggle"]').attributes('aria-expanded')).toBe('false')
    // Nothing but the bindings was read: no setting, never a value.
    expect(calls.filter((path) => path.includes('bridges'))).toEqual([BINDINGS])
    expect(page.text()).toContain('Checked')
    warned()
    page.unmount()
  })

  it('reads in Chinese with the same states', async () => {
    setLang('zh')
    api({
      'GET /ad/v1/doctor': () => ok(doctorWire()),
      [BINDINGS]: () => ok({ items: [] }),
      [MEMBERS]: () => ok(membersWire),
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()
    expect(page.get('h1').text()).toBe('集成：飞书')
    expect(page.get('[data-testid="feishu-badge"]').text()).toBe('未就绪')
    expect(page.get('[data-testid="feishu-check-senders"]').text()).toContain('尚未绑定发送者')
    expect(page.get('[data-testid="feishu-bind-btn"]').text()).toContain('绑定发送者')
    page.unmount()
  })
})

describe('the Feishu page: owner against member, and a failed status read', () => {
  it('gives an owner the drawer and the bindings, and a member a badge that claims no readiness', async () => {
    const warned = failOnVueWarn()
    const calls = api({
      'GET /ad/v1/doctor': () => ok(doctorWire(NAMES)), // all "set" as an older server says: nothing a member can read
      [BINDINGS]: () => ok({ items: [bindingWire()] }),
      [MEMBERS]: () => ok(membersWire),
    })
    const member = mountPage(await signedIn('member'))
    await flushPromises()
    expect(calls).not.toContain(BINDINGS) // the list is an owner's: never asked for
    expect(member.find('[data-testid="feishu-variables-btn"]').exists()).toBe(false)
    expect(member.find('[data-testid="feishu-bind-btn"]').exists()).toBe(false)
    expect(member.find('[data-testid="feishu-bindings"]').exists()).toBe(false)
    expect(member.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('owners')
    expect(member.get('[data-testid="feishu-owners-only"]').text()).toBe('Only workspace owners can see and change the sender bindings.')
    const badge = member.get('[data-testid="feishu-badge"]')
    expect(badge.text()).toBe('Only owners can check') // neither READY nor NOT READY: nothing was checked
    expect(badge.attributes('data-state')).toBe('owners')
    expect(badge.classes()).toContain('text-secondary')
    member.unmount()
    document.body.innerHTML = ''

    calls.length = 0
    const owner = mountPage(await signedIn('owner'))
    await flushPromises()
    expect(calls).toContain(BINDINGS)
    expect(owner.get('[data-testid="feishu-variables-btn"]').text()).toBe('Show the server variables')
    expect(owner.get('[data-testid="feishu-bind-btn"]').text()).toContain('Bind a sender')
    expect(owner.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('set')
    expect(owner.find('[data-testid="feishu-owners-only"]').exists()).toBe(false)
    warned()
    owner.unmount()
  })

  it('shows the standard error when the status cannot be read, keeps the guide, and recovers on Retry', async () => {
    const warned = failOnVueWarn()
    let down = true
    let offline = false
    api({
      'GET /ad/v1/doctor': () => {
        if (offline) throw new TypeError('Failed to fetch')
        return down ? refused(500, 'INTERNAL_ERROR', 'The status could not be read.') : ok(doctorWire())
      },
      [BINDINGS]: () => ok({ items: [bindingWire()] }),
      [MEMBERS]: () => ok(membersWire),
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()
    expect(page.get('[role="alert"]').text()).toMatch(/^Error/) // the standard block: the word and the message
    expect(page.get('[role="alert"]').text()).toContain('The status could not be read.')
    expect(page.find('[data-testid="feishu-badge"]').exists()).toBe(false)
    expect(page.find('[data-testid="feishu-checks"]').exists()).toBe(false)
    expect(page.get('[data-testid="feishu-steps"]').text()).toContain('Create the app') // the help needs no server
    expect(page.get('[data-testid="feishu-guide-link"]').text()).toBe('Open the set-up guide')

    offline = true
    await retry(page) // the block's Retry button, not its Copy
    await flushPromises()
    expect(page.get('[role="alert"]').text()).toContain('Offline. Changes are disabled until the connection returns.')

    offline = false
    down = false
    await retry(page)
    await flushPromises()
    expect(page.find('[role="alert"]').exists()).toBe(false)
    expect(page.get('[data-testid="feishu-badge"]').text()).toBe('Ready')

    down = true // a failed re-check keeps the last status, with the time it was read
    await page.get('[data-testid="feishu-check-again"]').trigger('click')
    await flushPromises()
    expect(page.get('[role="alert"]').text()).toContain('The status could not be read.')
    expect(page.get('[data-testid="feishu-badge"]').text()).toBe('Ready')
    expect(page.get('[data-testid="feishu-checked-at"]').text()).toBe('Checked now')
    warned()
    page.unmount()
  })
})

describe('the Feishu page: a bindings read that fails', () => {
  it('withholds the fourth row and READY while an owner\'s bindings are unread, and recovers on Retry', async () => {
    const warned = failOnVueWarn()
    let fail = true
    api({
      'GET /ad/v1/doctor': () => ok(doctorWire()),
      [BINDINGS]: () => (fail ? refused(500, 'INTERNAL_ERROR', 'The bindings could not be read.') : ok({ items: [bindingWire()] })),
      [MEMBERS]: () => ok(membersWire),
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()
    expect(page.get('[data-testid="feishu-badge"]').text()).toBe('Not ready') // still never READY
    expect(page.find('[data-testid="feishu-check-senders"]').exists()).toBe(false) // no sentence about it is true yet
    expect(page.get('[data-testid="feishu-checks"]').text()).toBe('')
    expect(page.get('[role="alert"]').text()).toContain('The bindings could not be read.')
    expect(page.get('[data-testid="feishu-bind-btn"]').text()).toContain('Bind a sender') // binding needs no list

    fail = false
    await retry(page)
    await flushPromises()
    expect(page.find('[role="alert"]').exists()).toBe(false)
    expect(page.get('[data-testid="feishu-badge"]').text()).toBe('Ready')
    expect(page.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('set')
    warned()
    page.unmount()
  })
})

describe('the Feishu page: bind and unbind, with their errors shown', () => {
  it('binds a sender an owner picks, shows a refused bind in the dialog, then the new row and the fourth check', async () => {
    const warned = failOnVueWarn()
    let items: object[] = []
    const bodies: object[] = []
    api({
      'GET /ad/v1/doctor': () => ok(doctorWire()),
      [BINDINGS]: () => ok({ items }),
      [MEMBERS]: () => ok(membersWire),
      'PUT /ad/v1/w/team_1/bridges/feishu/bindings/': (init, url) => {
        bodies.push(JSON.parse(String(init?.body ?? '{}')))
        if (url.pathname.endsWith('/ou%20ann')) { // a space in the open_id: the server's own rule refuses it
          return refused(400, 'VALIDATION_ERROR', 'Some fields are not valid.', { fields: [{ field: 'external_id', reason: 'invalid' }] })
        }
        items = [bindingWire({ display_name: 'Ann' })]
        return ok(bindingWire({ display_name: 'Ann' }))
      },
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()
    expect(page.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('missing')

    await page.get('[data-testid="feishu-bind-btn"]').trigger('click')
    await flushPromises()
    const bind = () => dialog()
    const fill = (id: string, value: string, event = 'input') => {
      const field = bind().querySelector(`[data-testid="${id}"]`) as HTMLInputElement
      field.value = value
      field.dispatchEvent(new Event(event))
    }
    fill('feishu-bind-open-id', 'ou ann')
    fill('feishu-bind-account', 'u-owner', 'change')
    fill('feishu-bind-bridge-account', 'u-bot', 'change')
    fill('feishu-bind-name', 'Ann')
    await flushPromises()
    expect([...bind().querySelectorAll('[data-testid="feishu-bind-account"] option')].map((o) => o.textContent)).toEqual([
      'Choose an account',
      'bot', // ruling F40: the email part before @
      'owner',
    ])

    ;(bind().querySelector('[data-testid="feishu-bind-submit"]') as HTMLButtonElement).click()
    await flushPromises()
    // The server refused: the reason stays in the dialog, which stays open, and nothing changed.
    expect(bodies).toEqual([{ user_id: 'u-owner', bridge_user_id: 'u-bot', name: 'Ann' }])
    expect(bind().querySelector('[role="alert"]')?.textContent).toContain('Some fields are not valid.')
    expect(bind().querySelector('[data-testid="feishu-bind-open-id"]')).not.toBeNull()
    expect(page.find('[data-testid="feishu-binding-ou_ann"]').exists()).toBe(false)

    fill('feishu-bind-open-id', 'ou_ann')
    await flushPromises()
    ;(bind().querySelector('[data-testid="feishu-bind-submit"]') as HTMLButtonElement).click()
    await flushPromises()
    expect(bodies.at(-1)).toEqual({ user_id: 'u-owner', bridge_user_id: 'u-bot', name: 'Ann' })
    expect(dialog()).toBeNull()
    const row = page.get('[data-testid="feishu-binding-ou_ann"]')
    expect(row.text()).toContain('Ann')
    expect(row.text()).toContain('Speaks as owner')
    expect(row.text()).toContain('through bridge account bot')
    expect(row.text()).toMatch(/bound .+ by owner/) // the time it was bound, and by whom
    expect(page.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('set')
    expect(page.get('[data-testid="feishu-badge"]').text()).toBe('Ready')
    expect(toasts.value.map((toast) => toast.text)).toEqual(['Ann can now speak from the Feishu group as owner.'])
    warned()
    page.unmount()
  })

  it('asks before an unbind, shows a refused unbind in the dialog, then removes the row', async () => {
    const warned = failOnVueWarn()
    let items: object[] = [bindingWire()]
    const calls = api({
      'GET /ad/v1/doctor': () => ok(doctorWire()),
      [BINDINGS]: () => ok({ items }),
      [MEMBERS]: () => ok(membersWire),
      'DELETE /ad/v1/w/team_1/bridges/feishu/bindings/ou_ann': () => {
        if (items.length) return refused(404, 'NOT_FOUND', 'Nothing answers to this request.')
        return new Response(null, { status: 204 })
      },
    })
    const page = mountPage(await signedIn('owner'))
    await flushPromises()
    expect(page.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('set')

    await page.get('[data-testid="feishu-unbind-ou_ann"]').trigger('click')
    await flushPromises()
    expect(dialog().textContent).toContain('Unbind Ann?')
    expect(dialog().textContent).toContain('Their messages are refused in the group until an owner binds them again.')
    expect(calls.filter((path) => path.startsWith('DELETE'))).toEqual([]) // nothing before the confirm
    button(dialog(), 'Cancel').click() // Cancel has the first focus and changes nothing
    await flushPromises()
    expect(dialog()).toBeNull()
    expect(page.get('[data-testid="feishu-binding-ou_ann"]').text()).toContain('Ann')

    await page.get('[data-testid="feishu-unbind-ou_ann"]').trigger('click')
    await flushPromises()
    button(dialog(), 'Unbind').click() // refused by the server: shown in the dialog, which stays open
    await flushPromises()
    expect(dialog().querySelector('[role="alert"]')?.textContent).toContain('Nothing answers to this request.')
    expect(page.get('[data-testid="feishu-binding-ou_ann"]').text()).toContain('Ann')

    items = [] // unbound elsewhere meanwhile; the second try succeeds
    button(dialog(), 'Unbind').click()
    await flushPromises()
    expect(dialog()).toBeNull()
    expect(page.find('[data-testid="feishu-binding-ou_ann"]').exists()).toBe(false)
    expect(page.get('[data-testid="feishu-bindings-none"]').text()).toBe('No sender is bound yet.')
    expect(page.get('[data-testid="feishu-check-senders"]').attributes('data-state')).toBe('missing')
    expect(page.get('[data-testid="feishu-badge"]').text()).toBe('Not ready')
    expect(toasts.value.map((toast) => toast.text)).toEqual(['Ann was unbound.'])
    warned()
    page.unmount()
  })
})
