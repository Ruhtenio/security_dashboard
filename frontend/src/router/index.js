import { createRouter, createWebHistory } from 'vue-router'
import Dashboard from '@/views/Dashboard.vue'
import BlockedIPs from '@/views/BlockedIPs.vue'
import AttackLogs from '@/views/AttackLogs.vue'
import RateLimits from '@/views/RateLimits.vue'

const routes = [
  { path: '/', name: 'Dashboard', component: Dashboard, meta: { title: 'Dashboard' } },
  { path: '/blocked-ips', name: 'BlockedIPs', component: BlockedIPs, meta: { title: 'IPs Bloqueadas' } },
  { path: '/attack-logs', name: 'AttackLogs', component: AttackLogs, meta: { title: 'Registro de Ataques' } },
  { path: '/rate-limits', name: 'RateLimits', component: RateLimits, meta: { title: 'Rate Limiting' } },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.afterEach((to) => {
  document.title = `${to.meta.title || 'Panel'} | CyberGuard`
})

export default router
