<script setup lang="ts">
import { computed, onMounted, shallowRef } from 'vue'
import { http } from '../api/http'
import { useAuthStore } from '../stores/auth'
import type { Dashboard } from '../types'
const auth = useAuthStore()
const canManageVehicles = computed(() => ['admin', 'manager'].includes(auth.user?.role ?? ''))
const currentDay = new Intl.DateTimeFormat('fr-FR', { weekday: 'long' }).format(new Date())
const data = shallowRef<Dashboard | null>(null),
  loading = shallowRef(true),
  error = shallowRef('')
async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = (await http.get('/dashboard')).data
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Chargement du tableau de bord impossible.'
  } finally {
    loading.value = false
  }
}
onMounted(load)
const metrics = [
  ['total_vehicles', 'Véhicules', 'mdi-car-multiple', 'primary'],
  ['available', 'Disponibles', 'mdi-check-circle-outline', 'success'],
  ['assigned', 'Affectés', 'mdi-account-arrow-right-outline', 'secondary'],
  ['maintenance', 'En maintenance', 'mdi-wrench-outline', 'warning'],
  ['critical_alerts', 'Alertes critiques', 'mdi-alert-octagon-outline', 'error'],
  ['open_incidents', 'Incidents ouverts', 'mdi-car-brake-alert', 'error'],
]
const vehicleStatusLabel: Record<string, string> = {
  available: 'Disponible',
  assigned: 'Affecté',
  maintenance: 'En maintenance',
  immobilized: 'Immobilisé',
  archived: 'Archivé',
}
</script>
<template>
  <div>
    <div class="d-flex flex-wrap justify-space-between align-end mb-8 ga-4">
      <div>
        <div class="eyebrow mb-2 text-capitalize">{{ currentDay }} · Centre opérationnel</div>
        <h1 class="font-heading text-h3">Vue d’ensemble</h1>
        <p class="text-medium-emphasis mt-2">
          Les indicateurs qui demandent votre attention aujourd’hui.
        </p>
      </div>
      <v-btn v-if="canManageVehicles" color="primary" prepend-icon="mdi-plus" to="/vehicles/new"
        >Ajouter un véhicule</v-btn
      >
    </div>
    <v-skeleton-loader v-if="loading" type="card, card" /><v-alert
      v-else-if="error"
      type="error"
      variant="tonal"
      class="mb-6"
      title="Tableau de bord indisponible"
      >{{ error }}
      <template #append><v-btn variant="text" @click="load">Réessayer</v-btn></template></v-alert
    ><template v-else-if="data"
      ><v-row
        ><v-col v-for="m in metrics" :key="m[0]" cols="12" sm="6" lg="4" xl="2"
          ><v-card
            class="fleet-card h-100"
            rounded="xl"
            :to="
              m[0] === 'critical_alerts'
                ? '/alerts?severity=critical'
                : m[0] === 'open_incidents'
                  ? '/incidents'
                  : undefined
            "
            ><v-card-text
              ><v-avatar :color="String(m[3])" variant="tonal" rounded="lg" class="mb-5"
                ><v-icon>{{ m[2] }}</v-icon></v-avatar
              >
              <div class="metric-value">{{ data[m[0] as keyof Dashboard] }}</div>
              <div class="text-body-2 text-medium-emphasis">{{ m[1] }}</div></v-card-text
            ></v-card
          ></v-col
        ></v-row
      ><v-row class="mt-2"
        ><v-col cols="12" lg="7"
          ><v-card class="fleet-card" rounded="xl"
            ><v-card-title class="pa-6">Répartition du parc</v-card-title
            ><v-card-text
              ><div v-for="(count, status) in data.status_distribution" :key="status" class="mb-5">
                <div class="d-flex justify-space-between mb-2">
                  <span>{{ vehicleStatusLabel[status] ?? status.replaceAll('_', ' ') }}</span
                  ><strong>{{ count }}</strong>
                </div>
                <v-progress-linear
                  :model-value="data.total_vehicles ? (count / data.total_vehicles) * 100 : 0"
                  color="primary"
                  height="9"
                  rounded
                /></div></v-card-text></v-card></v-col
        ><v-col cols="12" lg="5"
          ><v-card color="primary" rounded="xl" class="h-100"
            ><v-card-text class="pa-7 text-white"
              ><router-link to="/expenses" class="eyebrow text-blue-grey-lighten-3"
                >Coûts du mois</router-link
              >
              <div class="font-heading text-h3 my-3">
                {{ Number(data.month_cost).toLocaleString('fr-FR') }} €
              </div>
              <v-divider class="my-6" />
              <div class="d-flex justify-space-between">
                <router-link to="/fuel-records" class="text-white">Carburant consommé</router-link
                ><strong>{{ Number(data.month_fuel_liters).toLocaleString('fr-FR') }} L</strong>
              </div></v-card-text
            ></v-card
          ></v-col
        ></v-row
      ></template
    >
  </div>
</template>
