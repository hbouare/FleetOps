<script setup lang="ts">
import axios from 'axios'
import { onBeforeUnmount, onMounted, reactive, shallowRef, watch } from 'vue'
import { http } from '../api/http'
import type { Driver, Page } from '../types'

type SortItem = { key: string; order?: boolean | 'asc' | 'desc' }
const emptyForm = () => ({
  first_name: '',
  last_name: '',
  email: '',
  phone: '',
  license_number: '',
  license_category: 'B',
  license_expiry: '',
  status: 'active',
  hire_date: null as string | null,
  site: '',
  comment: '',
})
const result = shallowRef<Page<Driver>>({ items: [], total: 0, page: 1, page_size: 20 })
const loading = shallowRef(false),
  saving = shallowRef(false),
  deleting = shallowRef(false)
const error = shallowRef(''),
  search = shallowRef(''),
  status = shallowRef<string | null>(null),
  site = shallowRef('')
const page = shallowRef(1),
  pageSize = shallowRef(20)
const sortBy = shallowRef<SortItem[]>([{ key: 'last_name', order: 'asc' }])
const formDialog = shallowRef(false),
  deleteDialog = shallowRef(false)
const selected = shallowRef<Driver | null>(null)
const formRef = shallowRef<{ validate: () => Promise<{ valid: boolean }> } | null>(null)
const form = reactive(emptyForm())
let controller: AbortController | null = null,
  timer: number | undefined
const required = (value: unknown) =>
  String(value ?? '').trim().length > 0 || 'Ce champ est obligatoire.'
const emailRule = (value: unknown) =>
  /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(value)) || 'Adresse e-mail invalide.'

