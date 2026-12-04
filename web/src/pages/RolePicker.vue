<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import type { Role } from '../api/identity'

const role = defineModel<Role>({ required: true })
const { t } = useI18n()
</script>

<template>
  <fieldset class="flex flex-col gap-2 border-0 p-0">
    <legend class="label mb-2 text-secondary">{{ t('members.role') }}</legend>
    <div class="flex gap-6">
      <label v-for="value in ['member', 'owner'] as Role[]" :key="value" class="radio">
        <input v-model="role" type="radio" :value="value" />{{ t(`workspace.role_${value}`) }}
      </label>
    </div>
  </fieldset>
</template>
