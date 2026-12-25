// Runs before the first paint, so the page never flashes in the wrong theme.
(() => {
  let t = null
  try { t = localStorage.getItem('theme') } catch {}
  const dark = t === 'dark' || (t !== 'light' && matchMedia('(prefers-color-scheme: dark)').matches)
  document.documentElement.dataset.theme = dark ? 'dark' : 'light'
  document.querySelector('meta[name=theme-color]').content = dark ? '#2b1420' : '#f7d7ae'
})()
