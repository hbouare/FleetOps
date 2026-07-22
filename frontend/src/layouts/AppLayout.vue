<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useDisplay } from 'vuetify'
import { useAuthStore } from '../stores/auth'
const { mobile } = useDisplay()
const drawer = shallowRef(!mobile.value),
  router = useRouter(),
  auth = useAuthStore(),
  signingOut = shallowRef(false)
const roleLabels = { admin: 'Administrateur', manager: 'Gestionnaire', driver: 'Conducteur' }
const userInitials = computed(() =>
  (auth.user?.full_name ?? '')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join(''),
)
watch(mobile, (isMobile) => {
  drawer.value = !isMobile
})
const nav = [
  ['mdi-view-dashboard-outline', 'Tableau de bord', '/'],
  ['mdi-car-multiple', 'Véhicules', '/vehicles'],
  ['mdi-account-group-outline', 'Conducteurs', '/drivers'],
  ['mdi-swap-horizontal', 'Affectations', '/assignments'],
  ['mdi-wrench-clock', 'Entretiens', '/maintenances'],
  ['mdi-alert-decagram-outline', 'Alertes', '/alerts'],
  ['mdi-file-document-outline', 'Documents', '/documents'],
  ['mdi-gas-station-outline', 'Carburant', '/fuel-records'],
  ['mdi-car-brake-alert', 'Incidents', '/incidents'],
  ['mdi-cash-multiple', 'Coûts', '/expenses'],
  ['mdi-account-cog-outline', 'Utilisateurs', '/users'],
  ['mdi-tune', 'Paramètres', '/settings'],
]
const visibleNav = computed(() =>
  nav.filter((item) => {
    if (['/users', '/settings'].includes(item[2])) return auth.user?.role === 'admin'
    return (
      ![
        '/vehicles',
        '/drivers',
        '/assignments',
        '/maintenances',
        '/alerts',
        '/documents',
        '/fuel-records',
        '/incidents',
        '/expenses',
      ].includes(item[2]) || ['admin', 'manager'].includes(auth.user?.role ?? '')
    )
  }),
)
async function signOut() {
  if (signingOut.value) return
  signingOut.value = true
  try {
    await auth.logout()
  } finally {
    await router.push('/login')
    signingOut.value = false
  }
}
</script>
<template>
  <v-navigation-drawer v-model="drawer" :temporary="mobile" width="270" color="primary"
    ><div class="pa-6 d-flex align-center ga-3">
      <v-avatar color="accent" rounded="lg"><v-icon color="primary">mdi-routes</v-icon></v-avatar>
      <div>
        <div class="font-heading text-h6 text-white">FleetOps</div>
        <div class="text-caption text-blue-grey-lighten-3">Centre opérationnel</div>
      </div>
    </div>
    <v-list nav density="comfortable" class="px-3"
      ><v-list-item
        v-for="item in visibleNav"
        :key="item[2]"
        :prepend-icon="item[0]"
        :title="item[1]"
        :to="item[2]"
        :exact="item[2] === '/'"
        rounded="lg"
        color="accent" /></v-list></v-navigation-drawer
  ><v-app-bar flat color="surface" height="72" class="app-header"
    ><v-app-bar-nav-icon
      aria-label="Ouvrir la navigation"
      @click="drawer = !drawer" /><v-spacer /><v-btn
      icon="mdi-bell-outline"
      aria-label="Notifications"
      to="/alerts" /><v-tooltip text="Aide bientôt disponible"
      ><template #activator="{ props }"
        ><span v-bind="props"
          ><v-btn icon="mdi-help-circle-outline" aria-label="Aide" disabled /></span></template
    ></v-tooltip>
    <div class="header-separator mx-2 mx-sm-3" />
    <v-menu location="bottom end" :offset="10"
      ><template #activator="{ props }"
        ><v-btn
          v-bind="props"
          class="user-trigger"
          variant="text"
          rounded="pill"
          height="52"
          aria-label="Ouvrir le menu utilisateur"
          ><v-avatar size="36" color="accent" class="user-avatar">{{ userInitials }}</v-avatar
          ><span class="user-trigger-copy d-none d-sm-flex">
            <strong>{{ auth.user?.full_name }}</strong>
            <small>{{ auth.user?.role ? roleLabels[auth.user.role] : '' }}</small>
          </span>
          <v-icon class="d-none d-sm-flex" size="18">mdi-chevron-down</v-icon></v-btn
        ></template
      ><v-card class="user-menu" width="300" rounded="xl" elevation="12"
        ><div class="user-menu-accent" />
        <v-card-text class="pa-5 pb-4"
          ><div class="d-flex align-center ga-3">
            <v-avatar size="46" color="accent" class="user-avatar user-avatar--large">{{
              userInitials
            }}</v-avatar>
            <div class="user-menu-identity">
              <strong>{{ auth.user?.full_name }}</strong>
              <span>{{ auth.user?.email }}</span>
              <small>{{ auth.user?.role ? roleLabels[auth.user.role] : '' }}</small>
            </div>
          </div></v-card-text
        ><v-divider />
        <v-list class="pa-2" density="comfortable"
          ><v-list-item
            to="/profile"
            prepend-icon="mdi-account-circle-outline"
            title="Mon profil"
            subtitle="Informations et sécurité"
            rounded="lg" /><v-list-item
            prepend-icon="mdi-logout"
            :title="signingOut ? 'Déconnexion…' : 'Déconnexion'"
            subtitle="Fermer la session"
            rounded="lg"
            base-color="error"
            :disabled="signingOut"
            @click="signOut" /></v-list></v-card></v-menu></v-app-bar
  ><v-main
    ><v-container fluid class="pa-4 pa-md-8"><router-view /></v-container
  ></v-main>
