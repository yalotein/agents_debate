<script setup lang="ts">
// Access keys (design 33 section 7.13): your own keys only. Create asks for the password on every
// mint (F1) and shows the key once; revoke needs the key's name typed. Rotate stays in the memory
// Workbench (35 B2). A session signed in with a key cannot mint (F13), so Create is not offered.
import { storeToRefs } from 'pinia'
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ApiError } from '../api/client'
import { keys_list, keys_revoke, type Key } from '../api/identity'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import EmptyState from '../components/EmptyState.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import Skeleton from '../components/Skeleton.vue'
import WorkbenchLink from '../components/WorkbenchLink.vue'
import { absolute, when } from '../format'
import { online } from '../online'
import { serverTime, steadyNow } from '../serverClock'
import { useSession } from '../stores/session'
import { toast } from '../toast'
import { meaning } from '../ui/meaning'
import ConnectHelp from './ConnectHelp.vue'
import KeyCreate from './KeyCreate.vue'

const { t } = useI18n()
const session = useSession()
const { me, workspaces } = storeToRefs(session)
const keys = ref<Key[] | null>(null)
const cursor = ref<string | null>(null)
const error = ref<ApiError | null>(null)
const creating = ref(false)
const revoking = ref<Key | null>(null)

async function load(more = false) {
  error.value = null
  try {
    const page = await keys_list(more ? (cursor.value ?? undefined) : undefined)
    keys.value = more ? [...(keys.value ?? []), ...page.keys] : page.keys
    cursor.value = page.nextCursor
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
  }
}

function pinnedName(key: Key): string {
  if (!key.pinnedWorkspaceId) return t('keys.every_workspace')
  return workspaces.value?.find((ws) => ws.workspaceId === key.pinnedWorkspaceId)?.name ?? key.pinnedWorkspaceId
}

/** The masked key (design 33 section 7.13): the first characters agents_memory kept, three dots and
 * the last four (`sk_am_ab12...9f2c`). A key minted before it kept a shape sends neither: no masked key. */
function maskedKey(key: Key): string | null {
  return key.keyPrefix || key.keyLast4 ? `${key.keyPrefix ?? ''}...${key.keyLast4 ?? ''}` : null
}

async function revoke() {
  const key = revoking.value as Key
  await keys_revoke(key.keyId)
  toast(t('keys.revoked', { name: key.label }))
  await load()
}

// The browser's clock as its monotonic one carries it (`steadyNow`, `serverClock.ts`), ticked each
// second while the page lives: a key's "Created" and "Last used" lines are drawn again as the clock
// turns, not as first drawn (I-101), and read on the server's as they are drawn. The room keeps its own.
const now = ref(steadyNow())
const tick = setInterval(() => (now.value = steadyNow()), 1000)
onBeforeUnmount(() => clearInterval(tick))

onMounted(() => {
  session.loadWorkspaces().catch(() => undefined)
  load()
})
</script>

<template>
  <PageHeader :title="t('page.keys.title')" :purpose="t('page.keys.purpose')">
    <button
      v-if="me && !me.keyKind"
      type="button"
      class="btn btn-primary w-full sm:w-auto"
      :disabled="!online"
      @click="creating = true"
    >
      {{ t('keys.create') }}
    </button>
  </PageHeader>
  <ErrorBlock v-if="error" :error="error" retry @retry="load()" />
  <Skeleton v-if="!keys && !error" @retry="load()" />
  <EmptyState v-if="keys && keys.length === 0" :icon="meaning.accessKey" :title="t('keys.none_title')" :text="t('keys.none_text')" />
  <ul v-if="keys?.length" class="rows">
    <li v-for="key in keys" :key="key.keyId" class="row">
      <div class="min-w-0 flex-1">
        <p class="flex flex-wrap items-baseline gap-2">
          <span class="truncate">{{ key.label }}</span>
          <span v-if="maskedKey(key)" class="mono small text-secondary" data-testid="key-masked">{{ maskedKey(key) }}</span>
        </p>
        <p class="small text-secondary">
          {{ pinnedName(key) }} ·
          <time v-if="key.createdAt" :datetime="key.createdAt" :title="absolute(key.createdAt)">{{ t('keys.created', { when: when(key.createdAt, serverTime(now)) }) }}</time>
          ·
          <!-- When the key was last used, or that it never was (design 33 section 7.13, LAST USED).
               agents_memory dates a use only where a key is verified and keeps a key's shape only from the
               migration that added it: a key minted before has neither until it is used again, so a null date
               on a key without a shape is "none recorded", not "never used", and an older agents_memory
               sends no date at all. Then nothing is said, as before, and the separator after it goes with it. -->
          <template v-if="key.lastUsedAt || (key.lastUsedAt === null && maskedKey(key))">
            <time v-if="key.lastUsedAt" :datetime="key.lastUsedAt" :title="absolute(key.lastUsedAt)" data-testid="key-last-used">{{ t('keys.last_used', { when: when(key.lastUsedAt, serverTime(now)) }) }}</time>
            <span v-else data-testid="key-last-used">{{ t('keys.never_used') }}</span>
            ·
          </template>
          {{ key.expiresAt ? t('keys.expires', { when: absolute(key.expiresAt, false) }) : t('keys.no_expiry') }}
        </p>
      </div>
      <span class="badge label">{{ t(`keys.state_${key.status}`) }}</span>
      <button v-if="key.status === 'active'" type="button" class="btn btn-danger" :disabled="!online" @click="revoking = key">
        <component :is="meaning.remove" :size="16" aria-hidden="true" />{{ t('keys.revoke') }}
      </button>
    </li>
  </ul>
  <button v-if="cursor" type="button" class="btn mt-4" @click="load(true)">{{ t('common.show_more') }}</button>
  <p class="small mt-4 flex flex-wrap items-center gap-2 text-secondary">
    <span>{{ t('keys.rotate_elsewhere') }}</span>
    <WorkbenchLink hash="/keys" cli="am keys rotate <key-id>" />
  </p>

  <ConnectHelp />

  <KeyCreate v-model:open="creating" @created="load()" />
  <ConfirmDialog
    :open="revoking !== null"
    :title="t('keys.revoke_title', { name: revoking?.label })"
    :text="t('keys.revoke_text')"
    :action="t('keys.revoke')"
    :typed="revoking?.label"
    :run="revoke"
    @update:open="(value: boolean) => { if (!value) revoking = null }"
  />
</template>
