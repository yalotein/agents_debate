<script setup lang="ts">
// Publish to memory dialog (design 32 section 7.6, design 12 section 9.3-9.7; rulings F7, F71,
// F72, A13, D3). Lets the host tick the 8 content groups (all checked by default) plus a separate
// unchecked-by-default checkbox for `human_text`, calls `memory.publish`, and handles idempotent
// already-published responses (F72), CONFLICT (in-flight publisher or fixed groups), and rate limits.
import { computed, ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ApiError } from '../../api/client'
import {
  memory_publish,
  type Debate,
  type Publication,
  type PublishInclude,
  type Result,
} from '../../api/debates'
import ErrorBlock from '../../components/ErrorBlock.vue'
import Modal from '../../components/Modal.vue'
import { resolveName } from '../../components/names'
import { online } from '../../online'
import { useSession } from '../../stores/session'
import { toast } from '../../toast'
import { meaning } from '../../ui/meaning'
import { groupCount, PUBLISH_GROUPS, type ContentGroup } from '../room/memoryModel'

const open = defineModel<boolean>('open', { required: true })
const props = defineProps<{
  ws: string
  debate: Debate
  result: Result
  names?: Map<string, string>
}>()
const emit = defineEmits<{ published: [publication: Publication] }>()

const { t } = useI18n()
const session = useSession()
const uid = useId()

const selected = ref<ContentGroup[]>([...PUBLISH_GROUPS])
const humanText = ref(false)
const busy = ref(false)
const pickError = ref(false)
const error = ref<ApiError | null>(null)
const conflictPublisher = ref<string | null>(null)
const conflictInclude = ref<PublishInclude[] | null>(null)
const rateNotice = ref<{ done: number; calls: number; seconds: number } | null>(null)

const groupsWithCounts = computed(() =>
  PUBLISH_GROUPS.map((group) => ({ group, count: groupCount(props.result, group) })),
)

watch(open, (visible) => {
  if (!visible) return
  selected.value = [...PUBLISH_GROUPS]
  humanText.value = false
  pickError.value = false
  error.value = null
  conflictPublisher.value = null
  conflictInclude.value = null
  rateNotice.value = null
})

function toggleGroup(group: ContentGroup) {
  pickError.value = false
  if (selected.value.includes(group)) {
    selected.value = selected.value.filter((item) => item !== group)
  } else {
    selected.value = [...selected.value, group]
  }
}

function applyFixedGroups() {
  if (!conflictInclude.value) return
  const fixed = new Set(conflictInclude.value)
  selected.value = PUBLISH_GROUPS.filter((g) => fixed.has(g))
  humanText.value = fixed.has('human_text')
  conflictInclude.value = null
  error.value = null
  pickError.value = false
}

function publisherDisplay(userId: string): string {
  return resolveName(props.names ?? new Map(), session.me, userId)
}

