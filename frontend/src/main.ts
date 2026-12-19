import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import { setUnauthorizedHandler } from './api'
import router from './router'
import { useSessionStore } from './stores/session'
import { DEMO } from './demo'
import { installDemo } from './demo/install'
import './assets/main.css'

const app = createApp(App)

app.use(createPinia())
// Before the router starts, so the first page is already the demo's.
if (DEMO) installDemo(router)
app.use(router)

// The session ran out or was ended elsewhere: back to the login page.
setUnauthorizedHandler(() => {
  const session = useSessionStore()
  if (!session.member) return
  session.member = null
  router.push({ name: 'login', query: { redirect: router.currentRoute.value.fullPath } })
})

app.mount('#app')
