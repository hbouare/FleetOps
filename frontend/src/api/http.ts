import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'

type RetryableRequest = InternalAxiosRequestConfig & { _retry?: boolean }

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status?: number,
    public readonly code?: string,
    public readonly details?: unknown,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

const baseURL = import.meta.env.VITE_API_URL ?? '/api/v1'
export const http = axios.create({
  baseURL,
  withCredentials: true,
  timeout: 15000,
})
const refreshClient = axios.create({ baseURL, withCredentials: true, timeout: 15000 })
let token: string | null = null
let refreshPromise: Promise<string> | null = null
let authFailureHandler: (() => void) | null = null

export const setAccessToken = (value: string | null) => {
  token = value
}
export const setAuthFailureHandler = (handler: () => void) => {
  authFailureHandler = handler
}

function toApiError(error: unknown) {
  if (!(error instanceof AxiosError)) {
    return error instanceof Error ? error : new ApiError('Une erreur est survenue.')
  }

  const status = error.response?.status
  const body = error.response?.data as
    | {
        detail?: { message?: string; code?: string; details?: unknown } | unknown[]
        message?: string
        code?: string
        details?: unknown
      }
    | undefined
  const detail = body?.detail
  const message =
    (detail && !Array.isArray(detail) ? detail.message : undefined) ??
    body?.message ??
    (Array.isArray(detail) ? 'Certaines informations saisies sont invalides.' : undefined) ??
    (status ? `Le serveur a retourné une erreur (${status}).` : 'Le serveur est injoignable.')
  const code = body?.code ?? (!Array.isArray(detail) ? detail?.code : undefined)
  const details = body?.details ?? (Array.isArray(detail) ? detail : detail?.details)

  return new ApiError(message, status, code, details)
}

async function refreshAccessToken() {
  if (!refreshPromise) {
    refreshPromise = refreshClient
      .post('/auth/refresh')
      .then(({ data }) => {
        setAccessToken(data.access_token)
        return data.access_token as string
      })
      .catch((error) => {
        setAccessToken(null)
        authFailureHandler?.()
        throw error
      })
      .finally(() => {
        refreshPromise = null
      })
  }
  return refreshPromise
}

http.interceptors.request.use((config) => {
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})
http.interceptors.response.use(undefined, async (error: AxiosError) => {
  const request = error.config as RetryableRequest | undefined
  const isAuthRequest = request?.url?.startsWith('/auth/')

  if (error.response?.status === 401 && request && !request._retry && !isAuthRequest) {
    request._retry = true
    try {
      const accessToken = await refreshAccessToken()
      request.headers.Authorization = `Bearer ${accessToken}`
      return await http(request)
    } catch {
      // The normalized original response is more useful to the caller than the refresh failure.
    }
  }

  return Promise.reject(toApiError(error))
})
