/* =====================================================================
   DISTRIVIA — Sauvegarde complète et restauration contrôlée (lot 0, Mission P0)
   ---------------------------------------------------------------------
   EXPORTER  : LECTURE SEULE. Aucune écriture, aucune suppression. Lit chaque collection connue
               et produit un fichier JSON avec une empreinte SHA-256 par document et une empreinte globale.
   VÉRIFIER  : recalcule toutes les empreintes d'un fichier et reconstitue la base Gestion
               (erp/meta + erp_shards) pour en donner les totaux de contrôle.
   RESTAURER : écrit une sauvegarde dans une base CIBLE. Refuse la base de production
               (« distrivia-group », « distrivia-reel ») sauf phrase de confirmation exacte. Refuse une cible non vide
               sauf option explicite. Ne supprime jamais rien. Relit tout après écriture et compare les empreintes.

   Utilisation (navigateur, connecté en administrateur dans Gestion) :
     1. ouvrir la console du navigateur (F12), coller ce fichier entier, Entrée ;
     2. await DistriviaSauvegarde.telecharger()        → télécharge distrivia-sauvegarde-complete-AAAA-MM-JJ.json
   Fonctionne aussi dans Node (tests, émulateur) : require("./distrivia-sauvegarde.js").
   ===================================================================== */
