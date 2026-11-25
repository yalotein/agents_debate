// A dialog hides the page under it from the keyboard and the reader alike. The dialog library marks the
// page `aria-hidden` but leaves out whatever holds an `aria-live` region, a copy button's label among
// them, so that button stayed reachable to a reader and to the Tab key beside the dialog (the join-row
// Check's keyboard walk: with the stop dialog open, Tab never reaches "Copy"). The modal makes the app
// root `inert` for as long as a dialog is open.
// A dialog says what describes it (I-057): the dialog library warns on the console when a dialog has
// neither a description nor an explicit `aria-describedby`, and it is not a "[Vue warn]" line. The
// modal passes the attribute when it has no description, a confirm dialog's sentence is its
// description, and the test guard fails on the library's line as it does on Vue's.
import { flushPromises, mount } from '@vue/test-utils'
import { readFileSync, readdirSync } from 'node:fs'
import { join, relative } from 'node:path'
import { defineComponent, h, nextTick, ref } from 'vue'
import { expect, it } from 'vitest'
import { DialogContent, DialogOverlay, DialogPortal, DialogRoot, DialogTitle } from 'reka-ui'
import ConfirmDialog from './components/ConfirmDialog.vue'
import CopyButton from './components/CopyButton.vue'
import Modal from './components/Modal.vue'
import { i18n } from './i18n'
import { failOnVueWarn } from './testSupport/vueWarn'

const Page = defineComponent({
  setup() {
    const open = ref(false)
    return { open }
  },
  render() {
    return [
      h(CopyButton, { text: 'link' }),
      h(
        Modal,
        { open: this.open, 'onUpdate:open': (value: boolean) => (this.open = value), title: 'Title' },
        { default: () => h('button', 'In the dialog') },
      ),
    ]
  },
})

it('makes the page under a dialog inert, its copy button included, and gives it back on close', async () => {
  const check = failOnVueWarn()
  const root = document.createElement('div')
  root.id = 'app'
  document.body.append(root)
  const page = mount(Page, { attachTo: root, global: { plugins: [i18n] } })
  await nextTick()
  expect(root.hasAttribute('inert')).toBe(false)

  page.vm.open = true
  await nextTick()
  await flushPromises()
  expect(document.querySelector('[role="dialog"]')).not.toBeNull() // the dialog itself is outside the page
  expect(root.hasAttribute('inert')).toBe(true)
  const copy = root.querySelector('button') // a copy button: an aria-live label inside a control
  expect(copy?.textContent?.trim()).toBe('Copy')
  expect(copy?.closest('[inert]')).toBe(root)

  page.vm.open = false
  await nextTick()
  await flushPromises()
  expect(root.hasAttribute('inert')).toBe(false)

  page.vm.open = true // closed by leaving the page, dialog still open
  await nextTick()
  page.unmount()
  expect(root.hasAttribute('inert')).toBe(false)
  check()
  root.remove()
})

it('keeps the page inert while any dialog is open: another mounting closed, or closing, changes nothing', async () => {
  const check = failOnVueWarn()
  const root = document.createElement('div')
  root.id = 'app'
  document.body.append(root)
  const open = (title: string) => mount(Modal, { props: { open: false, title }, attachTo: root, global: { plugins: [i18n] } })
  const settle = async () => {
    await nextTick()
    await flushPromises()
  }
  const first = open('First')
  await settle()
  await first.setProps({ open: true })
  await settle()
  expect(root.hasAttribute('inert')).toBe(true)
  // A second dialog mounts after it, closed, as the publish dialog does once the result arrives:
  // before the count was the page's and not each dialog's own, that took the page's `inert` away.
  const second = open('Second')
  await settle()
  expect(root.hasAttribute('inert')).toBe(true)
  // Two open: one closing leaves the page inert under the other, and the last one gives it back.
  await second.setProps({ open: true })
  await settle()
  await first.setProps({ open: false })
  await settle()
  expect(root.hasAttribute('inert')).toBe(true)
  await second.setProps({ open: false })
  await settle()
  expect(root.hasAttribute('inert')).toBe(false)
  check()
  await cleanUp(first, second)
  root.remove()
})

