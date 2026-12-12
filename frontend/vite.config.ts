import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueDevTools from 'vite-plugin-vue-devtools'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue(), vueDevTools(), tailwindcss()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    // The backend runs separately in dev (`uv run songelier serve --reload`).
    // Proxying keeps the SPA and API on one origin, so session cookies just work.
    proxy: {
      '/api': 'http://127.0.0.1:8000',
      // OpenSubsonic, for phone apps (they use the address Settings shows).
      '/rest': 'http://127.0.0.1:8000',
    },
  },
})
