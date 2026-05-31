import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/Login.vue'),
    meta: { public: true },
  },
  {
    path: '/',
    component: () => import('../layouts/MainLayout.vue'),
    redirect: '/dashboard',
    children: [
      { path: 'dashboard', name: 'Dashboard', component: () => import('../views/Dashboard.vue'), meta: { title: '首页' } },
      { path: 'materials', name: 'Materials', component: () => import('../views/MaterialInfo.vue'), meta: { title: '料号信息' } },
      { path: 'demands', name: 'Demands', component: () => import('../views/DemandImport.vue'), meta: { title: '需求导入' } },
      { path: 'demand-summary', name: 'DemandSummary', component: () => import('../views/DemandSummary.vue'), meta: { title: '基础数据汇总' } },
      { path: 'pn-mappings', name: 'PnMappings', component: () => import('../views/PnFinishMapping.vue'), meta: { title: 'PN-成品对应' } },
      { path: 'bom', name: 'Bom', component: () => import('../views/FinishSubMapping.vue'), meta: { title: '成品-子料对应' } },
      { path: 'production-days', name: 'ProductionDays', component: () => import('../views/ProductionDays.vue'), meta: { title: '排产天数' } },
      { path: 'trial-changes', name: 'TrialChanges', component: () => import('../views/TrialLineChange.vue'), meta: { title: '线体信息' } },
      { path: 'schedule', component: () => import('../views/ScheduleLayout.vue'), redirect: '/schedule/demand',
        children: [
          { path: 'demand', name: 'ScheduleDemand', component: () => import('../views/ScheduleResult.vue'), meta: { title: '排产—需求' } },
          { path: 'line', name: 'ScheduleLine', component: () => import('../views/ScheduleByLine.vue'), meta: { title: '排产—线体' } },
          { path: 'summary', name: 'ScheduleSummary', component: () => import('../views/ResultSummary.vue'), meta: { title: '结果汇总' } },
        ]
      },
      { path: 'users', name: 'Users', component: () => import('../views/UserManage.vue'), meta: { title: '用户管理', admin: true } },
      { path: 'loading', name: 'Loading', component: () => import('../views/LoadingCalculation.vue'), meta: { title: 'Loading计算' } },
      { path: 'schedule/loading', redirect: '/loading' },
      { path: 'config', name: 'Config', component: () => import('../views/SystemConfig.vue'), meta: { title: '系统配置', admin: true } },
    ],
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to) => {
  const token = localStorage.getItem('token')
  if (to.meta.public) {
    return true
  }
  if (!token) {
    return '/login'
  }
  const user = JSON.parse(localStorage.getItem('user') || '{}')
  if (to.meta.admin && user.role_name !== 'admin') {
    return '/dashboard'
  }
  return true
})

export default router
