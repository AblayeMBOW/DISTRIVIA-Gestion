#!/usr/bin/env node
/* =====================================================================
   DISTRIVIA SaaS — création d'une entreprise cliente et de son premier administrateur
   ---------------------------------------------------------------------
   SDK administrateur uniquement (les règles v3 interdisent toute création d'entreprise depuis un navigateur).
   Crée : tenants/{id} (fiche), le compte d'authentification de l'administrateur (ou réutilise le compte
   existant de cet e-mail s'il n'appartient à aucune entreprise), tenants/{id}/members/{uid} (rôle admin)
   et memberships/{uid}. Refus : identifiant invalide ou déjà pris, compte déjà rattaché ailleurs,
   compte du personnel DISTRIVIA.

     node creer-entreprise.js --id acme --nom "ACME Distribution" --admin admin@acme.sn [--projet …] [--cle-service compte.json]
   Le mot de passe initial n'est jamais affiché : l'administrateur reçoit un lien de réinitialisation.
   ===================================================================== */
"use strict";
const fs = require("fs"), path = require("path");
function args() { const a = process.argv.slice(2), o = {}; for (let i = 0; i < a.length; i++) if (a[i].startsWith("--")) o[a[i].slice(2)] = (a[i + 1] && !a[i + 1].startsWith("--")) ? a[++i] : true; return o; }

async function creerEntreprise(admin, { id, nom, email }) {
  if (!/^[a-z0-9][a-z0-9-]{2,39}$/.test(String(id || ""))) throw new Error("Identifiant d'entreprise invalide (3 à 40 caractères : minuscules, chiffres, tirets)");
  if (!nom || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(String(email || ""))) throw new Error("--nom et --admin (e-mail) requis");
  const db = admin.firestore(), auth = admin.auth();
  const tRef = db.doc("tenants/" + id);
  if ((await tRef.get()).exists) throw new Error("Refus : l'entreprise « " + id + " » existe déjà");
  let user = null;
  try { user = await auth.getUserByEmail(email); } catch (e) { if (e.code !== "auth/user-not-found") throw e; }
  if (user) {
    if ((await db.doc("memberships/" + user.uid).get()).exists) throw new Error("Refus : ce compte appartient déjà à une entreprise");
    if ((await db.doc("staff/" + user.uid).get()).exists) throw new Error("Refus : ce compte est un compte du personnel DISTRIVIA");
  } else {
    user = await auth.createUser({ email, password: require("crypto").randomBytes(24).toString("base64url"), emailVerified: false });
  }
  const now = Date.now();
  await db.runTransaction(async t => {
    if ((await t.get(tRef)).exists) throw new Error("Refus : l'entreprise « " + id + " » existe déjà");
    t.set(tRef, { name: String(nom), created: now, createdBy: "script plateforme" });
    t.set(db.doc("tenants/" + id + "/members/" + user.uid), { role: "admin", active: true, name: String(nom) + " — administrateur", email, updated: new Date(now).toISOString() });
    t.set(db.doc("memberships/" + user.uid), { tenantId: id, updated: now });
  });
  let lien = null; try { lien = await auth.generatePasswordResetLink(email); } catch (e) { lien = null; }
  return { entreprise: id, administrateur: email, uid: user.uid, lien_mot_de_passe: lien };
}
module.exports = { creerEntreprise };
if (require.main === module) {
  const a = args();
  const admin = require(require.resolve("firebase-admin", { paths: [process.cwd(), path.join(__dirname, "../../functions")] }));
  const opts = {}; if (a.projet) opts.projectId = a.projet; if (a["cle-service"]) opts.credential = admin.credential.cert(JSON.parse(fs.readFileSync(a["cle-service"], "utf8")));
  admin.initializeApp(opts);
  creerEntreprise(admin, { id: a.id, nom: a.nom, email: a.admin })
    .then(r => { console.log(JSON.stringify(r, null, 2)); process.exit(0); })
    .catch(e => { console.error("ERREUR : " + e.message); process.exit(1); });
}
