/* App do CFAP: guarda as telas visitadas para abrir sem internet (só leitura) e mostra aviso quando offline. */
const CACHE = "cfap-v2";
const BASICO = ["/static/css/sistema.css", "/static/js/sistema.js", "/static/app/icone-192.png", "/offline/"];
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(BASICO)).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const r = e.request;
  if (r.method !== "GET" || new URL(r.url).origin !== location.origin) return;
  if (r.url.includes("/static/")) {   // arquivos fixos: do cache, atualizando por trás
    e.respondWith(caches.open(CACHE).then(async c => {
      const v = await c.match(r);
      const rede = fetch(r).then(x => { if (x.ok) c.put(r, x.clone()); return x; }).catch(() => v);
      return v || rede;
    }));
    return;
  }
  if (r.mode === "navigate") {        // telas: sempre da internet (dados atuais); sem internet, a última cópia
    e.respondWith(fetch(r).then(x => {
      if (x.ok && !x.redirected) { const c2 = x.clone(); caches.open(CACHE).then(c => c.put(r, c2)); }
      return x;
    }).catch(async () => (await caches.match(r)) || caches.match("/offline/")));
  }
});
