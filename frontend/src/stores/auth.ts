import { computed, shallowRef } from 'vue'
import { defineStore } from 'pinia'
import { http, setAccessToken, setAuthFailureHandler } from '../api/http'
import type { User } from '../types'
export const useAuthStore = defineStore('auth', () => {
  const user = shallowRef<User | null>(null)
  const ready = shallowRef(false)
  const isAuthenticated = computed(() => !!user.value)
  setAuthFailureHandler(() => {
    user.value = null
    if (window.location.pathname !== '/login') {
      const redirect = `${window.location.pathname}${window.location.search}${window.location.hash}`
      window.location.assign(`/login?redirect=${encodeURIComponent(redirect)}`)
    }
  })
  async function login(email: string, password: string) {
    const { data } = await http.post('/auth/login', { email, password })
    setAccessToken(data.access_token)
    user.value = data.user
  }
  async function restore() {
    try {
      const { data } = await http.post('/auth/refresh')
      setAccessToken(data.access_token)
      user.value = data.user
    } catch {
      user.value = null
    } finally {
      ready.value = true
    }
  }
  async function logout() {
    try {
      await http.post('/auth/logout')
    } finally {
      setAccessToken(null)
      user.value = null
    }
  }
  return { user, ready, isAuthenticated, login, restore, logout }
})
