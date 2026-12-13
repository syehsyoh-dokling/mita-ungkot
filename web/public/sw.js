/* Offline shell: cache the app files on install, serve them when the network is gone.
   API calls are never cached here; saved plans live in IndexedDB-free localStorage (see src/offline.ts). */
const SHELL = "mita-shell-v6";

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(SHELL);
    await cache.addAll(["/", "/manifest.webmanifest", "/icon.svg", "/icon-192.png", "/gate-fisher.webp", "/gate-boat.webp", "/home-lighthouse.webp"]);
    // the page names its hashed script and style files; without them a first visit would open blank when offline
    const page = await (await fetch("/", { cache: "no-store" })).text();
    const assets = [...new Set(page.match(/\/assets\/[\w.-]+\.(?:js|css)/g) || [])];
    await cache.addAll(assets).catch(() => undefined);
  })());
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== SHELL).map((k) => caches.delete(k)))),
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== location.origin || url.pathname.startsWith("/api/")) return;
  event.respondWith(
    fetch(req)
      .then((res) => {
        if (res.ok) {
          const copy = res.clone();
          caches.open(SHELL).then((c) => c.put(req, copy));
        }
        return res;
      })
      // only a page navigation falls back to the app shell; a missing script must fail, not come back as HTML
      .catch(() => caches.match(req).then((hit) => hit || (req.mode === "navigate" ? caches.match("/") : Response.error()))),
  );
});
