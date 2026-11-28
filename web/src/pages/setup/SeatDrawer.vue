<script setup lang="ts">
// The seat editor (design 32 section 7.4): name, stance, what to examine, and the part that depends on
// the kind. A local agent picks its CLI and model: Claude Code from the model list, Codex on its CLI's
// own model (the web names no Codex model). Codex is offered while the doctor says a live runner
// offers the kind, as the Agents page reads it (ruling F103), and listed disabled with its line
// otherwise (ruling F35). A connected agent is one registered in this workspace. A human seat goes to
// a member of the workspace. Per-seat rules and per-seat web research have no request field yet, so
// they are not drawn (7.0); the "Advanced" panel arrives with them.
import { storeToRefs } from 'pinia'
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ApiError } from '../../api/client'
import { agents_list, type Agent } from '../../api/debates'
import { members_list, type Member } from '../../api/identity'
import ErrorBlock from '../../components/ErrorBlock.vue'
import Modal from '../../components/Modal.vue'
import { useSession } from '../../stores/session'
import { useDraft } from './draft'
import { health } from '../agents/agent'
import { claudeModel, limits, MODELS, reservedName, STANCES, type DraftSeat } from './plan'

const props = defineProps<{ seat: DraftSeat; taken: string[] }>()
const emit = defineEmits<{ save: [seat: DraftSeat]; close: [] }>()
const { t } = useI18n()
const session = useSession()
const { me, workspaces } = storeToRefs(session)
const draft = useDraft()
const form = ref<DraftSeat>({ ...props.seat })
const open = ref(true)
const agents = ref<Agent[] | null>(null)
const members = ref<Member[] | null>(null)
/** Why the agents or the members could not be read: said, with Retry, never a quiet list of one (ADWEB-13). */
const loadError = ref<ApiError | null>(null)
const team = computed(() => workspaces.value?.find((w) => w.workspaceId === draft.ws)?.kind === 'team')
const local = computed(() => form.value.kind === 'claude_code' || form.value.kind === 'codex')
/** "Codex CLI", or the line that says the kind is not enabled, as the Agents page words it. */
const codexLine = computed(() =>
  t('debate.product_codex') + (draft.codexOffered ? '' : ` - ${t('setup.not_enabled')}`),
)
/** A remote agent is one registered in this workspace, of the seat's own kind (connected, or an endpoint agent). */
const remote = computed(() => form.value.kind === 'connected' || form.value.kind === 'a2a')
/** The models the seat may take: Claude Code's list, or for Codex the model the seat already has
 * beside the CLI's own default (the web names no Codex model; one made over the API stays). */
const models = computed((): readonly string[] =>
  form.value.kind === 'codex' ? (form.value.model ? [form.value.model] : []) : MODELS,
)
watch(
  () => form.value.kind,
  (kind) => {
    // A Claude Code model chosen before the seat turned Codex is not a Codex seat's.
    if (kind === 'codex' && claudeModel(form.value.model)) form.value.model = null
  },
)
const name = computed(() => form.value.name.trim())
const nameError = computed(() =>
  !name.value ? t('setup.name_required')
  : props.taken.includes(name.value) ? t('setup.name_taken')
  : reservedName(name.value, form.value.stance) ? t('setup.name_reserved')
  : null,
)
const ready = computed(() => !nameError.value && (!remote.value || Boolean(form.value.agent)))

async function load() {
  loadError.value = null
  try {
    if (remote.value) {
      agents.value = (await agents_list(draft.ws)).items.filter((a) => a.kind === form.value.kind)
    }
    if (form.value.kind === 'human') {
      members.value = team.value ? (await members_list(draft.ws)).members : []
      draft.rememberMembers(members.value)
    }
  } catch (caught) {
    loadError.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
    agents.value ??= []
    members.value ??= []
  }
}

onMounted(load)

function close(value: boolean) {
  if (!value) emit('close')
}
</script>

<template>
  <Modal :open="open" :title="t(`setup.seat_title_${seat.kind}`)" :description="t(`setup.seat_description_${seat.kind}`)" @update:open="close">
    <form class="flex flex-col gap-4" @submit.prevent="ready && emit('save', { ...form, name })">
      <ErrorBlock v-if="loadError" :error="loadError" retry @retry="load" />
      <label class="flex flex-col gap-2">
        <span class="label">{{ t('setup.seat_name') }}</span>
        <input v-model="form.name" class="input" :maxlength="limits.seatName" :aria-invalid="Boolean(nameError)" aria-describedby="seat-name-help" />
        <span v-if="nameError" id="seat-name-help" class="small text-error">{{ nameError }}</span>
      </label>
      <fieldset class="flex flex-col gap-2">
        <legend class="label mb-2">{{ t('setup.stance') }}</legend>
        <div class="segmented">
          <button v-for="stance in STANCES" :key="stance" type="button" :aria-pressed="form.stance === stance" @click="form.stance = stance">
            {{ t(`debate.stance_${stance}`) }}
          </button>
        </div>
      </fieldset>
      <label class="flex flex-col gap-2">
        <span class="label">{{ t('setup.role') }}</span>
        <textarea v-model="form.role" class="input area" rows="3" :maxlength="limits.seatRole" />
        <span class="small text-secondary">{{ t('setup.role_help') }}</span>
      </label>
      <template v-if="local">
        <label class="flex flex-col gap-2">
          <span class="label">{{ t('setup.product') }}</span>
          <select v-model="form.kind" class="input">
            <option value="claude_code">{{ t('debate.product_claude_code') }}</option>
            <option value="codex" :disabled="!draft.codexOffered">{{ codexLine }}</option>
          </select>
        </label>
        <label class="flex flex-col gap-2">
          <span class="label">{{ t('setup.model') }}</span>
          <select v-model="form.model" class="input">
            <option :value="null">{{ t('setup.model_default') }}</option>
            <option v-for="model in models" :key="model" :value="model">{{ model }}</option>
          </select>
        </label>
      </template>
      <label v-else-if="remote" class="flex flex-col gap-2">
        <span class="label">{{ t('setup.agent') }}</span>
        <select v-model="form.agent" class="input" :disabled="!agents?.length">
          <option :value="null" disabled>{{ t('setup.agent_choose') }}</option>
          <!-- The agent's state in the catalogue's word, as the Agents page words it (K:WEB-6): never the server's own code. -->
          <option v-for="agent in agents ?? []" :key="agent.id" :value="agent.name">{{ agent.name }} ({{ t(`agents.health_${health(agent)}`) }})</option>
        </select>
        <span v-if="agents && !agents.length" class="small text-secondary">{{ t('setup.no_agents') }}</span>
      </label>
      <label v-else class="flex flex-col gap-2">
        <span class="label">{{ t('setup.holder') }}</span>
        <select v-model="form.holder" class="input">
          <option :value="me?.userId">{{ me?.email || me?.userId }} {{ t('members.you') }}</option>
          <option v-for="member in (members ?? []).filter((m) => m.userId !== me?.userId)" :key="member.userId" :value="member.userId">
            {{ member.email || member.userId }}
          </option>
        </select>
        <span class="small text-secondary">{{ t('setup.holder_help') }}</span>
      </label>
      <div class="flex justify-end gap-2">
        <button type="button" class="btn" @click="emit('close')">{{ t('common.cancel') }}</button>
        <button type="submit" class="btn btn-primary" :disabled="!ready">{{ t('setup.seat_save') }}</button>
      </div>
    </form>
  </Modal>
</template>

<style scoped>
.area { padding: 8px 12px; resize: vertical; }
</style>
