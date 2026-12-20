/* =====================================================================
   DISTRIVIA — Enregistrement serveur de la base Gestion (erpCommit)
   ---------------------------------------------------------------------
   Seul chemin d'écriture de erp/meta et erp_shards quand les règles v3 sont publiées.
   Dans UNE transaction serveur :
     1. identifie le compte (authentification Firebase e-mail / mot de passe) et SON entreprise ;
     2. relit la fiche serveur du compte (rôle, droits, activation) — jamais la base Gestion ;
     3. vérifie la révision (sinon : conflit, l'application fusionne et renvoie) ;
     4. compare l'état serveur et l'état proposé, applique la politique (functions/politique.js) ;
     5. écrit les blocs, l'en-tête (révision fixée par le serveur) et une entrée de journal immuable.
   Code indépendant du SDK : « store » fournit runTransaction(tx.get / tx.set / tx.delete) sur des chemins.
   ===================================================================== */
(function (root) {
  "use strict";
  const Politique = (typeof require === "function" && typeof module !== "undefined" && module.exports) ? require("./politique.js") : root.DistriviaPolitique;
  const SECTIONS = ["orders","clients","products","suppliers","purchases","expenses","quotes","campaigns","employees","announcements","promos","cashMoves","cashSessions","stockMoves"];
  const OWNER_EMAILS = ["mbow8383@gmail.com"];           // identique à isOwner() dans firestore.rules
  const MAX = 950 * 1024, MAX_SHARDS = 450;

  const fail = (code, message, details) => { const e = new Error(message); e.code = code; e.details = details || null; throw e; };
  const bytes = s => (typeof Buffer !== "undefined") ? Buffer.byteLength(s, "utf8") : new Blob([s]).size;

  function valider(data) {
    if (!data || typeof data !== "object") fail("invalid-argument", "Requête vide");
    const t = data.tenant == null ? null : String(data.tenant);
    if (t !== null && !/^[a-z0-9][a-z0-9-]{2,39}$/.test(t)) fail("invalid-argument", "Entreprise invalide");
    if (!Number.isInteger(data.baseRev) || data.baseRev < 0) fail("invalid-argument", "Révision invalide");
    if (typeof data.core !== "string" || bytes(data.core) > MAX) fail("invalid-argument", "En-tête absent ou trop volumineux");
    let core; try { core = JSON.parse(data.core); } catch (e) { fail("invalid-argument", "En-tête illisible"); }
    if (!core || typeof core !== "object" || Array.isArray(core)) fail("invalid-argument", "En-tête illisible");
    SECTIONS.forEach(s => { if (s in core) fail("invalid-argument", "La section " + s + " doit être dans les blocs"); });
    const sh = data.shards || {};
    const keys = Object.keys(sh);
    if (keys.length > MAX_SHARDS) fail("invalid-argument", "Trop de blocs dans un enregistrement");
    const parsed = {};
    keys.forEach(k => {
      if (!/^[A-Za-z]+\.[A-Za-z0-9-]+$/.test(k) || !SECTIONS.includes(k.slice(0, k.indexOf(".")))) fail("invalid-argument", "Bloc invalide : " + k);
      if (sh[k] === null) { parsed[k] = []; return; }
      if (typeof sh[k] !== "string" || bytes(sh[k]) > MAX) fail("invalid-argument", "Bloc " + k + " absent ou trop volumineux");
      let v; try { v = JSON.parse(sh[k]); } catch (e) { fail("invalid-argument", "Bloc " + k + " illisible"); }
      if (!Array.isArray(v)) fail("invalid-argument", "Bloc " + k + " illisible");
      parsed[k] = v;
    });
    return { tenant: t, core, parsed, keys };
  }

  async function acteur(tx, ctx, tenant) {
    if (!ctx || !ctx.uid) fail("unauthenticated", "Connexion requise");
    if (ctx.provider && ctx.provider !== "password") fail("permission-denied", "Compte non autorisé (connexion e-mail requise)");
    const email = String(ctx.email || "").toLowerCase();
    if (tenant) {
      // entreprise cliente : SEULE la fiche de membre de CETTE entreprise compte (le propriétaire de la plateforme n'y a aucun droit)
      const m = await tx.get("tenants/" + tenant + "/members/" + ctx.uid);
      if (!m.exists || m.data().active === false) fail("permission-denied", "Ce compte n'appartient pas à cette entreprise");
      return profil(ctx.uid, m.data(), email);
    }
    const s = await tx.get("staff/" + ctx.uid);
    if (OWNER_EMAILS.includes(email)) return { uid: ctx.uid, admin: true, perms: {}, userId: s.exists ? s.data().userId : null, name: email };
    if (!s.exists || s.data().active === false || s.data().tenantId) fail("permission-denied", "Compte du personnel inactif ou inconnu");
    return profil(ctx.uid, s.data(), email);
  }
  /* fiche serveur → acteur. Fiche du référentiel : « permissions » (liste effective calculée par le serveur à chaque
     changement) ; ancienne fiche : rôle admin / droits historiques, traduits par le référentiel (habilitations.js). */
  function profil(uid, d, email) {
    return { uid, admin: d.role === "admin", administrateur: d.roleId === "administrateur" || (d.roleId == null && d.role === "admin"),
      permissions: Array.isArray(d.permissions) ? d.permissions.slice() : undefined,
      perms: (d.perms && typeof d.perms === "object") ? d.perms : {}, userId: d.userId, name: d.name || email };
  }

  async function erpCommit(store, ctx, data, now) {
    const v = valider(data);
    const base = v.tenant ? "tenants/" + v.tenant + "/" : "";
    const t0 = typeof now === "function" ? now() : Date.now();
    return store.runTransaction(async tx => {
      const actor = await acteur(tx, ctx, v.tenant);
      const ms = await tx.get(base + "erp/meta");
      const meta = ms.exists ? ms.data() : null;
      const curRev = meta ? (+meta.rev || 0) : 0;
      if (curRev !== data.baseRev) return { conflict: true, rev: curRev };
      const avant = { core: meta ? JSON.parse(meta.core || "{}") : {}, sections: {} };
      const apres = { core: v.core, sections: {} };
      for (const k of v.keys) {
        const s = await tx.get(base + "erp_shards/" + k);
        const sec = k.slice(0, k.indexOf("."));
        let old = []; if (s.exists) { try { old = JSON.parse(s.data().items || "[]"); } catch (e) { old = []; } }
        avant.sections[sec] = (avant.sections[sec] || []).concat(old);
        apres.sections[sec] = (apres.sections[sec] || []).concat(v.parsed[k]);
      }
      const r = Politique.verifier(avant, apres, actor, { initial: !meta });
      if (r.violations.length) fail("permission-denied", "Opération refusée par le serveur : " + r.violations.map(x => x.message).join(" ; "), { violations: r.violations });
      const newRev = curRev + 1;
      const index = Object.assign({}, (meta && meta.shards) || {});
      v.keys.forEach(k => {
        if (v.parsed[k].length) { tx.set(base + "erp_shards/" + k, { items: data.shards[k], rev: newRev, updated: t0 }); index[k] = true; }
        else { tx.delete(base + "erp_shards/" + k); delete index[k]; }
      });
      tx.set(base + "erp/meta", { schema: 2, rev: newRev, core: data.core, shards: index, updated: t0 });
      tx.set(base + "erp_journal/" + String(newRev).padStart(10, "0"), { rev: newRev, uid: actor.uid, name: actor.name, at: t0, blocs: v.keys, entete: !meta || meta.core !== data.core,
        evenements: r.evenements || [] });
      return { rev: newRev };
    });
  }

  const api = { erpCommit, valider, SECTIONS, OWNER_EMAILS };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.DistriviaCommit = api;
})(typeof window !== "undefined" ? window : globalThis);
