import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueDevTools from 'vite-plugin-vue-devtools'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue(), vueDevTools(), tailwindcss()],
  // The worker that reads tags loads the code for each format when it needs it.
  worker: { format: 'es' },
  // Found only when the worker starts, it would reload the page in the dev loop.
  optimizeDeps: { include: ['music-metadata'] },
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
