import { http } from './http'

const allowedTypes = ['application/pdf', 'image/jpeg', 'image/png']
const maxBytes = 10 * 1024 * 1024

export function validateAttachment(file: File | null) {
  if (!file) return 'Sélectionnez un fichier.'
  if (!allowedTypes.includes(file.type)) return 'Utilisez un fichier PDF, JPEG ou PNG.'
  if (file.size > maxBytes) return 'Le fichier ne doit pas dépasser 10 Mio.'
  return null
}

export async function uploadAttachment(path: string, file: File) {
  const data = new FormData()
  data.append('file', file)
  await http.post(path, data)
}

export async function downloadAttachment(path: string, filename: string) {
  const { data } = await http.get<Blob>(path, { responseType: 'blob' })
  const url = URL.createObjectURL(data)
  try {
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = filename
    anchor.click()
  } finally {
    setTimeout(() => URL.revokeObjectURL(url), 0)
  }
}
