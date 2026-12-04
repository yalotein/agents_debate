// Runs before first paint (design 31 section 5, ruling F61): reads stored theme or prefers-color-scheme
// and sets documentElement.dataset.theme and class "dark" synchronously. A file, not inline: CSP 'self'.
;(function () {
  var choice = null
  try {
    choice = localStorage.getItem('ds.theme')
  } catch {
    choice = null
  }
  var prefersLight = typeof matchMedia === 'function' && matchMedia('(prefers-color-scheme: light)').matches
  var light = choice === 'light' || (choice !== 'dark' && prefersLight)
  var root = document.documentElement
  root.dataset.theme = light ? 'light' : 'dark'
  root.classList.toggle('dark', !light)
})()
