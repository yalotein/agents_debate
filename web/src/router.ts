// Route map of design 30 section 6.2, the part this build has. The report's tabs (`lineage` among
// them) and the workspace memory page (`/w/:ws/memory`) came with row K.5 (I-039).
import { createRouter, createWebHistory, type NavigationGuard, type RouteRecordRaw } from 'vue-router'
import { fail } from './appError'
import { safeNext } from './nextPath'
import { parseLink } from './pages/mailedLink'
import { useSession } from './stores/session'

declare module 'vue-router' {
  interface RouteMeta {
    /** Open without a session. */
    public?: boolean
    /** Signed-out pages: only the language and theme switches in the bar. */
    bare?: boolean
    /** The debate list shows ended debates only (design 33 section 7.8). */
    archive?: boolean
    /** A room: its own bar and composer fill the screen, so the app shell draws no bottom tab bar. */
    room?: boolean
  }
}

/** Ruling F59 (NEW-249): existing-account invite mails land on /workbench#/workspaces -> /w. */
export const workspacesLanding: NavigationGuard = (to) => {
  const hash = to.hash || (typeof window !== 'undefined' ? window.location.hash : '')
  return parseLink(hash).purpose === 'workspaces' ? '/w' : true
}

const routes: RouteRecordRaw[] = [
  { path: '/signin', component: () => import('./pages/SignIn.vue'), meta: { public: true, bare: true } },
  { path: '/reset-password', component: () => import('./pages/ResetRequest.vue'), meta: { public: true, bare: true } },
  {
    path: '/workbench',
    component: () => import('./pages/MailedLink.vue'),
    meta: { public: true, bare: true },
    beforeEnter: workspacesLanding,
  },
  { path: '/invites/:inviteId', component: () => import('./pages/AcceptInvite.vue'), meta: { public: true, bare: true } },
  {
    path: '/',
    component: { render: () => null },
    beforeEnter: async () => {
      const session = useSession()
      const last = session.last()
      const known = (await session.loadWorkspaces()).some((ws) => ws.workspaceId === last)
      return known ? `/w/${encodeURIComponent(last as string)}` : '/w'
    },
  },
  { path: '/w', component: () => import('./pages/Workspaces.vue') },
  { path: '/w/:ws', component: () => import('./pages/Debates.vue') },
  { path: '/w/:ws/archive', component: () => import('./pages/Debates.vue'), meta: { archive: true } },
  { path: '/w/:ws/memory', component: () => import('./pages/Memory.vue') },
  { path: '/w/:ws/debates/new', component: () => import('./pages/setup/Setup.vue') },
  { path: '/w/:ws/debates/:id/setup/:step(topic|roster|protocol|review)', component: () => import('./pages/setup/Setup.vue') },
  { path: '/w/:ws/debates/:id/room', component: () => import('./pages/room/Room.vue'), meta: { room: true } },
  { path: '/w/:ws/debates/:id/:tab(report|claims|evidence|transcript|memory|lineage)?', component: () => import('./pages/report/Report.vue') },
  { path: '/w/:ws/members', component: () => import('./pages/Members.vue') },
  { path: '/w/:ws/agents', component: () => import('./pages/agents/Agents.vue') },
  { path: '/w/:ws/agents/:agentId', component: () => import('./pages/agents/Agent.vue') },
  { path: '/w/:ws/integrations/feishu', component: () => import('./pages/integrations/Feishu.vue') },
  { path: '/w/:ws/settings', component: () => import('./pages/Settings.vue') },
  { path: '/account/keys', component: () => import('./pages/Keys.vue') },
  { path: '/account/settings', component: () => import('./pages/Settings.vue') },
  { path: '/:pathMatch(.*)*', component: () => import('./pages/NotFound.vue'), meta: { public: true } },
]

export const router = createRouter({ history: createWebHistory(), routes })

router.onError(fail)

router.beforeEach(async (to) => {
  const session = useSession()
  let me
  try {
    me = await session.load()
  } catch (error) {
    fail(error)
    return true
  }
  if (to.path === '/signin' && me) return safeNext(to.query.next)
  if (to.meta.public || me) return true
  return { path: '/signin', query: { next: to.fullPath } }
})
