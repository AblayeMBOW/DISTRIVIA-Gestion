/* DISTRIVIA Gestion — Service Worker (PWA)
   Cache propre à cette application (les 3 apps partagent le même domaine github.io).
   Réseau d'abord : chaque déploiement est servi immédiatement ; le cache ne sert qu'hors connexion.
   Pour forcer une mise à jour sur tous les appareils : changer VERSION. */
const VERSION = "2026-12-22-4";
const PREFIX = "distrivia-gestion-";
const CACHE = PREFIX + VERSION;
const LEGACY = ["distrivia-ws-v1", "distrivia-ws-v2"];   // ancien cache partagé entre les 3 apps
const SHELL = ["./", "index.html", "manifest.json", "functions/habilitations.js"];

self.addEventListener("install", e => {
  self.skipWaiting();
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).catch(()=>{}));
});

self.addEventListener("activate", e => {
  e.waitUntil((async () => {
    const keys = await caches.keys();
    // on ne supprime QUE nos anciens caches (jamais ceux des deux autres apps)
    await Promise.all(keys.filter(k => (k.startsWith(PREFIX) && k !== CACHE) || LEGACY.includes(k)).map(k => caches.delete(k)));
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  // Firebase / Google (temps réel, authentification) : toujours en direct
  if (/firebaseio|googleapis|gstatic|firebaseapp|google\.com/.test(url.hostname)) return;
  // uniquement les fichiers de cette application
  if (url.origin !== self.location.origin || !url.pathname.startsWith(new URL("./", self.location).pathname)) return;
  // revalidation auprès du serveur (« no-cache ») : sans elle, le cache HTTP du navigateur (10 min sur
  // GitHub Pages) pouvait encore servir l'ancienne version juste après une mise en ligne
  const net = req.mode === "navigate" ? fetch(req.url, { cache: "no-cache", credentials: "same-origin" }) : fetch(req, { cache: "no-cache" });
  e.respondWith(
    net.then(res => {
      if (res && res.ok && res.type === "basic") {
        const copy = res.clone();
        caches.open(CACHE).then(c => c.put(req, copy)).catch(()=>{});
      }
      return res;
    }).catch(() => caches.match(req).then(r => r || (req.mode === "navigate" ? caches.match("index.html") : undefined)))
  );
});
