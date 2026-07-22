<script setup lang="ts">
import axios from 'axios'
import { onBeforeUnmount, onMounted, reactive, shallowRef, watch } from 'vue'
import { http } from '../api/http'
import type { Assignment, Driver, Page, Vehicle } from '../types'
type SortItem = { key: string; order?: boolean | 'asc' | 'desc' }
const toLocalInput = (value = new Date()) =>
  new Date(value.getTime() - value.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
const emptyForm = () => ({
  vehicle_id: null as number | null,
  driver_id: null as number | null,
  starts_at: toLocalInput(),
  planned_ends_at: null as string | null,
  start_mileage: 0,
  comment: '',
})
const result = shallowRef<Page<Assignment>>({ items: [], total: 0, page: 1, page_size: 20 })
const vehicles = shallowRef<Vehicle[]>([]),
  drivers = shallowRef<Driver[]>([])
const loading = shallowRef(false),
  saving = shallowRef(false),
  ending = shallowRef(false),
  error = shallowRef('')
const search = shallowRef(''),
  status = shallowRef<string | null>(null),
  page = shallowRef(1),
  pageSize = shallowRef(20)
const sortBy = shallowRef<SortItem[]>([{ key: 'starts_at', order: 'desc' }])
const formDialog = shallowRef(false),
  endDialog = shallowRef(false),
  selected = shallowRef<Assignment | null>(null)
const formRef = shallowRef<{ validate: () => Promise<{ valid: boolean }> } | null>(null),
  endFormRef = shallowRef<{ validate: () => Promise<{ valid: boolean }> } | null>(null)
const form = reactive(emptyForm()),
  endForm = reactive({ ended_at: toLocalInput(), return_mileage: 0, comment: '' })
let controller: AbortController | null = null,
  timer: number | undefined
const required = (value: unknown) =>
  (value !== null && value !== '' && value !== undefined) || 'Ce champ est obligatoire.'
const nonNegative = (value: unknown) =>
  (Number.isInteger(Number(value)) && Number(value) >= 0) || 'Saisissez un entier positif ou nul.'
const vehicleItems = () =>
  vehicles.value
    .filter(
      (vehicle) => vehicle.status === 'available' || vehicle.id === selected.value?.vehicle_id,
    )
    .map((vehicle) => ({
      title: `${vehicle.registration} · ${vehicle.brand} ${vehicle.model}`,
      value: vehicle.id,
    }))
const driverItems = () =>
  drivers.value.map((d) => ({ title: `${d.first_name} ${d.last_name}`, value: d.id }))
const vehicleName = (id: number) =>
  vehicles.value.find((v) => v.id === id)?.registration ?? `Véhicule #${id}`
const driverName = (id: number) => {
  const d = drivers.value.find((item) => item.id === id)
  return d ? `${d.first_name} ${d.last_name}` : `Conducteur #${id}`
}
async function loadLookups() {
  const [vehiclePage, driverPage] = await Promise.all([
    http.get<Page<Vehicle>>('/vehicles', { params: { page_size: 100 } }),
    http.get<Page<Driver>>('/drivers', { params: { page_size: 100, status: 'active' } }),
  ])
  vehicles.value = vehiclePage.data.items
  drivers.value = driverPage.data.items
}
async function load() {
  controller?.abort()
  const current = new AbortController()
  controller = current
  loading.value = true
  error.value = ''
  try {
    const sort = sortBy.value[0]
    result.value = (
      await http.get<Page<Assignment>>('/assignments', {
        params: {
          page: page.value,
          page_size: pageSize.value,
          search: search.value.trim() || undefined,
          status: status.value || undefined,
          sort_by: sort?.key,
          sort_dir: sort?.order === 'desc' ? 'desc' : 'asc',
        },
        signal: current.signal,
      })
    ).data
  } catch (e) {
    if (!axios.isCancel(e)) error.value = e instanceof Error ? e.message : 'Chargement impossible.'
  } finally {
    if (controller === current) loading.value = false
  }
}
function scheduleLoad() {
  if (timer) clearTimeout(timer)
  timer = window.setTimeout(() => {
    page.value = 1
    void load()
  }, 300)
}
async function openCreate() {
  error.value = ''
  selected.value = null
  Object.assign(form, emptyForm())
  formDialog.value = true
  try {
    if (!vehicles.value.length || !drivers.value.length) await loadLookups()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Référentiels indisponibles.'
    formDialog.value = false
  }
}
async function openEdit(item: Assignment) {
  error.value = ''
  selected.value = item
  Object.assign(form, item, {
    starts_at: item.starts_at.slice(0, 16),
    planned_ends_at: item.planned_ends_at?.slice(0, 16) ?? null,
    comment: item.comment ?? '',
  })
  formDialog.value = true
  if (!vehicles.value.length || !drivers.value.length) await loadLookups()
}
async function save() {
  if (!(await formRef.value?.validate())?.valid) return
  if (form.planned_ends_at && form.planned_ends_at < form.starts_at) {
    error.value = 'La fin planifiée doit être postérieure au début.'
    return
  }
  saving.value = true
  error.value = ''
  try {
    const payload = {
      ...form,
      starts_at: new Date(form.starts_at).toISOString(),
      planned_ends_at: form.planned_ends_at ? new Date(form.planned_ends_at).toISOString() : null,
      comment: form.comment || null,
    }
    if (selected.value) await http.put(`/assignments/${selected.value.id}`, payload)
    else await http.post('/assignments', payload)
    formDialog.value = false
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Enregistrement impossible.'
  } finally {
    saving.value = false
  }
}
function openEnd(item: Assignment) {
  error.value = ''
  selected.value = item
  Object.assign(endForm, {
    ended_at: toLocalInput(),
    return_mileage: item.start_mileage,
    comment: '',
  })
  endDialog.value = true
}
async function finish() {
  if (!(await endFormRef.value?.validate())?.valid || !selected.value) return
  if (endForm.return_mileage < selected.value.start_mileage) {
    error.value = 'Le kilométrage de retour ne peut pas être inférieur au départ.'
    return
  }
  ending.value = true
  error.value = ''
  try {
    await http.post(`/assignments/${selected.value.id}/end`, {
      ...endForm,
      ended_at: new Date(endForm.ended_at).toISOString(),
      comment: endForm.comment || null,
    })
    endDialog.value = false
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Clôture impossible.'
  } finally {
    ending.value = false
  }
}
watch(search, scheduleLoad)
watch(status, () => {
  if (page.value === 1) void load()
  else page.value = 1
})
watch([page, pageSize, sortBy], load, { deep: true })
onMounted(async () => {
  await Promise.allSettled([load(), loadLookups()])
})
onBeforeUnmount(() => {
  if (timer) clearTimeout(timer)
  controller?.abort()
})
</script>
<template>
  <div>
    <div class="d-flex flex-wrap justify-space-between align-end mb-7 ga-4">
      <div>
        <div class="eyebrow mb-2">Utilisation du parc</div>
        <h1 class="font-heading text-h3">Affectations</h1>
        <p class="text-medium-emphasis mt-2">
          {{ result.total }} affectation{{ result.total > 1 ? 's' : '' }} trouvée{{
            result.total > 1 ? 's' : ''
          }}.
        </p>
      </div>
      <v-btn color="primary" prepend-icon="mdi-plus" @click="openCreate"
        >Nouvelle affectation</v-btn
      >
    </div>
    <v-alert v-if="error" type="error" variant="tonal" class="mb-4"
      >{{ error
      }}<template #append><v-btn variant="text" @click="load">Réessayer</v-btn></template></v-alert
    >
    <v-card class="fleet-card" rounded="xl"
      ><v-card-text class="d-flex ga-3 flex-wrap"
        ><v-text-field
          v-model="search"
          label="Immatriculation ou conducteur"
          prepend-inner-icon="mdi-magnify"
          maxlength="100"
          clearable
          hide-details
          style="min-width: 270px" /><v-select
          v-model="status"
          label="Statut"
          :items="[
            { title: 'Active', value: 'active' },
            { title: 'Planifiée', value: 'planned' },
            { title: 'Terminée', value: 'ended' },
          ]"
          clearable
          hide-details
          style="min-width: 190px"
      /></v-card-text>
      <v-data-table-server
        v-model:page="page"
        v-model:items-per-page="pageSize"
        v-model:sort-by="sortBy"
        :items="result.items"
        :items-length="result.total"
        :loading="loading"
        :items-per-page-options="[10, 20, 50, 100]"
        :headers="[
          { title: 'Véhicule', key: 'vehicle_id', sortable: false },
          { title: 'Conducteur', key: 'driver_id', sortable: false },
          { title: 'Début', key: 'starts_at' },
          { title: 'Fin prévue', key: 'planned_ends_at' },
          { title: 'Statut', key: 'status' },
          { title: '', key: 'actions', sortable: false },
        ]"
      >
        <template #item.vehicle_id="{ item }"
          ><strong>{{ vehicleName(item.vehicle_id) }}</strong>
          <div class="text-caption">
            {{ item.start_mileage.toLocaleString('fr-FR') }} km
          </div></template
        ><template #item.driver_id="{ item }">{{ driverName(item.driver_id) }}</template
        ><template #item.starts_at="{ item }">{{
          new Date(item.starts_at).toLocaleString('fr-FR')
        }}</template
        ><template #item.planned_ends_at="{ item }">{{
          item.planned_ends_at ? new Date(item.planned_ends_at).toLocaleString('fr-FR') : '—'
        }}</template
        ><template #item.status="{ item }"
          ><v-chip size="small" variant="tonal">{{ item.status }}</v-chip></template
        ><template #item.actions="{ item }"
          ><div class="d-flex justify-end">
            <v-btn
              v-if="item.status !== 'ended'"
              icon="mdi-pencil-outline"
              variant="text"
              aria-label="Modifier l’affectation"
              @click="openEdit(item)"
            /><v-btn
              v-if="item.status === 'active'"
              icon="mdi-flag-checkered"
              color="primary"
              variant="text"
              aria-label="Terminer l’affectation"
              @click="openEnd(item)"
            /></div></template
        ><template #no-data
          ><div class="pa-12 text-center">
            <v-icon size="52">mdi-swap-horizontal</v-icon>
            <h3 class="mt-3">Aucune affectation</h3>
            <p>Modifiez les filtres ou créez une affectation.</p>
          </div></template
        >
      </v-data-table-server></v-card
    >
    <v-dialog v-model="formDialog" max-width="760" persistent
      ><v-card rounded="xl"
        ><v-card-title class="pa-6">{{
          selected ? 'Modifier l’affectation' : 'Nouvelle affectation'
        }}</v-card-title
        ><v-card-text
          ><v-form ref="formRef"
            ><v-row
              ><v-col cols="12" sm="6"
                ><v-select
                  v-model="form.vehicle_id"
                  label="Véhicule *"
                  :items="vehicleItems()"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="6"
                ><v-select
                  v-model="form.driver_id"
                  label="Conducteur *"
                  :items="driverItems()"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field
                  v-model="form.starts_at"
                  type="datetime-local"
                  label="Début *"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field
                  v-model="form.planned_ends_at"
                  type="datetime-local"
                  label="Fin prévue"
                  clearable /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field
                  v-model.number="form.start_mileage"
                  type="number"
                  min="0"
                  label="Kilométrage de départ *"
                  :rules="[required, nonNegative]" /></v-col
              ><v-col cols="12"
                ><v-textarea
                  v-model="form.comment"
                  label="Commentaire"
                  rows="2" /></v-col></v-row></v-form></v-card-text
        ><v-card-actions class="pa-6 pt-0 justify-end"
          ><v-btn :disabled="saving" @click="formDialog = false">Annuler</v-btn
          ><v-btn color="primary" :loading="saving" @click="save"
            >Enregistrer</v-btn
          ></v-card-actions
        ></v-card
      ></v-dialog
    >
    <v-dialog v-model="endDialog" max-width="600" persistent
      ><v-card rounded="xl"
        ><v-card-title class="pa-6">Terminer l’affectation</v-card-title
        ><v-card-text
          ><v-form ref="endFormRef"
            ><v-text-field
              v-model="endForm.ended_at"
              type="datetime-local"
              label="Date de retour *"
              :rules="[required]" /><v-text-field
              v-model.number="endForm.return_mileage"
              type="number"
              min="0"
              label="Kilométrage de retour *"
              :rules="[required, nonNegative]" /><v-textarea
              v-model="endForm.comment"
              label="Commentaire de retour"
              rows="2" /></v-form></v-card-text
        ><v-card-actions class="pa-6 pt-0 justify-end"
          ><v-btn :disabled="ending" @click="endDialog = false">Annuler</v-btn
          ><v-btn color="primary" :loading="ending" @click="finish">Terminer</v-btn></v-card-actions
        ></v-card
      ></v-dialog
    >
  </div>
</template>
