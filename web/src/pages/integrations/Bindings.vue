<script setup lang="ts">
// Sender bindings (ruling F65): which Feishu sender a bridge account may speak for, as which account of the
// workspace. All three calls are a workspace owner's (`bridges.list` too), so a member reads the owners-only
// line. The page reads the list (it needs it for a check); this section binds and unbinds. Unbind asks
// first (the capability is destructive) and a refused call shows its reason where it happened. Names
// follow ruling F40: the email part before `@`, else the id.
import { storeToRefs } from 'pinia'
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { bridges_unbind, type Binding } from '../../api/bridges'
import { ApiError } from '../../api/client'
import ConfirmDialog from '../../components/ConfirmDialog.vue'
import ErrorBlock from '../../components/ErrorBlock.vue'
import { loadMemberNames, resolveName } from '../../components/names'
import Skeleton from '../../components/Skeleton.vue'
import { absolute, when } from '../../format'
import { online } from '../../online'
import { serverTime } from '../../serverClock'
import { useSession } from '../../stores/session'
import { toast } from '../../toast'
import { meaning } from '../../ui/meaning'
import { useSteadyNow } from '../../useSteadyNow'
import BindSender from './BindSender.vue'

const props = defineProps<{ ws: string; owner: boolean; items: Binding[] | null; error: ApiError | null }>()
/** The list as it is now, after a bind or an unbind: the page keeps its check from it. */
const emit = defineEmits<{ changed: [bindings: Binding[]]; retry: [] }>()
const { t } = useI18n()
const session = useSession()
const { me, workspaces } = storeToRefs(session)
const names = ref(new Map<string, string>())
const bindingOpen = ref(false)
const unbinding = ref<Binding | null>(null)
// The browser's clock as its monotonic one carries it (`useSteadyNow`), ticked each second while the
// page lives: a binding's bound time is drawn again as the clock turns, not only when the Feishu page
// reads its list again, on focus (I-111), and it is read on the server's clock as it is drawn.
const now = useSteadyNow()

function person(userId: string): string {
  return resolveName(names.value, me.value, userId)
}

/** The members' names for the rows (ruling F40): read once per workspace, for an owner only. */
watch(() => props.ws, async () => {
  if (!props.owner) return
  const personal = workspaces.value?.find((item) => item.workspaceId === props.ws)?.kind === 'personal'
  names.value = await loadMemberNames(props.ws, me.value, personal)
}, { immediate: true })

function bound(binding: Binding) {
  emit('changed', [binding, ...(props.items ?? []).filter((item) => item.externalId !== binding.externalId)])
  toast(t('feishu.bound_toast', { name: binding.displayName, account: person(binding.userId) }))
}

async function unbind() {
  const target = unbinding.value as Binding
  await bridges_unbind(props.ws, target.externalId)
  emit('changed', (props.items ?? []).filter((item) => item.externalId !== target.externalId))
  toast(t('feishu.unbound_toast', { name: target.displayName }))
}
</script>

<template>
  <section class="mt-10">
    <div class="mb-2 flex flex-wrap items-start justify-between gap-4">
      <div>
        <h2>{{ t('feishu.bindings') }}</h2>
        <p v-if="owner" class="mt-1 text-secondary" data-testid="feishu-bindings-note">{{ t('feishu.bindings_purpose') }}</p>
        <p v-else class="mt-1 flex items-center gap-2 text-secondary" data-testid="feishu-owners-only">
          <component :is="meaning.noAccess" :size="16" aria-hidden="true" />{{ t('feishu.owners_only') }}
        </p>
      </div>
      <button
        v-if="owner"
        type="button"
        class="btn btn-primary w-full sm:w-auto"
        :disabled="!online"
        data-testid="feishu-bind-btn"
        @click="bindingOpen = true"
      >
        <component :is="meaning.add" :size="16" aria-hidden="true" />{{ t('feishu.bind') }}
      </button>
    </div>
    <template v-if="owner">
      <ErrorBlock v-if="error" :error="error" retry @retry="emit('retry')" />
      <Skeleton v-if="!items && !error" @retry="emit('retry')" />
      <p v-if="items && !items.length" class="card text-secondary" data-testid="feishu-bindings-none">{{ t('feishu.bindings_none') }}</p>
      <ul v-if="items?.length" class="rows" data-testid="feishu-bindings">
        <li
          v-for="binding in items"
          :key="`${binding.channel}:${binding.externalId}`"
          class="row"
          :data-testid="`feishu-binding-${binding.externalId}`"
        >
          <component :is="meaning.members" :size="20" aria-hidden="true" />
          <div class="min-w-0 flex-1">
            <p class="flex flex-wrap items-baseline gap-2">
              <span class="break-all">{{ binding.displayName }}</span>
              <span class="mono small text-secondary">{{ binding.externalId }}</span>
            </p>
            <p class="small text-secondary">
              {{ t('feishu.binding_speaks_as', { name: person(binding.userId) }) }}
              · {{ t('feishu.binding_via', { name: person(binding.bridgeUserId) }) }}
              ·
              <time :datetime="binding.createdAt" :title="absolute(binding.createdAt)">
                {{ t('feishu.binding_bound', { when: when(binding.createdAt, serverTime(now)), name: person(binding.createdBy) }) }}
              </time>
            </p>
          </div>
          <button
            type="button"
            class="btn btn-danger"
            :disabled="!online"
            :data-testid="`feishu-unbind-${binding.externalId}`"
            @click="unbinding = binding"
          >
            <component :is="meaning.remove" :size="16" aria-hidden="true" />{{ t('feishu.unbind') }}
          </button>
        </li>
      </ul>
    </template>
  </section>

  <BindSender v-if="owner" v-model:open="bindingOpen" :ws="ws" @bound="bound" />
  <ConfirmDialog
    :open="unbinding !== null"
    :title="t('feishu.unbind_title', { name: unbinding?.displayName ?? '' })"
    :text="t('feishu.unbind_text')"
    :action="t('feishu.unbind')"
    :run="unbind"
    @update:open="(value: boolean) => { if (!value) unbinding = null }"
  />
</template>
