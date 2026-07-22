<script setup lang="ts">
import { onMounted, reactive, shallowRef } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { http } from '../api/http'
const route = useRoute(),
  router = useRouter(),
  loading = shallowRef(false),
  saving = shallowRef(false),
  error = shallowRef(''),
  loadFailed = shallowRef(false),
  vehicleForm = shallowRef<{ validate: () => Promise<{ valid: boolean }> } | null>(null),
  id = Number(route.params.id) || null
const required = (value: unknown) =>
  String(value ?? '').trim().length > 0 || 'Ce champ est obligatoire.'
const lengthBetween = (minimum: number, maximum: number) => (value: unknown) => {
  const length = String(value ?? '').trim().length
  return (
    (length >= minimum && length <= maximum) ||
    `Saisissez entre ${minimum} et ${maximum} caractères.`
  )
}
const exactLength = (length: number) => (value: unknown) =>
  String(value ?? '').trim().length === length || `Saisissez exactement ${length} caractères.`
const yearRule = (value: unknown) => {
  const year = Number(value)
  return (
    (Number.isInteger(year) && year >= 1950 && year <= 2100) ||
    'Saisissez une année entre 1950 et 2100.'
  )
}
const mileageRule = (value: unknown) => {
  const mileage = Number(value)
  return (
    (Number.isInteger(mileage) && mileage >= 0) ||
    'Le kilométrage doit être un entier positif ou nul.'
  )
}
const form = reactive({
  registration: '',
  brand: '',
  model: '',
  year: new Date().getFullYear(),
  vin: '',
  vehicle_type: 'Utilitaire',
  energy: 'Diesel',
  current_mileage: 0,
  status: 'available',
  site: 'Agence principale',
  first_registration_date: null,
  acquisition_date: null,
  acquisition_price: null,
  photo_url: null,
  comment: null,
})
async function load() {
  if (!id) return
  loading.value = true
  error.value = ''
  loadFailed.value = false
  try {
    Object.assign(form, (await http.get(`/vehicles/${id}`)).data)
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Chargement du véhicule impossible.'
    loadFailed.value = true
  } finally {
    loading.value = false
  }
}
onMounted(load)
async function save() {
  const validation = await vehicleForm.value?.validate()
  if (!validation?.valid) return
  saving.value = true
  error.value = ''
  try {
    id ? await http.put(`/vehicles/${id}`, form) : await http.post('/vehicles', form)
    await router.push('/vehicles')
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Enregistrement impossible'
  } finally {
    saving.value = false
  }
}
</script>
<template>
  <div style="max-width: 1000px">
    <v-btn variant="text" prepend-icon="mdi-arrow-left" to="/vehicles" class="mb-4"
      >Retour au parc</v-btn
    >
    <div class="mb-7">
      <div class="eyebrow mb-2">Fiche parc</div>
      <h1 class="font-heading text-h3">{{ id ? 'Modifier le véhicule' : 'Nouveau véhicule' }}</h1>
      <p class="text-medium-emphasis mt-2">
        Renseignez les informations administratives et opérationnelles.
      </p>
    </div>
    <v-skeleton-loader v-if="loading" type="heading, paragraph, card, card" /><v-alert
      v-else-if="error"
      type="error"
      variant="tonal"
      class="mb-4"
      >{{ error }}
      <template v-if="loadFailed" #append
        ><v-btn variant="text" @click="load">Réessayer</v-btn></template
      ></v-alert
    ><v-form v-if="!loading && !loadFailed" ref="vehicleForm" @submit.prevent="save"
      ><v-card class="fleet-card mb-5" rounded="xl"
        ><v-card-title class="pa-6">Identification</v-card-title
        ><v-card-text
          ><v-row
            ><v-col cols="12" md="4"
              ><v-text-field
                v-model="form.registration"
                label="Immatriculation *"
                maxlength="30"
                :rules="[required, lengthBetween(2, 30)]"
                required /></v-col
            ><v-col cols="12" md="4"
              ><v-text-field
                v-model="form.vin"
                label="VIN (17 caractères) *"
                maxlength="17"
                :rules="[required, exactLength(17)]"
                required /></v-col
            ><v-col cols="12" md="4"
              ><v-text-field
                v-model.number="form.year"
                type="number"
                min="1950"
                max="2100"
                label="Année *"
                :rules="[required, yearRule]" /></v-col
            ><v-col cols="12" md="4"
              ><v-text-field
                v-model="form.brand"
                label="Marque *"
                maxlength="80"
                :rules="[required, lengthBetween(1, 80)]" /></v-col
            ><v-col cols="12" md="4"
              ><v-text-field
                v-model="form.model"
                label="Modèle *"
                maxlength="80"
                :rules="[required, lengthBetween(1, 80)]" /></v-col
            ><v-col cols="12" md="4"
              ><v-select
                v-model="form.vehicle_type"
                :items="['Citadine', 'Berline', 'Utilitaire', 'Poids lourd', 'Deux-roues']"
                :rules="[required]"
                label="Type" /></v-col></v-row></v-card-text></v-card
      ><v-card class="fleet-card" rounded="xl"
        ><v-card-title class="pa-6">Exploitation</v-card-title
        ><v-card-text
          ><v-row
            ><v-col cols="12" md="4"
              ><v-select
                v-model="form.energy"
                :items="['Diesel', 'Essence', 'Électrique', 'Hybride', 'GPL']"
                :rules="[required]"
                label="Énergie" /></v-col
            ><v-col cols="12" md="4"
              ><v-text-field
                v-model.number="form.current_mileage"
                type="number"
                min="0"
                suffix="km"
                :rules="[required, mileageRule]"
                label="Kilométrage" /></v-col
            ><v-col cols="12" md="4"
              ><v-select
                v-model="form.status"
                :items="[
                  { title: 'Disponible', value: 'available' },
                  { title: 'Affecté', value: 'assigned' },
                  { title: 'En maintenance', value: 'maintenance' },
                  { title: 'Immobilisé', value: 'immobilized' },
                  { title: 'Hors service', value: 'out_of_service' },
                  { title: 'Vendu', value: 'sold' },
                ]"
                :rules="[required]"
                label="Statut" /></v-col
            ><v-col cols="12" md="6"
              ><v-text-field
                v-model="form.site"
                label="Agence / site"
                maxlength="100"
                :rules="[required, lengthBetween(1, 100)]" /></v-col
            ><v-col cols="12"
              ><v-textarea
                v-model="form.comment"
                label="Commentaire"
                rows="3" /></v-col></v-row></v-card-text
        ><v-card-actions class="pa-6 pt-0 justify-end"
          ><v-btn to="/vehicles" variant="text">Annuler</v-btn
          ><v-btn type="submit" color="primary" :loading="saving"
            >Enregistrer</v-btn
          ></v-card-actions
        ></v-card
      ></v-form
    >
  </div>
</template>
