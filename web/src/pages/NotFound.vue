<script setup lang="ts">
// Not found (design 33 section 7.16). A page that does not exist and one you have no access to look
// the same, so a stranger learns nothing about a private workspace.
import { storeToRefs } from 'pinia'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import PageHeader from '../components/PageHeader.vue'
import { useSession } from '../stores/session'

const { t } = useI18n()
const router = useRouter()
const session = useSession()
const { me } = storeToRefs(session)

async function switchAccount() {
  await session.signOut()
  await router.push('/signin')
}
</script>

<template>
  <div class="mx-auto flex max-w-[640px] flex-col gap-4 pt-8">
    <p class="display">404</p>
    <PageHeader :title="t('page.not_found.title')" :purpose="t('page.not_found.purpose')" />
    <div class="flex flex-wrap items-center gap-4">
      <RouterLink v-if="me" to="/" class="btn btn-primary no-underline">{{ t('page.not_found.home') }}</RouterLink>
      <RouterLink v-else to="/signin" class="btn btn-primary no-underline">{{ t('auth.go_to_signin') }}</RouterLink>
      <button v-if="me" type="button" class="link" @click="switchAccount">{{ t('page.not_found.switch_account') }}</button>
    </div>
  </div>
</template>
