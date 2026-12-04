<script setup lang="ts">
// Link to the agents_memory Workbench when AD_MEMORY_PUBLIC_URL is set (ruling F60, NEW-250);
// when unset, hide the link and show the corresponding `am` CLI hint instead.
import { storeToRefs } from 'pinia'
import { computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { useSession } from '../stores/session'

const props = defineProps<{
  hash: string
  cli: string
  label?: string
  url?: string | null
  /** Nothing comes before the hint that it could be the alternative to: the command stands alone. */
  standalone?: boolean
}>()

const { t } = useI18n()
const session = useSession()
const { memoryPublicUrl } = storeToRefs(session)

const href = computed(() => {
  const raw = (props.url !== undefined ? props.url : memoryPublicUrl.value)?.trim()
  if (!raw) return null
  try {
    const parsed = new URL(raw)
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return null
    // User information would be put into every link's address; the server refuses it too.
    if (parsed.username !== '' || parsed.password !== '') return null
  } catch {
    return null
  }
  const base = raw.replace(/\/+$/, '')
  const root = base.endsWith('/workbench') ? base : `${base}/workbench`
  const tail = props.hash.startsWith('#') ? props.hash : `#${props.hash.startsWith('/') ? '' : '/'}${props.hash}`
  return `${root}${tail}`
})

onMounted(() => {
  if (props.url === undefined) void session.loadMeta()
})
</script>

<template>
  <a
    v-if="href"
    :href="href"
    target="_blank"
    rel="noopener noreferrer"
    data-testid="workbench-link"
  >
    {{ label || t('workbench.open') }}
  </a>
  <span v-else class="small text-secondary" data-testid="workbench-cli-hint">
    {{ standalone ? t('workbench.cli_only') : t('workbench.cli_hint') }} <code class="mono">{{ cli }}</code>
  </span>
</template>
