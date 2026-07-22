<script setup lang="ts">
import axios from 'axios'
import { onBeforeUnmount, onMounted, reactive, shallowRef, watch } from 'vue'
import { http } from '../api/http'
import { useFleetLookups } from '../api/lookups'
import type { FleetDocument, Page } from '../types'
type SortItem = { key: string; order?: boolean | 'asc' | 'desc' }
const { vehicles, drivers, loadFleetLookups } = useFleetLookups()
const result = shallowRef<Page<FleetDocument>>({ items: [], total: 0, page: 1, page_size: 20 }),
  loading = shallowRef(false),
  saving = shallowRef(false),
  acting = shallowRef(false),
  error = shallowRef(''),
  success = shallowRef(''),
  search = shallowRef(''),
  status = shallowRef<string | null>(null),
  documentType = shallowRef<string | null>(null),
  page = shallowRef(1),
  pageSize = shallowRef(20),
  sortBy = shallowRef<SortItem[]>([{ key: 'expires_at', order: 'asc' }]),
  dialog = shallowRef(false),
  archiveDialog = shallowRef(false),
  selected = shallowRef<FleetDocument | null>(null),
  file = shallowRef<File | null>(null),
  formRef = shallowRef<{ validate: () => Promise<{ valid: boolean }> } | null>(null)
const empty = () => ({
    document_type: 'insurance',
    vehicle_id: null as number | null,
    driver_id: null as number | null,
    valid_from: new Date().toISOString().slice(0, 10),
    expires_at: null as string | null,
    reference: '',
    issuer: '',
    comment: '',
    status: 'active',
  }),
  form = reactive(empty())
let controller: AbortController | null = null,
  timer: number | undefined
const required = (v: unknown) => (v !== null && v !== '' && v !== undefined) || 'Champ obligatoire.'
const types = [
  { title: 'Assurance', value: 'insurance' },
  { title: 'Carte grise', value: 'registration' },
  { title: 'Contrôle technique', value: 'inspection' },
  { title: 'Permis', value: 'license' },
  { title: 'Autre', value: 'other' },
]
const statusItems = [
    { title: 'Actif', value: 'active' },
    { title: 'Expiré', value: 'expired' },
  ],
  statusLabel: Record<string, string> = { active: 'Actif', expired: 'Expiré', archived: 'Archivé' }
const vehicleItems = () => vehicles.value.map((v) => ({ title: v.registration, value: v.id })),
  driverItems = () =>
    drivers.value.map((d) => ({ title: `${d.first_name} ${d.last_name}`, value: d.id }))
const owner = (d: FleetDocument) =>
  d.vehicle_id
    ? (vehicles.value.find((v) => v.id === d.vehicle_id)?.registration ??
      `Véhicule #${d.vehicle_id}`)
    : (drivers.value.find((x) => x.id === d.driver_id)?.last_name ?? `Conducteur #${d.driver_id}`)
