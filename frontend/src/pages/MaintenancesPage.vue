<script setup lang="ts">
import axios from 'axios'
import { onBeforeUnmount, onMounted, reactive, shallowRef, watch } from 'vue'
import { http } from '../api/http'
import type { Maintenance, MaintenanceType, Page, Vehicle } from '../types'
type SortItem = { key: string; order?: boolean | 'asc' | 'desc' }
const result = shallowRef<Page<Maintenance>>({ items: [], total: 0, page: 1, page_size: 20 }),
  vehicles = shallowRef<Vehicle[]>([]),
  types = shallowRef<MaintenanceType[]>([])
const loading = shallowRef(false),
  saving = shallowRef(false),
  acting = shallowRef(false),
  error = shallowRef(''),
  success = shallowRef('')
const search = shallowRef(''),
  status = shallowRef<string | null>(null),
  vehicleFilter = shallowRef<number | null>(null),
  page = shallowRef(1),
  pageSize = shallowRef(20),
  sortBy = shallowRef<SortItem[]>([{ key: 'planned_date', order: 'asc' }])
const formDialog = shallowRef(false),
  actionDialog = shallowRef<'complete' | 'cancel' | null>(null),
  selected = shallowRef<Maintenance | null>(null)
const formRef = shallowRef<{ validate: () => Promise<{ valid: boolean }> } | null>(null),
  actionRef = shallowRef<{ validate: () => Promise<{ valid: boolean }> } | null>(null)
const empty = () => ({
  vehicle_id: null as number | null,
  maintenance_type_id: null as number | null,
  planned_date: null as string | null,
  planned_mileage: null as number | null,
  provider: '',
  description: '',
  comment: '',
})
const form = reactive(empty()),
  complete = reactive({
    completed_date: new Date().toISOString().slice(0, 10),
    intervention_mileage: null as number | null,
    cost: null as number | null,
    invoice_reference: '',
    comment: '',
  }),
  cancel = reactive({ comment: '' })
let controller: AbortController | null = null,
  timer: number | undefined,
  lookupsPromise: Promise<void> | null = null
const required = (v: unknown) =>
  (v !== null && v !== '' && v !== undefined) || 'Ce champ est obligatoire.'
const nonNegative = (v: unknown) =>
  v === null ||
  v === '' ||
  (Number(v) >= 0 && Number.isFinite(Number(v))) ||
  'La valeur doit être positive ou nulle.'
const statusLabel: Record<string, string> = {
  planned: 'Planifié',
  in_progress: 'En cours',
  completed: 'Terminé',
  cancelled: 'Annulé',
}
const vehicleItems = () =>
    vehicles.value.map((v) => ({
      title: `${v.registration} · ${v.brand} ${v.model}`,
      value: v.id,
    })),
  typeItems = () => types.value.map((t) => ({ title: t.name, value: t.id }))
const vehicleName = (id: number) =>
    vehicles.value.find((v) => v.id === id)?.registration ?? `Véhicule #${id}`,
  typeName = (id: number) => types.value.find((t) => t.id === id)?.name ?? `Type #${id}`
