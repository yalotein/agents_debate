// A prop typed `object` refuses a Lucide v1 icon, which is a functional component (a function):
// Vue prints "[Vue warn]: Invalid prop: type check failed" on every mount and the page still works,
// so no other test noticed. Every prop that takes an icon takes a Vue component.
import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { describe, expect, it } from 'vitest'
import ConfirmDialog from './components/ConfirmDialog.vue'
import EmptyState from './components/EmptyState.vue'
import { i18n } from './i18n'
import { failOnVueWarn } from './testSupport/vueWarn'
import { meaning } from './ui/meaning'

describe('icon props', () => {
  it('take a Lucide icon and render it without a Vue warning', async () => {
    const check = failOnVueWarn()
    const dialog = mount(ConfirmDialog, {
      props: {
        open: true,
        title: 'Stop this debate?',
        text: 'The speech in progress is cut off.',
        action: 'Stop',
        icon: meaning.status_stopped,
        run: async () => undefined,
      },
      global: { plugins: [i18n] },
    })
    const empty = mount(EmptyState, {
      props: { icon: meaning.accessKey, title: 'No access keys yet', text: 'Create one to connect.' },
      global: { plugins: [i18n] },
    })
    await nextTick() // the dialog's content is portaled after the mount
    check()
    expect(document.body.querySelector('[role="dialog"] svg.lucide-square-icon')).not.toBeNull() // the dialog's icon, portaled
    expect(empty.find('svg.lucide-key-round-icon').exists()).toBe(true)
    dialog.unmount()
    empty.unmount()
    document.body.innerHTML = ''
  })
})
