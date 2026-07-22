<script setup lang="ts">
import axios from 'axios'
import { computed, onBeforeUnmount, onMounted, reactive, shallowRef, watch } from 'vue'
import { http } from '../api/http'
import { useFleetLookups } from '../api/lookups'
import AttachmentActions from '../components/AttachmentActions.vue'
import type { Expense, Page } from '../types'
type SortItem = { key: string; order?: boolean | 'asc' | 'desc' }
const { vehicles, loadVehicles } = useFleetLookups(),
  result = shallowRef<Page<Expense>>({ items: [], total: 0, page: 1, page_size: 20 }),
  loading = shallowRef(false),
  saving = shallowRef(false),
  acting = shallowRef(false),
  error = shallowRef(''),
  success = shallowRef(''),
  search = shallowRef(''),
  category = shallowRef<string | null>(null),
  vehicleFilter = shallowRef<number | null>(null),
  includeVoided = shallowRef(false),
  page = shallowRef(1),
  pageSize = shallowRef(20),
  sortBy = shallowRef<SortItem[]>([{ key: 'expense_date', order: 'desc' }]),
  dialog = shallowRef(false),
  voidDialog = shallowRef(false),
  selected = shallowRef<Expense | null>(null),
  formRef = shallowRef<{ validate: () => Promise<{ valid: boolean }> } | null>(null)
const empty = () => ({
    vehicle_id: null as number | null,
    category: 'maintenance',
    expense_date: new Date().toISOString().slice(0, 10),
    amount_excl_tax: 0,
    tax: 0,
    supplier: '',
    reference: '',
    comment: '',
  }),
  form = reactive(empty()),
  preview = computed(() => Math.round((form.amount_excl_tax + form.tax) * 100) / 100),
  pageTotal = computed(() =>
    result.value.items.reduce((sum, e) => sum + Number(e.amount_incl_tax), 0),
  )
let controller: AbortController | null = null,
  timer: number | undefined
const required = (v: unknown) =>
    (v !== null && v !== '' && v !== undefined) || 'Champ obligatoire.',
  nonNegative = (v: unknown) => Number(v) >= 0 || 'Valeur positive ou nulle.',
  vehicleItems = () => vehicles.value.map((v) => ({ title: v.registration, value: v.id })),
  vehicleName = (id: number) => vehicles.value.find((v) => v.id === id)?.registration ?? `#${id}`
