import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

const API_PROXY_TARGET = 'http://localhost:8000'

export default defineConfig(({ command }) => ({
  plugins: [vue()],
  define: {
    // The built app is served by the API itself, so there is no proxy to name.
    __API_PROXY_TARGET__: command === 'serve' ? JSON.stringify(API_PROXY_TARGET) : 'undefined',
  },
  server: {
    port: 5173,
    proxy: {
      '/api': { target: API_PROXY_TARGET, changeOrigin: true },
    },
  },
  test: {
    include: ['tests/**/*.test.ts'],
    environment: 'node',
  },
}))
