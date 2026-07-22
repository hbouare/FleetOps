<script setup lang="ts">
import axios from 'axios'
import { onBeforeUnmount, onMounted, reactive, shallowRef, watch } from 'vue'
import { http } from '../api/http'
import type { ManagedUser, Page, Role } from '../types'
type SortItem = { key: string; order?: boolean | 'asc' | 'desc' }
const result = shallowRef<Page<ManagedUser>>({ items: [], total: 0, page: 1, page_size: 20 }),
  loading = shallowRef(false),
  saving = shallowRef(false),
  acting = shallowRef(false),
  error = shallowRef(''),
  success = shallowRef(''),
  search = shallowRef(''),
  roleFilter = shallowRef<Role | null>(null),
  activeFilter = shallowRef<boolean | null>(null),
  page = shallowRef(1),
  pageSize = shallowRef(20),
  sortBy = shallowRef<SortItem[]>([{ key: 'email', order: 'asc' }]),
  dialog = shallowRef(false),
  confirmDialog = shallowRef(false),
  selected = shallowRef<ManagedUser | null>(null),
  formRef = shallowRef<{ validate: () => Promise<{ valid: boolean }> } | null>(null),
  form = reactive({
    email: '',
    full_name: '',
    role: 'manager' as Role,
    password: '',
    must_change_password: true,
  })
let controller: AbortController | null = null,
  timer: number | undefined
const required = (v: unknown) => String(v ?? '').trim().length > 0 || 'Champ obligatoire.',
  emailRule = (v: unknown) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(v)) || 'E-mail invalide.',
  passwordRule = (v: unknown) => String(v ?? '').length >= 12 || '12 caractères minimum.',
  roles = [
    { title: 'Administrateur', value: 'admin' },
    { title: 'Gestionnaire', value: 'manager' },
    { title: 'Conducteur', value: 'driver' },
  ],
  roleLabel = (r: Role) => roles.find((x) => x.value === r)?.title ?? r
