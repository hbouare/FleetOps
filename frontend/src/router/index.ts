import { createRouter, createWebHistory } from 'vue-router'
import AppLayout from '../layouts/AppLayout.vue'
import { useAuthStore } from '../stores/auth'
import type { Role } from '../types'
const LoginPage = () => import('../pages/LoginPage.vue')
const DashboardPage = () => import('../pages/DashboardPage.vue')
const VehiclesPage = () => import('../pages/VehiclesPage.vue')
const VehicleFormPage = () => import('../pages/VehicleFormPage.vue')
const DriversPage = () => import('../pages/DriversPage.vue')
const AssignmentsPage = () => import('../pages/AssignmentsPage.vue')
const MaintenancesPage = () => import('../pages/MaintenancesPage.vue')
const AlertsPage = () => import('../pages/AlertsPage.vue')
const DocumentsPage = () => import('../pages/DocumentsPage.vue')
const FuelRecordsPage = () => import('../pages/FuelRecordsPage.vue')
const IncidentsPage = () => import('../pages/IncidentsPage.vue')
const ExpensesPage = () => import('../pages/ExpensesPage.vue')
const UsersPage = () => import('../pages/UsersPage.vue')
const SettingsPage = () => import('../pages/SettingsPage.vue')
const ProfilePage = () => import('../pages/ProfilePage.vue')
const NotFoundPage = () => import('../pages/NotFoundPage.vue')
const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: LoginPage, meta: { public: true } },
    {
      path: '/',
      component: AppLayout,
      children: [
        { path: '', name: 'dashboard', component: DashboardPage },
        {
          path: 'vehicles',
          name: 'vehicles',
          component: VehiclesPage,
          meta: { roles: ['admin', 'manager'] },
        },
        {
          path: 'vehicles/new',
          name: 'vehicle-new',
          component: VehicleFormPage,
          meta: { roles: ['admin', 'manager'] },
        },
        {
          path: 'vehicles/:id/edit',
          name: 'vehicle-edit',
          component: VehicleFormPage,
          meta: { roles: ['admin', 'manager'] },
        },
        {
          path: 'drivers',
          name: 'drivers',
          component: DriversPage,
          meta: { roles: ['admin', 'manager'] },
        },
        {
          path: 'assignments',
          name: 'assignments',
          component: AssignmentsPage,
          meta: { roles: ['admin', 'manager'] },
        },
        {
          path: 'maintenances',
          name: 'maintenances',
          component: MaintenancesPage,
          meta: { roles: ['admin', 'manager'] },
        },
        {
          path: 'alerts',
          name: 'alerts',
          component: AlertsPage,
          meta: { roles: ['admin', 'manager'] },
        },
        {
          path: 'documents',
          name: 'documents',
          component: DocumentsPage,
          meta: { roles: ['admin', 'manager'] },
        },
        {
          path: 'fuel-records',
          name: 'fuel-records',
          component: FuelRecordsPage,
          meta: { roles: ['admin', 'manager'] },
        },
        {
          path: 'incidents',
          name: 'incidents',
          component: IncidentsPage,
          meta: { roles: ['admin', 'manager'] },
        },
        {
          path: 'expenses',
          name: 'expenses',
          component: ExpensesPage,
          meta: { roles: ['admin', 'manager'] },
        },
        { path: 'users', name: 'users', component: UsersPage, meta: { roles: ['admin'] } },
        { path: 'settings', name: 'settings', component: SettingsPage, meta: { roles: ['admin'] } },
        { path: 'profile', name: 'profile', component: ProfilePage },
      ],
    },
    { path: '/:pathMatch(.*)*', component: NotFoundPage },
  ],
})
router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (!auth.ready) await auth.restore()
  if (!to.meta.public && !auth.isAuthenticated)
    return { name: 'login', query: { redirect: to.fullPath } }
  if (to.name === 'login' && auth.isAuthenticated) return { name: 'dashboard' }
  const roles = to.meta.roles as Role[] | undefined
  if (roles && auth.user && !roles.includes(auth.user.role)) return { name: 'dashboard' }
})
export default router
