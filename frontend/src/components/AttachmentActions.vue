<script setup lang="ts">
import { shallowRef } from 'vue'
import { useDisplay } from 'vuetify'
import { http } from '../api/http'
import { downloadAttachment, uploadAttachment, validateAttachment } from '../api/attachments'

const props = defineProps<{
  itemId: number
  hasFile: boolean
  basePath: string
  endpoint: 'receipt' | 'attachment'
  filename: string
  label: string
}>()
const emit = defineEmits<{ changed: [] }>()
const { mobile } = useDisplay()
const uploadDialog = shallowRef(false)
const deleteDialog = shallowRef(false)
const file = shallowRef<File | null>(null)
const loadingId = shallowRef<number | null>(null)
const error = shallowRef('')
const success = shallowRef('')
const snackbar = shallowRef(false)
const path = () => `${props.basePath}/${props.itemId}/${props.endpoint}`
function openUpload() {
  error.value = ''
  file.value = null
  uploadDialog.value = true
}
function openDelete() {
  error.value = ''
  deleteDialog.value = true
}

async function upload() {
  const validationError = validateAttachment(file.value)
  if (validationError) {
    error.value = validationError
    return
  }
  loadingId.value = props.itemId
  error.value = ''
  try {
    await uploadAttachment(path(), file.value!)
    uploadDialog.value = false
    file.value = null
    success.value = `${props.label} enregistré.`
    snackbar.value = true
    emit('changed')
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Envoi impossible.'
  } finally {
    loadingId.value = null
  }
}
async function download() {
  loadingId.value = props.itemId
  error.value = ''
  try {
    await downloadAttachment(path(), props.filename)
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Téléchargement impossible.'
  } finally {
    loadingId.value = null
  }
}
async function remove() {
  loadingId.value = props.itemId
  error.value = ''
  try {
    await http.delete(path())
    deleteDialog.value = false
    success.value = `${props.label} supprimé.`
    snackbar.value = true
    emit('changed')
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Suppression impossible.'
  } finally {
    loadingId.value = null
  }
}
</script>
<template>
  <span class="d-inline-flex">
    <v-btn
      :icon="hasFile ? 'mdi-file-replace-outline' : 'mdi-paperclip-plus'"
      variant="text"
      :aria-label="hasFile ? `Remplacer ${label}` : `Ajouter ${label}`"
      @click="openUpload"
    />
    <v-btn
      v-if="hasFile"
      icon="mdi-download"
      variant="text"
      :loading="loadingId === itemId"
      :aria-label="`Télécharger ${label}`"
      @click="download"
    />
    <v-btn
      v-if="hasFile"
      icon="mdi-paperclip-remove"
      variant="text"
      color="error"
      :aria-label="`Supprimer ${label}`"
      @click="openDelete"
    />
    <v-dialog v-model="uploadDialog" :fullscreen="mobile" max-width="560" persistent
      ><v-card>
        <v-card-title class="pa-6">{{ hasFile ? 'Remplacer' : 'Ajouter' }} {{ label }}</v-card-title
        ><v-card-text>
          <v-alert v-if="error" type="error" class="mb-4">{{ error }}</v-alert>
          <v-file-input
            v-model="file"
            accept="application/pdf,image/jpeg,image/png"
            label="PDF, JPEG ou PNG — 10 Mio maximum"
          /> </v-card-text
        ><v-card-actions class="pa-6 justify-end"
          ><v-btn :disabled="loadingId === itemId" @click="uploadDialog = false">Annuler</v-btn>
          <v-btn color="primary" :loading="loadingId === itemId" @click="upload"
            >Enregistrer</v-btn
          ></v-card-actions
        ></v-card
      ></v-dialog
    >
    <v-dialog v-model="deleteDialog" max-width="480"
      ><v-card
        ><v-card-title class="pa-6">Supprimer {{ label }} ?</v-card-title>
        <v-card-actions class="pa-6 justify-end"
          ><v-btn :disabled="loadingId === itemId" @click="deleteDialog = false">Annuler</v-btn>
          <v-btn color="error" :loading="loadingId === itemId" @click="remove"
            >Supprimer</v-btn
          ></v-card-actions
        ></v-card
      ></v-dialog
    >
    <v-snackbar v-model="snackbar" timeout="3000" color="success">{{ success }}</v-snackbar>
  </span>
</template>
