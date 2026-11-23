// Who is signed in and which workspaces they have. Nothing about the session is stored by the page:
// the cookie is HttpOnly, so "signed in" means `auth.whoami` answered.
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { ApiError } from '../api/client'
import {
  auth_login,
  auth_logout,
  auth_whoami,
  service_meta,
  workspaces_list,
  type Me,
  type Workspace,
} from '../api/identity'

const LAST = 'ad.last_workspace'

export const useSession = defineStore('session', () => {
  const me = ref<Me | null>(null)
  const checked = ref(false)
  const workspaces = ref<Workspace[] | null>(null)
  const memoryPublicUrl = ref<string | null>(null)
  const metaChecked = ref(false)

  async function load(): Promise<Me | null> {
    if (checked.value) return me.value
    try {
      me.value = await auth_whoami()
    } catch (error) {
      if (!(error instanceof ApiError) || error.code !== 'UNAUTHORIZED') throw error
      me.value = null
    }
    checked.value = true
    return me.value
  }

  async function signIn(email: string, password: string): Promise<void> {
    await auth_login({ email, password })
    checked.value = false
    workspaces.value = null
    await load()
  }

  /** A mailed link opened a session (reset or magic): read who it is. */
  async function reload(): Promise<Me | null> {
    checked.value = false
    workspaces.value = null
    return load()
  }

  async function signOut(): Promise<void> {
    try {
      await auth_logout()
    } finally {
      me.value = null
      workspaces.value = null
    }
  }

  async function loadWorkspaces(force = false): Promise<Workspace[]> {
    if (!workspaces.value || force) workspaces.value = (await workspaces_list()).workspaces
    return workspaces.value
  }

  async function loadMeta(force = false): Promise<string | null> {
    if (metaChecked.value && !force) return memoryPublicUrl.value
    metaChecked.value = true
    try {
      const meta = await service_meta()
      memoryPublicUrl.value = meta.memoryPublicUrl ?? null
    } catch {
      // Non-blocking: missing or offline /meta falls back to the am CLI hint (ruling F60).
    }
    return memoryPublicUrl.value
  }

  function setMemoryPublicUrl(url: string | null): void {
    memoryPublicUrl.value = url
    metaChecked.value = true
  }

  function remember(ws: string): void {
    localStorage.setItem(LAST, ws)
  }

  function last(): string | null {
    return localStorage.getItem(LAST)
  }

  return {
    me,
    checked,
    workspaces,
    memoryPublicUrl,
    load,
    signIn,
    reload,
    signOut,
    loadWorkspaces,
    loadMeta,
    setMemoryPublicUrl,
    remember,
    last,
  }
})
