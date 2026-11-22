// The offline state of design 32 section 7.0: a banner, and every control that writes is disabled.
import { ref } from 'vue'

export const online = ref(navigator.onLine)
export const since = ref<Date | null>(null)

window.addEventListener('offline', () => {
  online.value = false
  since.value = new Date()
})
window.addEventListener('online', () => {
  online.value = true
})
