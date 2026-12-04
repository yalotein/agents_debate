<script setup lang="ts">
// Add a member (`members.add`, design 33 section 7.11): an unknown email becomes an account that
// joins at once and is mailed a set-password link; an existing account is invited and joins when it
// accepts, so the dialog shows the invite link to send.
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ApiError } from '../api/client'
import { members_add, type Added, type Role } from '../api/identity'
import CopyButton from '../components/CopyButton.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import Modal from '../components/Modal.vue'
import { online } from '../online'
import { inviteLink } from './inviteLink'
import RolePicker from './RolePicker.vue'

const open = defineModel<boolean>('open', { required: true })
const props = defineProps<{ ws: string }>()
const emit = defineEmits<{ added: [] }>()
const { t } = useI18n()
const user = ref('')
const role = ref<Role>('member')
const busy = ref(false)
const error = ref<ApiError | null>(null)
const added = ref<Added | null>(null)

watch(open, (value) => {
  if (value) {
    user.value = ''
    role.value = 'member'
    error.value = null
    added.value = null
  }
})

async function submit() {
  busy.value = true
  error.value = null
  try {
    added.value = await members_add(props.ws, { user: user.value.trim(), role: role.value })
    emit('added')
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <Modal v-model:open="open" :title="t('members.add')" :description="t('members.add_purpose')">
    <ErrorBlock v-if="error" :error="error" />
    <div v-if="added" class="flex flex-col gap-4" role="status">
      <p v-if="added.inviteId">{{ t('members.added_invited', { name: user }) }}</p>
      <p v-else>{{ t('members.added_new', { name: user }) }}</p>
      <div v-if="added.inviteId" class="flex flex-wrap items-center gap-2">
        <span class="mono min-w-0 flex-1">{{ inviteLink(added.inviteId) }}</span>
        <CopyButton :text="inviteLink(added.inviteId)" />
      </div>
      <div class="flex justify-end"><button type="button" class="btn" @click="open = false">{{ t('common.done') }}</button></div>
    </div>
    <form v-else class="flex flex-col gap-4" @submit.prevent="submit">
      <label class="flex flex-col gap-2">
        <span class="label text-secondary">{{ t('members.email_or_id') }}</span>
        <input v-model="user" class="input" maxlength="320" required autocomplete="off" />
      </label>
      <RolePicker v-model="role" />
      <div class="flex justify-end gap-2">
        <button type="button" class="btn" @click="open = false">{{ t('common.cancel') }}</button>
        <button type="submit" class="btn btn-primary" :disabled="busy || !online || !user.trim()">{{ t('members.add') }}</button>
      </div>
    </form>
  </Modal>
</template>
