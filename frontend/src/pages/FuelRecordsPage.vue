<script setup lang="ts">
import axios from 'axios'
import { computed, onBeforeUnmount, onMounted, reactive, shallowRef, watch } from 'vue'
import { http } from '../api/http'
import { useFleetLookups } from '../api/lookups'
import AttachmentActions from '../components/AttachmentActions.vue'
import type { FuelRecord, Page } from '../types'
type SortItem = { key: string; order?: boolean | 'asc' | 'desc' }
const { vehicles, drivers, loadFleetLookups } = useFleetLookups(),
  result = shallowRef<Page<FuelRecord>>({ items: [], total: 0, page: 1, page_size: 20 }),
  loading = shallowRef(false),
  saving = shallowRef(false),
  error = shallowRef(''),
  success = shallowRef(''),
  search = shallowRef(''),
  vehicleFilter = shallowRef<number | null>(null),
  page = shallowRef(1),
  pageSize = shallowRef(20),
  sortBy = shallowRef<SortItem[]>([{ key: 'filled_at', order: 'desc' }]),
  dialog = shallowRef(false),
  selected = shallowRef<FuelRecord | null>(null),
  formRef = shallowRef<{ validate: () => Promise<{ valid: boolean }> } | null>(null)
const now = () =>
    new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16),
  empty = () => ({
    vehicle_id: null as number | null,
    driver_id: null as number | null,
    filled_at: now(),
    mileage: 0,
    liters: 0,
    price_per_liter: 0,
    fuel_type: 'diesel',
    station: '',
    is_full: true,
    comment: '',
  }),
  form = reactive(empty()),
  preview = computed(() => Math.round(form.liters * form.price_per_liter * 100) / 100)
let controller: AbortController | null = null,
  timer: number | undefined
const required = (v: unknown) =>
    (v !== null && v !== '' && v !== undefined) || 'Champ obligatoire.',
  positive = (v: unknown) => Number(v) > 0 || 'Valeur strictement positive.',
  nonNegative = (v: unknown) => Number(v) >= 0 || 'Valeur positive ou nulle.'
const vehicleItems = () => vehicles.value.map((v) => ({ title: v.registration, value: v.id })),
  driverItems = () =>
    drivers.value.map((d) => ({ title: `${d.first_name} ${d.last_name}`, value: d.id })),
  vehicleName = (id: number) => vehicles.value.find((v) => v.id === id)?.registration ?? `#${id}`
