<script setup lang="ts">
// A dialog: flat scrim, square card, 2px border, hard shadow. `locked` dialogs close only through
// their own buttons (the new-key dialog, design 33 section 7.13).
import { DialogContent, DialogDescription, DialogOverlay, DialogPortal, DialogRoot, DialogTitle } from 'reka-ui'

const open = defineModel<boolean>('open', { required: true })
const props = defineProps<{ title: string; description?: string; locked?: boolean }>()
const emit = defineEmits<{ opened: [event: Event] }>()

function block(event: Event) {
  if (props.locked) event.preventDefault()
}
</script>

<template>
  <DialogRoot v-model:open="open">
    <DialogPortal>
      <DialogOverlay class="overlay" />
      <DialogContent
        class="dialog card"
        @escape-key-down="block"
        @pointer-down-outside="block"
        @interact-outside="block"
        @open-auto-focus="emit('opened', $event)"
      >
        <DialogTitle as="h2" class="mb-2">{{ title }}</DialogTitle>
        <DialogDescription v-if="description" class="mb-4 text-secondary">{{ description }}</DialogDescription>
        <slot />
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
