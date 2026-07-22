<script setup lang="ts">
import { onMounted, reactive, shallowRef } from 'vue'
import { useRouter } from 'vue-router'
import { http } from '../api/http'
import { useAuthStore } from '../stores/auth'
import type { ManagedUser } from '../types'
const router = useRouter(),
  auth = useAuthStore(),
  loading = shallowRef(true),
  saving = shallowRef(false),
  error = shallowRef(''),
  success = shallowRef(''),
  profile = shallowRef<ManagedUser | null>(null),
  name = shallowRef(''),
  profileRef = shallowRef<{ validate: () => Promise<{ valid: boolean }> } | null>(null),
  passwordRef = shallowRef<{ validate: () => Promise<{ valid: boolean }> } | null>(null),
  password = reactive({ current_password: '', new_password: '', confirmation: '' })
const required = (v: unknown) => String(v ?? '').trim().length > 0 || 'Champ obligatoire.',
  passwordRule = (v: unknown) => String(v ?? '').length >= 12 || '12 caractères minimum.',
  confirmationRule = (v: unknown) =>
    v === password.new_password || 'La confirmation ne correspond pas.'
async function load() {
  loading.value = true
  error.value = ''
  try {
    profile.value = (await http.get<ManagedUser>('/profile')).data
    name.value = profile.value.full_name
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Chargement impossible.'
  } finally {
    loading.value = false
  }
}
async function saveProfile() {
  if (!(await profileRef.value?.validate())?.valid) return
  saving.value = true
  error.value = ''
  try {
    const { data } = await http.put<ManagedUser>('/profile', { full_name: name.value })
    profile.value = data
    if (auth.user) auth.user.full_name = data.full_name
    success.value = 'Profil mis à jour.'
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Modification impossible.'
  } finally {
    saving.value = false
  }
}
async function changePassword() {
  if (!(await passwordRef.value?.validate())?.valid) return
  saving.value = true
  error.value = ''
  try {
    await http.post('/profile/change-password', password)
    await auth.logout()
    await router.replace({ name: 'login', query: { password_changed: '1' } })
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Changement impossible.'
  } finally {
    saving.value = false
  }
}
onMounted(load)
</script>
<template>
  <div style="max-width: 850px" aria-live="polite">
    <div class="mb-7">
      <div class="eyebrow">Compte</div>
      <h1 class="font-heading text-h3">Mon profil</h1>
    </div>
    <v-skeleton-loader v-if="loading" type="card,card" /><template v-else
      ><v-alert v-if="success" type="success" closable class="mb-4" @click:close="success = ''">{{
        success
      }}</v-alert
      ><v-alert v-if="error" type="error" class="mb-4"
        >{{ error }}<template #append><v-btn @click="load">Réessayer</v-btn></template></v-alert
      ><v-card class="fleet-card mb-5"
        ><v-card-title class="pa-6">Informations</v-card-title
        ><v-card-text
          ><v-form ref="profileRef"
            ><v-text-field
              v-model="name"
              label="Nom complet *"
              maxlength="150"
              :rules="[required]" /><v-text-field
              :model-value="profile?.email"
              label="E-mail"
              readonly /><v-text-field
              :model-value="profile?.role"
              label="Rôle"
              readonly /></v-form></v-card-text
        ><v-card-actions class="pa-6 pt-0 justify-end"
          ><v-btn color="primary" :loading="saving" @click="saveProfile"
            >Enregistrer</v-btn
          ></v-card-actions
        ></v-card
      ><v-card class="fleet-card"
        ><v-card-title class="pa-6">Changer le mot de passe</v-card-title
        ><v-card-text
          ><v-alert type="info" variant="tonal" class="mb-4"
            >Vous devrez vous reconnecter après le changement.</v-alert
          ><v-form ref="passwordRef"
            ><input
              :value="profile?.email ?? ''"
              type="text"
              name="username"
              autocomplete="username"
              class="visually-hidden"
              readonly
              tabindex="-1"
              aria-hidden="true" /><v-text-field
              v-model="password.current_password"
              type="password"
              autocomplete="current-password"
              label="Mot de passe actuel *"
              :rules="[required]" /><v-text-field
              v-model="password.new_password"
              type="password"
              autocomplete="new-password"
              label="Nouveau mot de passe *"
              :rules="[required, passwordRule]" /><v-text-field
              v-model="password.confirmation"
              type="password"
              autocomplete="new-password"
              label="Confirmation *"
              :rules="[required, confirmationRule]" /></v-form></v-card-text
        ><v-card-actions class="pa-6 pt-0 justify-end"
          ><v-btn color="primary" :loading="saving" @click="changePassword"
            >Changer le mot de passe</v-btn
          ></v-card-actions
        ></v-card
      ></template
    >
  </div>
</template>