async function load() {
  controller?.abort()
  const c = new AbortController()
  controller = c
  loading.value = true
  error.value = ''
  try {
    const s = sortBy.value[0]
    result.value = (
      await http.get<Page<ManagedUser>>('/users', {
        params: {
          page: page.value,
          page_size: pageSize.value,
          search: search.value.trim() || undefined,
          role_name: roleFilter.value || undefined,
          is_active: activeFilter.value ?? undefined,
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
function open(item?: ManagedUser) {
  selected.value = item ?? null
  Object.assign(
    form,
    item
      ? {
          email: item.email,
          full_name: item.full_name,
          role: item.role,
          password: '',
          must_change_password: item.must_change_password,
        }
      : { email: '', full_name: '', role: 'manager', password: '', must_change_password: true },
  )
  dialog.value = true
  error.value = ''
  success.value = ''
}
async function save() {
  if (!(await formRef.value?.validate())?.valid) return
  saving.value = true
  error.value = ''
  try {
    if (selected.value)
      await http.put(`/users/${selected.value.id}`, {
        email: form.email,
        full_name: form.full_name,
        role: form.role,
      })
    else await http.post('/users', form)
    dialog.value = false
    success.value = 'Utilisateur enregistré.'
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Enregistrement impossible.'
  } finally {
    saving.value = false
  }
}
function confirmToggle(item: ManagedUser) {
  selected.value = item
  confirmDialog.value = true
}
async function toggle() {
  if (!selected.value) return
  acting.value = true
  error.value = ''
  try {
    await http.post(
      `/users/${selected.value.id}/${selected.value.is_active ? 'deactivate' : 'activate'}`,
    )
    confirmDialog.value = false
    success.value = selected.value.is_active ? 'Utilisateur désactivé.' : 'Utilisateur activé.'
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Action impossible.'
  } finally {
    acting.value = false
  }
}
watch(search, schedule)
watch([roleFilter, activeFilter], () => {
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
  <div aria-live="polite">
    <div class="d-flex flex-wrap justify-space-between align-end mb-7 ga-4">
      <div>
        <div class="eyebrow">Administration</div>
        <h1 class="font-heading text-h3">Utilisateurs</h1>
        <p>{{ result.total }} compte{{ result.total > 1 ? 's' : '' }}.</p>
      </div>
      <v-btn color="primary" prepend-icon="mdi-account-plus" @click="open()"
        >Créer un utilisateur</v-btn
      >
    </div>
    <v-alert v-if="success" type="success" closable class="mb-4" @click:close="success = ''">{{
      success
    }}</v-alert
    ><v-alert v-if="error" type="error" class="mb-4"
      >{{ error }}<template #append><v-btn @click="load">Réessayer</v-btn></template></v-alert
    ><v-card class="fleet-card"
      ><v-card-text class="d-flex flex-wrap ga-3"
        ><v-text-field v-model="search" label="Nom ou e-mail" clearable hide-details /><v-select
          v-model="roleFilter"
          :items="roles"
          label="Rôle"
          clearable
          hide-details /><v-select
          v-model="activeFilter"
          :items="[
            { title: 'Actifs', value: true },
            { title: 'Inactifs', value: false },
          ]"
          label="État"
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
          { title: 'Utilisateur', key: 'email' },
          { title: 'Rôle', key: 'role', sortable: false },
          { title: 'État', key: 'is_active', sortable: false },
          { title: 'Dernière connexion', key: 'last_login_at' },
          { title: '', key: 'actions', sortable: false },
        ]"
        ><template #item.email="{ item }"
          ><strong>{{ item.full_name }}</strong>
          <div>{{ item.email }}</div></template
        ><template #item.role="{ item }">{{ roleLabel(item.role) }}</template
        ><template #item.is_active="{ item }"
          ><v-chip :color="item.is_active ? 'success' : 'error'" size="small">{{
            item.is_active ? 'Actif' : 'Inactif'
          }}</v-chip></template
        ><template #item.last_login_at="{ item }">{{
          item.last_login_at ? new Date(item.last_login_at).toLocaleString('fr-FR') : 'Jamais'
        }}</template
        ><template #item.actions="{ item }"
          ><v-btn
            icon="mdi-pencil"
            variant="text"
            aria-label="Modifier l’utilisateur"
            @click="open(item)" /><v-btn
            :icon="item.is_active ? 'mdi-account-off' : 'mdi-account-check'"
            variant="text"
            :color="item.is_active ? 'error' : 'success'"
            :aria-label="item.is_active ? 'Désactiver l’utilisateur' : 'Activer l’utilisateur'"
            @click="confirmToggle(item)" /></template
        ><template #no-data
          ><div class="pa-12 text-center">Aucun utilisateur.</div></template
        ></v-data-table-server
      ></v-card
    ><v-dialog v-model="dialog" max-width="680" persistent
      ><v-card
        ><v-card-title class="pa-6"
          >{{ selected ? 'Modifier' : 'Créer' }} un utilisateur</v-card-title
        ><v-card-text
          ><v-form ref="formRef"
            ><v-text-field
              v-model="form.full_name"
              label="Nom complet *"
              maxlength="150"
              :rules="[required]" /><v-text-field
              v-model="form.email"
              type="email"
              label="E-mail *"
              :rules="[required, emailRule]" /><v-select
              v-model="form.role"
              :items="roles"
              label="Rôle *" /><template v-if="!selected"
              ><v-text-field
                v-model="form.password"
                type="password"
                label="Mot de passe temporaire *"
                :rules="[required, passwordRule]" /><v-checkbox
                v-model="form.must_change_password"
                label="Imposer le changement à la première connexion" /></template></v-form></v-card-text
        ><v-card-actions class="pa-6 justify-end"
          ><v-btn @click="dialog = false">Annuler</v-btn
          ><v-btn color="primary" :loading="saving" @click="save"
            >Enregistrer</v-btn
          ></v-card-actions
        ></v-card
      ></v-dialog
    ><v-dialog v-model="confirmDialog" max-width="500"
      ><v-card
        ><v-card-title class="pa-6"
          >{{ selected?.is_active ? 'Désactiver' : 'Activer' }} ce compte ?</v-card-title
        ><v-card-actions class="pa-6 justify-end"
          ><v-btn @click="confirmDialog = false">Retour</v-btn
          ><v-btn color="primary" :loading="acting" @click="toggle"
            >Confirmer</v-btn
          ></v-card-actions
        ></v-card
      ></v-dialog
    >
  </div>
</template>