async function loadLookups() {
  if (vehicles.value.length && types.value.length) return
  if (lookupsPromise) return lookupsPromise
  lookupsPromise = Promise.all([
    http.get<Page<Vehicle>>('/vehicles', { params: { page_size: 100 } }),
    http.get<MaintenanceType[]>('/maintenances/types'),
  ])
    .then(([v, t]) => {
      vehicles.value = v.data.items
      types.value = t.data
    })
    .finally(() => {
      lookupsPromise = null
    })
  return lookupsPromise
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
      await http.get<Page<Maintenance>>('/maintenances', {
        params: {
          page: page.value,
          page_size: pageSize.value,
          search: search.value.trim() || undefined,
          status: status.value || undefined,
          vehicle_id: vehicleFilter.value || undefined,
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
function schedule() {
  if (timer) clearTimeout(timer)
  timer = window.setTimeout(() => {
    page.value = 1
    void load()
  }, 300)
}
async function openCreate() {
  selected.value = null
  Object.assign(form, empty())
  formDialog.value = true
  try {
    await loadLookups()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Référentiels indisponibles.'
    formDialog.value = false
  }
}
async function openEdit(item: Maintenance) {
  selected.value = item
  Object.assign(form, { ...item, provider: item.provider ?? '', comment: item.comment ?? '' })
  formDialog.value = true
  await loadLookups()
}
async function save() {
  if (!(await formRef.value?.validate())?.valid) return
  if (!form.planned_date && form.planned_mileage === null) {
    error.value = 'Renseignez une date ou un kilométrage planifié.'
    return
  }
  saving.value = true
  error.value = ''
  success.value = ''
  try {
    const payload = { ...form, provider: form.provider || null, comment: form.comment || null }
    if (selected.value) await http.put(`/maintenances/${selected.value.id}`, payload)
    else await http.post('/maintenances', payload)
    formDialog.value = false
    success.value = selected.value ? 'Entretien modifié.' : 'Entretien planifié.'
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Enregistrement impossible.'
  } finally {
    saving.value = false
  }
}
async function start(item: Maintenance) {
  acting.value = true
  error.value = ''
  success.value = ''
  try {
    await http.post(`/maintenances/${item.id}/start`)
    success.value = 'Entretien démarré.'
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Action impossible.'
  } finally {
    acting.value = false
  }
}
function openAction(item: Maintenance, kind: 'complete' | 'cancel') {
  selected.value = item
  actionDialog.value = kind
  Object.assign(complete, {
    completed_date: new Date().toISOString().slice(0, 10),
    intervention_mileage: item.planned_mileage,
    cost: null,
    invoice_reference: '',
    comment: '',
  })
  cancel.comment = ''
}
async function submitAction() {
  if (!selected.value || !(await actionRef.value?.validate())?.valid) return
  acting.value = true
  error.value = ''
  success.value = ''
  try {
    if (actionDialog.value === 'complete')
      await http.post(`/maintenances/${selected.value.id}/complete`, {
        ...complete,
        invoice_reference: complete.invoice_reference || null,
        comment: complete.comment || null,
      })
    else
      await http.post(`/maintenances/${selected.value.id}/cancel`, {
        comment: cancel.comment || null,
      })
    success.value = actionDialog.value === 'complete' ? 'Entretien terminé.' : 'Entretien annulé.'
    actionDialog.value = null
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Action impossible.'
  } finally {
    acting.value = false
  }
}
watch(search, schedule)
watch([status, vehicleFilter], () => {
  if (page.value === 1) void load()
  else page.value = 1
})
watch([page, pageSize, sortBy], load, { deep: true })
onMounted(() => {
  void Promise.allSettled([load(), loadLookups()])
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
        <div class="eyebrow mb-2">Disponibilité du parc</div>
        <h1 class="font-heading text-h3">Entretiens</h1>
        <p class="text-medium-emphasis mt-2">
          {{ result.total }} intervention{{ result.total > 1 ? 's' : '' }} trouvée{{
            result.total > 1 ? 's' : ''
          }}.
        </p>
      </div>
      <v-btn color="primary" prepend-icon="mdi-plus" @click="openCreate"
        >Planifier un entretien</v-btn
      >
    </div>
    <v-alert v-if="success" type="success" closable class="mb-4" @click:close="success = ''">{{
      success
    }}</v-alert
    ><v-alert v-if="error" type="error" variant="tonal" class="mb-4"
      >{{ error
      }}<template #append><v-btn variant="text" @click="load">Réessayer</v-btn></template></v-alert
    >
    <v-card class="fleet-card" rounded="xl"
      ><v-card-text class="d-flex ga-3 flex-wrap"
        ><v-text-field
          v-model="search"
          label="Véhicule, prestataire ou description"
          prepend-inner-icon="mdi-magnify"
          maxlength="100"
          clearable
          hide-details
          style="min-width: 280px" /><v-select
          v-model="status"
          label="Statut"
          :items="[
            { title: 'Planifié', value: 'planned' },
            { title: 'En cours', value: 'in_progress' },
            { title: 'Terminé', value: 'completed' },
            { title: 'Annulé', value: 'cancelled' },
          ]"
          clearable
          hide-details
          style="min-width: 180px" /><v-select
          v-model="vehicleFilter"
          label="Véhicule"
          :items="vehicleItems()"
          clearable
          hide-details
          style="min-width: 220px"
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
          { title: 'Entretien', key: 'maintenance_type_id', sortable: false },
          { title: 'Échéance', key: 'planned_date' },
          { title: 'Statut', key: 'status' },
          { title: 'Prestataire', key: 'provider' },
          { title: '', key: 'actions', sortable: false },
        ]"
      >
        <template #item.vehicle_id="{ item }"
          ><strong>{{ vehicleName(item.vehicle_id) }}</strong>
          <div class="text-caption">
            {{ item.planned_mileage?.toLocaleString('fr-FR') ?? '—' }} km
          </div></template
        ><template #item.maintenance_type_id="{ item }"
          >{{ typeName(item.maintenance_type_id) }}
          <div class="text-caption text-medium-emphasis">{{ item.description }}</div></template
        ><template #item.planned_date="{ item }">{{
          item.planned_date ? new Date(item.planned_date).toLocaleDateString('fr-FR') : '—'
        }}</template
        ><template #item.status="{ item }"
          ><v-chip size="small" variant="tonal">{{
            statusLabel[item.status] ?? item.status
          }}</v-chip></template
        ><template #item.actions="{ item }"
          ><div class="d-flex justify-end">
            <v-btn
              v-if="item.status === 'planned'"
              icon="mdi-pencil-outline"
              variant="text"
              aria-label="Modifier"
              @click="openEdit(item)"
            /><v-btn
              v-if="item.status === 'planned'"
              icon="mdi-play"
              variant="text"
              color="primary"
              :loading="acting"
              aria-label="Démarrer"
              @click="start(item)"
            /><v-btn
              v-if="item.status === 'in_progress'"
              icon="mdi-check"
              variant="text"
              color="success"
              aria-label="Terminer"
              @click="openAction(item, 'complete')"
            /><v-btn
              v-if="['planned', 'in_progress'].includes(item.status)"
              icon="mdi-cancel"
              variant="text"
              color="error"
              aria-label="Annuler"
              @click="openAction(item, 'cancel')"
            /></div></template
        ><template #no-data
          ><div class="pa-12 text-center">
            <v-icon size="52">mdi-wrench-clock</v-icon>
            <h3 class="mt-3">Aucun entretien</h3>
            <p>Modifiez les filtres ou planifiez une intervention.</p>
          </div></template
        ></v-data-table-server
      ></v-card
    >
    <v-dialog v-model="formDialog" max-width="820" persistent
      ><v-card rounded="xl"
        ><v-card-title class="pa-6">{{
          selected ? 'Modifier l’entretien' : 'Planifier un entretien'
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
                  v-model="form.maintenance_type_id"
                  label="Type *"
                  :items="typeItems()"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field v-model="form.planned_date" type="date" label="Date prévue" /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field
                  v-model.number="form.planned_mileage"
                  type="number"
                  min="0"
                  label="Kilométrage prévu"
                  :rules="[nonNegative]" /></v-col
              ><v-col cols="12"
                ><v-text-field v-model="form.provider" label="Prestataire" maxlength="150" /></v-col
              ><v-col cols="12"
                ><v-textarea
                  v-model="form.description"
                  label="Description *"
                  :rules="[required]" /></v-col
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
    <v-dialog
      :model-value="!!actionDialog"
      max-width="650"
      persistent
      @update:model-value="
        (v) => {
          if (!v) actionDialog = null
        }
      "
      ><v-card rounded="xl"
        ><v-card-title class="pa-6">{{
          actionDialog === 'complete' ? 'Terminer l’entretien' : 'Annuler l’entretien'
        }}</v-card-title
        ><v-card-text
          ><v-form ref="actionRef"
            ><template v-if="actionDialog === 'complete'"
              ><v-row
                ><v-col cols="12" sm="6"
                  ><v-text-field
                    v-model="complete.completed_date"
                    type="date"
                    label="Date de réalisation *"
                    :rules="[required]" /></v-col
                ><v-col cols="12" sm="6"
                  ><v-text-field
                    v-model.number="complete.intervention_mileage"
                    type="number"
                    min="0"
                    label="Kilométrage *"
                    :rules="[required, nonNegative]" /></v-col
                ><v-col cols="12" sm="6"
                  ><v-text-field
                    v-model.number="complete.cost"
                    type="number"
                    min="0"
                    step="0.01"
                    label="Coût"
                    :rules="[nonNegative]" /></v-col
                ><v-col cols="12" sm="6"
                  ><v-text-field
                    v-model="complete.invoice_reference"
                    label="Référence facture"
                    maxlength="100" /></v-col
                ><v-col cols="12"
                  ><v-textarea
                    v-model="complete.comment"
                    label="Compte rendu" /></v-col></v-row></template
            ><v-textarea
              v-else
              v-model="cancel.comment"
              label="Motif d’annulation"
              :rules="[required]" /></v-form></v-card-text
        ><v-card-actions class="pa-6 pt-0 justify-end"
          ><v-btn :disabled="acting" @click="actionDialog = null">Retour</v-btn
          ><v-btn
            :color="actionDialog === 'cancel' ? 'error' : 'success'"
            :loading="acting"
            @click="submitAction"
            >Confirmer</v-btn
          ></v-card-actions
        ></v-card
      ></v-dialog
    >
  </div>
</template>
