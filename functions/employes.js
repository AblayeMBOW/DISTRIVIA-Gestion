/* =====================================================================
   DISTRIVIA — Employés et habilitations : opérations serveur (Cloud Functions)
   ---------------------------------------------------------------------
   Toutes les écritures sur les fiches du personnel, les rôles, les invitations et l'historique des
   habilitations passent par ces fonctions (les règles Firestore v3.1 les interdisent depuis un navigateur).
   Code indépendant du SDK, testable en mémoire et sur l'émulateur :
     store : runTransaction(fn) avec tx.get(chemin) / tx.set(chemin, données) / tx.delete(chemin)
     auth  : revoquer(uid), activer(uid, bool) — révocation des sessions et blocage du compte
     outils: { maintenant():ms, jeton():chaîne aléatoire, hash(chaîne):hex }
   Chemins (entreprise « t ») :
     tenants/{t}                         fiche entreprise
     tenants/{t}/roles/{roleId}          15 modèles figés (modele:true) + rôles personnalisés (modele:false)
     tenants/{t}/members/{uid}           fiche employé (droits effectifs calculés ici, jamais par le navigateur)
     tenants/{t}/invitations/{hash}      invitation (seule l'empreinte du jeton est conservée)
     tenants/{t}/habilitations_journal/… historique immuable des changements d'habilitations
     memberships/{uid}                   rattachement unique d'un compte à SON entreprise
     plateforme_admins/{uid}             profil technique plateforme, sans aucun droit dans une entreprise
   ===================================================================== */
