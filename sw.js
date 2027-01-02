/* DISTRIVIA Gestion — Service Worker (PWA)
   Cache propre à cette application (les 3 apps partagent le même domaine github.io).
   Réseau d'abord : chaque déploiement est servi immédiatement ; le cache ne sert qu'hors connexion.
   Pour forcer une mise à jour sur tous les appareils : changer VERSION. */
const VERSION = "2027-01-02-8";
const PREFIX = "distrivia-gestion-";
const CACHE = PREFIX + VERSION;
// lecteur de codes-barres (1 Mo, version figée dans le chemin) : cache à part, conservé d'une mise à jour à l'autre
const LIB = "vendor/zxing-wasm-3.1.9/", LIB_CACHE = PREFIX + "zxing-3.1.9";
// bibliothèques externes à version figée (Firebase, graphiques, PDF) : gardées après la première visite, pour que
// l'ouverture ne dépende plus de la réponse de gstatic ou cdnjs
const EXT = /^https:\/\/(www\.gstatic\.com\/firebasejs\/|cdnjs\.cloudflare\.com\/ajax\/libs\/)/, EXT_CACHE = PREFIX + "bibliotheques-1";
const ATTENTE_PAGE = 8000;   // serveur muet : la dernière version connue s'affiche après ce délai
const LEGACY = ["distrivia-ws-v1", "distrivia-ws-v2"];   // ancien cache partagé entre les 3 apps
const SHELL = ["./", "partage/distrivia-groupes.js", "groupes/groupes.js", "groupes/groupes.css", "partage/distrivia-carte.js", "partage/distrivia-carte.css", "suivi/suivi.js", "suivi/suivi.css", "index.html", "manifest.json", "partage/distrivia-pannes.js", "partage/distrivia-pannes-suivi.js", "partage/distrivia-ecoute.js", "functions/habilitations.js", "projets/projets.js", "bases/catalogue.js", "partage/distrivia-photos.js", "manifest-essais.json", "projets/projets.css", "terrain/terrain.js", "terrain/terrain.css", "partage/distrivia-documents.js", "partage/distrivia-polices.js", "lots/lots.js", "lots/ecrans.js", "lots/lots.css", "stock/moteur.js", "stock/ecrans.js", "stock/outils.js", "stock/stock.css", "caisse/billetage.js", "caisse/ecrans.js", "caisse/billetage.css", "pilotage/moteur.js", "pilotage/ecrans.js", "pilotage/pilotage.css", "compta/compta.js", "compta/factures.js", "compta/ecrans.js", "compta/compta.css", "achats/achats.js", "achats/ecrans.js", "achats/achats.css", "previsions/previsions.js", "previsions/ecrans.js", "previsions/previsions.css", "partage/distrivia-passages.js", "partage/distrivia-factures.js", "fidelite/fidelite.js", "fidelite/fidelite.css", "tournee/tournee.js", "tournee/tournee.css", "devis/devis.js", "devis/devis.css", "besoins/besoins.js", "besoins/besoins.css", "design/dessins.js", "design/scenes.js", "design/accueil.js", "design/habillage.css"];

self.addEventListener("install", e => {
  // tout ou rien : si un fichier n'arrive pas (réseau faible), l'ancienne version et son cache restent en service ;
  // prendre la place avec un cache incomplet empêcherait d'ouvrir l'application sans réseau
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", e => {
  e.waitUntil((async () => {
    const keys = await caches.keys();
    // on ne supprime QUE nos anciens caches (jamais ceux des deux autres apps)
    await Promise.all(keys.filter(k => (k.startsWith(PREFIX) && k !== CACHE && k !== LIB_CACHE && k !== EXT_CACHE) || LEGACY.includes(k)).map(k => caches.delete(k)));
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (EXT.test(req.url)) {
    e.respondWith(caches.open(EXT_CACHE).then(async c => {
      const hit = await c.match(req.url); if (hit) return hit;
      // « cors » : seule une réponse lisible et réussie est gardée (jamais une page d'erreur)
      try { const res = await fetch(req.url, { mode: "cors", credentials: "omit" }); if (res.ok) c.put(req.url, res.clone()).catch(()=>{}); return res; }
      catch (x) { return fetch(req); }
    }));
    return;
  }
  // Firebase / Google (temps réel, authentification) : toujours en direct
  if (/firebaseio|googleapis|gstatic|firebaseapp|google\.com/.test(url.hostname)) return;
  // uniquement les fichiers de cette application
  if (url.origin !== self.location.origin || !url.pathname.startsWith(new URL("./", self.location).pathname)) return;
  if (url.pathname.includes("/" + LIB)) {   // fichiers figés : cache d'abord, le scan marche ensuite sans réseau
    e.respondWith(caches.open(LIB_CACHE).then(async c => {
      const hit = await c.match(req.url); if (hit) return hit;
      const res = await fetch(req); if (res && res.ok) c.put(req.url, res.clone()).catch(()=>{});
      return res;
    }));
    return;
  }
  // revalidation auprès du serveur (« no-cache ») : sans elle, le cache HTTP du navigateur (10 min sur
  // GitHub Pages) pouvait encore servir l'ancienne version juste après une mise en ligne
  const net = req.mode === "navigate" ? fetch(req.url, { cache: "no-cache", credentials: "same-origin" }) : fetch(req, { cache: "no-cache" });
  const reponse = net.then(res => {
      if (res && res.ok && res.type === "basic") {
        const copy = res.clone();
        caches.open(CACHE).then(c => c.put(req, copy)).catch(()=>{});
      }
      return res;
    });
  const secours = () => caches.match(req).then(r => r || (req.mode === "navigate" ? caches.match("index.html") : undefined));
  const lent = req.mode !== "navigate" ? null : new Promise(ok => setTimeout(ok, ATTENTE_PAGE)).then(secours).then(r => r || reponse);
  e.respondWith((lent ? Promise.race([reponse, lent]) : reponse).catch(secours));
});
