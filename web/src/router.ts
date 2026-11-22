// Route map of design 30 section 6.2, the part this build has. A route whose page is not built yet is
// not offered: /w/:ws opens Members until the debate list (plan row 6.2) takes its place.
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { fail } from './appError'
import { safeNext } from './nextPath'
import { useSession } from './stores/session'

declare module 'vue-router' {
  interface RouteMeta {
    /** Open without a session. */
    public?: boolean
    /** Signed-out pages: only the language and theme switches in the bar. */
    bare?: boolean
  }
}

const routes: RouteRecordRaw[] = [
  { path: '/signin', component: () => import('./pages/SignIn.vue'), meta: { public: true, bare: true } },
  { path: '/reset-password', component: () => import('./pages/ResetRequest.vue'), meta: { public: true, bare: true } },
  { path: '/workbench', component: () => import('./pages/MailedLink.vue'), meta: { public: true, bare: true } },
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
  { path: '/w/:ws', redirect: (to) => `/w/${encodeURIComponent(String(to.params.ws))}/members` },
  { path: '/w/:ws/members', component: () => import('./pages/Members.vue') },
  { path: '/account/keys', component: () => import('./pages/Keys.vue') },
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
