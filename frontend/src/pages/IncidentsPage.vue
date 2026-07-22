<script setup lang="ts">
import axios from 'axios'
import { onBeforeUnmount, onMounted, reactive, shallowRef, watch } from 'vue'
import { http } from '../api/http'
import { useFleetLookups } from '../api/lookups'
import { useRoute } from 'vue-router'
import AttachmentActions from '../components/AttachmentActions.vue'
import type { Incident, Page } from '../types'
type SortItem = { key: string; order?: boolean | 'asc' | 'desc' }
const { vehicles, drivers, loadFleetLookups } = useFleetLookups(),
  route = useRoute(),
  result = shallowRef<Page<Incident>>({ items: [], total: 0, page: 1, page_size: 20 }),
  loading = shallowRef(false),
  saving = shallowRef(false),
  acting = shallowRef(false),
  error = shallowRef(''),
  success = shallowRef(''),
  search = shallowRef(''),
  status = shallowRef<string | null>(
    typeof route.query.status === 'string' ? route.query.status : null,
  ),
  severity = shallowRef<string | null>(null),
  page = shallowRef(1),
  pageSize = shallowRef(20),
  sortBy = shallowRef<SortItem[]>([{ key: 'occurred_at', order: 'desc' }]),
  dialog = shallowRef(false),
  actionDialog = shallowRef<'resolve' | 'close' | 'reopen' | null>(null),
  selected = shallowRef<Incident | null>(null),
  formRef = shallowRef<{ validate: () => Promise<{ valid: boolean }> } | null>(null),
  actionRef = shallowRef<{ validate: () => Promise<{ valid: boolean }> } | null>(null)
const now = () =>
    new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16),
  empty = () => ({
    vehicle_id: null as number | null,
    driver_id: null as number | null,
    occurred_at: now(),
    category: 'accident',
    severity: 'medium',
    description: '',
    location: '',
    estimated_cost: null as number | null,
  }),
  form = reactive(empty()),
  action = reactive({ comment: '', actual_cost: null as number | null })
let controller: AbortController | null = null,
  timer: number | undefined
const required = (v: unknown) =>
    (v !== null && v !== '' && v !== undefined) || 'Champ obligatoire.',
  nonNegative = (v: unknown) =>
    v === null || v === '' || Number(v) >= 0 || 'Valeur positive ou nulle.',
  vehicleItems = () => vehicles.value.map((v) => ({ title: v.registration, value: v.id })),
  driverItems = () =>
    drivers.value.map((d) => ({ title: `${d.first_name} ${d.last_name}`, value: d.id })),
  vehicleName = (id: number) => vehicles.value.find((v) => v.id === id)?.registration ?? `#${id}`
const severityItems = [
    { title: 'Faible', value: 'low' },
    { title: 'Moyenne', value: 'medium' },
    { title: 'Élevée', value: 'high' },
    { title: 'Critique', value: 'critical' },
  ],
  statusItems = [
    { title: 'Déclaré', value: 'reported' },
    { title: 'En investigation', value: 'investigating' },
    { title: 'Résolu', value: 'resolved' },
    { title: 'Clos', value: 'closed' },
  ],
  categoryLabel: Record<string, string> = {
    accident: 'Accident',
    damage: 'Dommage',
    breakdown: 'Panne',
    theft: 'Vol',
  }
const labelFor = (items: { title: string; value: string }[], value: string) =>
  items.find((item) => item.value === value)?.title ?? value
