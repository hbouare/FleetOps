<script setup lang="ts">
import { shallowRef } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
const email = shallowRef(''),
  password = shallowRef(''),
  loading = shallowRef(false),
  error = shallowRef(''),
  auth = useAuthStore(),
  router = useRouter(),
  route = useRoute()
async function submit() {
  loading.value = true
  error.value = ''
  try {
    await auth.login(email.value, password.value)
    await router.push(String(route.query.redirect ?? '/'))
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Connexion impossible'
  } finally {
    loading.value = false
  }
}
</script>
<template>
  <v-main
    ><v-container fluid class="fill-height pa-0"
      ><v-row no-gutters class="fill-height"
        ><v-col cols="12" md="7" class="d-none d-md-flex bg-primary pa-12 align-end"
          ><div class="mb-12" style="max-width: 650px">
            <div class="eyebrow text-amber-lighten-1 mb-4">Pilotage de flotte</div>
            <h1 class="font-heading text-h2 text-white mb-5">
              Gardez chaque véhicule en mouvement.
            </h1>
            <p class="text-h6 text-blue-grey-lighten-3">
              Une vision nette du parc, des échéances et des coûts. Toutes les décisions
              opérationnelles au même endroit.
            </p>
          </div></v-col
        ><v-col cols="12" md="5" class="d-flex align-center"
          ><v-container style="max-width: 480px" class="pa-8"
            ><v-avatar color="primary" rounded="lg" size="54" class="mb-8"
              ><v-icon size="30">mdi-routes</v-icon></v-avatar
            >
            <h2 class="font-heading text-h3 mb-2">Bon retour</h2>
            <p class="text-medium-emphasis mb-8">Connectez-vous à votre espace FleetOps.</p>
            <v-alert v-if="error" type="error" variant="tonal" class="mb-4">{{ error }}</v-alert
            ><v-alert
              v-else-if="route.query.password_changed"
              type="success"
              variant="tonal"
              class="mb-4"
              >Mot de passe modifié. Reconnectez-vous.</v-alert
            ><v-form @submit.prevent="submit"
              ><v-text-field
                v-model="email"
                label="Adresse e-mail"
                prepend-inner-icon="mdi-email-outline"
                type="email"
                autocomplete="username"
                class="mb-2"
              /><v-text-field
                v-model="password"
                label="Mot de passe"
                prepend-inner-icon="mdi-lock-outline"
                type="password"
                autocomplete="current-password"
              /><v-btn
                type="submit"
                block
                color="primary"
                size="large"
                :loading="loading"
                class="mt-4"
                >Se connecter</v-btn
              ></v-form
            >
          </v-container></v-col
        ></v-row
      ></v-container
    ></v-main
  >
</template>
