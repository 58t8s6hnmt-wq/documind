import { createRouter, createWebHashHistory } from 'vue-router'
import LoginView from '../views/LoginView.vue'
import WorkspaceView from '../views/WorkspaceView.vue'

const routes = [
  { path: '/', redirect: '/workspace' },
  { path: '/login', name: 'login', component: LoginView },
  { path: '/workspace', name: 'workspace', component: WorkspaceView },
]

const router = createRouter({
  history: createWebHashHistory(),
  routes,
})

// 没有令牌就回登录页；反之已登录不用再看登录页
router.beforeEach((to) => {
  const token = localStorage.getItem('dm_token')
  if (to.name !== 'login' && !token) return { name: 'login' }
  if (to.name === 'login' && token) return { name: 'workspace' }
  return true
})

export default router
