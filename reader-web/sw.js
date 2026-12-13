/* 墨读 Service Worker
   策略：
   - /api/ ：network-first，失败回落缓存（离线续读已看章节）
   - 静态资源：stale-while-revalidate（先给缓存，后台更新，下次生效）
   - 导航请求：network-first，保证更新能下发
*/
const VERSION = 'md-v3';
const SHELL = [
  '/reader/style.css',
  '/reader/reader.js',
  '/reader/icons/icon-192.png',
  '/reader/icons/icon-512.png',
];

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(VERSION)
      .then((c) => Promise.allSettled(SHELL.map((u) => c.add(u))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);
  if (url.origin !== location.origin) return;

  // 1) 导航（打开页面）：network-first，新版本能立刻拿到
  if (req.mode === 'navigate' || url.pathname === '/' || url.pathname.endsWith('.html')) {
    e.respondWith(
      fetch(req)
        .then((r) => {
          const copy = r.clone();
          caches.open(VERSION).then((c) => c.put(req, copy));
          return r;
        })
        .catch(() => caches.match(req).then((hit) => hit || caches.match('/')))
    );
    return;
  }

  // 2) API：network-first
  if (url.pathname.startsWith('/api/')) {
    e.respondWith(
      fetch(req)
        .then((r) => {
          if (r.ok) {
            const copy = r.clone();
            caches.open(VERSION).then((c) => c.put(req, copy));
          }
          return r;
        })
        .catch(() => caches.match(req))
    );
    return;
  }

  // 3) 静态资源：stale-while-revalidate
  e.respondWith(
    caches.match(req).then((hit) => {
      const network = fetch(req).then((r) => {
        if (r.ok) {
          const copy = r.clone();
          caches.open(VERSION).then((c) => c.put(req, copy));
        }
        return r;
      }).catch(() => hit);
      return hit || network;
    })
  );
});
