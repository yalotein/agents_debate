<script setup lang="ts">
// Room & Report Memory tab (design 32 section 7.5, design 33 section 7.9; rulings B22, D3, F60).
// Reads `memory.recalled` and `memory.published` events from the debate's event stream (plus an
// optional `publication` prop on the Result screen), renders recalled lines under the B22 trust-label
// header with source links, speaker, stance, final status and claim text, says why a still-open
// line is open in the reader's language (the event's gap code, I-048 a), shows share_with_remote,
// and shows honest empty or unavailable states.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Debate, DebateEvent, Publication } from '../../api/debates'
import { resolveName } from '../../components/names'
import WorkbenchLink from '../../components/WorkbenchLink.vue'
import { absolute } from '../../format'
import { online } from '../../online'
import { useSession } from '../../stores/session'
import { meaning } from '../../ui/meaning'
import {
  extractMemoryPublished,
  extractMemoryRecalled,
  groupRecalledLines,
  type RecalledLine,
} from './memoryModel'

const props = withDefaults(
  defineProps<{
    ws: string
    debate: Debate
    events: DebateEvent[]
    publication?: Publication | null
    names?: Map<string, string>
    host?: boolean
    ended?: boolean
    /** False where the page has no publish dialog to open (the room): the button is not drawn. */
    publishable?: boolean
  }>(),
  { publishable: true },
)
const emit = defineEmits<{ publish: [] }>()

const { t, te } = useI18n()
const session = useSession()

const recalled = computed(() => extractMemoryRecalled(props.events))
const groups = computed(() =>
  recalled.value
    ? groupRecalledLines(recalled.value.lines, recalled.value.investigations, recalled.value.gaps)
    : [],
)
const published = computed(() => props.publication ?? extractMemoryPublished(props.events))
const configShareRemote = computed(() => {
  const mem = (props.debate.config as { memory?: { shareWithRemote?: boolean } } | undefined)?.memory
  return mem?.shareWithRemote === true
})
const shareStatusKey = computed(() => {
  if (recalled.value?.sharedWithRemote) return 'memory.shared_remote_on'
  if (configShareRemote.value) return 'memory.shared_remote_enabled'
  return 'memory.shared_remote_off'
})
const publisherName = computed(() =>
  published.value ? resolveName(props.names ?? new Map(), session.me, published.value.by) : '',
)
const includedLabels = computed(() =>
  (published.value?.include ?? []).map((key) => (te(`memory.group_${key}`) ? t(`memory.group_${key}`) : key)).join(', '),
)

function debateLink(debateId: string): string {
  return `/w/${encodeURIComponent(props.ws)}/debates/${debateId}/report`
}

// A recalled blind spot carries its source where a claim carries its label: named in words, as on
// the result screen, never as the identifier memory stored.
const spotSourceLabel = (source: string) => (te(`report.spot_${source}`) ? t(`report.spot_${source}`) : source)

function statusClass(item: RecalledLine): string {
  if (item.status === 'agreed') return 'badge-agreed'
  if (item.status === 'contested') return 'badge-contested'
  if (item.status === 'conceded') return 'badge-conceded'
  if (item.status === 'unanswered') return 'badge-warn'
  return ''
}
</script>