const categoryLabel: Record<string, string> = {
  fuel: 'Carburant',
  maintenance: 'Entretien',
  incident: 'Incident',
  toll: 'Péage',
  insurance: 'Assurance',
  other: 'Autre',
}
async function load() {
  controller?.abort()
  const c = new AbortController()
  controller = c
  loading.value = true
  error.value = ''
  try {
    const s = sortBy.value[0]
    result.value = (
      await http.get<Page<Expense>>('/expenses', {
        params: {
          page: page.value,
          page_size: pageSize.value,
          search: search.value.trim() || undefined,
          category: category.value || undefined,
          vehicle_id: vehicleFilter.value || undefined,
          include_voided: includeVoided.value,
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
async function open(item?: Expense) {
  selected.value = item ?? null
  Object.assign(
    form,
    item
      ? {
          ...item,
          amount_excl_tax: Number(item.amount_excl_tax),
          tax: Number(item.tax),
          supplier: item.supplier ?? '',
          reference: item.reference ?? '',
          comment: item.comment ?? '',
        }
      : empty(),
  )
  dialog.value = true
  await loadVehicles()
}
function confirmVoid(expense: Expense) {
  selected.value = expense
  voidDialog.value = true
}
async function save() {
  if (!(await formRef.value?.validate())?.valid) return
  saving.value = true
  error.value = ''
  try {
    const payload = {
      ...form,
      supplier: form.supplier || null,
      reference: form.reference || null,
      comment: form.comment || null,
    }
    if (selected.value) await http.put(`/expenses/${selected.value.id}`, payload)
    else await http.post('/expenses', payload)
    dialog.value = false
    success.value = 'Dépense enregistrée.'
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Enregistrement impossible.'
  } finally {
    saving.value = false
  }
}
async function voidExpense() {
  if (!selected.value) return
  acting.value = true
  try {
    await http.post(`/expenses/${selected.value.id}/void`)
    voidDialog.value = false
    success.value = 'Dépense annulée.'
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Annulation impossible.'
  } finally {
    acting.value = false
  }
}
watch(search, schedule)
watch([category, vehicleFilter, includeVoided], () => {
  if (page.value === 1) void load()
  else page.value = 1
})
watch([page, pageSize, sortBy], load, { deep: true })
onMounted(() => void Promise.allSettled([load(), loadVehicles()]))
onBeforeUnmount(() => {
  if (timer) clearTimeout(timer)
  controller?.abort()
})
</script>
<template>
  <div>
    <div class="d-flex flex-wrap justify-space-between align-end mb-7 ga-4">
      <div>
        <div class="eyebrow">Pilotage financier</div>
        <h1 class="font-heading text-h3">Coûts</h1>
        <p>
          {{ result.total }} dépense{{ result.total > 1 ? 's' : '' }} ·
          {{ pageTotal.toLocaleString('fr-FR', { style: 'currency', currency: 'EUR' }) }} sur cette
          page.
        </p>
      </div>
      <v-btn color="primary" prepend-icon="mdi-plus" @click="open()">Ajouter une dépense</v-btn>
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
          label="Fournisseur ou référence"
          clearable
          hide-details /><v-text-field
          v-model="category"
          label="Catégorie"
          clearable
          hide-details /><v-select
          v-model="vehicleFilter"
          :items="vehicleItems()"
          label="Véhicule"
          clearable
          hide-details /><v-checkbox
          v-model="includeVoided"
          label="Inclure annulées"
          hide-details /></v-card-text
      ><v-data-table-server
        v-model:page="page"
        v-model:items-per-page="pageSize"
        v-model:sort-by="sortBy"
        :items="result.items"
        :items-length="result.total"
        :loading="loading"
        :headers="[
          { title: 'Date', key: 'expense_date' },
          { title: 'Véhicule', key: 'vehicle_id', sortable: false },
          { title: 'Catégorie', key: 'category', sortable: false },
          { title: 'Fournisseur', key: 'supplier', sortable: false },
          { title: 'Total TTC', key: 'amount_incl_tax' },
          { title: '', key: 'actions', sortable: false },
        ]"
        ><template #item.vehicle_id="{ item }">{{ vehicleName(item.vehicle_id) }}</template
        ><template #item.category="{ item }">{{
          categoryLabel[item.category] ?? item.category
        }}</template
        ><template #item.amount_incl_tax="{ item }"
          ><strong>{{
            Number(item.amount_incl_tax).toLocaleString('fr-FR', {
              style: 'currency',
              currency: 'EUR',
            })
          }}</strong></template
        ><template #item.actions="{ item }"
          ><AttachmentActions
            :item-id="item.id"
            :has-file="item.has_attachment"
            base-path="/expenses"
            endpoint="attachment"
            filename="justificatif-depense"
            label="le justificatif"
            @changed="load" /><v-btn
            v-if="item.status !== 'voided'"
            icon="mdi-pencil"
            variant="text"
            aria-label="Modifier la dépense"
            @click="open(item)" /><v-btn
            v-if="item.status !== 'voided'"
            icon="mdi-cancel"
            color="error"
            variant="text"
            aria-label="Annuler la dépense"
            @click="confirmVoid(item)" /></template
        ><template #no-data
          ><div class="pa-12 text-center">Aucune dépense.</div></template
        ></v-data-table-server
      ></v-card
    ><v-dialog v-model="dialog" max-width="760" persistent
      ><v-card
        ><v-card-title class="pa-6"
          >{{ selected ? 'Modifier' : 'Ajouter' }} une dépense</v-card-title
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
                ><v-text-field
                  v-model="form.category"
                  label="Catégorie *"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="4"
                ><v-text-field
                  v-model="form.expense_date"
                  type="date"
                  label="Date *"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="4"
                ><v-text-field
                  v-model.number="form.amount_excl_tax"
                  type="number"
                  min="0"
                  step="0.01"
                  label="Montant HT *"
                  :rules="[required, nonNegative]" /></v-col
              ><v-col cols="12" sm="4"
                ><v-text-field
                  v-model.number="form.tax"
                  type="number"
                  min="0"
                  step="0.01"
                  label="Taxe *"
                  :rules="[required, nonNegative]" /></v-col
              ><v-col cols="12"
                ><v-text-field
                  :model-value="preview.toFixed(2)"
                  label="Total TTC estimé"
                  suffix="€"
                  readonly
                  hint="Recalculé par le serveur"
                  persistent-hint /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field v-model="form.supplier" label="Fournisseur" /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field v-model="form.reference" label="Référence" /></v-col
              ><v-col cols="12"
                ><v-textarea
                  v-model="form.comment"
                  label="Commentaire" /></v-col></v-row></v-form></v-card-text
        ><v-card-actions class="pa-6 justify-end"
          ><v-btn @click="dialog = false">Annuler</v-btn
          ><v-btn color="primary" :loading="saving" @click="save"
            >Enregistrer</v-btn
          ></v-card-actions
        ></v-card
      ></v-dialog
    ><v-dialog v-model="voidDialog" max-width="480"
      ><v-card
        ><v-card-title class="pa-6">Annuler cette dépense ?</v-card-title
        ><v-card-actions class="pa-6 justify-end"
          ><v-btn @click="voidDialog = false">Retour</v-btn
          ><v-btn color="error" :loading="acting" @click="voidExpense"
            >Annuler la dépense</v-btn
          ></v-card-actions
        ></v-card
      ></v-dialog
    >
  </div>
</template>