async function load() {
  controller?.abort()
  const c = new AbortController()
  controller = c
  loading.value = true
  error.value = ''
  try {
    const s = sortBy.value[0]
    result.value = (
      await http.get<Page<FuelRecord>>('/fuel-records', {
        params: {
          page: page.value,
          page_size: pageSize.value,
          search: search.value.trim() || undefined,
          vehicle_id: vehicleFilter.value || undefined,
          sort_by: s?.key,
          sort_dir: s?.order === 'desc' ? 'desc' : 'asc',
        },
        signal: c.signal,
      })
    ).data
  } catch (e) {
    if (!axios.isCancel(e)) error.value = e instanceof Error ? e.message : 'Chargement impossible.'
  } finally {
    if (controller === c) loading.value = false
  }
}
function schedule() {
  if (timer) clearTimeout(timer)
  timer = window.setTimeout(() => {
    page.value = 1
    void load()
  }, 300)
}
async function open(item?: FuelRecord) {
  selected.value = item ?? null
  Object.assign(
    form,
    item
      ? {
          ...item,
          filled_at: item.filled_at.slice(0, 16),
          liters: Number(item.liters),
          price_per_liter: Number(item.price_per_liter),
          station: item.station ?? '',
          comment: item.comment ?? '',
        }
      : empty(),
  )
  dialog.value = true
  await loadFleetLookups()
}
async function save() {
  if (!(await formRef.value?.validate())?.valid) return
  saving.value = true
  error.value = ''
  try {
    const payload = {
      ...form,
      filled_at: new Date(form.filled_at).toISOString(),
      station: form.station || null,
      comment: form.comment || null,
    }
    if (selected.value) await http.put(`/fuel-records/${selected.value.id}`, payload)
    else await http.post('/fuel-records', payload)
    dialog.value = false
    success.value = 'Plein enregistré.'
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Enregistrement impossible.'
  } finally {
    saving.value = false
  }
}
watch(search, schedule)
watch(vehicleFilter, () => {
  if (page.value === 1) void load()
  else page.value = 1
})
watch([page, pageSize, sortBy], load, { deep: true })
onMounted(() => void Promise.allSettled([load(), loadFleetLookups()]))
onBeforeUnmount(() => {
  if (timer) clearTimeout(timer)
  controller?.abort()
})
</script>
<template>
  <div>
    <div class="d-flex flex-wrap justify-space-between align-end mb-7 ga-4">
      <div>
        <div class="eyebrow">Consommation</div>
        <h1 class="font-heading text-h3">Carburant</h1>
        <p>
          {{ result.total }} plein{{ result.total > 1 ? 's' : '' }} trouvé{{
            result.total > 1 ? 's' : ''
          }}.
        </p>
      </div>
      <v-btn color="primary" prepend-icon="mdi-plus" @click="open()">Saisir un plein</v-btn>
    </div>
    <v-alert v-if="success" type="success" closable class="mb-4" @click:close="success = ''">{{
      success
    }}</v-alert
    ><v-alert v-if="error" type="error" class="mb-4"
      >{{ error }}<template #append><v-btn @click="load">Réessayer</v-btn></template></v-alert
    ><v-card class="fleet-card"
      ><v-card-text class="d-flex ga-3 flex-wrap"
        ><v-text-field v-model="search" label="Station" clearable hide-details /><v-select
          v-model="vehicleFilter"
          :items="vehicleItems()"
          label="Véhicule"
          clearable
          hide-details /></v-card-text
      ><v-data-table-server
        v-model:page="page"
        v-model:items-per-page="pageSize"
        v-model:sort-by="sortBy"
        :items="result.items"
        :items-length="result.total"
        :loading="loading"
        :headers="[
          { title: 'Véhicule', key: 'vehicle_id', sortable: false },
          { title: 'Date', key: 'filled_at' },
          { title: 'Kilométrage', key: 'mileage' },
          { title: 'Volume', key: 'liters', sortable: false },
          { title: 'Total', key: 'total_cost' },
          { title: '', key: 'actions', sortable: false },
        ]"
        ><template #item.vehicle_id="{ item }"
          ><strong>{{ vehicleName(item.vehicle_id) }}</strong>
          <div>{{ item.station ?? '—' }}</div></template
        ><template #item.filled_at="{ item }">{{
          new Date(item.filled_at).toLocaleString('fr-FR')
        }}</template
        ><template #item.mileage="{ item }">{{ item.mileage.toLocaleString('fr-FR') }} km</template
        ><template #item.liters="{ item }"
          >{{ Number(item.liters).toLocaleString('fr-FR') }} L</template
        ><template #item.total_cost="{ item }">{{
          Number(item.total_cost).toLocaleString('fr-FR', { style: 'currency', currency: 'EUR' })
        }}</template
        ><template #item.actions="{ item }"
          ><AttachmentActions
            :item-id="item.id"
            :has-file="item.has_receipt"
            base-path="/fuel-records"
            endpoint="receipt"
            filename="justificatif-carburant"
            label="le justificatif"
            @changed="load" /><v-btn
            icon="mdi-pencil"
            variant="text"
            aria-label="Modifier"
            @click="open(item)" /></template
        ><template #no-data
          ><div class="pa-12 text-center">Aucun plein enregistré.</div></template
        ></v-data-table-server
      ></v-card
    ><v-dialog v-model="dialog" max-width="800" persistent
      ><v-card
        ><v-card-title class="pa-6">{{ selected ? 'Modifier' : 'Saisir' }} un plein</v-card-title
        ><v-card-text
          ><v-form ref="formRef"
            ><v-row
              ><v-col cols="12" sm="6"
                ><v-select
                  v-model="form.vehicle_id"
                  :items="vehicleItems()"
                  label="Véhicule *"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="6"
                ><v-select
                  v-model="form.driver_id"
                  :items="driverItems()"
                  label="Conducteur"
                  clearable /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field
                  v-model="form.filled_at"
                  type="datetime-local"
                  label="Date *"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field
                  v-model.number="form.mileage"
                  type="number"
                  min="0"
                  label="Kilométrage *"
                  :rules="[required, nonNegative]" /></v-col
              ><v-col cols="12" sm="4"
                ><v-text-field
                  v-model.number="form.liters"
                  type="number"
                  min="0.001"
                  step="0.001"
                  label="Litres *"
                  :rules="[required, positive]" /></v-col
              ><v-col cols="12" sm="4"
                ><v-text-field
                  v-model.number="form.price_per_liter"
                  type="number"
                  min="0"
                  step="0.001"
                  label="Prix/L *"
                  :rules="[required, nonNegative]" /></v-col
              ><v-col cols="12" sm="4"
                ><v-text-field
                  :model-value="preview.toFixed(2)"
                  label="Total estimé"
                  suffix="€"
                  readonly
                  hint="Recalculé par le serveur"
                  persistent-hint /></v-col
              ><v-col cols="12" sm="6"
                ><v-select
                  v-model="form.fuel_type"
                  :items="['diesel', 'petrol', 'electricity', 'lpg']"
                  label="Énergie *" /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field v-model="form.station" label="Station" /></v-col
              ><v-col cols="12"
                ><v-checkbox v-model="form.is_full" label="Plein complet" /><v-textarea
                  v-model="form.comment"
                  label="Commentaire" /></v-col></v-row></v-form></v-card-text
        ><v-card-actions class="pa-6 justify-end"
          ><v-btn @click="dialog = false">Annuler</v-btn
          ><v-btn color="primary" :loading="saving" @click="save"
            >Enregistrer</v-btn
          ></v-card-actions
        ></v-card
      ></v-dialog
    >
  </div>
</template>
