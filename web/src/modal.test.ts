// A dialog hides the page under it from the keyboard and the reader alike. The dialog library marks the
// page `aria-hidden` but leaves out whatever holds an `aria-live` region, a copy button's label among
// them, so that button stayed reachable to a reader and to the Tab key beside the dialog (the join-row
// Check's keyboard walk: with the stop dialog open, Tab never reaches "Copy"). The modal makes the app
// root `inert` for as long as a dialog is open.
import { flushPromises, mount } from '@vue/test-utils'
import { defineComponent, h, nextTick, ref } from 'vue'
import { expect, it } from 'vitest'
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
