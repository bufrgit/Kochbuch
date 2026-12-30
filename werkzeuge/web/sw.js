/* Offline-Speicher der Kochbuch-App (Vorlage; webseite.py setzt Version und Liste ein).
   - Beim ersten Besuch werden App, alle Rezeptseiten und die kleinen Bilder im Handy abgelegt,
     danach lassen sich alle Rezepte auch ohne Internet lesen.
   - Seiten: erst Netz (damit Änderungen ankommen), bei Funkloch die gespeicherte Fassung.
   - Bilder und Schriften: aus dem Speicher, sonst aus dem Netz (und dann merken).
   - Der Online-Speicher des Wochenplans wird nie zwischengespeichert. */
const VERSION = "__VERSION__";
const CACHE = "kochbuch-" + VERSION;
const VORAB = __VORAB__;
const GRUND = VORAB.slice(0, 7);   // App-Gerüst: muss da sein

self.addEventListener("install", (e) => {
  e.waitUntil((async () => {
    const c = await caches.open(CACHE);
    await c.addAll(GRUND);
    // Rest in kleinen Paketen; einzelne Fehler stören nicht
    for (let i = 7; i < VORAB.length; i += 12) {
      await Promise.allSettled(VORAB.slice(i, i + 12).map((u) => c.add(u)));
    }
    // große Bilder, die schon angesehen wurden, aus dem alten Speicher übernehmen
    for (const k of await caches.keys()) {
      if (k === CACHE || !k.startsWith("kochbuch-")) continue;
      const alt = await caches.open(k);
      for (const req of await alt.keys()) {
        if (/\/bilder\/[^/]+\.jpg$/.test(req.url) && !(await c.match(req))) {
          const res = await alt.match(req); if (res) await c.put(req, res);
        }
      }
    }
    self.skipWaiting();
  })());
});

self.addEventListener("activate", (e) => {
  e.waitUntil((async () => {
    for (const k of await caches.keys()) if (k !== CACHE && k.startsWith("kochbuch")) await caches.delete(k);
    await self.clients.claim();
  })());
});

const istSchrift = (u) => u.hostname === "fonts.googleapis.com" || u.hostname === "fonts.gstatic.com";

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const u = new URL(req.url);
  if (u.origin !== location.origin && !istSchrift(u)) return;   // Online-Speicher, Bring! usw.: nicht anfassen

  if (istSchrift(u) || u.pathname.includes("/bilder/")) {      // erst Speicher, dann Netz
    e.respondWith(caches.match(req).then((treffer) => treffer || fetch(req).then((res) => {
      if (res.ok || res.type === "opaque") { const k = res.clone(); caches.open(CACHE).then((c) => c.put(req, k)); }
      return res;
    })));
    return;
  }

  // Seiten, app.js, app.css: erst Netz (max. 4 s), sonst gespeicherte Fassung
  e.respondWith((async () => {
    const c = await caches.open(CACHE);
    const netz = fetch(req).then((res) => { if (res.ok) c.put(req, res.clone()); return res; });
    const zeit = new Promise((ok) => setTimeout(ok, 4000));
    try {
      const res = await Promise.race([netz, zeit.then(() => null)]);
      if (res) return res;
    } catch (err) { /* offline */ }
    const treffer = await c.match(req, { ignoreSearch: true });
    if (treffer) return treffer;
    try { return await netz; } catch (err) {
      return (await c.match(new URL("./", self.registration.scope).href)) || Response.error();
    }
  })());
});
