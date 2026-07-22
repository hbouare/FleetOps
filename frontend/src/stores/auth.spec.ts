import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

const { post, setAccessToken, setAuthFailureHandler } = vi.hoisted(() => ({
  post: vi.fn(),
  setAccessToken: vi.fn(),
  setAuthFailureHandler: vi.fn(),
}))

vi.mock('../api/http', () => ({
  http: { post },
  setAccessToken,
  setAuthFailureHandler,
}))

import { useAuthStore } from './auth'

const user = {
  id: 1,
  email: 'admin@fleetops.fr',
  full_name: 'Sofia Martin',
  role: 'admin' as const,
}

describe('auth store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('authenticates a user and stores the access token', async () => {
    post.mockResolvedValueOnce({ data: { access_token: 'token-login', user } })
    const auth = useAuthStore()

    await auth.login(user.email, 'correct-password')

    expect(post).toHaveBeenCalledWith('/auth/login', {
      email: user.email,
      password: 'correct-password',
    })
    expect(setAccessToken).toHaveBeenCalledWith('token-login')
    expect(auth.user).toEqual(user)
    expect(auth.isAuthenticated).toBe(true)
  })

  it('restores an authenticated session and marks the store ready', async () => {
    post.mockResolvedValueOnce({ data: { access_token: 'token-refresh', user } })
    const auth = useAuthStore()

    await auth.restore()

    expect(post).toHaveBeenCalledWith('/auth/refresh')
    expect(setAccessToken).toHaveBeenCalledWith('token-refresh')
    expect(auth.user).toEqual(user)
    expect(auth.ready).toBe(true)
  })

  it('handles an expired session without leaving the store loading', async () => {
    post.mockRejectedValueOnce(new Error('expired'))
    const auth = useAuthStore()

    await expect(auth.restore()).resolves.toBeUndefined()

    expect(auth.user).toBeNull()
    expect(auth.isAuthenticated).toBe(false)
    expect(auth.ready).toBe(true)
  })

  it('logs out and clears both token and user', async () => {
    post.mockResolvedValueOnce({ data: { access_token: 'token-login', user } })
    post.mockResolvedValueOnce({ data: undefined })
    const auth = useAuthStore()
    await auth.login(user.email, 'correct-password')

    await auth.logout()

    expect(post).toHaveBeenLastCalledWith('/auth/logout')
    expect(setAccessToken).toHaveBeenLastCalledWith(null)
    expect(auth.user).toBeNull()
    expect(auth.isAuthenticated).toBe(false)
  })
})
