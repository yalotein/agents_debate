<script setup lang="ts">
// Integrations: Feishu (design 33 section 7.15). Whether debates can be followed and steered from a Feishu
// group, and what is missing: the sender bindings (ruling F65), the set-up steps and the server-variables
// reference. The debate server holds none of the bridge's settings (design 50 section 3.3), so nothing
// here checks them: the bridge reads them where it runs. Owners act; members read the status and the
// check. Nothing here edits or shows a secret. An integration with no sender bound is NOT READY in a
// neutral badge with an unticked box: it is not an error. A member, who cannot read the bindings, gets a
// badge that claims no readiness either way.
import { storeToRefs } from 'pinia'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { system_doctor, type DoctorReport } from '../../api/agents'
import { bridges_list, type Binding } from '../../api/bridges'
import { ApiError } from '../../api/client'
import ErrorBlock from '../../components/ErrorBlock.vue'
import { workspaceName } from '../../components/names'
import PageHeader from '../../components/PageHeader.vue'
import Skeleton from '../../components/Skeleton.vue'
import { absolute, when } from '../../format'
import { online } from '../../online'
import { useSession } from '../../stores/session'
import { meaning } from '../../ui/meaning'
import { useSteadyNow } from '../../useSteadyNow'
import Bindings from './Bindings.vue'
import { checks, GUIDE, ready, refusal, STEPS, unChecked } from './feishu'
import ServerVariables from './ServerVariables.vue'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const session = useSession()
const { workspaces } = storeToRefs(session)
const ws = computed(() => String(route.params.ws))
const workspace = computed(() => workspaces.value?.find((item) => item.workspaceId === ws.value))
const owner = computed(() => workspace.value?.role === 'owner')
const report = ref<DoctorReport | null>(null)
const checkedAt = ref<Date | null>(null)
const statusError = ref<ApiError | null>(null)
const checking = ref(false)
/** An owner's `bridges.list`; null while it has not answered. A member's page never asks for it. */
const bindings = ref<Binding[] | null>(null)
const bindingsError = ref<ApiError | null>(null)
const stepsOpen = ref(true)
const variablesOpen = ref(false)
let loadTicket = 0

const list = computed(() => (report.value ? checks(bindings.value, owner.value) : []))
/** A check that has not answered (an owner's bindings) is not drawn: no sentence about it is true yet. */
const drawn = computed(() => list.value.filter((check) => check.set !== undefined))
const isReady = computed(() => ready(list.value))
/** A member's badge: nothing could be checked, so it says so and reads neither READY nor NOT READY. */
const nothingChecked = computed(() => unChecked(list.value))
/** The browser's clock as its monotonic one carries it (`useSteadyNow`), ticked each second while the
 * page lives: "Checked" is drawn again as the clock turns, with the bindings' line under it (WS-2),
 * and it is the browser's clock, where `load()` takes `checkedAt`, not the server's (`format.ts`; I-095). */
const now = useSteadyNow()
const checkedAgo = (at: Date) => when(at, now.value)

/**
 * The server's status, and for an owner the bindings the check needs, read together; each fails on its
 * own. A re-check keeps the last status on screen with its time (design 32 section 7.0).
 */
async function load() {
  const mine = ++loadTicket
  statusError.value = null
  bindingsError.value = null
  checking.value = report.value !== null
  try {
    const known = await session.loadWorkspaces()
    if (mine !== loadTicket) return
    if (!known.some((item) => item.workspaceId === ws.value)) {
      await router.replace({ path: '/not-found' })
      return
    }
    session.remember(ws.value)
    const [status, listed] = await Promise.all([
      read(system_doctor()),
      owner.value ? read(bridges_list(ws.value)) : Promise.resolve(null),
    ])
    if (mine !== loadTicket) return
    if (status.ok) {
      report.value = status.value
      checkedAt.value = new Date()
      session.setMemoryPublicUrl(status.value.memory?.publicUrl ?? null)
    } else {
      statusError.value = status.error
    }
    if (owner.value) {
      if (listed?.ok) bindings.value = listed.value.items
      else bindingsError.value = listed?.error ?? new ApiError('INTERNAL_ERROR', '')
    }
  } catch (caught) {
    if (mine !== loadTicket) return
    statusError.value = refusal(caught)
  } finally {
    if (mine === loadTicket) checking.value = false
  }
}

async function read<T>(work: Promise<T>): Promise<{ ok: true; value: T } | { ok: false; error: ApiError }> {
  try {
    return { ok: true, value: await work }
  } catch (caught) {
    return { ok: false, error: refusal(caught) }
  }
}

const refresh = () => online.value && load()
window.addEventListener('focus', refresh) // loaded on open and refreshed on focus (design 34 section 9)
onBeforeUnmount(() => window.removeEventListener('focus', refresh))
watch(ws, () => {
  report.value = null
  bindings.value = null
  load()
}, { immediate: true })
</script>

