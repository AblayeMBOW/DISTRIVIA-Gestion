/* DISTRIVIA — Cloud Functions (Mission P0). Déploiement : sur autorisation écrite de la Direction uniquement.
   Prérequis : forfait Firebase Blaze (les Cloud Functions ne sont pas disponibles sur le forfait gratuit). */
"use strict";
const { onCall, HttpsError } = require("firebase-functions/v2/https");
const { setGlobalOptions } = require("firebase-functions/v2");
const admin = require("firebase-admin");
const { erpCommit } = require("./commit.js");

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

exports.erpCommit = onCall({ memory: "512MiB", timeoutSeconds: 60 }, async req => {
  const a = req.auth;
  const ctx = a ? { uid: a.uid, email: a.token.email || "", provider: a.token.firebase && a.token.firebase.sign_in_provider } : null;
  try { return await erpCommit(store, ctx, req.data); }
  catch (e) {
    const code = ["invalid-argument", "permission-denied", "unauthenticated", "failed-precondition"].includes(e.code) ? e.code : "internal";
    if (code === "internal") console.error("erpCommit", e);
    throw new HttpsError(code, e.message || "Erreur", e.details || undefined);
  }
});
