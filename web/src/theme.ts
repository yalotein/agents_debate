// Theme (design 31 section 5): Light, Dark or System, kept in localStorage["ds.theme"]. System with
// no preference is dark. public/theme-init.js applies the stored choice before first paint.
import { ref, watch } from 'vue'

export type Theme = 'light' | 'dark' | 'system'
const KEY = 'ds.theme'
const query = typeof window.matchMedia === 'function' ? window.matchMedia('(prefers-color-scheme: light)') : null

function stored(): Theme {
  const value = localStorage.getItem(KEY)
  return value === 'light' || value === 'dark' ? value : 'system'
}

export const theme = ref<Theme>(stored())

function apply(): void {
  const light = theme.value === 'light' || (theme.value === 'system' && Boolean(query?.matches))
  document.documentElement.dataset.theme = light ? 'light' : 'dark'
  document.documentElement.classList.toggle('dark', !light)
  // The browser bar takes bgSecondary (31 section 5.7), read from the tokens, not repeated here.
  const colour = getComputedStyle(document.documentElement).getPropertyValue('--ds-bg-secondary').trim()
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', colour)
}

export function setTheme(value: Theme): void {
  theme.value = value
}

watch(theme, (value) => {
  if (value === 'system') localStorage.removeItem(KEY)
  else localStorage.setItem(KEY, value)
  apply()
})
query?.addEventListener('change', apply)
apply()
