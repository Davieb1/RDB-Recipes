/* RDB Recipes offline support (filled in by build.py).
   Pages: try the network first (so updates show), fall back to the saved copy with no signal.
   Other files: use the saved copy, fetch if missing. Login redirects are passed straight through. */
const VERSION = "rdb-__VERSION__";
const FILES = __FILES__;

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(VERSION);
    await Promise.all(FILES.map(async (url) => {
      try {
        const res = await fetch(url, { credentials: "include" });
        if (res.ok && !res.redirected) await cache.put(url, res);
      } catch (e) { /* offline or signed out: skip, it will be saved on first visit */ }
    }));
    self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) if (key !== VERSION) await caches.delete(key);
    await self.clients.claim();
  })());
});

function save(request, res) {
  if (res && res.ok && res.type === "basic" && !res.redirected) {
    const copy = res.clone();
    caches.open(VERSION).then((c) => c.put(request, copy));
  }
  return res;
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;
  if (req.url.includes("/cdn-cgi/")) return; // Cloudflare login: never cache
  if (req.mode === "navigate") {
    event.respondWith(fetch(req).then((res) => save(req, res)).catch(async () =>
      (await caches.match(req, { ignoreSearch: true })) ||
      (await caches.match("./index.html")) ||
      new Response("You're offline and this page hasn't been saved yet.", { headers: { "Content-Type": "text/plain" } })));
    return;
  }
  event.respondWith(caches.match(req, { ignoreSearch: true }).then((hit) =>
    hit || fetch(req).then((res) => save(req, res))));
});