async function load() {
  controller?.abort()
  const c = new AbortController()
  controller = c
  loading.value = true
  error.value = ''
  try {
    const s = sortBy.value[0]
    result.value = (
      await http.get<Page<Incident>>('/incidents', {
        params: {
          page: page.value,
          page_size: pageSize.value,
          search: search.value.trim() || undefined,
          status: status.value || undefined,
          severity: severity.value || undefined,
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
async function open(item?: Incident) {
  selected.value = item ?? null
  Object.assign(
    form,
    item
      ? {
          ...item,
          occurred_at: item.occurred_at.slice(0, 16),
          location: item.location ?? '',
          estimated_cost: item.estimated_cost ? Number(item.estimated_cost) : null,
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
      occurred_at: new Date(form.occurred_at).toISOString(),
      location: form.location || null,
    }
    if (selected.value) await http.put(`/incidents/${selected.value.id}`, payload)
    else await http.post('/incidents', payload)
    dialog.value = false
    success.value = 'Incident enregistré.'
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Enregistrement impossible.'
  } finally {
    saving.value = false
  }
}
async function investigate(item: Incident) {
  acting.value = true
  try {
    await http.post(`/incidents/${item.id}/investigate`)
    success.value = 'Investigation démarrée.'
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Action impossible.'
  } finally {
    acting.value = false
  }
}
function openAction(item: Incident, kind: 'resolve' | 'close' | 'reopen') {
  selected.value = item
  action.comment = ''
  action.actual_cost = null
  actionDialog.value = kind
}
async function submitAction() {
  if (!selected.value || !(await actionRef.value?.validate())?.valid) return
  acting.value = true
  try {
    if (actionDialog.value === 'resolve')
      await http.post(`/incidents/${selected.value.id}/resolve`, {
        comment: action.comment,
        actual_cost: action.actual_cost,
      })
    else await http.post(`/incidents/${selected.value.id}/${actionDialog.value}`)
    success.value = 'Statut de l’incident mis à jour.'
    actionDialog.value = null
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Action impossible.'
  } finally {
    acting.value = false
  }
}
watch(search, schedule)
watch([status, severity], () => {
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
        <div class="eyebrow">Sécurité</div>
        <h1 class="font-heading text-h3">Incidents</h1>
        <p>
          {{ result.total }} incident{{ result.total > 1 ? 's' : '' }} trouvé{{
            result.total > 1 ? 's' : ''
          }}.
        </p>
      </div>
      <v-btn color="primary" prepend-icon="mdi-plus" @click="open()">Déclarer un incident</v-btn>
    </div>
    <v-alert v-if="success" type="success" closable class="mb-4" @click:close="success = ''">{{
      success
    }}</v-alert
    ><v-alert v-if="error" type="error" class="mb-4"
      >{{ error }}<template #append><v-btn @click="load">Réessayer</v-btn></template></v-alert
    ><v-card class="fleet-card"
      ><v-card-text class="d-flex ga-3 flex-wrap"
        ><v-text-field
          v-model="search"
          label="Description ou lieu"
          clearable
          hide-details /><v-select
          v-model="severity"
          :items="severityItems"
          label="Sévérité"
          clearable
          hide-details /><v-select
          v-model="status"
          :items="statusItems"
          label="Statut"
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
          { title: 'Incident', key: 'occurred_at' },
          { title: 'Véhicule', key: 'vehicle_id', sortable: false },
          { title: 'Sévérité', key: 'severity' },
          { title: 'Statut', key: 'status' },
          { title: '', key: 'actions', sortable: false },
        ]"
        ><template #item.occurred_at="{ item }"
          ><strong>{{ categoryLabel[item.category] ?? item.category }}</strong>
          <div>
            {{ new Date(item.occurred_at).toLocaleString('fr-FR') }} · {{ item.description }}
          </div></template
        ><template #item.vehicle_id="{ item }">{{ vehicleName(item.vehicle_id) }}</template
        ><template #item.severity="{ item }"
          ><v-chip size="small">{{ labelFor(severityItems, item.severity) }}</v-chip></template
        ><template #item.status="{ item }"
          ><v-chip size="small" variant="tonal">{{
            labelFor(statusItems, item.status)
          }}</v-chip></template
        ><template #item.actions="{ item }"
          ><AttachmentActions
            :item-id="item.id"
            :has-file="item.has_attachment"
            base-path="/incidents"
            endpoint="attachment"
            filename="piece-jointe-incident"
            label="la pièce jointe"
            @changed="load" /><v-btn
            v-if="['reported', 'investigating'].includes(item.status)"
            icon="mdi-pencil"
            variant="text"
            aria-label="Modifier l’incident"
            @click="open(item)" /><v-btn
            v-if="item.status === 'reported'"
            icon="mdi-magnify"
            variant="text"
            aria-label="Démarrer l’investigation"
            @click="investigate(item)" /><v-btn
            v-if="item.status === 'investigating'"
            icon="mdi-check"
            color="success"
            variant="text"
            aria-label="Résoudre l’incident"
            @click="openAction(item, 'resolve')" /><v-btn
            v-if="item.status === 'resolved'"
            icon="mdi-lock"
            variant="text"
            aria-label="Clore l’incident"
            @click="openAction(item, 'close')" /><v-btn
            v-if="['resolved', 'closed'].includes(item.status)"
            icon="mdi-lock-open"
            variant="text"
            aria-label="Rouvrir l’incident"
            @click="openAction(item, 'reopen')" /></template
        ><template #no-data
          ><div class="pa-12 text-center">Aucun incident.</div></template
        ></v-data-table-server
      ></v-card
    ><v-dialog v-model="dialog" max-width="800" persistent
      ><v-card
        ><v-card-title class="pa-6"
          >{{ selected ? 'Modifier' : 'Déclarer' }} un incident</v-card-title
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
                  v-model="form.occurred_at"
                  type="datetime-local"
                  label="Date *"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="3"
                ><v-text-field
                  v-model="form.category"
                  label="Catégorie *"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="3"
                ><v-select
                  v-model="form.severity"
                  :items="severityItems"
                  label="Sévérité *" /></v-col
              ><v-col cols="12"
                ><v-textarea
                  v-model="form.description"
                  label="Description *"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="6"><v-text-field v-model="form.location" label="Lieu" /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field
                  v-model.number="form.estimated_cost"
                  type="number"
                  min="0"
                  label="Coût estimé"
                  :rules="[nonNegative]" /></v-col></v-row></v-form></v-card-text
        ><v-card-actions class="pa-6 justify-end"
          ><v-btn @click="dialog = false">Annuler</v-btn
          ><v-btn color="primary" :loading="saving" @click="save"
            >Enregistrer</v-btn
          ></v-card-actions
        ></v-card
      ></v-dialog
    ><v-dialog
      :model-value="!!actionDialog"
      max-width="560"
      @update:model-value="
        (v) => {
          if (!v) actionDialog = null
        }
      "
      ><v-card
        ><v-card-title class="pa-6">Mettre à jour l’incident</v-card-title
        ><v-card-text
          ><v-form ref="actionRef"
            ><v-textarea
              v-if="actionDialog === 'resolve'"
              v-model="action.comment"
              label="Commentaire de résolution *"
              :rules="[required]"
            /><v-text-field
              v-if="actionDialog === 'resolve'"
              v-model.number="action.actual_cost"
              type="number"
              min="0"
              label="Coût réel"
              :rules="[nonNegative]"
            />
            <p v-else>Confirmer cette transition de statut ?</p></v-form
          ></v-card-text
        ><v-card-actions class="pa-6 justify-end"
          ><v-btn @click="actionDialog = null">Annuler</v-btn
          ><v-btn color="primary" :loading="acting" @click="submitAction"
            >Confirmer</v-btn
          ></v-card-actions
        ></v-card
      ></v-dialog
    >
  </div>
</template>
