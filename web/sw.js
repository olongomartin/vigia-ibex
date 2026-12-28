// Abrir sin conexión. Siempre se pide primero a la red; lo guardado solo sale si la red falla o tarda demasiado.
// Solo toca archivos de la propia app: ni Kraken, ni GitHub, ni la cartera, que vive en localStorage.
const CAJA = "vigia:" + new URL("./", self.location).pathname, ESPERA = 7000;
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method != "GET" || u.origin != self.location.origin) return;
  u.search = u.hash = "";
  if (u.pathname.endsWith("/index.html")) u.pathname = u.pathname.slice(0, -10);
  e.respondWith((async () => {
    const caja = await caches.open(CAJA), clave = u.href, vieja = await caja.match(clave);
    const red = fetch(e.request).then(r => {
      if (r.ok && r.status == 200) { const c = r.clone(); e.waitUntil(caja.put(clave, c).catch(() => {})); }
      return r;
    });
    if (!vieja) return red;
    red.catch(() => {});
    return Promise.race([red.then(r => r.status >= 500 ? vieja : r), new Promise(k => setTimeout(() => k(vieja), ESPERA))]).catch(() => vieja);
  })());
});
