// RIZINダッシュボードを機内などで見るための保存。保存は画面の「機内用に保存」ボタンから。
// 通信できる時は通信を使い、できない(3秒以内に返らない)時だけ保存分を返す。
const CACHE = "rizin-offline-v1";
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin) return;
  e.respondWith((async () => {
    const hit = await caches.match(e.request, { ignoreSearch: true, cacheName: CACHE });
    if (!hit) return fetch(e.request);
    try {
      const r = await Promise.race([fetch(e.request), new Promise((_, ng) => setTimeout(ng, 3000))]);
      return r.ok ? r : hit;
    } catch (err) { return hit; }
  })());
});
