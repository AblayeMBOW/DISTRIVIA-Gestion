/* DISTRIVIA — deux bases séparées : la base RÉELLE (adresse habituelle) et la base d'ESSAIS (adresse?base=essais).
   SOURCE UNIQUE : partage/distrivia-base.js du dépôt DISTRIVIA-Gestion ; copié dans les trois index.html par
   tools/sync-base.mjs. Écrit dans la page (jamais un fichier à part) : une page ne peut pas s'ouvrir sans lui,
   donc jamais sur la mauvaise base. Doit rester le PREMIER script de la page.
   - deux projets Firebase : comptes, données et règles n'ont rien en commun ;
   - sur l'appareil aussi : saisies en attente, paniers, brouillons et copies hors connexion sont rangés par base.
     La base d'essais garde les noms d'origine (tout ce qui existait avant l'ouverture est un essai) ; la base réelle
     ajoute « reelle: » à chaque nom, sans que l'application ait à y penser ;
   - tant que « reelle » vaut null, rien ne change : l'adresse habituelle ouvre la base d'essais, sans bandeau. */
(function () {
  "use strict";
  var BASES = {
    reelle: {
      apiKey: "AIzaSyBpPiSaSybBG7V8Hxtob3V-8uHsRf-I8iI",
      authDomain: "distrivia-reel.firebaseapp.com",
      projectId: "distrivia-reel",
      storageBucket: "distrivia-reel.firebasestorage.app",
      messagingSenderId: "1023484712263",
      appId: "1:1023484712263:web:fc72e516cc671fa0bca862"
    },
    essais: {
      apiKey: "AIzaSyCcl7rBRT1jiDwVR30_1dUND9HCKkq8sgg",
      authDomain: "distrivia-group.firebaseapp.com",
      projectId: "distrivia-group",
      storageBucket: "distrivia-group.firebasestorage.app",
      messagingSenderId: "379306867104",
      appId: "1:379306867104:web:08d849ee32095d67a88cc5"
    }
  };
  var prete = !!BASES.reelle, CLE = "distrivia-base", P = "reelle:", demande = null, retenue = null;
  var m = /[?&]base=(essais|reelle)(?=&|$)/.exec(location.search); if (m) demande = m[1];
  // l'onglet garde sa base : un lien interne ou un rechargement ne fait jamais changer de base
  try { if (demande) sessionStorage.setItem(CLE, demande); retenue = sessionStorage.getItem(CLE); } catch (e) {}
  var essais = (demande || retenue) === "essais", nom = essais || !prete ? "essais" : "reelle";

  /* Adresse à partager ou à ouvrir : depuis les essais, elle ramène aux essais */
  function lien(u) {
    if (!essais || u === undefined || u === null) return u;
    var x = new URL(String(u), location.href); x.searchParams.set("base", "essais"); return x.href;
  }
  function adresse(b) { return location.pathname + "?base=" + b; }

  /* Bascule d'une base à l'autre : Mon profil (menu du nom dans le Workspace) et écran de connexion.
     Côté réel, elle n'est montrée qu'aux personnes autorisées par l'administrateur (droit « base_essais » de Gestion).
     Gestion et le Workspace l'annoncent par autoriser(), une fois la personne connue ; l'appareil le retient jusqu'à sa
     déconnexion, pour l'écran de connexion et pour le Portail, où un vrai client ne voit donc jamais la bascule.
     Dans les essais, elle est toujours là : c'est le chemin du retour.
     Affichage seulement : ce qui protège la base d'essais, ce sont ses propres comptes. */
  var EQUIPE = "distrivia-equipe", permis = false;
  try { permis = localStorage.getItem(EQUIPE) === "1"; } catch (e) {}
  function surPortail() { return /portail/i.test(document.documentElement.getAttribute("data-app") || ""); }
  function autoriser(oui) {
    if (essais || !prete || !!oui === permis) return;
    permis = !!oui;
    try { if (permis) localStorage.setItem(EQUIPE, "1"); else localStorage.removeItem(EQUIPE); } catch (e) {}
  }
  function bascule() {
    if (!prete || !(essais || permis)) return "";
    var choix = [["reelle", surPortail() ? "Vrai site" : "Base réelle"], ["essais", surPortail() ? "Site d'essai" : "Base d'essais"]];
    return '<nav class="dv-bases" aria-label="Changer de base">' + choix.map(function (c) {
      return c[0] === nom ? '<span aria-current="true">' + c[1] + "</span>" : '<a href="' + adresse(c[0]) + '">' + c[1] + "</a>";
    }).join("") + "</nav>";
  }

  window.DISTRIVIA_FIREBASE = BASES[nom];
  window.DISTRIVIA_BASE = { nom: nom, prete: prete, essais: essais, lien: lien, adresse: adresse, bascule: bascule, autoriser: autoriser };

  if (prete) document.addEventListener("DOMContentLoaded", function () {
    var st = document.createElement("style");
    st.textContent = ".dv-bases{display:flex;gap:3px;padding:3px;border-radius:9px;background:var(--ds-sunken);border:1px solid var(--ds-border);font-size:13px;font-weight:600;line-height:1.3}"
      + ".dv-bases>*{flex:1;display:flex;align-items:center;justify-content:center;min-height:38px;padding:0 12px;border-radius:7px;text-align:center;text-decoration:none;color:var(--ds-text);white-space:nowrap}"
      + ".dv-bases>a:hover{background:var(--ds-surface)}.dv-bases>a:focus-visible{outline:2px solid var(--ds-focus,currentColor);outline-offset:1px}"
      + ".dv-bases>[aria-current]{background:var(--ds-primary);color:var(--ds-on-primary)}"
      + "[data-base=essais] .dv-bases>[aria-current]{background:#8C6A1E;color:#fff}"
      + "@media(max-width:900px){.dv-bases>*{min-height:44px}}";
    document.head.appendChild(st);
  });

  if (nom === "reelle") {
    // Communs aux deux bases : l'affichage (thème, langue) et ce que Firebase range déjà par projet (« __ » : noms techniques)
    var COMMUN = /^(firebase|firestore|__|distrivia-base$|distrivia-equipe$|distrivia-env$|distrivia-erp-preprod|distrivia-theme$|distrivia-ws-theme$|distrivia-lang$)/;
    var cle = function (k) { k = String(k); return COMMUN.test(k) ? k : P + k; };
    ["getItem", "setItem", "removeItem"].forEach(function (f) {
      var o = Storage.prototype[f];
      Storage.prototype[f] = function (k) { var a = [].slice.call(arguments); if (a.length) a[0] = cle(k); return o.apply(this, a); };
    });
    if (window.IDBFactory) ["open", "deleteDatabase"].forEach(function (f) {
      var o = IDBFactory.prototype[f];
      IDBFactory.prototype[f] = function (n) { var a = [].slice.call(arguments); if (/^distrivia-/.test(n) && !/-preprod$/.test(n)) a[0] = P + n; return o.apply(this, a); };
    });
    if (demande) try { var u = new URL(location.href); u.searchParams.delete("base"); history.replaceState(history.state, "", u.href); } catch (e) {}
  }

  if (essais) {
    // l'adresse garde « base=essais » : copiée, mise en favori ou ouverte dans un autre onglet, elle rouvre les essais
    ["pushState", "replaceState"].forEach(function (f) {
      var o = history[f]; history[f] = function (s, t, u) { return arguments.length > 2 && u != null ? o.call(history, s, t, lien(u)) : o.call(history, s, t); };
    });
    try { history.replaceState(history.state, "", location.href); } catch (e) {}
    document.documentElement.setAttribute("data-base", "essais");
    document.addEventListener("DOMContentLoaded", function () {
      var portail = surPortail();
      var st = document.createElement("style");
      st.textContent = "#base-essais{position:relative;z-index:71;background:#8C6A1E;color:#fff;font:600 13px/1.35 system-ui,sans-serif;padding:8px 14px;display:flex;gap:4px 14px;align-items:center;justify-content:center;flex-wrap:wrap;text-align:center}"
        + "#base-essais a{color:#fff;text-decoration:underline;padding:4px 0}"
        + "#base-cadre{position:fixed;inset:0;z-index:99998;border:3px solid #C9962B;pointer-events:none}"
        + "@media(min-width:901px){[data-base=essais] .sidebar{padding-top:44px}}"   // menu fixe du Workspace, sous le bandeau
        + "@media print{#base-essais,#base-cadre{display:none}}";
      document.head.appendChild(st);
      var b = document.createElement("div"); b.id = "base-essais"; b.setAttribute("role", "status");
      b.appendChild(document.createTextNode(portail ? "Site d'essai : aucune commande passée ici ne sera livrée." : "Base d'essais : sans effet sur la vraie activité."));
      if (prete) { var a = document.createElement("a"); a.href = adresse("reelle"); a.textContent = portail ? "Aller sur le vrai site" : "Ouvrir la vraie base"; b.appendChild(a); }
      document.body.insertBefore(b, document.body.firstChild);
      var c = document.createElement("div"); c.id = "base-cadre"; c.setAttribute("aria-hidden", "true"); document.body.appendChild(c);
      // installée sur un téléphone, la version d'essais a son propre nom et sa propre icône à l'écran d'accueil
      var mf = document.querySelector('link[rel="manifest"]'); if (mf) mf.setAttribute("href", "manifest-essais.json");
      var ti = document.querySelector('meta[name="apple-mobile-web-app-title"]'); if (ti) ti.setAttribute("content", "ESSAIS " + ti.getAttribute("content"));
      var tc = document.querySelector('meta[name="theme-color"]'); if (tc) tc.setAttribute("content", "#8C6A1E");
      document.title = "ESSAIS · " + document.title;
    });
  }
})();
