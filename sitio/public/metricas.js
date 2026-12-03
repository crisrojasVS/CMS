// Avisa a la API del CMS de cada vista y del tiempo que la página estuvo visible.
// No usa cookies ni datos personales: solo un identificador aleatorio por navegador.
;(() => {
  const { api, post } = document.currentScript.dataset
  // La vista previa del panel no cuenta como visita.
  if (!api || location.pathname.includes('/api/preview/')) return

  const randomId = () =>
    crypto.randomUUID ? crypto.randomUUID() : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`
  let visitor
  try {
    visitor = localStorage.getItem('visitante') || randomId()
    localStorage.setItem('visitante', visitor)
  } catch {
    visitor = randomId()
  }

  const view = randomId()
  let visibleSince = document.visibilityState === 'visible' ? performance.now() : null
  let visibleTotal = 0

  const send = () => {
    const current = visibleSince === null ? 0 : performance.now() - visibleSince
    const body = {
      view_id: view,
      visitor_id: visitor,
      path: location.pathname.slice(0, 300),
      post_slug: post || null,
      seconds: Math.min(3600, Math.round((visibleTotal + current) / 1000)),
    }
    navigator.sendBeacon(`${api}/api/metrics/events`, JSON.stringify(body))
  }

  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') {
      visibleSince = performance.now()
      return
    }
    send()
    if (visibleSince !== null) visibleTotal += performance.now() - visibleSince
    visibleSince = null
  })
  addEventListener('pagehide', send)
  send()
})()
