/* Радар эмитента — service worker (offline-first for the demo hall).
   Strategy:
   - Navigations: network-first, fall back to cached index (seamless offline).
   - Same-origin assets (json/js/css/img): stale-while-revalidate.
   - /api/*: never intercepted (app degrades gracefully on its own).
*/
const VERSION = 'radar-v13';
// Max wait for the network on a navigation before serving cache (demo-hall safety:
// slow/dead Wi-Fi must never hang the first paint > ~2s).
const NET_TIMEOUT = 2000;
const CORE = [
  './',
  './index.html',
  './cards.json',
  './favorites_pulse.json',
  './favorites_list.json',
  './fallback_cards.js',
  './manifest.webmanifest',
  './fonts/manrope.css',
  './fonts/manrope-latin-wght-normal.woff2',
  './fonts/manrope-cyrillic-wght-normal.woff2',
  './fonts/manrope-latin-ext-wght-normal.woff2',
  './fonts/manrope-cyrillic-ext-wght-normal.woff2',
  './icon-192.png',
  './icon-512.png',
  './icon-512-maskable.png',
  './apple-touch-icon.png',
  './learn.html',
  './pilot.html'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(VERSION)
      .then((c) => Promise.allSettled(CORE.map((u) => c.add(u))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

function networkFirst(req) {
  // Race the network against NET_TIMEOUT. On slow/dead network, serve cache fast
  // (and still let the in-flight fetch refresh the cache in the background).
  return new Promise((resolve) => {
    let settled = false;
    const fallback = () =>
      caches.match(req)
        .then((cached) => cached || caches.match('./index.html'))
        .catch(() => caches.match('./index.html'));

    const timer = setTimeout(() => {
      if (settled) return;
      settled = true;
      fallback().then(resolve);
    }, NET_TIMEOUT);

    fetch(req)
      .then((res) => {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(VERSION).then((c) => c.put(req, copy)).catch(() => {});
        }
        if (!settled) {
          settled = true;
          clearTimeout(timer);
          resolve(res);
        }
      })
      .catch(() => {
        if (!settled) {
          settled = true;
          clearTimeout(timer);
          fallback().then(resolve);
        }
      });
  });
}

function staleWhileRevalidate(req) {
  return caches.match(req).then((cached) => {
    const network = fetch(req)
      .then((res) => {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(VERSION).then((c) => c.put(req, copy)).catch(() => {});
        }
        return res;
      })
      .catch(() => cached);
    return cached || network;
  });
}

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return; // let POST (comments/pilot) pass through
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return; // fonts/CDN: let browser handle
  if (url.pathname.startsWith('/api/')) return;    // API: app handles failure

  // Живые данные (снимок «Пульса», карточки, алерты) — network-first, чтобы после
  // обновления на сервере (cron) не показывать устаревший снимок из кэша.
  if (/\/(favorites_list|favorites_pulse|cards|alerts)\.json$/.test(url.pathname)) {
    event.respondWith(networkFirst(req));
    return;
  }

  if (req.mode === 'navigate') {
    event.respondWith(networkFirst(req));
    return;
  }
  event.respondWith(staleWhileRevalidate(req));
});

// ── Web Push: показ уведомления ───────────────────────────────────────
// Payload (JSON): {title, body, url, tag, alert_id, demo}
self.addEventListener('push', (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch (e) {
    try { data = { body: event.data.text() }; } catch (_) { data = {}; }
  }
  const title = data.title || 'Радар эмитента';
  const body = data.body || 'Новое событие по вашей бумаге.';
  const url = data.url || './';
  event.waitUntil(
    self.registration.showNotification(title, {
      body: body,
      icon: 'icon-192.png',
      badge: 'icon-192.png',
      tag: data.tag || 'radar-alert',
      renotify: true,
      data: { url: url, alert_id: data.alert_id || null, demo: !!data.demo }
    })
  );
});

// ── Web Push: клик по уведомлению ─────────────────────────────────────
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const target = (event.notification.data && event.notification.data.url) || './';
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clientsArr) => {
      for (const client of clientsArr) {
        if (client.url && client.url.indexOf(self.registration.scope) === 0 && 'focus' in client) {
          if ('navigate' in client) {
            return client.navigate(target).then(() => client.focus()).catch(() => client.focus());
          }
          return client.focus();
        }
      }
      if (self.clients.openWindow) return self.clients.openWindow(target);
    })
  );
});