async function load() {
  controller?.abort()
  const c = new AbortController()
  controller = c
  loading.value = true
  error.value = ''
  try {
    const s = sortBy.value[0]
    result.value = (
      await http.get<Page<FleetDocument>>('/documents', {
        params: {
          page: page.value,
          page_size: pageSize.value,
          search: search.value.trim() || undefined,
          status: status.value || undefined,
          document_type: documentType.value || undefined,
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
async function openCreate() {
  selected.value = null
  Object.assign(form, empty())
  file.value = null
  dialog.value = true
  await loadFleetLookups()
}
function openEdit(d: FleetDocument) {
  selected.value = d
  Object.assign(form, {
    ...d,
    reference: d.reference ?? '',
    issuer: d.issuer ?? '',
    comment: d.comment ?? '',
  })
  file.value = null
  dialog.value = true
}
function confirmArchive(document: FleetDocument) {
  selected.value = document
  archiveDialog.value = true
}
async function save() {
  if (!(await formRef.value?.validate())?.valid) return
  if ((form.vehicle_id ? 1 : 0) + (form.driver_id ? 1 : 0) !== 1) {
    error.value = 'Choisissez soit un véhicule, soit un conducteur.'
    return
  }
  if (form.expires_at && form.expires_at < form.valid_from) {
    error.value = 'La date d’expiration doit suivre la date de début.'
    return
  }
  if (
    !selected.value &&
    (!file.value ||
      file.value.size > 10 * 1024 * 1024 ||
      !['application/pdf', 'image/jpeg', 'image/png'].includes(file.value.type))
  ) {
    error.value = 'Ajoutez un PDF, JPEG ou PNG de 10 Mio maximum.'
    return
  }
  saving.value = true
  error.value = ''
  success.value = ''
  try {
    const metadata = {
      ...form,
      reference: form.reference || null,
      issuer: form.issuer || null,
      comment: form.comment || null,
      expires_at: form.expires_at || null,
    }
    if (selected.value) await http.put(`/documents/${selected.value.id}`, metadata)
    else {
      const data = new FormData()
      Object.entries(metadata).forEach(([k, v]) => {
        if (v !== null) data.append(k, String(v))
      })
      data.append('file', file.value!)
      await http.post('/documents', data)
    }
    dialog.value = false
    success.value = 'Document enregistré.'
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Enregistrement impossible.'
  } finally {
    saving.value = false
  }
}
async function download(d: FleetDocument) {
  acting.value = true
  error.value = ''
  try {
    const r = await http.get(`/documents/${d.id}/download`, { responseType: 'blob' })
    const url = URL.createObjectURL(r.data)
    const a = document.createElement('a')
    a.href = url
    a.download = d.file_name ?? `document-${d.id}`
    a.click()
    setTimeout(() => URL.revokeObjectURL(url), 0)
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Téléchargement impossible.'
  } finally {
    acting.value = false
  }
}
async function archive() {
  if (!selected.value) return
  acting.value = true
  try {
    await http.delete(`/documents/${selected.value.id}`)
    archiveDialog.value = false
    success.value = 'Document archivé.'
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Archivage impossible.'
  } finally {
    acting.value = false
  }
}
watch(search, schedule)
watch([status, documentType], () => {
  if (page.value === 1) void load()
  else page.value = 1
})
watch([page, pageSize, sortBy], load, { deep: true })
onMounted(() => {
  void Promise.allSettled([load(), loadFleetLookups()])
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
        <div class="eyebrow">Conformité</div>
        <h1 class="font-heading text-h3">Documents</h1>
        <p>
          {{ result.total }} document{{ result.total > 1 ? 's' : '' }} trouvé{{
            result.total > 1 ? 's' : ''
          }}.
        </p>
      </div>
      <v-btn color="primary" prepend-icon="mdi-plus" @click="openCreate">Ajouter un document</v-btn>
    </div>
    <v-alert v-if="success" type="success" closable class="mb-4" @click:close="success = ''">{{
      success
    }}</v-alert
    ><v-alert v-if="error" type="error" class="mb-4"
      >{{ error
      }}<template #append><v-btn variant="text" @click="load">Réessayer</v-btn></template></v-alert
    ><v-card rounded="xl" class="fleet-card"
      ><v-card-text class="d-flex flex-wrap ga-3"
        ><v-text-field
          v-model="search"
          label="Référence, émetteur"
          clearable
          hide-details /><v-select
          v-model="documentType"
          label="Type"
          :items="types"
          clearable
          hide-details /><v-select
          v-model="status"
          label="Statut"
          :items="statusItems"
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
          { title: 'Document', key: 'created_at', sortable: false },
          { title: 'Rattaché à', key: 'owner', sortable: false },
          { title: 'Validité', key: 'expires_at' },
          { title: 'Statut', key: 'status', sortable: false },
          { title: '', key: 'actions', sortable: false },
        ]"
        ><template #item.created_at="{ item }"
          ><strong>{{ types.find((t) => t.value === item.document_type)?.title }}</strong>
          <div>{{ item.reference ?? 'Sans référence' }}</div></template
        ><template #item.owner="{ item }">{{ owner(item) }}</template
        ><template #item.expires_at="{ item }"
          >{{ item.valid_from }} → {{ item.expires_at ?? '—' }}</template
        ><template #item.status="{ item }">{{ statusLabel[item.status] ?? item.status }}</template
        ><template #item.actions="{ item }"
          ><v-btn
            icon="mdi-download"
            variant="text"
            aria-label="Télécharger"
            @click="download(item)" /><v-btn
            icon="mdi-pencil"
            variant="text"
            aria-label="Modifier"
            @click="openEdit(item)" /><v-btn
            icon="mdi-archive"
            color="error"
            variant="text"
            aria-label="Archiver"
            @click="confirmArchive(item)" /></template
        ><template #no-data
          ><div class="pa-12 text-center">Aucun document.</div></template
        ></v-data-table-server
      ></v-card
    >
    <v-dialog v-model="dialog" max-width="800" persistent
      ><v-card
        ><v-card-title class="pa-6"
          >{{ selected ? 'Modifier' : 'Ajouter' }} un document</v-card-title
        ><v-card-text
          ><v-form ref="formRef"
            ><v-row
              ><v-col cols="12" sm="6"
                ><v-select
                  v-model="form.document_type"
                  :items="types"
                  label="Type *"
                  :rules="[required]" /></v-col
              ><v-col v-if="!selected" cols="12" sm="6"
                ><v-file-input
                  v-model="file"
                  label="Fichier PDF/JPEG/PNG *"
                  accept="application/pdf,image/jpeg,image/png"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="6"
                ><v-select
                  v-model="form.vehicle_id"
                  :items="vehicleItems()"
                  label="Véhicule"
                  clearable
                  @update:model-value="
                    (v) => {
                      if (v) form.driver_id = null
                    }
                  " /></v-col
              ><v-col cols="12" sm="6"
                ><v-select
                  v-model="form.driver_id"
                  :items="driverItems()"
                  label="Conducteur"
                  clearable
                  @update:model-value="
                    (v) => {
                      if (v) form.vehicle_id = null
                    }
                  " /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field
                  v-model="form.valid_from"
                  type="date"
                  label="Valide depuis *"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field v-model="form.expires_at" type="date" label="Expire le" /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field v-model="form.reference" label="Référence" /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field v-model="form.issuer" label="Émetteur" /></v-col
              ><v-col v-if="selected" cols="12"
                ><v-select v-model="form.status" :items="statusItems" label="Statut" /></v-col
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
    ><v-dialog v-model="archiveDialog" max-width="480"
      ><v-card
        ><v-card-title class="pa-6">Archiver ce document ?</v-card-title
        ><v-card-actions class="pa-6 justify-end"
          ><v-btn @click="archiveDialog = false">Annuler</v-btn
          ><v-btn color="error" :loading="acting" @click="archive">Archiver</v-btn></v-card-actions
        ></v-card
      ></v-dialog
    >
  </div>
</template>
