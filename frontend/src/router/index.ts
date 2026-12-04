import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import RestoreDashboard from '@/views/RestoreDashboard.vue'
import CustodyHandover from '@/views/CustodyHandover.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/dashboard', name: 'dashboard', component: RestoreDashboard },
    { path: '/custody-handover', name: 'custody-handover', component: CustodyHandover },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
