// Shows phone alerts sent by the backend (Web Push) and opens the right screen when one is tapped.
self.addEventListener('install', () => self.skipWaiting())
// Take control of open tabs at once, so tapping an alert works on the very first visit too.
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()))

self.addEventListener('push', event => {
  let data = {}
  try {
    data = event.data ? event.data.json() : {}
  } catch {
    data = { body: event.data ? event.data.text() : '' }
  }
  event.waitUntil(
    self.registration.showNotification(data.title || 'Angithi Guardian', {
      body: data.body || '',
      icon: '/icon-192.png',
      badge: '/icon-192.png',
      tag: data.url || 'alert',
      renotify: true,
      requireInteraction: true,
      vibrate: [400, 200, 400, 200, 400],
      data: { url: data.url || '/' },
    }),
  )
})

self.addEventListener('notificationclick', event => {
  event.notification.close()
  const url = new URL(event.notification.data.url, self.location.origin).href
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(list => {
      const open = list.find(c => c.url.startsWith(self.location.origin))
      if (!open) return self.clients.openWindow(url)
      return open
        .navigate(url)
        .then(c => (c || open).focus())
        .catch(() => open.focus().then(() => open.postMessage({ open: url })))
    }),
  )
})
