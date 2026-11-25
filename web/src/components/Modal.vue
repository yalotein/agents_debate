<script lang="ts">
// How many dialogs are open, for the page's `inert` (below). It belongs to the module: a `<script
// setup>` binding is each dialog's own, and a dialog that mounted closed then took `inert` away
// from the page under one that was open (the publish dialog mounting once a report's result
// arrived, under the follow-up dialog the host had just opened).
let openDialogs = 0
</script>

<script setup lang="ts">
// A dialog: flat scrim, square card, 2px border, hard shadow. `locked` dialogs close only through
// their own buttons (the new-key dialog, design 33 section 7.13). The title and the `footer` slot
// stay put; only the body between them scrolls (design 34 section 2: never taller than the viewport
// minus 64, the body scrolls, the header and footer stay). `description` is the sentence that says
// what the dialog is for, read by a screen reader as its description; a dialog with none is drawn
// without one, declared (I-057). `wide` is a dialog with more to read than a confirmation, such as
// three checklists: 640 wide on a screen that has it (the follow-up dialog, design 32 section 7.6).
import { onBeforeUnmount, watch } from 'vue'
import { DialogContent, DialogDescription, DialogOverlay, DialogPortal, DialogRoot, DialogTitle } from 'reka-ui'

const open = defineModel<boolean>('open', { required: true })
const props = defineProps<{ title: string; description?: string; locked?: boolean; wide?: boolean }>()
const emit = defineEmits<{ opened: [event: Event] }>()

function block(event: Event) {
  if (props.locked) event.preventDefault()
}

// The page under a dialog is inert, on top of the `aria-hidden` the dialog sets on it. That alone
// leaves out whatever holds an `aria-live` region, a copy button's label among them: such a control
// stayed reachable to a reader and to the Tab key beside the dialog.
let counted = false // whether this dialog is in the page's count (one mounted open counts at once)
const settlePage = () => {
  const page = document.getElementById('app')
  if (!page) return
  if (openDialogs > 0) page.setAttribute('inert', '')
  else page.removeAttribute('inert')
}
const sync = (isOpen: boolean) => {
  if (isOpen !== counted) {
    openDialogs += isOpen ? 1 : -1
    counted = isOpen
  }
  settlePage()
}
watch(open, sync, { immediate: true })
onBeforeUnmount(() => sync(false))
</script>

<template>
  <DialogRoot v-model:open="open">
    <DialogPortal>
      <DialogOverlay class="overlay" />
      <!-- With a description the library links the dialog to it. Without one the dialog says so
           (`aria-describedby` left out on purpose): otherwise the library warns on the console, as it
           did for every dialog that has no helper sentence (I-057). -->
      <DialogContent
        class="dialog card"
        :class="wide ? 'dialog-wide' : ''"
        v-bind="description ? {} : { 'aria-describedby': undefined }"
        @escape-key-down="block"
        @pointer-down-outside="block"
        @interact-outside="block"
        @open-auto-focus="emit('opened', $event)"
      >
        <DialogTitle as="h2" class="mb-2">{{ title }}</DialogTitle>
        <DialogDescription v-if="description" class="mb-4 text-secondary">{{ description }}</DialogDescription>
        <div class="dialog-body"><slot /></div>
        <div v-if="$slots.footer" class="dialog-foot"><slot name="footer" /></div>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
