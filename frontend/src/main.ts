import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import { setUnauthorizedHandler } from './api'
import router from './router'
import { useSessionStore } from './stores/session'
import './assets/main.css'

const app = createApp(App)

app.use(createPinia())
app.use(router)

// The session ran out or was ended elsewhere: back to the login page.
setUnauthorizedHandler(() => {
  const session = useSessionStore()
  if (!session.member) return
  session.member = null
  router.push({ name: 'login', query: { redirect: router.currentRoute.value.fullPath } })
})

app.mount('#app')
