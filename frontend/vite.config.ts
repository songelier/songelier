import { fileURLToPath, URL } from 'node:url'

import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueDevTools from 'vite-plugin-vue-devtools'
import tailwindcss from '@tailwindcss/vite'

import { demoServer } from './vite.demo.ts'

// https://vite.dev/config/
export default defineConfig(({ mode }) => ({
  plugins: [
    vue(),
    vueDevTools(),
    tailwindcss(),
    // The dev loop's stand-in for the demo's server.
    mode === 'demo' && demoServer(loadEnv(mode, process.cwd(), '').DEMO_PASSWORD),
  ],
  // The public demo's build (src/demo/), with `--mode demo` or
  // VITE_SONGELIER_DEMO=true. A literal, so any other build leaves the demo out.
  define: {
    __SONGELIER_DEMO__: JSON.stringify(loadEnv(mode, process.cwd()).VITE_SONGELIER_DEMO === 'true'),
  },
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
}))
