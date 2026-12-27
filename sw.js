/* Kavach service worker.
 * Makes the app installable on Android/desktop Chrome and lets the shell open instantly.
 * Browser-only copy: there is no server, so everything here is a static file. */
const BASE = "/kavach-ai";
const CACHE = "kavach-pages-v1";
const SHELL = ["/", "/guardian/", "/manifest.json", "/guardian-manifest.json", "/icon-192.png", "/icon-512.png"].map((p) => BASE + p);

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE)
      .then((c) => c.addAll(SHELL))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    // Other projects share this github.io address, so only Kavach's own old caches are removed.
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith("kavach-") && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== self.location.origin) return;
  if (!url.pathname.startsWith(`${BASE}/`)) return;

  // Build output under /_next/static has a content hash in the name, so it is safe to serve from cache first.
  if (url.pathname.startsWith(`${BASE}/_next/static/`)) {
    event.respondWith(
      caches.match(req).then(
        (hit) =>
          hit ||
          fetch(req).then((res) => {
            const copy = res.clone();
            caches.open(CACHE).then((c) => c.put(req, copy));
            return res;
          }),
      ),
    );
    return;
  }

  // Everything else (pages, icons, samples): network first, cached copy when offline.
  event.respondWith(
    fetch(req)
      .then((res) => {
        if (res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(req, copy));
        }
        return res;
      })
      .catch(() => caches.match(req, { ignoreSearch: true }).then((hit) => hit || caches.match(`${BASE}/`))),
  );
});
