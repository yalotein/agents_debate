<script setup lang="ts">
// The room's overflow menu (design 32 section 7.5): Export so far and Text size everywhere; the
// People, Questions and Memory panels; and, where the room bar hides its own buttons (640px and
// narrower, a phone), Copy link and the host's Pause or Resume and Stop. Stop still asks first.
import {
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuPortal,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuRoot,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from 'reka-ui'
import { useI18n } from 'vue-i18n'
import { copyLink } from '../../clipboard'
import { prefs, SIZES } from '../../prefs'
import { meaning } from '../../ui/meaning'
import type { SideTab } from './LedgerPanel.vue'

defineProps<{
  /** The bar's own controls are hidden: the menu carries them. */
  compact: boolean
  link: string
  host: boolean
  ended: boolean
  paused: boolean
  locked: boolean
  asking: 'pause' | 'resume' | 'stop' | null
}>()
const emit = defineEmits<{
  pause: []
  resume: []
  stop: []
  export: []
  openTab: [tab: SideTab]
}>()

const { t } = useI18n()
</script>

<template>
  <DropdownMenuRoot>
    <DropdownMenuTrigger
      class="btn btn-small overflow-trigger"
      :aria-label="t('room.more_actions')"
      :title="t('room.more_actions')"
      data-testid="room-overflow-trigger"
    >
      <component :is="meaning.more" :size="18" aria-hidden="true" />
    </DropdownMenuTrigger>
    <DropdownMenuPortal>
      <DropdownMenuContent class="menu" align="end" :side-offset="4" data-testid="room-overflow-menu">
        <template v-if="compact">
          <DropdownMenuItem class="menu-item" data-testid="menu-copy-link" @select="copyLink(link)">
            <span>{{ t('room.copy_link') }}</span>
            <component :is="meaning.copy" :size="16" aria-hidden="true" />
          </DropdownMenuItem>
          <template v-if="host && !ended">
            <DropdownMenuItem
              v-if="paused"
              class="menu-item"
              :disabled="locked || Boolean(asking)"
              data-testid="menu-resume"
              @select="emit('resume')"
            >
              <span>{{ asking === 'resume' ? t('room.resuming') : t('room.resume') }}</span>
              <component :is="meaning.status_running" :size="16" aria-hidden="true" />
            </DropdownMenuItem>
            <DropdownMenuItem
              v-else
              class="menu-item"
              :disabled="locked || Boolean(asking)"
              data-testid="menu-pause"
              @select="emit('pause')"
            >
              <span>{{ asking === 'pause' ? t('room.pausing') : t('room.pause') }}</span>
              <component :is="meaning.status_paused" :size="16" aria-hidden="true" />
            </DropdownMenuItem>
            <DropdownMenuItem
              class="menu-item menu-item-danger"
              :disabled="locked || Boolean(asking)"
              data-testid="menu-stop"
              @select="emit('stop')"
            >
              <span>{{ asking === 'stop' ? t('room.stopping') : t('room.stop') }}</span>
              <component :is="meaning.status_stopped" :size="16" aria-hidden="true" />
            </DropdownMenuItem>
          </template>
          <DropdownMenuSeparator class="menu-sep" />
        </template>
        <DropdownMenuItem class="menu-item" data-testid="menu-tab-people" @select="emit('openTab', 'people')">
          <span>{{ t('ledger.tab_people') }}</span>
          <component :is="meaning.members" :size="16" aria-hidden="true" />
        </DropdownMenuItem>
        <DropdownMenuItem class="menu-item" data-testid="menu-tab-questions" @select="emit('openTab', 'questions')">
          <span>{{ t('ledger.tab_questions') }}</span>
          <component :is="meaning.question" :size="16" aria-hidden="true" />
        </DropdownMenuItem>
        <DropdownMenuItem class="menu-item" data-testid="menu-tab-memory" @select="emit('openTab', 'memory')">
          <span>{{ t('ledger.tab_memory') }}</span>
          <component :is="meaning.memory" :size="16" aria-hidden="true" />
        </DropdownMenuItem>
        <DropdownMenuSeparator class="menu-sep" />
        <DropdownMenuItem class="menu-item" data-testid="menu-export" @select="emit('export')">
          <span>{{ t('room.export_so_far') }}</span>
          <component :is="meaning.download" :size="16" aria-hidden="true" />
        </DropdownMenuItem>
        <DropdownMenuLabel class="menu-label label">{{ t('room.text_size_menu') }}</DropdownMenuLabel>
        <!-- A radio group: assistive technology hears which size is the current one (aria-checked). -->
        <DropdownMenuRadioGroup v-model="prefs.speechSize">
          <DropdownMenuRadioItem
            v-for="size in SIZES"
            :key="size"
            class="menu-item"
            :value="size"
            :data-testid="`menu-size-${size}`"
          >
            <span>{{ t('room.text_size_px', { n: size }) }}</span>
            <component :is="meaning.success" v-if="prefs.speechSize === size" :size="14" aria-hidden="true" />
          </DropdownMenuRadioItem>
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenuPortal>
  </DropdownMenuRoot>
</template>

<style scoped>
.overflow-trigger {
  min-width: 36px;
  padding: 0 8px;
}
@media (max-width: 768px) {
  .overflow-trigger {
    min-width: 44px;
    min-height: 44px;
  }
}
</style>
