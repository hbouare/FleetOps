<script setup lang="ts">
defineProps<{ module: string; title: string }>()
const config: Record<string, [string, string, string]> = {
  drivers: [
    'mdi-account-group-outline',
    'Gérez les habilitations, disponibilités et échéances de permis.',
    'Ajouter un conducteur',
  ],
  assignments: [
    'mdi-swap-horizontal',
    'Suivez qui conduit quoi, depuis quand et jusqu’à quand.',
    'Nouvelle affectation',
  ],
  maintenances: [
    'mdi-wrench-clock',
    'Planifiez les interventions avant qu’elles ne deviennent urgentes.',
    'Planifier un entretien',
  ],
  alerts: [
    'mdi-alert-decagram-outline',
    'Priorisez les anomalies et échéances qui demandent une action.',
    'Recalculer les alertes',
  ],
  documents: [
    'mdi-file-document-outline',
    'Centralisez assurances, cartes grises et justificatifs.',
    'Ajouter un document',
  ],
  'fuel-records': [
    'mdi-gas-station-outline',
    'Mesurez les consommations et identifiez les écarts.',
    'Saisir un plein',
  ],
  incidents: [
    'mdi-car-brake-alert',
    'Déclarez et traitez les incidents de la flotte.',
    'Déclarer un incident',
  ],
  expenses: [
    'mdi-cash-multiple',
    'Analysez le coût total de possession de chaque véhicule.',
    'Ajouter une dépense',
  ],
  users: [
    'mdi-account-cog-outline',
    'Administrez les accès et les rôles.',
    'Inviter un utilisateur',
  ],
  settings: [
    'mdi-tune',
    'Adaptez les règles de fonctionnement de votre organisation.',
    'Enregistrer',
  ],
  profile: [
    'mdi-account-circle-outline',
    'Gérez vos informations et la sécurité du compte.',
    'Modifier le profil',
  ],
}
</script>
<template>
  <div>
    <div class="d-flex flex-wrap justify-space-between align-end mb-8 ga-4">
      <div>
        <div class="eyebrow mb-2">FleetOps</div>
        <h1 class="font-heading text-h3">{{ title }}</h1>
        <p class="text-medium-emphasis mt-2">{{ config[module]?.[1] }}</p>
      </div>
      <v-btn color="primary" prepend-icon="mdi-plus">{{ config[module]?.[2] }}</v-btn>
    </div>
    <v-card class="fleet-card" rounded="xl"
      ><v-card-text class="pa-12 text-center"
        ><v-avatar size="72" color="primary" variant="tonal" class="mb-5"
          ><v-icon size="36">{{ config[module]?.[0] }}</v-icon></v-avatar
        >
        <h2 class="font-heading text-h5 mb-2">Module prêt à être connecté</h2>
        <p class="text-medium-emphasis mx-auto" style="max-width: 550px">
          Le modèle de données est disponible dans l’API. Cette vue fournit une entrée cohérente au
          parcours et sera alimentée par l’endpoint {{ module }}.
        </p></v-card-text
      ></v-card
    >
  </div>
</template>
