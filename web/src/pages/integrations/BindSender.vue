<script setup lang="ts">
// Bind a Feishu sender (`bridges.bind`, ruling F65): one chat sender (`open_id`) speaks as one account of
// the workspace, through the bridge account the binding names. Owners only; the page opens it for them.
// The accounts are picked from the members, never typed: a sender can only be bound to a member.
import { storeToRefs } from 'pinia'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { bridges_bind, type Binding } from '../../api/bridges'
import { ApiError } from '../../api/client'
import ErrorBlock from '../../components/ErrorBlock.vue'
import Modal from '../../components/Modal.vue'
import { loadMemberNames } from '../../components/names'
import { online } from '../../online'
import { useSession } from '../../stores/session'

const open = defineModel<boolean>('open', { required: true })
const props = defineProps<{ ws: string }>()
const emit = defineEmits<{ bound: [binding: Binding] }>()
const { t } = useI18n()
const session = useSession()
const { me, workspaces } = storeToRefs(session)
const externalId = ref('')
const userId = ref('')
const bridgeUserId = ref('')
const name = ref('')
const accounts = ref<{ userId: string; name: string }[]>([])
const busy = ref(false)
const error = ref<ApiError | null>(null)

const canSubmit = computed(
  () => !busy.value && online.value && Boolean(externalId.value.trim() && userId.value && bridgeUserId.value),
)

watch(open, async (value) => {
  error.value = null
  if (!value) return
  externalId.value = ''
  userId.value = ''
  bridgeUserId.value = ''
  name.value = ''
  const personal = workspaces.value?.find((item) => item.workspaceId === props.ws)?.kind === 'personal'
  const names = await loadMemberNames(props.ws, me.value, personal)
  accounts.value = [...names.entries()].map(([userId, label]) => ({ userId, name: label })).sort((a, b) => a.name.localeCompare(b.name))
})

async function submit() {
  busy.value = true
  error.value = null
  const shown = name.value.trim()
  try {
    const binding = await bridges_bind(props.ws, externalId.value.trim(), {
      userId: userId.value,
      bridgeUserId: bridgeUserId.value,
      ...(shown ? { name: shown } : {}),
    })
    emit('bound', binding)
    open.value = false
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <Modal v-model:open="open" :title="t('feishu.bind')" :description="t('feishu.bind_purpose')">
    <form class="flex flex-col gap-4" @submit.prevent="canSubmit && submit()">
      <ErrorBlock v-if="error" :error="error" />
      <label class="flex flex-col gap-2">
        <span class="label text-secondary">{{ t('feishu.bind_open_id') }}</span>
        <input v-model="externalId" class="input" required autocomplete="off" spellcheck="false" data-testid="feishu-bind-open-id" />
        <span class="small text-secondary">{{ t('feishu.bind_open_id_help') }}</span>
      </label>
      <label class="flex flex-col gap-2">
        <span class="label text-secondary">{{ t('feishu.bind_account') }}</span>
        <select v-model="userId" class="input" required data-testid="feishu-bind-account">
          <option value="" disabled>{{ t('feishu.bind_choose') }}</option>
          <option v-for="account in accounts" :key="account.userId" :value="account.userId">{{ account.name }}</option>
        </select>
      </label>
      <label class="flex flex-col gap-2">
        <span class="label text-secondary">{{ t('feishu.bind_bridge_account') }}</span>
        <select v-model="bridgeUserId" class="input" required data-testid="feishu-bind-bridge-account">
          <option value="" disabled>{{ t('feishu.bind_choose') }}</option>
          <option v-for="account in accounts" :key="account.userId" :value="account.userId">{{ account.name }}</option>
        </select>
        <span class="small text-secondary">{{ t('feishu.bind_bridge_account_help') }}</span>
      </label>
      <label class="flex flex-col gap-2">
        <span class="label text-secondary">{{ t('feishu.bind_name') }}</span>
        <input v-model="name" class="input" autocomplete="off" data-testid="feishu-bind-name" />
        <span class="small text-secondary">{{ t('feishu.bind_name_help') }}</span>
      </label>
      <div class="flex justify-end gap-2">
        <button type="button" class="btn" @click="open = false">{{ t('common.cancel') }}</button>
        <button type="submit" class="btn btn-primary" :disabled="!canSubmit" data-testid="feishu-bind-submit">{{ t('feishu.bind') }}</button>
      </div>
    </form>
  </Modal>
</template>
