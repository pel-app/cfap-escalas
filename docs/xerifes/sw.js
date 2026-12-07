/* App Xerifes (teste): guarda a própria tela para abrir rápido; os dados vêm sempre do banco dos Xerifes. */
const CACHE = "xerifes-v2";
const ARQ = ["./", "./manifest.webmanifest", "./icone-192.png", "./config.js", "./lib/pdf.min.js", "./lib/jszip.min.js", "./lib/xlsx.full.min.js"];
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(ARQ)).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const r = e.request;
  if (r.method !== "GET" || new URL(r.url).origin !== location.origin) return;   // site do CFAP: sempre pela internet
  e.respondWith(fetch(r, {cache: "no-cache"}).then(x => { if (x.ok) { const c2 = x.clone(); caches.open(CACHE).then(c => c.put(r, c2)); } return x; })
    .catch(() => caches.match(r, {ignoreSearch: true})));
});
