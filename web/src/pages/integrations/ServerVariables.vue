<script setup lang="ts">
// The server-variables drawer (design 33 section 7.15): each Feishu setting's name and what it is for.
// The page offers it to owners only. It reads nothing from the server: a value is never in it.
import { useI18n } from 'vue-i18n'
import Modal from '../../components/Modal.vue'
import { VARIABLES } from './feishu'

const open = defineModel<boolean>('open', { required: true })
const { t } = useI18n()
</script>

<template>
  <Modal v-model:open="open" :title="t('feishu.variables_title')" :description="t('feishu.variables_purpose')">
    <dl class="variables" data-testid="feishu-variables">
      <template v-for="variable in VARIABLES" :key="variable.name">
        <dt class="mono">{{ variable.name }}</dt>
        <dd class="small text-secondary">{{ t(variable.key) }}</dd>
      </template>
    </dl>
    <p class="small mt-4 text-secondary">{{ t('feishu.variables_note') }}</p>
    <div class="mt-4 flex justify-end">
      <button type="button" class="btn" data-testid="feishu-variables-close" @click="open = false">{{ t('common.done') }}</button>
    </div>
  </Modal>
</template>

<style scoped>
/* A definition list at every width: at 390px the name sits above what it is for. */
.variables { display: grid; grid-template-columns: minmax(0, 1fr); gap: 4px 16px; margin: 0; }
.variables dt { color: var(--ds-text-primary); font-weight: 700; }
.variables dd { margin: 0 0 12px; }
@media (min-width: 640px) {
  .variables { grid-template-columns: minmax(0, 15rem) minmax(0, 1fr); }
  .variables dd { margin-bottom: 12px; }
}
</style>
