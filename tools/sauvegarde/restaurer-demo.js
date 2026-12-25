#!/usr/bin/env node
/* =====================================================================
   DISTRIVIA — Restauration d'une copie PROTÉGÉE sur un projet Firebase de DÉMONSTRATION
   ---------------------------------------------------------------------
   SDK administrateur (firebase-admin) : écrit tous les documents, y compris le journal d'audit horodaté.
   Garde-fous, sans option pour les contourner :
     - les bases « distrivia-group » et « distrivia-reel » sont TOUJOURS refusées (une restauration de production est une
       décision écrite de la Direction, avec une procédure séparée) ;
     - seule une copie ANONYMISÉE est acceptée ;
     - la base cible doit être vide ; rien n'est jamais supprimé ;
     - après écriture, tout est relu : empreintes identiques document par document, puis contrôle Gestion
       et rapprochement recalculés sur la base restaurée et comparés à la copie.

     DISTRIVIA_PHRASE=…  node restaurer-demo.js --projet distrivia-demo --fichier copie.dsv [--cle-service compte.json]
   Émulateur : définir FIRESTORE_EMULATOR_HOST (aucune clé nécessaire).
   ===================================================================== */
"use strict";
const fs = require("fs");
const path = require("path");
const Sv = require("./distrivia-sauvegarde.js");
const { dechiffrer } = require("./proteger.js");
const Rap = require("../rapprochement/rapprochement.js");
const PROD = ["distrivia-group", "distrivia-reel"];

function args() {
  const a = process.argv.slice(2), o = {};
  for (let i = 0; i < a.length; i++) if (a[i].startsWith("--")) { o[a[i].slice(2)] = (a[i + 1] && !a[i + 1].startsWith("--")) ? a[++i] : true; }
  return o;
}

async function restaurerDemo({ projet, fichier, cleService, phrase }) {
  if (!projet) throw new Error("--projet requis");
  if (PROD.includes(projet)) throw new Error("Refus : « " + projet + " » est la base de PRODUCTION. Ce script ne restaure que sur un projet de démonstration.");
  if (!fichier) throw new Error("--fichier requis");
  let backup = JSON.parse(fs.readFileSync(fichier, "utf8"));
  if (backup.format === "distrivia-sauvegarde-chiffree") backup = dechiffrer(backup, phrase);
  if (!backup.anonymise) throw new Error("Refus : la copie n'est pas anonymisée (tools/sauvegarde/proteger.js anonymiser)");
  const v = await Sv.verifier(backup);
  if (!v.ok) throw new Error("Copie invalide : " + v.erreurs.slice(0, 3).join(" | "));
  const admin = require(require.resolve("firebase-admin", { paths: [process.cwd(), path.join(__dirname, "../../functions"), path.join(__dirname, "../../tests/regles")] }));
  const opts = { projectId: projet };
  if (cleService) opts.credential = admin.credential.cert(JSON.parse(fs.readFileSync(cleService, "utf8")));
  const app = admin.initializeApp(opts, "restauration-" + Date.now());
  if (!process.env.FIRESTORE_EMULATOR_HOST && cleService) {
    const sa = JSON.parse(fs.readFileSync(cleService, "utf8"));
    if (sa.project_id !== projet) throw new Error("Refus : la clé de service appartient au projet « " + sa.project_id + " », pas à « " + projet + " »");
  }
  const db = app.firestore();
  try {
    const t0 = Date.now();
    const r = await Sv.restaurer(db, backup, { projet, Timestamp: admin.firestore.Timestamp });
    const relu = await Sv.exporter(db, { projet, tenant: backup.entreprise || null, auteur: "contrôle" });
    const avant = Rap.analyser(backup), apres = Rap.analyser(relu);
    const memesTotaux = JSON.stringify(avant.totaux) === JSON.stringify(apres.totaux) && avant.constats.length === apres.constats.length;
    return { projet, documents_ecrits: r.documents_ecrits, identique: r.identique && relu.empreinte_globale === backup.empreinte_globale,
      documents_differents: r.documents_differents, empreinte_copie: backup.empreinte_globale, empreinte_relue: relu.empreinte_globale,
      controle_gestion_identique: JSON.stringify(r.controle_avant) === JSON.stringify(r.controle_apres),
      rapprochement_identique: memesTotaux, totaux: apres.totaux, constats: apres.constats.length, duree_ms: Date.now() - t0 };
  } finally { await app.delete(); }
}

module.exports = { restaurerDemo };
if (require.main === module) {
  const a = args();
  restaurerDemo({ projet: a.projet, fichier: a.fichier, cleService: a["cle-service"], phrase: process.env.DISTRIVIA_PHRASE })
    .then(r => { console.log(JSON.stringify(r, null, 2)); process.exit(r.identique && r.controle_gestion_identique && r.rapprochement_identique ? 0 : 1); })
    .catch(e => { console.error("ERREUR : " + e.message); process.exit(1); });
}
