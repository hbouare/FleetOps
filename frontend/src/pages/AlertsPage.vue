<script setup lang="ts">
import axios from 'axios'
import { onBeforeUnmount, onMounted, reactive, shallowRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { http } from '../api/http'
import type { Alert, Page } from '../types'
type SortItem = { key: string; order?: boolean | 'asc' | 'desc' }
const route = useRoute(),
  result = shallowRef<Page<Alert>>({ items: [], total: 0, page: 1, page_size: 20 })
const loading = shallowRef(false),
  acting = shallowRef(false),
  error = shallowRef(''),
  success = shallowRef(''),
  search = shallowRef('')
const status = shallowRef<string | null>(null),
  severity = shallowRef<string | null>(
    typeof route.query.severity === 'string' ? route.query.severity : null,
  ),
  page = shallowRef(1),
  pageSize = shallowRef(20),
  sortBy = shallowRef<SortItem[]>([{ key: 'detected_at', order: 'desc' }])
const resolveDialog = shallowRef(false),
  selected = shallowRef<Alert | null>(null),
  resolveForm = reactive({ resolution_comment: '' })
const resolveRef = shallowRef<{ validate: () => Promise<{ valid: boolean }> } | null>(null)
let controller: AbortController | null = null,
  timer: number | undefined
const required = (v: unknown) => String(v ?? '').trim().length > 0 || 'Ce champ est obligatoire.'
const severityColor: Record<string, string> = {
  critical: 'error',
  warning: 'warning',
}
const severityLabel: Record<string, string> = {
    critical: 'Critique',
    warning: 'Avertissement',
  },
  statusLabel: Record<string, string> = {
    new: 'Nouvelle',
    acknowledged: 'Prise en compte',
    resolved: 'Résolue',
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
      await http.get<Page<Alert>>('/alerts', {
        params: {
          page: page.value,
          page_size: pageSize.value,
          search: search.value.trim() || undefined,
          status: status.value || undefined,
          severity: severity.value || undefined,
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
async function recalculate() {
  acting.value = true
  error.value = ''
  success.value = ''
  try {
    const { data } = await http.post('/alerts/recalculate')
    success.value =
      typeof data?.created === 'number'
        ? data.created === 1
          ? '1 nouvelle alerte détectée.'
          : `${data.created} nouvelles alertes détectées.`
        : 'Alertes recalculées.'
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Recalcul impossible.'
  } finally {
    acting.value = false
  }
}
async function acknowledge(item: Alert) {
  acting.value = true
  error.value = ''
  success.value = ''
  try {
    await http.post(`/alerts/${item.id}/acknowledge`)
    success.value = 'Alerte prise en compte.'
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Action impossible.'
  } finally {
    acting.value = false
  }
}
function openResolve(item: Alert) {
  selected.value = item
  resolveForm.resolution_comment = ''
  resolveDialog.value = true
}
async function resolveAlert() {
  if (!selected.value || !(await resolveRef.value?.validate())?.valid) return
  acting.value = true
  error.value = ''
  success.value = ''
  try {
    await http.post(`/alerts/${selected.value.id}/resolve`, {
      comment: resolveForm.resolution_comment,
    })
    resolveDialog.value = false
    success.value = 'Alerte résolue.'
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Résolution impossible.'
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
        <div class="eyebrow mb-2">Surveillance du parc</div>
        <h1 class="font-heading text-h3">Alertes</h1>
        <p class="text-medium-emphasis mt-2">
          {{ result.total }} alerte{{ result.total > 1 ? 's' : '' }} trouvée{{
            result.total > 1 ? 's' : ''
          }}.
        </p>
      </div>
      <v-btn color="primary" prepend-icon="mdi-refresh" :loading="acting" @click="recalculate"
        >Recalculer les alertes</v-btn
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
          label="Titre, description ou ressource"
          prepend-inner-icon="mdi-magnify"
          maxlength="100"
          clearable
          hide-details
          style="min-width: 280px" /><v-select
          v-model="severity"
          label="Sévérité"
          :items="[
            { title: 'Critique', value: 'critical' },
            { title: 'Avertissement', value: 'warning' },
          ]"
          clearable
          hide-details
          style="min-width: 170px" /><v-select
          v-model="status"
          label="Statut"
          :items="[
            { title: 'Nouvelle', value: 'new' },
            { title: 'Prise en compte', value: 'acknowledged' },
            { title: 'Résolue', value: 'resolved' },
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
          { title: 'Alerte', key: 'title' },
          { title: 'Sévérité', key: 'severity' },
          { title: 'Détectée', key: 'detected_at' },
          { title: 'Échéance', key: 'due_at' },
          { title: 'Statut', key: 'status' },
          { title: '', key: 'actions', sortable: false },
        ]"
      >
        <template #item.title="{ item }"
          ><strong>{{ item.title }}</strong>
          <div class="text-caption text-medium-emphasis">{{ item.description }}</div>
          <div class="text-caption">{{ item.resource_type }} #{{ item.resource_id }}</div></template
        ><template #item.severity="{ item }"
          ><v-chip :color="severityColor[item.severity] ?? 'grey'" size="small" variant="tonal">{{
            severityLabel[item.severity] ?? item.severity
          }}</v-chip></template
        ><template #item.detected_at="{ item }">{{
          new Date(item.detected_at).toLocaleString('fr-FR')
        }}</template
        ><template #item.due_at="{ item }">{{
          item.due_at ? new Date(item.due_at).toLocaleString('fr-FR') : '—'
        }}</template
        ><template #item.status="{ item }"
          ><v-chip size="small" variant="tonal">{{
            statusLabel[item.status] ?? item.status
          }}</v-chip></template
        ><template #item.actions="{ item }"
          ><div class="d-flex justify-end">
            <v-btn
              v-if="item.status === 'new'"
              icon="mdi-eye-check-outline"
              variant="text"
              color="primary"
              :loading="acting"
              aria-label="Prendre en compte"
              @click="acknowledge(item)"
            /><v-btn
              v-if="item.status !== 'resolved'"
              icon="mdi-check-circle-outline"
              variant="text"
              color="success"
              aria-label="Résoudre"
              @click="openResolve(item)"
            /></div></template
        ><template #no-data
          ><div class="pa-12 text-center">
            <v-icon size="52" color="success">mdi-check-decagram-outline</v-icon>
            <h3 class="mt-3">Aucune alerte</h3>
            <p>Le parc ne présente aucune alerte correspondant aux filtres.</p>
          </div></template
        ></v-data-table-server
      ></v-card
    >
    <v-dialog v-model="resolveDialog" max-width="580" persistent
      ><v-card rounded="xl"
        ><v-card-title class="pa-6">Résoudre l’alerte</v-card-title
        ><v-card-text
          ><p class="mb-4">{{ selected?.title }}</p>
          <v-form ref="resolveRef"
            ><v-textarea
              v-model="resolveForm.resolution_comment"
              label="Commentaire de résolution *"
              :rules="[required]"
              rows="3" /></v-form></v-card-text
        ><v-card-actions class="pa-6 pt-0 justify-end"
          ><v-btn :disabled="acting" @click="resolveDialog = false">Annuler</v-btn
          ><v-btn color="success" :loading="acting" @click="resolveAlert"
            >Résoudre</v-btn
          ></v-card-actions
        ></v-card
      ></v-dialog
    >
  </div>
</template>