</template>

<style scoped>
.app-header {
  border-bottom: 1px solid rgba(18, 59, 85, 0.08);
  box-shadow: 0 8px 28px rgba(18, 59, 85, 0.035) !important;
}

.header-separator {
  width: 1px;
  height: 30px;
  background: rgba(18, 59, 85, 0.12);
}

.user-trigger {
  min-width: 52px;
  padding: 0 10px !important;
  border: 1px solid transparent;
  text-transform: none;
  letter-spacing: normal;
  transition:
    background-color 160ms ease,
    border-color 160ms ease,
    transform 160ms ease;
}

.user-trigger:hover,
.user-trigger[aria-expanded='true'] {
  background: rgba(18, 59, 85, 0.06);
  border-color: rgba(18, 59, 85, 0.1);
}

.user-trigger:active {
  transform: translateY(1px);
}

.user-avatar {
  color: #123b55;
  font-weight: 800;
  font-size: 0.75rem;
  letter-spacing: 0.04em;
  box-shadow: inset 0 0 0 1px rgba(18, 59, 85, 0.08);
}

.user-avatar--large {
  font-size: 0.9rem;
}

.user-trigger-copy {
  min-width: 118px;
  margin: 0 8px 0 10px;
  flex-direction: column;
  align-items: flex-start;
  line-height: 1.15;
}

.user-trigger-copy strong {
  max-width: 150px;
  overflow: hidden;
  color: rgb(var(--v-theme-primary));
  font-size: 0.82rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-trigger-copy small {
  margin-top: 4px;
  color: rgba(18, 59, 85, 0.6);
  font-size: 0.68rem;
}

.user-menu {
  position: relative;
  overflow: hidden;
  border: 1px solid rgba(18, 59, 85, 0.1);
}

.user-menu-accent {
  height: 4px;
  background: linear-gradient(90deg, #123b55 0%, #55737f 62%, #e29d3a 100%);
}

.user-menu-identity {
  min-width: 0;
  display: flex;
  flex: 1;
  flex-direction: column;
}

.user-menu-identity strong,
.user-menu-identity span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-menu-identity strong {
  color: rgb(var(--v-theme-primary));
  font-size: 0.94rem;
}

.user-menu-identity span {
  margin-top: 2px;
  color: rgba(18, 59, 85, 0.6);
  font-size: 0.76rem;
}

.user-menu-identity small {
  width: fit-content;
  margin-top: 7px;
  padding: 3px 8px;
  border-radius: 999px;
  background: rgba(18, 59, 85, 0.07);
  color: rgb(var(--v-theme-primary));
  font-size: 0.65rem;
  font-weight: 700;
}
</style>
