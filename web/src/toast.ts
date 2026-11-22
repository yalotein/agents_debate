// Toasts, top right under the app bar (design 30 section 0.5 #40). Never red; errors stay in place.
import { ref } from 'vue'

export interface Toast {
  id: number
  text: string
}
export const toasts = ref<Toast[]>([])
let next = 0

export function toast(text: string): void {
  toasts.value.push({ id: next++, text })
}
