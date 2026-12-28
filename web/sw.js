// Abrir sin conexión. Siempre se pide primero a la red; lo guardado solo sale si la red falla o tarda demasiado.
// Solo toca archivos de la propia app: ni Kraken, ni GitHub, ni la cartera, que vive en localStorage.
const CAJA = "vigia:" + new URL("./", self.location).pathname, ESPERA = 7000, ESPERA_APP = 2000;
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method != "GET" || u.origin != self.location.origin) return;
  u.search = u.hash = "";
  if (u.pathname.endsWith("/index.html")) u.pathname = u.pathname.slice(0, -10);
  e.respondWith((async () => {
    const caja = await caches.open(CAJA), clave = u.href, vieja = await caja.match(clave);
    // La letra y los iconos no cambian: sin esperar a la red
    if (vieja && /\.(woff2|png)$/.test(u.pathname)) return vieja;
    const red = fetch(e.request).then(r => {
      if (r.ok && r.status == 200) { const c = r.clone(); e.waitUntil(caja.put(clave, c).catch(() => {})); }
      return r;
    });
    // Al pulsar «Actualizar la app» (?v=) se espera a la nueva
    if (!vieja || e.request.mode == "navigate" && /[?&]v=/.test(e.request.url)) return vieja ? red.catch(() => vieja) : red;
    red.catch(() => {});
    return Promise.race([red.then(r => r.status >= 500 ? vieja : r), new Promise(k => setTimeout(() => k(vieja), e.request.mode == "navigate" ? ESPERA_APP : ESPERA))]).catch(() => vieja);
  })());
});