<template>
  <div class="memory-tab flex flex-col gap-5" data-testid="memory-tab">
    <section aria-labelledby="memory-recalled-heading">
      <div class="mb-2 flex flex-wrap items-center justify-between gap-2">
        <h2 id="memory-recalled-heading" class="label flex items-center gap-2">
          <component :is="meaning.memory" :size="14" aria-hidden="true" />
          {{ t('memory.recalled_heading') }}
        </h2>
        <span class="badge label" data-testid="memory-share-remote">{{ t(shareStatusKey) }}</span>
      </div>

      <div v-if="recalled?.status === 'failed'" class="notice-box" role="status" data-testid="memory-unavailable">
        <component :is="meaning.warning" :size="18" class="shrink-0" aria-hidden="true" />
        <div class="flex flex-col gap-1">
          <p class="small m-0 font-bold">
            {{ recalled.reason === 'MEMORY_CONTRACT_MISMATCH' ? t('memory.unavailable_mismatch') : t('memory.unavailable_title') }}
          </p>
          <p v-if="recalled.reason" class="mono small m-0 text-secondary">{{ recalled.reason }}</p>
          <p class="small m-0 text-secondary">{{ t('memory.unavailable_note') }}</p>
        </div>
      </div>

      <div v-else-if="!recalled || recalled.status === 'none' || !groups.length" class="empty-box" data-testid="memory-empty">
        <!-- Nothing matched: one sentence that carries how memory looked, never "Matched by topic" under it. -->
        <p class="small m-0 text-secondary">
          <template v-if="recalled?.status !== 'none'">{{ t('memory.none_yet') }}</template>
          <template v-else-if="recalled.method === 'title'">{{ t('memory.none_matched_title') }}</template>
          <template v-else-if="recalled.method === 'semantic'">{{ t('memory.none_matched_semantic') }}</template>
          <template v-else>{{ t('memory.none_matched') }}</template>
        </p>
      </div>

      <template v-else>
        <div class="trust-banner mb-3" data-testid="memory-trust-header">
          <component :is="meaning.warning" :size="16" class="shrink-0" aria-hidden="true" />
          <div class="flex flex-col gap-0.5">
            <span class="label">{{ t('memory.trust_header') }}</span>
            <span class="small text-secondary">
              {{ t('memory.trust_note') }}
              <template v-if="recalled.method"> · {{ t(`memory.method_${recalled.method}`) }}</template>
            </span>
          </div>
        </div>

        <ul class="source-list" data-testid="memory-recalled-list">
          <li v-for="group in groups" :key="group.key" class="source-group">
            <div class="source-head">
              <RouterLink v-if="group.debateId" :to="debateLink(group.debateId)" class="font-bold">
                {{ group.title || t('memory.source_unknown') }}
              </RouterLink>
              <span v-else class="font-bold">{{ group.title || t('memory.source_unknown') }}</span>
              <span v-if="group.date" class="mono small text-secondary">{{ group.date }}</span>
            </div>
            <ul class="claim-items">
              <li v-for="(item, idx) in group.items" :key="idx" class="recalled-item" data-testid="recalled-item">
                <div class="mb-1 flex flex-wrap items-center gap-2">
                  <span class="badge label" data-testid="recalled-trust">{{ t(`memory.trust_${item.trust}`) }}</span>
                  <span v-if="item.label && item.kind !== 'blind_spot'" class="mono small font-bold">{{ item.label }}</span>
                  <span v-if="item.status" class="badge label" :class="statusClass(item)" data-testid="recalled-status">
                    {{ t(`memory.status_${item.status}`) }}
                  </span>
                  <span v-if="item.kind === 'question'" class="small text-secondary">{{ t('memory.kind_question') }}</span>
                  <span v-else-if="item.kind === 'blind_spot'" class="small text-secondary">
                    {{ item.label ? t('memory.blind_spot_of', { source: spotSourceLabel(item.label) }) : t('memory.kind_blind_spot') }}
                  </span>
                  <span v-else-if="item.kind === 'verdict'" class="small text-secondary">{{ t('memory.kind_verdict') }}</span>
                  <!-- Why a still-open line is open: the event's code, worded here (never a note glued to the line). -->
                  <span v-if="item.gap" class="small text-secondary" data-testid="recalled-gap">{{ t(`memory.gap_${item.gap}`) }}</span>
                </div>
                <div v-if="item.speaker || item.stance" class="mb-1 flex flex-wrap items-center gap-2 small">
                  <span
                    v-if="item.stance && item.stance !== 'judge'"
                    class="stance-tile"
                    :class="`stance-tile-${item.stance}`"
                    aria-hidden="true"
                  />
                  <span v-if="item.stance" class="label text-secondary">{{ t(`debate.stance_${item.stance}`) }}</span>
                  <span v-if="item.speaker" class="font-bold">{{ item.speaker }}</span>
                </div>
                <p class="prose small m-0" :lang="debate.language ?? undefined">{{ item.text }}</p>
              </li>
            </ul>
          </li>
        </ul>
      </template>
    </section>

    <section class="pub-box" aria-labelledby="memory-published-heading" data-testid="memory-published-section">
      <h2 id="memory-published-heading" class="label mb-2">{{ t('memory.published_heading') }}</h2>
      <template v-if="published">
        <div class="mb-2 flex flex-wrap items-center gap-2">
          <span class="badge label badge-agreed">{{ t('memory.published_badge') }}</span>
          <span class="small text-secondary">{{ t('memory.published_meta', { name: publisherName, at: absolute(published.at) }) }}</span>
        </div>
        <p class="small m-0">{{ t('memory.published_counts', published.counts) }}</p>
        <p v-if="includedLabels" class="small m-0 mt-1 text-secondary">
          {{ t('memory.included_groups', { groups: includedLabels }) }}
        </p>
      </template>
      <template v-else-if="ended">
        <p class="small m-0 mb-2 text-secondary">{{ t('memory.not_published') }}</p>
        <button
          v-if="host && publishable"
          type="button"
          class="btn btn-small"
          :disabled="!online"
          @click="emit('publish')"
        >
          <component :is="meaning.memory" :size="14" aria-hidden="true" />
          {{ t('memory.publish_action') }}
        </button>
        <p v-else-if="!host" class="small m-0 text-secondary">{{ t('memory.only_host_publish') }}</p>
      </template>
      <p v-else class="small m-0 text-secondary">{{ t('ledger.memory_publish_later') }}</p>
      <p class="small m-0 mt-3">
        <WorkbenchLink
          standalone
          :hash="published ? `/w/${encodeURIComponent(ws)}/memory/investigations/${encodeURIComponent(published.investigationId)}` : `/w/${encodeURIComponent(ws)}/memory`"
          :cli="published ? `am investigations recall ${published.investigationId}` : 'am investigations list'"
        />
      </p>
    </section>
  </div>
</template>

<style scoped>
.trust-banner {
  display: flex; align-items: flex-start; gap: 8px; padding: 10px 12px;
  border: 2px solid var(--ds-warning); background: var(--ds-bg-tertiary);
}
.notice-box {
  display: flex; align-items: flex-start; gap: 10px; padding: 12px;
  border: 2px solid var(--ds-warning); background: var(--ds-bg-surface);
}
.empty-box, .pub-box {
  padding: 12px 14px; border: 2px solid var(--ds-border); background: var(--ds-bg-surface);
}
.source-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 12px; }
.source-group { border: 2px solid var(--ds-border); background: var(--ds-bg-surface); }
.source-head {
  display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 6px 12px;
  padding: 8px 12px; border-bottom: 2px solid var(--ds-border); background: var(--ds-bg-secondary);
}
.claim-items { list-style: none; margin: 0; padding: 0; }
.recalled-item { padding: 10px 12px; }
.recalled-item + .recalled-item { border-top: 2px solid var(--ds-border); }
</style>
