<script setup lang="ts">
// The LIVE NOW band of the workspace home (design 32 section 7.3): queued, running and paused debates.
// With none it is one line, not empty cards (DUI-14). The page refreshes it with the list.
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { debates_list, LIVE, type ListedDebate } from '../api/debates'
import StatusBadge from '../components/StatusBadge.vue'
import { when } from '../format'

const props = defineProps<{ ws: string }>()
const { t } = useI18n()
const live = ref<ListedDebate[] | null>(null)

let ticket = 0 // only the newest load() fills the band: an older answer can arrive last (ADWEB-8)

async function load() {
  const asked = ++ticket
  const team = props.ws
  const pages = await Promise.all(LIVE.map((status) => debates_list(team, { status, limit: 6 })))
  if (asked !== ticket || team !== props.ws) return
  live.value = pages.flatMap((page) => page.items)
}
// The band lives as long as the workspace home, whose own instance survives a switch to another
// workspace: the earlier workspace's debates leave it at once, not when the new list answers
// (or never, when that fails), and it is read again for the workspace the page is on now
// (ADWEB-22), as the invites tab is (ADWEB-2).
watch(() => props.ws, () => {
  live.value = null
  void load().catch(() => undefined) // a failure shows in the list below, once
}, { immediate: true })
defineExpose({ load })
</script>

<template>
  <section class="mb-8" :aria-label="t('debates.live_now')">
    <h2 class="label mb-3">{{ t('debates.live_now') }}<template v-if="live?.length"> ({{ live.length }})</template></h2>
    <p v-if="live && !live.length" class="text-secondary">{{ t('debates.none_live') }}</p>
    <div v-else-if="live" class="grid gap-4 md:grid-cols-2">
      <article v-for="item in live" :key="item.id" class="card flex flex-col gap-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <StatusBadge :status="item.status" />
          <span v-if="item.rounds && item.round" class="small text-secondary" data-testid="live-round">{{ t('debates.round_of', { n: item.round, max: item.rounds }) }}</span>
          <span class="small text-secondary" :title="item.createdAt">{{ when(item.createdAt) }}</span>
        </div>
        <h3 class="topic">{{ item.title || item.topic }}</h3>
        <RouterLink :to="`/w/${encodeURIComponent(ws)}/debates/${item.id}`" class="btn btn-primary self-start">
          {{ t('debates.open') }}
        </RouterLink>
      </article>
    </div>
  </section>
</template>

<style scoped>
.topic { overflow-wrap: anywhere; }
a.btn { text-decoration: none; }
</style>