/** The dialog drawn at the end of the page's body (the library's portal). */
const shownDialog = () => document.body.querySelector('[role="dialog"]') as HTMLElement | null

/** What a reader is given as the dialog's description: the text of the element its `aria-describedby` names. */
const descriptionOf = () => {
  const by = shownDialog()?.getAttribute('aria-describedby')
  return by ? document.getElementById(by)?.textContent?.trim() : null
}

/** A modal open on the app root, as a page opens one. */
async function openedModal(props: Record<string, unknown>) {
  const root = document.createElement('div')
  root.id = 'app'
  document.body.append(root)
  const modal = mount(Modal, {
    props: { open: true, ...props } as never,
    attachTo: root,
    global: { plugins: [i18n] },
  })
  await nextTick()
  await flushPromises()
  return { modal, root }
}

async function cleanUp(...pages: { unmount: () => void }[]) {
  for (const page of pages) page.unmount()
  await nextTick()
  document.body.innerHTML = ''
}

it('a dialog with no description says so: no accessibility warning, and nothing named as its description', async () => {
  const check = failOnVueWarn()
  const { modal, root } = await openedModal({ title: 'An example brief' })
  check() // the library warned here before: "Missing `Description` or aria-describedby for DialogContent"
  expect(shownDialog()?.hasAttribute('aria-describedby')).toBe(false)
  await cleanUp(modal)
  root.remove()
})

it('a dialog with a description is described by it, and stays quiet', async () => {
  const check = failOnVueWarn()
  const { modal, root } = await openedModal({ title: 'Create a team', description: 'A team is a workspace you share.' })
  await nextTick()
  check()
  expect(descriptionOf()).toBe('A team is a workspace you share.')
  await cleanUp(modal)
  root.remove()
})

it('a confirm dialog\'s sentence is its description', async () => {
  const check = failOnVueWarn()
  const confirm = mount(ConfirmDialog, {
    props: {
      open: true, title: 'Stop this debate?', text: 'The speech in progress is cut off.', action: 'Stop', run: async () => undefined,
    }, // fmt: skip
    global: { plugins: [i18n] },
  })
  await nextTick()
  await flushPromises()
  check()
  expect(shownDialog()?.querySelector('h2')?.textContent?.trim()).toBe('Stop this debate?')
  expect(descriptionOf()).toBe('The speech in progress is cut off.')
  // The first focus is Cancel's, never the destructive button's (design 31 section 2.4).
  const buttons = [...(shownDialog()?.querySelectorAll('button') ?? [])]
  expect(buttons.map((button) => button.textContent?.trim())).toEqual(['Cancel', 'Stop'])
  expect(document.activeElement).toBe(buttons[0])
  await cleanUp(confirm)
})

it('the test guard fails while one dialog warns', async () => {
  const check = failOnVueWarn()
  const title = () => h(DialogTitle, { as: 'h2' }, { default: () => 'Title' })
  const bare = mount({
    // the library's own dialog, opened with neither a description nor the attribute
    render: () =>
      h(DialogRoot, { open: true }, {
        default: () => h(DialogPortal, null, { default: () => [h(DialogOverlay), h(DialogContent, null, { default: title })] }),
      }),
  })
  await nextTick()
  await flushPromises()
  expect(check).toThrowError('Missing `Description`') // the failure carries the library's own line
  await cleanUp(bare)
})

it('every dialog of the app is this modal, so each one follows the rules above', () => {
  const files = (folder: string): string[] =>
    readdirSync(folder).flatMap((name) => {
      const path = join(folder, name)
      return name.endsWith('.vue') ? [path] : name.endsWith('.ts') || name.includes('.') ? [] : files(path)
    })
  const drawing = files(__dirname).filter((path) => /<DialogContent\b|<AlertDialogContent\b/.test(readFileSync(path, 'utf8')))
  expect(drawing.map((path) => relative(__dirname, path))).toEqual(['components/Modal.vue'])
})