async function load() {
  controller?.abort()
  const current = new AbortController()
  controller = current
  loading.value = true
  error.value = ''
  try {
    const sort = sortBy.value[0]
    result.value = (
      await http.get<Page<Driver>>('/drivers', {
        params: {
          page: page.value,
          page_size: pageSize.value,
          search: search.value.trim() || undefined,
          status: status.value || undefined,
          site: site.value.trim() || undefined,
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
function openCreate() {
  error.value = ''
  selected.value = null
  Object.assign(form, emptyForm())
  formDialog.value = true
}
function openEdit(driver: Driver) {
  error.value = ''
  selected.value = driver
  Object.assign(form, driver, {
    phone: driver.phone ?? '',
    hire_date: driver.hire_date ?? null,
    comment: driver.comment ?? '',
  })
  formDialog.value = true
}
function confirmArchive(driver: Driver) {
  error.value = ''
  selected.value = driver
  deleteDialog.value = true
}
async function save() {
  if (!(await formRef.value?.validate())?.valid) return
  saving.value = true
  error.value = ''
  try {
    const payload = { ...form, phone: form.phone || null, comment: form.comment || null }
    if (selected.value) await http.put(`/drivers/${selected.value.id}`, payload)
    else await http.post('/drivers', payload)
    formDialog.value = false
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Enregistrement impossible.'
  } finally {
    saving.value = false
  }
}
async function archive() {
  if (!selected.value) return
  deleting.value = true
  error.value = ''
  try {
    await http.delete(`/drivers/${selected.value.id}`)
    deleteDialog.value = false
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Archivage impossible.'
  } finally {
    deleting.value = false
  }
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
</script>

<template>
  <div>
    <div class="d-flex flex-wrap justify-space-between align-end mb-7 ga-4">
      <div>
        <div class="eyebrow mb-2">Équipe mobile</div>
        <h1 class="font-heading text-h3">Conducteurs</h1>
        <p class="text-medium-emphasis mt-2">
          {{ result.total }} conducteur{{ result.total > 1 ? 's' : '' }} trouvé{{
            result.total > 1 ? 's' : ''
          }}.
        </p>
      </div>
      <v-btn color="primary" prepend-icon="mdi-plus" @click="openCreate"
        >Ajouter un conducteur</v-btn
      >
    </div>
    <v-alert v-if="error" type="error" variant="tonal" class="mb-4"
      >{{ error }}
      <template #append><v-btn variant="text" @click="load">Réessayer</v-btn></template></v-alert
    >
    <v-card class="fleet-card" rounded="xl">
      <v-card-text class="d-flex ga-3 flex-wrap">
        <v-text-field
          v-model="search"
          label="Nom, e-mail ou permis"
          prepend-inner-icon="mdi-magnify"
          maxlength="100"
          clearable
          hide-details
          style="min-width: 260px"
        />
        <v-select
          v-model="status"
          label="Statut"
          :items="[
            { title: 'Actif', value: 'active' },
            { title: 'Indisponible', value: 'unavailable' },
            { title: 'Suspendu', value: 'suspended' },
          ]"
          clearable
          hide-details
          style="min-width: 190px"
        />
        <v-text-field
          v-model="site"
          label="Site"
          maxlength="100"
          clearable
          hide-details
          style="min-width: 190px"
        />
      </v-card-text>
      <v-data-table-server
        v-model:page="page"
        v-model:items-per-page="pageSize"
        v-model:sort-by="sortBy"
        :items="result.items"
        :items-length="result.total"
        :loading="loading"
        :items-per-page-options="[10, 20, 50, 100]"
        :headers="[
          { title: 'Conducteur', key: 'last_name' },
          { title: 'Permis', key: 'license_expiry' },
          { title: 'Statut', key: 'status' },
          { title: 'Site', key: 'site' },
          { title: '', key: 'actions', sortable: false },
        ]"
      >
        <template #item.last_name="{ item }"
          ><strong>{{ item.first_name }} {{ item.last_name }}</strong>
          <div class="text-caption text-medium-emphasis">{{ item.email }}</div></template
        >
        <template #item.license_expiry="{ item }"
          >{{ item.license_category }} ·
          {{ new Date(item.license_expiry).toLocaleDateString('fr-FR') }}</template
        >
        <template #item.status="{ item }"
          ><v-chip size="small" variant="tonal">{{ item.status }}</v-chip></template
        >
        <template #item.actions="{ item }"
          ><div class="d-flex justify-end">
            <v-btn
              icon="mdi-pencil-outline"
              variant="text"
              :aria-label="`Modifier ${item.first_name} ${item.last_name}`"
              @click="openEdit(item)"
            /><v-btn
              icon="mdi-archive-outline"
              variant="text"
              color="error"
              :aria-label="`Archiver ${item.first_name} ${item.last_name}`"
              @click="confirmArchive(item)"
            /></div
        ></template>
        <template #no-data
          ><div class="pa-12 text-center">
            <v-icon size="52">mdi-account-off-outline</v-icon>
            <h3 class="mt-3">Aucun conducteur</h3>
            <p>Modifiez les filtres ou créez une fiche.</p>
          </div></template
        >
      </v-data-table-server>
    </v-card>
    <v-dialog v-model="formDialog" max-width="850" persistent
      ><v-card rounded="xl"
        ><v-card-title class="pa-6">{{
          selected ? 'Modifier le conducteur' : 'Nouveau conducteur'
        }}</v-card-title
        ><v-card-text>
          <v-form ref="formRef"
            ><v-row
              ><v-col cols="12" sm="6"
                ><v-text-field
                  v-model="form.first_name"
                  label="Prénom *"
                  maxlength="80"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field
                  v-model="form.last_name"
                  label="Nom *"
                  maxlength="80"
                  :rules="[required]"
              /></v-col>
              <v-col cols="12" sm="6"
                ><v-text-field
                  v-model="form.email"
                  label="E-mail *"
                  type="email"
                  :rules="[required, emailRule]" /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field v-model="form.phone" label="Téléphone" maxlength="30"
              /></v-col>
              <v-col cols="12" sm="6"
                ><v-text-field
                  v-model="form.license_number"
                  label="Numéro de permis *"
                  maxlength="80"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="3"
                ><v-text-field
                  v-model="form.license_category"
                  label="Catégorie *"
                  maxlength="20"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="3"
                ><v-text-field
                  v-model="form.license_expiry"
                  label="Expiration *"
                  type="date"
                  :rules="[required]"
              /></v-col>
              <v-col cols="12" sm="4"
                ><v-select
                  v-model="form.status"
                  label="Statut *"
                  :items="[
                    { title: 'Actif', value: 'active' },
                    { title: 'Indisponible', value: 'unavailable' },
                    { title: 'Suspendu', value: 'suspended' },
                  ]"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="4"
                ><v-text-field
                  v-model="form.hire_date"
                  label="Date d’embauche"
                  type="date"
                  clearable /></v-col
              ><v-col cols="12" sm="4"
                ><v-text-field
                  v-model="form.site"
                  label="Site *"
                  maxlength="100"
                  :rules="[required]" /></v-col
              ><v-col cols="12"
                ><v-textarea v-model="form.comment" label="Commentaire" rows="2" /></v-col></v-row
          ></v-form> </v-card-text
        ><v-card-actions class="pa-6 pt-0 justify-end"
          ><v-btn :disabled="saving" @click="formDialog = false">Annuler</v-btn
          ><v-btn color="primary" :loading="saving" @click="save"
            >Enregistrer</v-btn
          ></v-card-actions
        ></v-card
      ></v-dialog
    >
    <v-dialog v-model="deleteDialog" max-width="500"
      ><v-card rounded="xl"
        ><v-card-title class="pa-6 pb-2">Archiver ce conducteur ?</v-card-title
        ><v-card-text
          >{{ selected?.first_name }} {{ selected?.last_name }} ne sera plus proposé dans les
          affectations.</v-card-text
        ><v-card-actions class="pa-6 justify-end"
          ><v-btn :disabled="deleting" @click="deleteDialog = false">Annuler</v-btn
          ><v-btn color="error" :loading="deleting" @click="archive"
            >Archiver</v-btn
          ></v-card-actions
        ></v-card
      ></v-dialog
    >
  </div>
</template>