(function (root) {
  "use strict";
  const VERSION = 1;
  const PROD_PROJECTS = ["distrivia-group", "distrivia-reel"];   // base d'essais (historique) et base réelle : jamais écrasées sans confirmation
  // Toutes les collections citées par les règles Firestore v2.2 et par les trois applications.
  const COLLECTIONS = [
    "erp", "erp_shards", "erp_journal", "distrivia", "distrivia_data", "audit_log", "memberships", "members",
    "staff", "staff_directory", "admins", "roles", "invitations", "habilitations_journal", "plateforme_admins",
    "portal_public", "portal_announcements", "portal_clientdata", "portal_track",
    "portal_clients", "portal_suppliers", "portal_orders", "portal_devis", "portal_appointments",
    "portal_quotes", "portal_threads", "portal_payproofs", "portal_claims",
    "ws_messages", "ws_tasks", "ws_approvals", "ws_announcements", "ws_leave",
    "ws_objectives", "ws_presence", "ws_attendance", "ws_expenses"
  ];
  // Documents connus à relire un par un quand la collection n'est pas listable (règles « list: false »).
  const KNOWN_DOCS = { erp: ["meta"], distrivia: ["etat", "archive"] };
  const SECTIONS = ["orders","clients","products","suppliers","purchases","expenses","quotes","campaigns","employees","announcements","promos","cashMoves","cashSessions","stockMoves"];

  /* ---------- sérialisation stable ---------- */
  function encode(v) {
    if (v === null || typeof v !== "object") return v;
    if (typeof v.toMillis === "function" && typeof v.seconds === "number") return { __type: "timestamp", ms: v.toMillis() };
    if (Array.isArray(v)) return v.map(encode);
    const o = {}; Object.keys(v).forEach(k => { o[k] = encode(v[k]); }); return o;
  }
  function decode(v, Timestamp) {
    if (v === null || typeof v !== "object") return v;
    if (v.__type === "timestamp" && typeof v.ms === "number") return Timestamp ? Timestamp.fromMillis(v.ms) : new Date(v.ms);
    if (Array.isArray(v)) return v.map(x => decode(x, Timestamp));
    const o = {}; Object.keys(v).forEach(k => { o[k] = decode(v[k], Timestamp); }); return o;
  }
  function stable(v) {
    if (v === null || typeof v !== "object") return JSON.stringify(v);
    if (Array.isArray(v)) return "[" + v.map(stable).join(",") + "]";
    return "{" + Object.keys(v).sort().map(k => JSON.stringify(k) + ":" + stable(v[k])).join(",") + "}";
  }
  async function sha256(text) {
    const c = (root.crypto && root.crypto.subtle) ? root.crypto : (typeof require === "function" ? require("crypto").webcrypto : null);
    const buf = await c.subtle.digest("SHA-256", new TextEncoder().encode(text));
    return Array.from(new Uint8Array(buf)).map(b => b.toString(16).padStart(2, "0")).join("");
  }
  async function globalHash(hashes) {
    const lines = Object.keys(hashes).sort().map(k => k + ":" + hashes[k]);
    return sha256(lines.join("\n"));
  }
  // clé de publication Portail (identique à invoiceKey() de Gestion) : portal_clientdata n'est pas listable,
  // chaque dossier client est relu un par un à partir des e-mails des clients de la base Gestion
  const INV_SALT = "distrivia-inv-v1:";
  async function invoiceKey(kind, value) { const v = String(value || "").trim().toLowerCase(); if (!v) return null; return (await sha256(INV_SALT + kind + ":" + v)).slice(0, 40); }
  const projectOf = fs => {
    try { if (fs && fs.app && fs.app.options && fs.app.options.projectId) return fs.app.options.projectId; } catch (e) {}
    try { if (root.firebase && root.firebase.app) return root.firebase.app().options.projectId || ""; } catch (e) {}
    return "";
  };

  /* ---------- EXPORTER (lecture seule) ---------- */
  async function exporter(fs, opts) {
    opts = opts || {};
    const data = {}, hashes = {}, report = {};
    const base = opts.tenant ? "tenants/" + opts.tenant + "/" : "";     // sauvegarde d'une entreprise cliente
    const col = name => fs.collection((["staff", "staff_directory", "admins", "memberships", "plateforme_admins"].includes(name) ? "" : base) + name);
    for (const name of COLLECTIONS) {
      if ((name === "members" || name === "roles") && !opts.tenant) continue;
      if (opts.tenant && ["staff", "staff_directory", "admins", "memberships", "plateforme_admins"].includes(name)) continue;
      const docs = {};
      let mode = "liste", error = null;
      try {
        const snap = await col(name).get();
        snap.docs.forEach(d => { docs[d.id] = encode(d.data()); });
      } catch (e) {
        mode = "documents connus"; error = (e && (e.code || e.message)) || String(e);
        for (const id of (KNOWN_DOCS[name] || [])) {
          try { const s = await col(name).doc(id).get(); if (s.exists) docs[id] = encode(s.data()); }
          catch (e2) { error += " ; " + id + " : " + ((e2 && (e2.code || e2.message)) || e2); }
        }
      }
      data[name] = docs;
      report[name] = { documents: Object.keys(docs).length, lecture: mode, erreur: error };
    }
    // dossiers publiés au Portail : relus un par un (clé calculée depuis l'e-mail de chaque client)
    const g0 = etatGestion({ donnees: data });
    if (g0) {
      let lus = 0, err = null;
      for (const c of (g0.etat.clients || [])) {
        const k = await invoiceKey("e", c.email); if (!k || data.portal_clientdata[k]) continue;
        try { const s = await col("portal_clientdata").doc(k).get(); if (s.exists) { data.portal_clientdata[k] = encode(s.data()); lus++; } }
        catch (e) { err = (e && (e.code || e.message)) || String(e); }
      }
      report.portal_clientdata = { documents: Object.keys(data.portal_clientdata).length, lecture: "un par un (clé e-mail)", erreur: err };
    }
    for (const name of Object.keys(data)) for (const id of Object.keys(data[name])) hashes[name + "/" + id] = await sha256(stable(data[name][id]));
    const backup = {
      format: "distrivia-sauvegarde", version: VERSION,
      projet: opts.projet || projectOf(fs), entreprise: opts.tenant || null, date: new Date().toISOString(), auteur: opts.auteur || "",
      collections: report, empreintes: hashes, empreinte_globale: await globalHash(hashes), donnees: data
    };
    backup.controle = controleGestion(backup);
    return backup;
  }

  /* ---------- reconstitution de la base Gestion (mêmes règles que StoreV2.assemble) ---------- */
  function etatGestion(backup) {
    const meta = backup.donnees.erp && backup.donnees.erp.meta;
    if (!meta) return null;
    const st = Object.assign({}, JSON.parse(meta.core || "{}"));
    SECTIONS.forEach(s => { st[s] = []; });
    const shards = backup.donnees.erp_shards || {};
    Object.keys(shards).sort().forEach(k => {
      const sec = k.slice(0, k.indexOf("."));
      if (SECTIONS.includes(sec)) st[sec] = st[sec].concat(JSON.parse(shards[k].items || "[]"));
    });
    return { etat: st, rev: +meta.rev || 0, blocsIndex: Object.keys(meta.shards || {}).length, blocsPresents: Object.keys(shards).length,
      blocsManquants: Object.keys(meta.shards || {}).filter(k => !shards[k]), blocsOrphelins: Object.keys(shards).filter(k => !(meta.shards || {})[k]) };
  }
  function controleGestion(backup) {
    const g = etatGestion(backup);
    if (!g) return { gestion: "absente" };
    const S = g.etat, sum = (a, f) => a.reduce((x, y) => x + (+f(y) || 0), 0);
    const orders = S.orders || [];
    return {
      rev: g.rev, blocs_index: g.blocsIndex, blocs_presents: g.blocsPresents,
      blocs_manquants: g.blocsManquants, blocs_orphelins: g.blocsOrphelins,
      commandes: orders.length,
      montant_lignes: sum(orders, o => sum(o.lines || [], l => Math.round((+l.qty || 0) * (+l.price || 0)))),
      versements: sum(orders, o => (o.payments || []).length),
      montant_versements: sum(orders, o => sum(o.payments || [], p => p.amount)),
      clients: (S.clients || []).length, produits: (S.products || []).length,
      stock_total: sum(S.products || [], p => p.stock), mouvements_stock: (S.stockMoves || []).length,
      sessions_caisse: (S.cashSessions || []).length, mouvements_caisse: (S.cashMoves || []).length,
      depenses: (S.expenses || []).length, achats: (S.purchases || []).length
    };
  }

  /* ---------- VÉRIFIER un fichier ---------- */
  async function verifier(backup) {
    const errs = [];
    if (!backup || backup.format !== "distrivia-sauvegarde") return { ok: false, erreurs: ["format inconnu"] };
    const recomputed = {};
    for (const c of Object.keys(backup.donnees)) for (const id of Object.keys(backup.donnees[c])) {
      const h = await sha256(stable(backup.donnees[c][id]));
      recomputed[c + "/" + id] = h;
      if (backup.empreintes[c + "/" + id] !== h) errs.push("empreinte différente : " + c + "/" + id);
    }
    Object.keys(backup.empreintes).forEach(k => { if (!recomputed[k]) errs.push("document absent : " + k); });
    const gh = await globalHash(recomputed);
    if (gh !== backup.empreinte_globale) errs.push("empreinte globale différente");
    const ctrl = controleGestion(backup);
    if (ctrl.blocs_manquants && ctrl.blocs_manquants.length) errs.push("blocs Gestion manquants : " + ctrl.blocs_manquants.join(", "));
    return { ok: errs.length === 0, erreurs: errs, documents: Object.keys(recomputed).length, empreinte_globale: gh, controle: ctrl };
  }

  /* ---------- RESTAURER dans une base cible (jamais de suppression) ---------- */
  async function restaurer(fs, backup, opts) {
    opts = opts || {};
    const v = await verifier(backup);
    if (!v.ok) throw new Error("Sauvegarde invalide, restauration refusée : " + v.erreurs.slice(0, 5).join(" | "));
    const cible = opts.projet || projectOf(fs);
    if (!cible) throw new Error("Refus : projet cible inconnu. La restauration exige une base identifiée (projet de démonstration ou émulateur).");
    if (PROD_PROJECTS.includes(cible) && opts.confirmation !== "RESTAURER " + cible)
      throw new Error("Refus : la cible est la base de PRODUCTION (" + cible + "). Restauration de production seulement sur décision écrite de la Direction, avec la phrase de confirmation exacte.");
    if (!opts.cibleNonVide) {
      for (const c of Object.keys(backup.donnees)) {
        let n = 0;
        try { n = (await fs.collection((["staff", "staff_directory", "admins", "memberships", "plateforme_admins"].includes(c) ? "" : (backup.entreprise ? "tenants/" + backup.entreprise + "/" : "")) + c).get()).docs.length; } catch (e) { n = 0; }
        if (n > 0) throw new Error("Refus : la collection cible « " + c + " » n'est pas vide (" + n + " documents). Utilisez une base vide.");
      }
    }
    const tb = backup.entreprise ? "tenants/" + backup.entreprise + "/" : "";
    const rpath = c => (["staff", "staff_directory", "admins", "memberships", "plateforme_admins"].includes(c) ? "" : tb) + c;
    const Timestamp = opts.Timestamp || (root.firebase && root.firebase.firestore && root.firebase.firestore.Timestamp) || null;
    let written = 0;
    // erp/meta en DERNIER : l'application ne voit la base qu'une fois tous les blocs écrits.
    const items = [];
    Object.keys(backup.donnees).forEach(c => Object.keys(backup.donnees[c]).forEach(id => items.push([c, id])));
    items.sort((a, b) => (a[0] === "erp" && a[1] === "meta") - (b[0] === "erp" && b[1] === "meta"));
    for (let i = 0; i < items.length; i += 400) {
      const b = fs.batch();
      items.slice(i, i + 400).forEach(([c, id]) => b.set(fs.collection(rpath(c)).doc(id), decode(backup.donnees[c][id], Timestamp)));
      await b.commit(); written += Math.min(400, items.length - i);
    }
    // relecture complète et comparaison des empreintes
    const relu = await exporter(fs, { auteur: "contrôle de restauration", tenant: backup.entreprise || null, projet: cible });
    const diff = [];
    Object.keys(backup.empreintes).forEach(k => { if (relu.empreintes[k] !== backup.empreintes[k]) diff.push(k); });
    return { projet: cible, documents_ecrits: written, documents_differents: diff, identique: diff.length === 0,
             controle_avant: backup.controle, controle_apres: relu.controle };
  }

  async function telecharger(opts) {
    const fs = root.firebase.firestore();
    const who = (root.firebase.auth && root.firebase.auth().currentUser) ? root.firebase.auth().currentUser.email : "";
    const backup = await exporter(fs, Object.assign({ auteur: who }, opts || {}));
    const blob = new Blob([JSON.stringify(backup)], { type: "application/json" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob);
    a.download = "distrivia-sauvegarde-complete-" + backup.date.slice(0, 10) + ".json"; a.click();
    console.table(backup.collections);
    console.log("Empreinte globale :", backup.empreinte_globale, "— contrôle Gestion :", backup.controle);
    return { empreinte_globale: backup.empreinte_globale, collections: backup.collections, controle: backup.controle };
  }

  const api = { VERSION, COLLECTIONS, exporter, verifier, restaurer, telecharger, etatGestion, controleGestion, stable, sha256 };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.DistriviaSauvegarde = api;
})(typeof window !== "undefined" ? window : globalThis);
