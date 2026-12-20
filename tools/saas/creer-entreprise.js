#!/usr/bin/env node
/* =====================================================================
   DISTRIVIA SaaS — outils du profil technique de la plateforme (SDK administrateur)
   ---------------------------------------------------------------------
   Même logique que la fonction serveur creerEntreprise (functions/employes.js) : une seule source de vérité.
   1. Déclarer un administrateur de la PLATEFORME (profil technique, séparé des entreprises clientes) :
        node creer-entreprise.js --declarer-plateforme ops@distrivia.app [--projet …] [--cle-service compte.json]
      Le compte doit exister dans Firebase Auth (créé par la personne elle-même) ; aucun mot de passe n'est créé ici.
   2. Créer une entreprise cliente :
        node creer-entreprise.js --id acme --nom "ACME Distribution" --admin admin@acme.sn --plateforme <uid> [--url https://…/DISTRIVIA-Gestion/]
      Crée la fiche entreprise, les 15 rôles MODÈLES du référentiel et une invitation sécurisée (7 jours, usage unique)
      pour le premier administrateur. Aucun compte, aucun mot de passe : l'administrateur crée son accès en ouvrant le lien.
   ===================================================================== */
"use strict";
const fs = require("fs"), path = require("path"), crypto = require("crypto");
const E = require("../../functions/employes.js");
function args() { const a = process.argv.slice(2), o = {}; for (let i = 0; i < a.length; i++) if (a[i].startsWith("--")) o[a[i].slice(2)] = (a[i + 1] && !a[i + 1].startsWith("--")) ? a[++i] : true; return o; }
function adaptateur(admin) {
  const db = admin.firestore();
  return { runTransaction: fn => db.runTransaction(async t => fn({
    get: async p => { const s = await t.get(db.doc(p)); return { exists: s.exists, data: () => s.data() }; },
    set: (p, d) => { t.set(db.doc(p), d); }, delete: p => { t.delete(db.doc(p)); } })) };
}
const outils = { maintenant: () => Date.now(), jeton: () => crypto.randomBytes(32).toString("base64url"),
  hash: s => crypto.createHash("sha256").update("distrivia-invitation-v1:" + s).digest("hex") };

async function declarerPlateforme(admin, email) {
  const db = admin.firestore();
  const u = await admin.auth().getUserByEmail(String(email || "").toLowerCase());
  if ((await db.doc("memberships/" + u.uid).get()).exists) throw new Error("Refus : ce compte appartient à une entreprise cliente");
  if ((await db.doc("staff/" + u.uid).get()).exists) throw new Error("Refus : ce compte est un compte du personnel DISTRIVIA");
  await db.doc("plateforme_admins/" + u.uid).set({ active: true, email: u.email, declare: Date.now() });
  return { plateforme: u.uid, email: u.email };
}
async function creerEntreprise(admin, { id, nom, email, plateformeUid, url }) {
  if (!plateformeUid) throw new Error("--plateforme <uid> requis (profil technique de la plateforme)");
  const r = await E.creerEntreprise(adaptateur(admin), { uid: plateformeUid, email: "", provider: "password" }, { id, nom, adminEmail: email }, outils);
  const lien = (url || "https://ablayembow.github.io/DISTRIVIA-Gestion/") + "#invitation=" + encodeURIComponent(r.entreprise + ":" + r.invitation.jeton);
  return { entreprise: r.entreprise, roles: r.roles, invitation: { email: r.invitation.email, expire: new Date(r.invitation.expire).toISOString(), lien } };
}
module.exports = { creerEntreprise, declarerPlateforme };
if (require.main === module) {
  const a = args();
  const admin = require(require.resolve("firebase-admin", { paths: [process.cwd(), path.join(__dirname, "../../functions")] }));
  const opts = {}; if (a.projet) opts.projectId = a.projet; if (a["cle-service"]) opts.credential = admin.credential.cert(JSON.parse(fs.readFileSync(a["cle-service"], "utf8")));
  admin.initializeApp(opts);
  const p = a["declarer-plateforme"] ? declarerPlateforme(admin, a["declarer-plateforme"])
    : creerEntreprise(admin, { id: a.id, nom: a.nom, email: a.admin, plateformeUid: a.plateforme, url: a.url });
  p.then(r => { console.log(JSON.stringify(r, null, 2)); process.exit(0); })
   .catch(e => { console.error("ERREUR : " + e.message); process.exit(1); });
}
