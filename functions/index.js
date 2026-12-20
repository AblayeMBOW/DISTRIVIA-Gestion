/* DISTRIVIA — Cloud Functions. Déploiement : sur autorisation écrite de la Direction uniquement.
   Prérequis : forfait Firebase Blaze (les Cloud Functions ne sont pas disponibles sur le forfait gratuit).
   Fonctions :
     erpCommit            seul chemin d'écriture de la base Gestion (politique des opérations sensibles)
     creerEntreprise      profil plateforme : nouvelle entreprise + 15 rôles modèles + invitation du 1er administrateur
     inviterEmploye       invitation sécurisée (jeton à usage unique, 7 jours ; seule son empreinte est stockée)
     accepterInvitation   l'employé rejoint son entreprise avec SON compte et SON mot de passe
     modifierEmploye      rôle, permissions sensibles, retraits, fiche, désactivation (sessions révoquées)
     creerRole            rôle personnalisé par duplication d'un modèle (les modèles restent intacts)
     noterConnexion       date de dernière connexion (écrite par le serveur) */
"use strict";
const { onCall, HttpsError } = require("firebase-functions/v2/https");
const { setGlobalOptions } = require("firebase-functions/v2");
const admin = require("firebase-admin");
const crypto = require("crypto");
const { erpCommit } = require("./commit.js");
const E = require("./employes.js");

admin.initializeApp();
setGlobalOptions({ region: "europe-west1", maxInstances: 10 });
const db = admin.firestore();

/* Adaptateur : transaction Firestore (SDK administrateur, hors règles) exposée par chemins. */
const store = {
  runTransaction: fn => db.runTransaction(async t => fn({
    get: async p => { const s = await t.get(db.doc(p)); return { exists: s.exists, data: () => s.data() }; },
    set: (p, d) => { t.set(db.doc(p), d); },
    delete: p => { t.delete(db.doc(p)); }
  }))
};
const auth = {
  revoquer: uid => admin.auth().revokeRefreshTokens(uid),
  activer: (uid, actif) => admin.auth().updateUser(uid, { disabled: !actif })
};
const outils = {
  maintenant: () => Date.now(),
  jeton: () => crypto.randomBytes(32).toString("base64url"),
  hash: s => crypto.createHash("sha256").update("distrivia-invitation-v1:" + s).digest("hex")
};
const contexte = req => { const a = req.auth; return a ? { uid: a.uid, email: a.token.email || "", provider: a.token.firebase && a.token.firebase.sign_in_provider } : null; };
const CODES = ["invalid-argument", "permission-denied", "unauthenticated", "failed-precondition", "not-found"];
const appel = (nom, fn) => onCall({ memory: "512MiB", timeoutSeconds: 60 }, async req => {
  try { return await fn(contexte(req), req.data || {}); }
  catch (e) {
    const code = CODES.includes(e.code) ? e.code : "internal";
    if (code === "internal") console.error(nom, e);
    throw new HttpsError(code, e.message || "Erreur", e.details || undefined);
  }
});

exports.erpCommit = appel("erpCommit", (ctx, d) => erpCommit(store, ctx, d));
exports.creerEntreprise = appel("creerEntreprise", (ctx, d) => E.creerEntreprise(store, ctx, d, outils));
exports.inviterEmploye = appel("inviterEmploye", (ctx, d) => E.inviter(store, ctx, d, outils));
exports.accepterInvitation = appel("accepterInvitation", (ctx, d) => E.accepterInvitation(store, ctx, d, outils));
exports.modifierEmploye = appel("modifierEmploye", (ctx, d) => E.modifierEmploye(store, auth, ctx, d, outils));
exports.creerRole = appel("creerRole", (ctx, d) => E.creerRole(store, ctx, d, outils));
exports.noterConnexion = appel("noterConnexion", (ctx, d) => E.noterConnexion(store, ctx, d, outils));
