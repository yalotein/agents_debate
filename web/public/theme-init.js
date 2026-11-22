// Runs before first paint (design 31 section 5): <html> ships with class "dark"; a stored or system
// choice of light removes it, so the page never flashes. A file, not inline: the CSP allows 'self' only.
;(function () {
  var choice = null
  try {
    choice = localStorage.getItem('ds.theme')
  } catch {
    choice = null
  }
  var light = choice === 'light' || (choice !== 'dark' && matchMedia('(prefers-color-scheme: light)').matches)
  if (light) document.documentElement.classList.remove('dark')
})()