(function (root) {
  "use strict";
  const H = (typeof require === "function" && typeof module !== "undefined" && module.exports) ? require("./habilitations.js") : root.DistriviaHabilitations;
  const JOURS_INVITATION = 7;
  const fail = (code, message, details) => { const e = new Error(message); e.code = code; e.details = details || null; throw e; };
  const okId = t => /^[a-z0-9][a-z0-9-]{2,39}$/.test(String(t || ""));
  const okMail = m => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(String(m || ""));
  const txt = (v, max) => String(v == null ? "" : v).trim().slice(0, max || 120);
  const PROFIL = ["nom", "prenom", "matricule", "telephone", "departement", "fonction"];
  const nettoyerProfil = p => { const o = {}; PROFIL.forEach(k => { if (p && p[k] != null) o[k] = txt(p[k], k === "fonction" || k === "departement" ? 80 : 60); }); return o; };
  const base = t => t ? "tenants/" + t + "/" : "";
  const fichePath = (t, uid) => t ? "tenants/" + t + "/members/" + uid : "staff/" + uid;

  function exigerConnexion(ctx) {
    if (!ctx || !ctx.uid) fail("unauthenticated", "Connexion requise");
    if (ctx.provider && ctx.provider !== "password") fail("permission-denied", "Connexion e-mail requise");
  }
  /** acteur d'entreprise (ou de la base DISTRIVIA historique quand t est null), relu sur le serveur */
  async function acteur(tx, ctx, t) {
    exigerConnexion(ctx);
    const s = await tx.get(fichePath(t, ctx.uid));
    if (!s.exists || s.data().active === false) fail("permission-denied", "Compte inactif ou n'appartenant pas à cette entreprise");
    const d = s.data();
    if (!t && d.tenantId) fail("permission-denied", "Compte d'entreprise cliente");
    const permissions = Array.isArray(d.permissions) ? d.permissions : (d.role === "admin" ? H.role("administrateur").permissions : H.depuisAnciens(d.perms));
    return { uid: ctx.uid, nom: d.name || [d.prenom, d.nom].filter(Boolean).join(" ") || ctx.email || ctx.uid, permissions,
      administrateur: d.roleId === "administrateur" || (d.roleId == null && d.role === "admin"), userId: d.userId };
  }
  async function roleDe(tx, t, roleId) {
    if (t) { const r = await tx.get(base(t) + "roles/" + roleId); if (r.exists) return r.data(); }
    return H.role(roleId);
  }
  /** calcule la partie « droits » d'une fiche à partir du rôle, des attributions et des retraits */
  function droits(fiche, roleDoc) {
    const permissions = H.effectives(Object.assign({}, fiche, { actif: true }), roleDoc);
    const d = {}; permissions.forEach(k => { d[k] = true; });
    const administrateur = !!(roleDoc && roleDoc.administrateur);
    return { permissions, droits: d, perms: administrateur ? {} : H.versAnciens(permissions), role: administrateur ? "admin" : "staff",
      roleId: fiche.roleId, roleNom: (roleDoc && roleDoc.nom) || fiche.roleId };
  }
  function journal(tx, t, outils, entree) {
    const at = outils.maintenant();
    const id = String(at).padStart(14, "0") + "-" + outils.jeton().slice(0, 8);
    tx.set(base(t) + "habilitations_journal/" + id, Object.assign({ at, iso: new Date(at).toISOString() }, entree));
    return id;
  }
  /** répercute nom / rôle / droits / statut dans la liste des utilisateurs de la base Gestion (erp/meta), avec journal */
  async function majBaseGestion(tx, t, outils, ficheUid, fiche, auteur, creation) {
    const ms = await tx.get(base(t) + "erp/meta");
    if (!ms.exists) {
      if (!creation) return null;
      const core = { users: [] };
      const rev = 1, u = utilisateurBase(fiche, ficheUid, 1);
      core.users.push(u);
      tx.set(base(t) + "erp/meta", { schema: 2, rev, core: JSON.stringify(core), shards: {}, updated: outils.maintenant() });
      tx.set(base(t) + "erp_journal/" + String(rev).padStart(10, "0"), { rev, uid: auteur.uid, name: auteur.nom, at: outils.maintenant(), blocs: [], entete: true, evenements: [{ type: "creation_base" }, { type: "employe_ajoute", utilisateur: 1 }] });
      return 1;
    }
    const meta = ms.data(); const core = JSON.parse(meta.core || "{}"); core.users = Array.isArray(core.users) ? core.users : [];
    let u = fiche.userId != null ? core.users.find(x => String(x.id) === String(fiche.userId)) : null;
    let userId = fiche.userId;
    if (!u) { userId = core.users.reduce((m, x) => Math.max(m, +x.id || 0), 0) + 1; u = utilisateurBase(fiche, ficheUid, userId); core.users.push(u); }
    else Object.assign(u, utilisateurBase(fiche, ficheUid, userId));
    const rev = (+meta.rev || 0) + 1;
    tx.set(base(t) + "erp/meta", Object.assign({}, meta, { rev, core: JSON.stringify(core), updated: outils.maintenant() }));
    tx.set(base(t) + "erp_journal/" + String(rev).padStart(10, "0"), { rev, uid: auteur.uid, name: auteur.nom, at: outils.maintenant(), blocs: [], entete: true,
      evenements: [{ type: creation ? "employe_ajoute" : "habilitations_modifiees", utilisateur: userId, role: fiche.roleId, actif: fiche.active !== false }] });
    return userId;
  }
  function utilisateurBase(f, uid, id) {
    const nom = [f.prenom, f.nom].filter(Boolean).join(" ") || f.email;
    const login = String(f.email || "").split("@")[0].toLowerCase().replace(/[^a-z0-9._-]/g, "").slice(0, 40) || ("u" + id);
    return { id, name: nom, login, role: f.role === "admin" ? "admin" : "employee", perms: f.role === "admin" ? {} : Object.assign({}, f.perms), roleId: f.roleId,
      active: f.active !== false, authUid: uid, authEmail: f.email };
  }

  /* ---------- 1. création d'une entreprise (profil plateforme uniquement) ---------- */
  async function creerEntreprise(store, ctx, data, outils) {
    exigerConnexion(ctx);
    const id = txt(data && data.id, 40).toLowerCase(), nom = txt(data && data.nom, 120), email = txt(data && data.adminEmail, 120).toLowerCase();
    if (!okId(id)) fail("invalid-argument", "Identifiant d'entreprise invalide (3 à 40 caractères : minuscules, chiffres, tirets)");
    if (!nom || !okMail(email)) fail("invalid-argument", "Nom de l'entreprise et e-mail de l'administrateur requis");
    const jeton = outils.jeton();
    return store.runTransaction(async tx => {
      const p = await tx.get("plateforme_admins/" + ctx.uid);
      if (!p.exists || p.data().active === false) fail("permission-denied", "Réservé au profil technique de la plateforme DISTRIVIA");
      if ((await tx.get("tenants/" + id)).exists) fail("failed-precondition", "L'entreprise « " + id + " » existe déjà");
      const at = outils.maintenant();
      tx.set("tenants/" + id, { name: nom, created: at, createdBy: "plateforme:" + ctx.uid, referentiel: H.VERSION });
      H.ROLES.forEach(r => tx.set("tenants/" + id + "/roles/" + r.id, { id: r.id, nom: r.nom, departement: r.departement, responsabilite: r.responsabilite,
        permissions: r.permissions, sensibles: r.sensibles, administrateur: !!r.administrateur, lectureSeule: !!r.lectureSeule, perimetre: r.perimetre || "",
        modele: true, version: H.VERSION, cree: at }));
      tx.set("tenants/" + id + "/invitations/" + outils.hash(jeton), { email, roleId: "administrateur", profil: { fonction: "Administrateur" }, accorder: [],
        statut: "en_attente", expire: at + JOURS_INVITATION * 864e5, cree: at, par: "plateforme" });
      journal(tx, id, outils, { action: "entreprise_creee", par: { uid: ctx.uid, nom: "Plateforme DISTRIVIA" }, details: { roles: H.ROLES.length, invitation: email } });
      return { entreprise: id, roles: H.ROLES.length, invitation: { email, jeton, expire: at + JOURS_INVITATION * 864e5 } };
    });
  }

  /* ---------- 2. invitation d'un employé ---------- */
  async function inviter(store, ctx, data, outils) {
    const t = data && data.tenant ? String(data.tenant) : null;
    if (t !== null && !okId(t)) fail("invalid-argument", "Entreprise invalide");
    const email = txt(data && data.email, 120).toLowerCase();
    if (!okMail(email)) fail("invalid-argument", "E-mail professionnel invalide");
    const roleId = txt(data && data.roleId, 60);
    const accorder = (Array.isArray(data && data.accorder) ? data.accorder : []).map(g => ({ cle: txt(g && g.cle, 60), motif: txt(g && g.motif, 300) }));
    const jeton = outils.jeton();
    return store.runTransaction(async tx => {
      const a = await acteur(tx, ctx, t);
      const roleDoc = await roleDe(tx, t, roleId);
      const V = H.controlerChangement(a, null, { roleId, roleDoc, accorder }, null);
      if (V.length) fail("permission-denied", "Invitation refusée : " + V.map(x => x.message).join(" ; "), { violations: V });
      const at = outils.maintenant();
      tx.set(base(t) + "invitations/" + outils.hash(jeton), { email, roleId, profil: nettoyerProfil(data.profil), accorder: accorder.map(g => ({ cle: g.cle, motif: g.motif, par: a.uid, le: at })),
        statut: "en_attente", expire: at + JOURS_INVITATION * 864e5, cree: at, par: a.uid, parNom: a.nom });
      journal(tx, t, outils, { action: "invitation", par: { uid: a.uid, nom: a.nom }, cible: { email }, apres: { roleId, sensibles: accorder.map(g => g.cle) } });
      return { email, jeton, expire: at + JOURS_INVITATION * 864e5 };
    });
  }

  /* ---------- 3. acceptation par l'employé (son propre compte, son propre mot de passe) ---------- */
  async function accepterInvitation(store, ctx, data, outils) {
    exigerConnexion(ctx);
    const t = data && data.tenant ? String(data.tenant) : null;
    if (t !== null && !okId(t)) fail("invalid-argument", "Entreprise invalide");
    const jeton = txt(data && data.jeton, 200);
    if (jeton.length < 20) fail("invalid-argument", "Invitation invalide");
    return store.runTransaction(async tx => {
      const ip = base(t) + "invitations/" + outils.hash(jeton);
      const inv = await tx.get(ip);
      if (!inv.exists) fail("permission-denied", "Invitation inconnue");
      const I = inv.data();
      if (I.statut !== "en_attente") fail("failed-precondition", "Invitation déjà utilisée ou révoquée");
      if (I.expire < outils.maintenant()) fail("failed-precondition", "Invitation expirée : demandez-en une nouvelle");
      if (String(ctx.email || "").toLowerCase() !== I.email) fail("permission-denied", "Cette invitation est destinée à une autre adresse e-mail");
      if ((await tx.get("memberships/" + ctx.uid)).exists) fail("failed-precondition", "Ce compte appartient déjà à une entreprise");
      if ((await tx.get("plateforme_admins/" + ctx.uid)).exists) fail("failed-precondition", "Le profil plateforme ne peut pas appartenir à une entreprise");
      if (t && (await tx.get("staff/" + ctx.uid)).exists) fail("failed-precondition", "Compte du personnel DISTRIVIA : il ne peut pas rejoindre une entreprise cliente");
      if (!t && (await tx.get("staff/" + ctx.uid)).exists) fail("failed-precondition", "Ce compte a déjà une fiche du personnel");
      const roleDoc = await roleDe(tx, t, I.roleId);
      if (!roleDoc) fail("failed-precondition", "Le rôle de l'invitation n'existe plus");
      const at = outils.maintenant();
      const accordees = {}; (I.accorder || []).forEach(g => { accordees[g.cle] = { par: g.par, le: g.le, motif: g.motif }; });
      const fiche = Object.assign({ uid: ctx.uid, email: I.email }, I.profil || {}, { roleId: I.roleId, accordees, retirees: [], active: true, statut: "actif", creeLe: at, invitePar: I.par || "" });
      Object.assign(fiche, droits(fiche, roleDoc));
      fiche.name = [fiche.prenom, fiche.nom].filter(Boolean).join(" ") || I.email;
      const userId = await majBaseGestion(tx, t, outils, ctx.uid, fiche, { uid: ctx.uid, nom: fiche.name }, true);
      fiche.userId = userId;
      fiche.updated = new Date(at).toISOString();
      tx.set(fichePath(t, ctx.uid), fiche);
      if (t) tx.set("memberships/" + ctx.uid, { tenantId: t, updated: at });
      tx.set(ip, Object.assign({}, I, { statut: "acceptee", accepteePar: ctx.uid, accepteeLe: at }));
      journal(tx, t, outils, { action: "invitation_acceptee", par: { uid: ctx.uid, nom: fiche.name }, cible: { uid: ctx.uid, email: I.email },
        apres: { roleId: fiche.roleId, sensibles: Object.keys(accordees) } });
      return { entreprise: t, roleId: fiche.roleId, userId };
    });
  }

  /* ---------- 4. modification contrôlée : rôle, permissions sensibles, retraits, statut, fiche ---------- */
  async function modifierEmploye(store, auth, ctx, data, outils) {
    const t = data && data.tenant ? String(data.tenant) : null;
    if (t !== null && !okId(t)) fail("invalid-argument", "Entreprise invalide");
    const uid = txt(data && data.uid, 128);
    if (!uid) fail("invalid-argument", "Employé requis");
    const ch = {};
    if (data.roleId !== undefined) ch.roleId = txt(data.roleId, 60);
    if (Array.isArray(data.accorder)) ch.accorder = data.accorder.map(g => ({ cle: txt(g && g.cle, 60), motif: txt(g && g.motif, 300) }));
    if (Array.isArray(data.retirer)) ch.retirer = data.retirer.map(k => txt(k, 60));
    if (data.actif !== undefined) ch.actif = !!data.actif;
    if (data.profil) ch.profil = nettoyerProfil(data.profil);
    const motif = txt(data.motif, 300);
    const res = await store.runTransaction(async tx => {
      const a = await acteur(tx, ctx, t);
      const fs = await tx.get(fichePath(t, uid));
      if (!fs.exists) fail("not-found", "Employé introuvable");
      const avant = fs.data();
      if (!t && avant.tenantId) fail("permission-denied", "Compte d'une autre entreprise");
      if (ch.roleId !== undefined) ch.roleDoc = await roleDe(tx, t, ch.roleId);
      const V = H.controlerChangement(a, avant, ch, uid);
      // retirer un droit sensible ou désactiver un employé : motif obligatoire (traçabilité)
      if ((ch.retirer || []).some(H.estSensible) && motif.length < 5) V.push({ code: "motif", message: "Motif obligatoire pour retirer une permission sensible" });
      if (ch.actif === false && motif.length < 5) V.push({ code: "motif", message: "Motif obligatoire pour désactiver un employé" });
      // un administrateur ne retire pas le dernier administrateur actif : vérifié côté appel (liste) — ici : jamais soi-même
      if (V.length) fail("permission-denied", "Modification refusée : " + V.map(x => x.message).join(" ; "), { violations: V });
      const at = outils.maintenant();
      const apres = Object.assign({}, avant, ch.profil || {});
      if (ch.roleId !== undefined) apres.roleId = ch.roleId;
      apres.accordees = Object.assign({}, avant.accordees || {});
      (ch.accorder || []).forEach(g => { apres.accordees[g.cle] = { par: a.uid, parNom: a.nom, le: at, motif: g.motif }; });
      apres.retirees = (avant.retirees || []).filter(k => !(ch.accorder || []).some(g => g.cle === k));
      (ch.retirer || []).forEach(k => { delete apres.accordees[k]; if (!apres.retirees.includes(k)) apres.retirees.push(k); });
      if (ch.actif !== undefined) { apres.active = ch.actif; apres.statut = ch.actif ? "actif" : "desactive"; if (!ch.actif) { apres.desactiveLe = at; apres.desactivePar = a.uid; } }
      const roleDoc = await roleDe(tx, t, apres.roleId);
      if (!roleDoc && !(avant.roleId == null)) fail("failed-precondition", "Rôle introuvable");
      if (roleDoc) Object.assign(apres, droits(apres, roleDoc));
      apres.name = [apres.prenom, apres.nom].filter(Boolean).join(" ") || apres.name || apres.email;
      apres.updated = new Date(at).toISOString();
      delete ch.roleDoc;
      await majBaseGestion(tx, t, outils, uid, apres, a, false);
      tx.set(fichePath(t, uid), apres);
      const resume = f => ({ roleId: f.roleId || (f.role === "admin" ? "administrateur" : null), sensibles: (f.permissions || []).filter(H.estSensible), actif: f.active !== false, nb: (f.permissions || []).length });
      journal(tx, t, outils, { action: ch.actif === false ? "desactivation" : ch.actif === true ? "reactivation" : (ch.roleId !== undefined || ch.accorder || ch.retirer) ? "habilitations" : "fiche",
        par: { uid: a.uid, nom: a.nom }, cible: { uid, nom: apres.name, email: apres.email || "" }, avant: resume(avant), apres: resume(apres), motif,
        accordees: (ch.accorder || []).map(g => g.cle), retirees: ch.retirer || [] });
      return { uid, actif: apres.active !== false, permissions: apres.permissions || [] };
    });
    // hors transaction : révocation effective des sessions (aucun nouvel accès, jetons existants invalidés)
    if (ch.actif === false && auth) { await auth.revoquer(uid); await auth.activer(uid, false); }
    if (ch.actif === true && auth) await auth.activer(uid, true);
    return res;
  }

  /* ---------- 5. rôle personnalisé par duplication (les modèles restent intacts) ---------- */
  async function creerRole(store, ctx, data, outils) {
    const t = data && data.tenant ? String(data.tenant) : null;
    if (!okId(t)) fail("invalid-argument", "Les rôles personnalisés sont propres à une entreprise");
    const nom = txt(data.nom, 80), depuis = txt(data.depuis, 60);
    const perms = Array.isArray(data.permissions) ? data.permissions.map(k => txt(k, 60)) : null;
    return store.runTransaction(async tx => {
      const a = await acteur(tx, ctx, t);
      const source = await roleDe(tx, t, depuis);
      if (!source) fail("not-found", "Rôle d'origine introuvable");
      const roleDoc = { nom, permissions: perms || source.permissions.filter(k => !H.estSensible(k)), sensibles: source.sensibles || [] };
      const V = H.controlerRole(a, roleDoc);
      if (V.length) fail("permission-denied", "Rôle refusé : " + V.map(x => x.message).join(" ; "), { violations: V });
      const id = "perso-" + outils.jeton().slice(0, 10).toLowerCase().replace(/[^a-z0-9]/g, "x");
      const at = outils.maintenant();
      tx.set(base(t) + "roles/" + id, Object.assign({ id, departement: source.departement || "", responsabilite: "Rôle personnalisé (d'après « " + source.nom + " »)",
        administrateur: false, modele: false, basedOn: source.id || depuis, cree: at, par: a.uid }, roleDoc));
      journal(tx, t, outils, { action: "role_cree", par: { uid: a.uid, nom: a.nom }, cible: { role: id, nom }, apres: { depuis, permissions: roleDoc.permissions.length } });
      return { id };
    });
  }

  /* ---------- 6. dernière connexion (écrite par le serveur, jamais par le navigateur) ---------- */
  async function noterConnexion(store, ctx, data, outils) {
    const t = data && data.tenant ? String(data.tenant) : null;
    if (t !== null && !okId(t)) fail("invalid-argument", "Entreprise invalide");
    return store.runTransaction(async tx => {
      exigerConnexion(ctx);
      const fs = await tx.get(fichePath(t, ctx.uid));
      if (!fs.exists || fs.data().active === false) fail("permission-denied", "Compte inactif");
      tx.set(fichePath(t, ctx.uid), Object.assign({}, fs.data(), { derniereConnexion: outils.maintenant() }));
      return { ok: true };
    });
  }

  const api = { creerEntreprise, inviter, accepterInvitation, modifierEmploye, creerRole, noterConnexion, droits, JOURS_INVITATION };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.DistriviaEmployes = api;
})(typeof window !== "undefined" ? window : globalThis);
