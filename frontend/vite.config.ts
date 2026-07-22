import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: { proxy: { '/api': { target: 'http://localhost:8000' } } },
  test: {
    environment: 'jsdom',
    clearMocks: true,
  },
})
