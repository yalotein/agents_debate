import '@fontsource/inter/400.css'
import '@fontsource/inter/500.css'
import '@fontsource/inter/700.css'
import '@fontsource/space-grotesk/400.css'
import '@fontsource/space-grotesk/500.css'
import '@fontsource/space-grotesk/700.css'
import './styles/base.css'
import { createPinia } from 'pinia'
import { createApp } from 'vue'
import App from './App.vue'
import { fail } from './appError'
import { i18n } from './i18n'
import { router } from './router'
import './theme'

const app = createApp(App)
app.config.errorHandler = fail
app.use(createPinia()).use(i18n).use(router).mount('#app')
