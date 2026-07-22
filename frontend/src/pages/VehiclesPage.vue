<script setup lang="ts">
import axios from 'axios'
import { onBeforeUnmount, onMounted, shallowRef, watch } from 'vue'
import { http } from '../api/http'
import type { Page, Vehicle } from '../types'

type SortItem = { key: string; order?: boolean | 'asc' | 'desc' }

const result = shallowRef<Page<Vehicle>>({ items: [], total: 0, page: 1, page_size: 20 })
const loading = shallowRef(false)
const deleting = shallowRef(false)
const search = shallowRef('')
const status = shallowRef<string | null>(null)
const site = shallowRef<string | null>(null)
const error = shallowRef('')
const page = shallowRef(1)
const pageSize = shallowRef(20)
const sortBy = shallowRef<SortItem[]>([{ key: 'registration', order: 'asc' }])
const showFilters = shallowRef(false)
const archiveDialog = shallowRef(false)
const vehicleToArchive = shallowRef<Vehicle | null>(null)
let timer: number | undefined
let controller: AbortController | null = null

const statusOptions = [
  { title: 'Disponible', value: 'available' },
  { title: 'Affecté', value: 'assigned' },
  { title: 'En maintenance', value: 'maintenance' },
  { title: 'Immobilisé', value: 'immobilized' },
  { title: 'Hors service', value: 'out_of_service' },
  { title: 'Vendu', value: 'sold' },
]
async function load() {
  controller?.abort()
  const requestController = new AbortController()
  controller = requestController
  loading.value = true
  error.value = ''
  try {
    const sort = sortBy.value[0]
    result.value = (
      await http.get<Page<Vehicle>>('/vehicles', {
        params: {
          page: page.value,
          page_size: pageSize.value,
          search: search.value.trim() || undefined,
          status: status.value || undefined,
          site: site.value?.trim() || undefined,
          sort_by: sort?.key,
          sort_dir: sort?.order === 'desc' ? 'desc' : 'asc',
        },
        signal: requestController.signal,
      })
    ).data
  } catch (e) {
    if (!axios.isCancel(e)) {
      error.value = e instanceof Error ? e.message : 'Chargement des véhicules impossible.'
    }
  } finally {
    if (controller === requestController) loading.value = false
  }
}

function scheduleLoad() {
  if (timer) clearTimeout(timer)
  timer = window.setTimeout(() => {
    page.value = 1
    void load()
  }, 300)
}
function requestArchive(vehicle: Vehicle) {
  vehicleToArchive.value = vehicle
  archiveDialog.value = true
}
async function archiveVehicle() {
  if (!vehicleToArchive.value) return
  deleting.value = true
  error.value = ''
  try {
    await http.delete(`/vehicles/${vehicleToArchive.value.id}`)
    archiveDialog.value = false
    vehicleToArchive.value = null
    if (result.value.items.length === 1 && page.value > 1) page.value -= 1
    else await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Archivage du véhicule impossible.'
  } finally {
    deleting.value = false
  }
}
function resetFilters() {
  status.value = null
  site.value = null
  page.value = 1
}

watch(search, scheduleLoad)
watch([status, site], () => {
  if (page.value === 1) void load()
  else page.value = 1
})
watch([page, pageSize, sortBy], load, { deep: true })
onMounted(load)
onBeforeUnmount(() => {
  if (timer) clearTimeout(timer)
  controller?.abort()
})

const colors: Record<string, string> = {
  available: 'success',
  assigned: 'secondary',
  maintenance: 'warning',
  immobilized: 'error',
}
</script>