<template>
  <PageHeader
    :title="t('page.feishu.title')"
    :purpose="t('page.feishu.purpose')"
    :workspace="workspace ? workspaceName(workspace, t) : undefined"
  >
    <span
      v-if="report"
      class="badge label"
      :class="isReady ? 'badge-link-ok' : 'text-secondary'"
      :data-state="isReady ? 'ready' : nothingChecked ? 'owners' : 'not-ready'"
      data-testid="feishu-badge"
    >
      <component :is="isReady ? meaning.success : nothingChecked ? meaning.noAccess : meaning.unticked" :size="14" aria-hidden="true" />{{ isReady ? t('feishu.ready') : nothingChecked ? t('feishu.not_checked') : t('feishu.not_ready') }}
    </span>
    <button
      type="button"
      class="btn"
      :disabled="!online || checking"
      data-testid="feishu-check-again"
      @click="load"
    >
      {{ checking ? t('feishu.checking') : t('feishu.check_again') }}
    </button>
  </PageHeader>

  <ErrorBlock v-if="statusError" :error="statusError" retry @retry="load" />
  <Skeleton v-if="!report && !statusError" :rows="4" data-testid="feishu-loading" @retry="load" />
  <section v-if="report" class="mb-10">
    <h2 class="mb-2">{{ t('feishu.checks') }}</h2>
    <ul class="rows" data-testid="feishu-checks">
      <li
        v-for="check in drawn"
        :key="check.id"
        class="row"
        :data-state="check.set === null ? 'owners' : check.set ? 'set' : 'missing'"
        :data-testid="`feishu-check-${check.id}`"
      >
        <component
          :is="check.set === true ? meaning.success : check.set === false ? meaning.unticked : meaning.noAccess"
          :size="18"
          :class="check.set === true ? '' : 'text-secondary'"
          aria-hidden="true"
        />
        <span class="min-w-0 flex-1">{{ t(`feishu.check_${check.id}_${check.set === true ? 'set' : check.set === false ? 'missing' : 'owners'}`) }}</span>
      </li>
    </ul>
    <p class="small mt-2 text-secondary" data-testid="feishu-scope">{{ t('feishu.scope') }}</p>
    <p v-if="checkedAt" class="small mt-1 text-secondary" data-testid="feishu-checked-at">
      <time :datetime="checkedAt.toISOString()" :title="absolute(checkedAt)">{{ t('feishu.checked', { when: checkedAgo(checkedAt) }) }}</time>
    </p>
  </section>

  <section class="mb-8">
    <div class="mb-2 flex flex-wrap items-center justify-between gap-2">
      <h2>{{ t('feishu.steps') }}</h2>
      <button
        type="button"
        class="btn btn-ghost btn-small"
        :aria-expanded="stepsOpen"
        data-testid="feishu-steps-toggle"
        @click="stepsOpen = !stepsOpen"
      >
        {{ stepsOpen ? t('feishu.steps_hide') : t('feishu.steps_show') }}
      </button>
    </div>
    <ol class="steps" data-testid="feishu-steps">
      <li v-for="(step, index) in STEPS" :key="step.key" class="step" :data-testid="`feishu-step-${step.code}`">
        <span class="badge label" aria-hidden="true">{{ index + 1 }}</span>
        <div class="min-w-0 flex-1">
          <p class="font-bold">{{ t(step.key) }}</p>
          <p v-if="stepsOpen" class="small text-secondary" data-testid="feishu-step-text">{{ t(`feishu.step_text_${step.code}`) }}</p>
        </div>
      </li>
    </ol>
  </section>

  <p class="flex flex-wrap items-center gap-2">
    <button v-if="owner" type="button" class="btn" data-testid="feishu-variables-btn" @click="variablesOpen = true">
      {{ t('feishu.show_variables') }}
    </button>
    <a :href="GUIDE" data-testid="feishu-guide-link">{{ t('feishu.open_guide') }}</a>
  </p>

  <Bindings
    :ws="ws"
    :owner="owner"
    :items="bindings"
    :error="bindingsError"
    @changed="(known: Binding[]) => { bindings = known }"
    @retry="load"
  />
  <ServerVariables v-if="owner" v-model:open="variablesOpen" />
</template>

<style scoped>
/* A static numbered stepper: the number in a badge, the title, and the text only while expanded. */
.steps { list-style: none; margin: 0; padding: 0; background: var(--ds-bg-surface); border: 2px solid var(--ds-border); }
.step { display: flex; align-items: flex-start; gap: 12px; padding: 12px 16px; }
.step + .step { border-top: 2px solid var(--ds-border); }
</style>
