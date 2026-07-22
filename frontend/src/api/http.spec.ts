import type { AxiosResponse, InternalAxiosRequestConfig } from 'axios'
import { AxiosError } from 'axios'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, http, setAccessToken } from './http'

function response(
  config: InternalAxiosRequestConfig,
  status: number,
  data: unknown,
): AxiosResponse {
  return {
    config,
    data,
    headers: {},
    status,
    statusText: String(status),
  }
}

function rejectWithResponse(status: number, data: unknown) {
  return (config: InternalAxiosRequestConfig) =>
    Promise.reject(
      new AxiosError(
        'Request failed',
        'ERR_BAD_RESPONSE',
        config,
        undefined,
        response(config, status, data),
      ),
    )
}

describe('HTTP client', () => {
  afterEach(() => {
    setAccessToken(null)
    vi.restoreAllMocks()
  })

  it('adds the bearer token to authenticated requests', async () => {
    setAccessToken('access-token')
    const adapter = vi.fn(async (config: InternalAxiosRequestConfig) =>
      response(config, 200, { ok: true }),
    )

    await http.get('/vehicles', { adapter })

    expect(adapter).toHaveBeenCalledOnce()
    expect(adapter.mock.calls[0]?.[0].headers.Authorization).toBe('Bearer access-token')
  })

  it('normalizes a backend business error', async () => {
    const details = { vehicle_id: 42 }

    await expect(
      http.get('/vehicles/42', {
        adapter: rejectWithResponse(409, {
          detail: { code: 'VEHICLE_ASSIGNED', message: 'Le véhicule est affecté.', details },
        }),
      }),
    ).rejects.toMatchObject({
      name: 'ApiError',
      message: 'Le véhicule est affecté.',
      status: 409,
      code: 'VEHICLE_ASSIGNED',
      details,
    } satisfies Partial<ApiError>)
  })

  it('turns FastAPI validation details into a comprehensible error', async () => {
    const validation = [{ loc: ['body', 'vin'], msg: 'Field required', type: 'missing' }]

    await expect(
      http.post('/vehicles', {}, { adapter: rejectWithResponse(422, { detail: validation }) }),
    ).rejects.toMatchObject({
      name: 'ApiError',
      message: 'Certaines informations saisies sont invalides.',
      status: 422,
      details: validation,
    } satisfies Partial<ApiError>)
  })

  it('uses a stable message when the server is unreachable', async () => {
    const adapter = (config: InternalAxiosRequestConfig) =>
      Promise.reject(new AxiosError('Network Error', 'ERR_NETWORK', config))

    await expect(http.get('/dashboard', { adapter })).rejects.toMatchObject({
      name: 'ApiError',
      message: 'Le serveur est injoignable.',
      status: undefined,
    } satisfies Partial<ApiError>)
  })
})