<template>
  <div>
    <div class="d-flex flex-wrap justify-space-between align-end mb-7 ga-4">
      <div>
        <div class="eyebrow mb-2">Patrimoine roulant</div>
        <h1 class="font-heading text-h3">Véhicules</h1>
        <p class="text-medium-emphasis mt-2">
          {{ result.total }} véhicule{{ result.total > 1 ? 's' : '' }} suivi{{
            result.total > 1 ? 's' : ''
          }}
          dans votre parc.
        </p>
      </div>
      <v-btn color="primary" prepend-icon="mdi-plus" to="/vehicles/new">Nouveau véhicule</v-btn>
    </div>
    <v-alert v-if="error" type="error" variant="tonal" class="mb-4" title="Parc indisponible">
      {{ error }}
      <template #append><v-btn variant="text" @click="load">Réessayer</v-btn></template>
    </v-alert>
    <v-card class="fleet-card" rounded="xl">
      <v-card-text class="d-flex ga-3 flex-wrap">
        <v-text-field
          v-model="search"
          prepend-inner-icon="mdi-magnify"
          label="Rechercher immatriculation, marque, VIN…"
          maxlength="100"
          hide-details
          clearable
          style="min-width: 280px"
        />
        <v-btn
          variant="tonal"
          prepend-icon="mdi-filter-variant"
          size="large"
          :aria-expanded="showFilters"
          @click="showFilters = !showFilters"
        >
          Filtres
        </v-btn>
      </v-card-text>
      <v-expand-transition>
        <v-card-text v-if="showFilters" class="d-flex ga-3 flex-wrap pt-0">
          <v-select
            v-model="status"
            :items="statusOptions"
            label="Statut"
            clearable
            hide-details
            style="min-width: 220px"
          />
          <v-text-field
            v-model="site"
            label="Site"
            clearable
            hide-details
            style="min-width: 220px"
          />
          <v-btn
            variant="text"
            prepend-icon="mdi-filter-off-outline"
            size="large"
            @click="resetFilters"
          >
            Réinitialiser
          </v-btn>
        </v-card-text>
      </v-expand-transition>
      <v-data-table-server
        v-model:page="page"
        v-model:items-per-page="pageSize"
        v-model:sort-by="sortBy"
        :items="result.items"
        :items-length="result.total"
        :loading="loading"
        :items-per-page-options="[10, 20, 50, 100]"
        :headers="[
          { title: 'Véhicule', key: 'registration' },
          { title: 'Statut', key: 'status' },
          { title: 'Kilométrage', key: 'current_mileage' },
          { title: 'Site', key: 'site' },
          { title: '', key: 'actions', sortable: false },
        ]"
        hover
      >
        <template #item.registration="{ item }">
          <div class="py-3">
            <strong>{{ item.registration }}</strong>
            <div class="text-caption text-medium-emphasis">
              {{ item.brand }} {{ item.model }} · {{ item.year }}
            </div>
          </div>
        </template>
        <template #item.status="{ item }">
          <v-chip :color="colors[item.status] ?? 'grey'" size="small" variant="tonal">
            {{ item.status.replaceAll('_', ' ') }}
          </v-chip>
        </template>
        <template #item.current_mileage="{ item }">
          {{ item.current_mileage.toLocaleString('fr-FR') }} km
        </template>
        <template #item.actions="{ item }">
          <div class="d-flex justify-end">
            <v-btn
              icon="mdi-pencil-outline"
              variant="text"
              :to="`/vehicles/${item.id}/edit`"
              :aria-label="`Modifier ${item.registration}`"
            />
            <v-btn
              icon="mdi-archive-outline"
              variant="text"
              color="error"
              :aria-label="`Archiver ${item.registration}`"
              @click="requestArchive(item)"
            />
          </div>
        </template>
        <template #no-data>
          <div class="pa-12 text-center">
            <v-icon size="54" color="secondary">mdi-car-off</v-icon>
            <h3 class="mt-4">Aucun véhicule trouvé</h3>
            <p class="text-medium-emphasis">Modifiez votre recherche ou ajoutez un véhicule.</p>
          </div>
        </template>
      </v-data-table-server>
    </v-card>
    <v-dialog v-model="archiveDialog" max-width="520">
      <v-card rounded="xl">
        <v-card-title class="pa-6 pb-2">Archiver ce véhicule ?</v-card-title>
        <v-card-text>
          Le véhicule <strong>{{ vehicleToArchive?.registration }}</strong> ne sera plus visible
          dans le parc.
        </v-card-text>
        <v-card-actions class="pa-6 pt-2 justify-end">
          <v-btn :disabled="deleting" @click="archiveDialog = false">Annuler</v-btn>
          <v-btn color="error" :loading="deleting" @click="archiveVehicle">Archiver</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>
