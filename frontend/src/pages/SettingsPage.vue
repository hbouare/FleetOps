<script setup lang="ts">
import { onMounted, reactive, shallowRef } from 'vue'
import { http } from '../api/http'
import type { OrganizationSettings } from '../types'
const loading = shallowRef(true),
  saving = shallowRef(false),
  error = shallowRef(''),
  success = shallowRef(''),
  formRef = shallowRef<{ validate: () => Promise<{ valid: boolean }> } | null>(null),
  form = reactive({
    organization_name: '',
    currency: 'EUR',
    timezone: 'Europe/Paris',
    alert_horizon_days: 30,
    default_tax_rate: 20,
    version: 1,
  }),
  required = (v: unknown) => String(v ?? '').trim().length > 0 || 'Champ obligatoire.',
  horizon = (v: unknown) => (Number(v) >= 1 && Number(v) <= 365) || 'Entre 1 et 365 jours.',
  tax = (v: unknown) => (Number(v) >= 0 && Number(v) <= 100) || 'Entre 0 et 100 %.',
  currency = (v: unknown) => /^[A-Z]{3}$/.test(String(v)) || 'Code ISO à 3 lettres.'
function assign(data: OrganizationSettings) {
  Object.assign(form, data, { default_tax_rate: Number(data.default_tax_rate) })
}
async function load() {
  loading.value = true
  error.value = ''
  try {
    assign((await http.get<OrganizationSettings>('/settings')).data)
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Chargement impossible.'
  } finally {
    loading.value = false
  }
}
async function save() {
  if (!(await formRef.value?.validate())?.valid) return
  saving.value = true
  error.value = ''
  try {
    const { data } = await http.put<OrganizationSettings>('/settings', {
      ...form,
      currency: form.currency.toUpperCase(),
    })
    assign(data)
    success.value = 'Paramètres enregistrés.'
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Enregistrement impossible.'
  } finally {
    saving.value = false
  }
}
onMounted(load)
</script>
<template>
  <div style="max-width: 850px" aria-live="polite">
    <div class="mb-7">
      <div class="eyebrow">Organisation</div>
      <h1 class="font-heading text-h3">Paramètres</h1>
    </div>
    <v-skeleton-loader v-if="loading" type="card" /><template v-else
      ><v-alert v-if="success" type="success" closable class="mb-4" @click:close="success = ''">{{
        success
      }}</v-alert
      ><v-alert v-if="error" type="error" class="mb-4"
        >{{ error }}<template #append><v-btn @click="load">Recharger</v-btn></template></v-alert
      ><v-card class="fleet-card"
        ><v-card-text class="pa-6"
          ><v-form ref="formRef"
            ><v-text-field
              v-model="form.organization_name"
              label="Nom de l’organisation *"
              maxlength="150"
              :rules="[required]" /><v-row
              ><v-col cols="12" sm="6"
                ><v-text-field
                  v-model="form.currency"
                  label="Devise ISO *"
                  maxlength="3"
                  :rules="[required, currency]"
                  @update:model-value="(v) => (form.currency = String(v).toUpperCase())" /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field
                  v-model="form.timezone"
                  label="Fuseau horaire *"
                  maxlength="80"
                  :rules="[required]" /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field
                  v-model.number="form.alert_horizon_days"
                  type="number"
                  min="1"
                  max="365"
                  label="Horizon des alertes (jours) *"
                  :rules="[required, horizon]" /></v-col
              ><v-col cols="12" sm="6"
                ><v-text-field
                  v-model.number="form.default_tax_rate"
                  type="number"
                  min="0"
                  max="100"
                  step="0.01"
                  label="TVA par défaut (%) *"
                  :rules="[required, tax]" /></v-col></v-row
          ></v-form>
          <p class="text-caption">
            Version {{ form.version }} — la sauvegarde détecte les modifications concurrentes.
          </p></v-card-text
        ><v-card-actions class="pa-6 pt-0 justify-end"
          ><v-btn color="primary" :loading="saving" @click="save"
            >Enregistrer</v-btn
          ></v-card-actions
        ></v-card
      ></template
    >
  </div>
</template>