async function submit() {
  error.value = null
  conflictPublisher.value = null
  conflictInclude.value = null
  rateNotice.value = null
  if (!selected.value.length) {
    pickError.value = true
    return
  }
  pickError.value = false
  busy.value = true
  const include: PublishInclude[] = humanText.value ? [...selected.value, 'human_text'] : [...selected.value]
  try {
    const pub = await memory_publish(props.ws, props.debate.id, include)
    emit('published', pub)
    open.value = false
    if (session.me && pub.by !== session.me.userId) {
      toast(t('memory.already_published_toast', { name: publisherDisplay(pub.by) }))
    } else {
      toast(t('memory.published_toast'))
    }
  } catch (caught) {
    const apiErr = caught instanceof ApiError ? caught : new ApiError('INTERNAL_ERROR', '')
    if (apiErr.code === 'CONFLICT') {
      const pubId = apiErr.details.publisher
      const fixedInc = apiErr.details.include
      if (typeof pubId === 'string' && pubId) {
        conflictPublisher.value = publisherDisplay(pubId)
      } else if (Array.isArray(fixedInc)) {
        conflictInclude.value = fixedInc.filter((v): v is PublishInclude => typeof v === 'string')
      } else {
        error.value = apiErr
      }
    } else if (apiErr.code === 'RATE_LIMITED' && typeof apiErr.details.calls === 'number') {
      rateNotice.value = {
        done: Number(apiErr.details.done ?? 0),
        calls: Number(apiErr.details.calls),
        seconds: Number(apiErr.details.retryAfter ?? 60),
      }
    } else {
      error.value = apiErr
    }
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <Modal v-model:open="open" :title="t('memory.publish_title')" :description="t('memory.publish_description')">
    <form id="publish-memory-form" novalidate @submit.prevent="submit">
      <div v-if="conflictPublisher" class="conflict mb-4" role="alert" data-testid="publish-conflict">
        <component :is="meaning.warning" :size="18" class="shrink-0" aria-hidden="true" />
        <p class="small m-0">{{ t('memory.conflict_publisher', { name: conflictPublisher }) }}</p>
      </div>
      <div v-else-if="conflictInclude" class="conflict mb-4" role="alert" data-testid="publish-conflict">
        <component :is="meaning.warning" :size="18" class="shrink-0" aria-hidden="true" />
        <div class="flex flex-col gap-2">
          <p class="small m-0">{{ t('memory.conflict_include') }}</p>
          <button type="button" class="btn btn-small self-start" data-testid="publish-sync-groups" @click="applyFixedGroups">
            {{ t('memory.conflict_sync') }}
          </button>
        </div>
      </div>
      <div v-else-if="rateNotice" class="conflict mb-4" role="alert" data-testid="publish-rate-limit">
        <component :is="meaning.warning" :size="18" class="shrink-0" aria-hidden="true" />
        <p class="small m-0">{{ t('memory.rate_limited', rateNotice) }}</p>
      </div>
      <ErrorBlock v-else-if="error" :error="error" />

      <fieldset class="group-box mb-4">
        <legend class="label">{{ t('memory.publish_groups_legend') }}</legend>
        <div class="group-grid">
          <div v-for="{ group, count } in groupsWithCounts" :key="group" class="check-row">
            <input
              :id="`${uid}-group-${group}`"
              :name="`group-${group}`"
              type="checkbox"
              :checked="selected.includes(group)"
              :disabled="busy"
              :data-testid="`publish-group-${group}`"
              @change="toggleGroup(group)"
            />
            <label :for="`${uid}-group-${group}`" class="check-label">
              <span>{{ t(`memory.group_${group}`) }}</span>
              <span class="mono small text-secondary">({{ count }})</span>
            </label>
          </div>
        </div>
        <p v-if="pickError" class="small mt-2 text-error" role="alert" data-testid="publish-pick-error">
          {{ t('memory.publish_pick_one') }}
        </p>
      </fieldset>

      <fieldset class="human-box mb-4">
        <legend class="label">{{ t('memory.human_text_legend') }}</legend>
        <div class="check-row">
          <input
            :id="`${uid}-human-text`"
            v-model="humanText"
            name="human_text"
            type="checkbox"
            :disabled="busy"
            :aria-describedby="`${uid}-human-help`"
            data-testid="publish-human-text"
          />
          <label :for="`${uid}-human-text`" class="check-label font-bold">
            {{ t('memory.human_text_label') }}
          </label>
        </div>
        <p :id="`${uid}-human-help`" class="small m-0 mt-2 text-secondary">
          {{ t('memory.human_text_help') }}
        </p>
      </fieldset>

      <p class="small m-0 text-secondary">{{ t('memory.publish_visibility') }}</p>
    </form>
    <!-- In the dialog's fixed footer, so Cancel and Publish stay in view on a phone (design 34 section 2). -->
    <template #footer>
      <div class="flex flex-wrap justify-end gap-2">
        <button type="button" class="btn" :disabled="busy" @click="open = false">{{ t('common.cancel') }}</button>
        <button
          type="submit"
          form="publish-memory-form"
          class="btn btn-primary"
          :disabled="!online || busy"
          data-testid="publish-submit"
        >
          <component :is="meaning.memory" :size="16" aria-hidden="true" />
          {{ busy ? t('memory.publishing') : t('memory.publish_action') }}
        </button>
      </div>
    </template>
  </Modal>
</template>

<style scoped>
.group-box { border: 2px solid var(--ds-border); padding: 12px 16px; margin-inline: 0; }
.group-box legend, .human-box legend { padding: 0 6px; color: var(--ds-text-secondary); }
.group-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 4px 12px; }
.human-box {
  border: 2px solid var(--ds-border-strong); background: var(--ds-bg-tertiary);
  padding: 12px 16px; margin-inline: 0;
}
.check-row { display: flex; align-items: flex-start; gap: 8px; min-height: 36px; padding-block: 4px; }
.check-row input[type='checkbox'] {
  flex: none; width: 18px; height: 18px; margin: 2px 0 0; cursor: pointer;
  accent-color: var(--ds-accent);
}
.check-label { display: inline-flex; flex-wrap: wrap; align-items: baseline; gap: 6px; cursor: pointer; }
.conflict {
  display: flex; align-items: flex-start; gap: 10px; padding: 12px 16px;
  border: 2px solid var(--ds-warning); background: var(--ds-bg-tertiary);
}
</style>
