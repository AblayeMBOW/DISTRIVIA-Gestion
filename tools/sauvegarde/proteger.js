#!/usr/bin/env node
/* =====================================================================
   DISTRIVIA — Copie PROTÉGÉE d'une sauvegarde : anonymisation puis chiffrement
   ---------------------------------------------------------------------
   anonymiser : remplace noms, e-mails, téléphones, identifiants de connexion, adresses, textes libres,
                identifiants d'entreprise ; supprime images, empreintes et sels de mots de passe.
                Pseudonymes DÉTERMINISTES (HMAC-SHA256 avec une clé secrète) : un même client garde le même
                pseudonyme partout (commandes, journaux, Portail), les montants, quantités, dates et
                identifiants techniques sont conservés → les contrôles et le rapprochement restent valables.
                Les dossiers Portail sont réindexés sous la clé du pseudonyme. Échec si une seule valeur
                personnelle d'origine subsiste dans le résultat (vérification exhaustive).
   chiffrer   : AES-256-GCM, clé dérivée de la phrase secrète (PBKDF2-SHA256, 310 000 itérations).
   dechiffrer : refuse une phrase fausse ou un fichier altéré (authentification GCM).

     node proteger.js anonymiser  entree.json sortie.json   (clé : variable DISTRIVIA_CLE_ANONYMAT, 16 caractères min.)
     node proteger.js chiffrer    entree.json sortie.dsv    (phrase : variable DISTRIVIA_PHRASE, 12 caractères min.)
     node proteger.js dechiffrer  entree.dsv  sortie.json
   ===================================================================== */
"use strict";
const crypto = require("crypto");
const fs = require("fs");
const Sv = require("./distrivia-sauvegarde.js");

const NAME_KEYS = ["name", "nom", "client_name", "clientName", "contact", "displayName", "by", "createdBy", "deliveredBy", "openedBy", "closedBy", "decidedBy", "user", "u", "driver", "livreur", "supplier_name", "fullName", "firstName", "lastName", "prenom", "parNom", "invitePar"];
const EMAIL_KEYS = ["email", "client_email", "ownerEmail", "authEmail", "supplier_email"];
const PHONE_KEYS = ["phone", "tel", "telephone", "local", "whatsapp", "client_phone", "mobile"];
const LOGIN_KEYS = ["login"];
const ADDRESS_KEYS = ["address", "adresse", "street", "rue", "landmark", "gps"];
const TEXT_KEYS = ["note", "notes", "comment", "message", "text", "reason", "cancelReason", "rejectReason", "reference", "body", "subject", "replies", "contenu", "motif"];
const ID_KEYS = ["ninea", "rccm", "cni", "passport", "iban", "rib", "matricule"];
const DROP_KEYS = ["img", "image", "photo", "avatar", "proof", "signature", "salt", "hash", "pass", "password", "pin"];
const JSON_FIELDS = { erp: ["core"], erp_shards: ["items"], distrivia: ["blob"] };

const kindOf = k => NAME_KEYS.includes(k) ? "nom" : EMAIL_KEYS.includes(k) ? "email" : PHONE_KEYS.includes(k) ? "tel"
  : LOGIN_KEYS.includes(k) ? "login" : ADDRESS_KEYS.includes(k) ? "adresse" : TEXT_KEYS.includes(k) ? "texte" : ID_KEYS.includes(k) ? "id" : null;
const isObj = v => v !== null && typeof v === "object" && !Array.isArray(v);

function anonymiser(backup, cle) {
  if (!cle || String(cle).length < 16) throw new Error("Clé d'anonymisation absente ou trop courte (16 caractères minimum)");
  const h = (kind, v) => crypto.createHmac("sha256", String(cle)).update(kind + ":" + String(v).trim().toLowerCase()).digest("hex");
  const pseudo = (kind, v) => {
    const x = h(kind, v);
    if (kind === "nom") return "Nom-" + x.slice(0, 6);
    if (kind === "email") return x.slice(0, 10) + "@anonyme.invalid";
    if (kind === "tel") return "+22170" + String(parseInt(x.slice(0, 8), 16) % 10000000).padStart(7, "0");
    if (kind === "login") return "u" + x.slice(0, 8);
    if (kind === "adresse") return "Adresse " + x.slice(0, 6);
    if (kind === "id") return "ID-" + x.slice(0, 8);
    return "[texte anonymisé " + x.slice(0, 6) + "]";
  };
  const data = JSON.parse(JSON.stringify(backup.donnees));
  // 1. lecture : relève toutes les valeurs personnelles (y compris dans les JSON imbriqués de la base Gestion)
  const found = new Map();                                    // valeur d'origine → [nature]
  const unpack = (c, d) => { (JSON_FIELDS[c] || []).forEach(f => { if (typeof d[f] === "string") { try { d[f] = { __json: JSON.parse(d[f]) }; } catch (e) {} } }); };
  const repack = (c, d) => { (JSON_FIELDS[c] || []).forEach(f => { if (d[f] && d[f].__json !== undefined) d[f] = JSON.stringify(d[f].__json); }); };
  Object.keys(data).forEach(c => Object.values(data[c]).forEach(d => unpack(c, d)));
  const collect = v => {
    if (Array.isArray(v)) return v.forEach(collect);
    if (!isObj(v)) return;
    Object.keys(v).forEach(k => {
      const kind = kindOf(k), x = v[k];
      if (kind && typeof x === "string" && x.trim().length >= 3 && kind !== "texte") found.set(x.trim(), kind);
      collect(x);
    });
  };
  Object.values(data).forEach(col => Object.values(col).forEach(collect));
  // l'annuaire de connexion est indexé par l'identifiant de connexion : ces noms de documents sont personnels
  Object.keys(data.staff_directory || {}).forEach(id => { if (id.length >= 3) found.set(id, "login"); });
  // 2. réécriture
  const sorted = [...found.keys()].filter(v => v.length >= 4).sort((a, b) => b.length - a.length);
  const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const big = sorted.length ? new RegExp(sorted.map(esc).join("|"), "gi") : null;
  const lower = new Map(sorted.map(v => [v.toLowerCase(), v]));
  const scrub = s => big ? s.replace(big, m => pseudo(found.get(lower.get(m.toLowerCase())) || "nom", lower.get(m.toLowerCase()) || m)) : s;
  let champs = 0, retires = 0;
  const rewrite = v => {
    if (Array.isArray(v)) return v.map(rewrite);
    if (typeof v === "string") return scrub(v);
    if (!isObj(v)) return v;
    const o = {};
    Object.keys(v).forEach(k => {
      const x = v[k];
      if (DROP_KEYS.includes(k) && x != null) { o[k] = null; retires++; return; }
      const kind = kindOf(k);
      if (kind && typeof x === "string" && x.trim()) { o[k] = kind === "texte" ? pseudo("texte", x) : pseudo(kind, x.trim()); champs++; return; }
      if (kind === "texte" && Array.isArray(x)) { o[k] = x.map(y => isObj(y) ? rewrite(y) : pseudo("texte", String(y))); champs++; return; }
      o[k] = rewrite(x);
    });
    return o;
  };
  const out = {};
  Object.keys(data).forEach(c => {
    out[c] = {};
    Object.keys(data[c]).forEach(id => { const d = rewrite(data[c][id]); repack(c, d); out[c][scrub(id)] = d; });
  });
  // 3. dossiers Portail réindexés sous la clé du pseudonyme (lecture par e-mail comme dans Gestion)
  const pc = {};
  const INV_SALT = "distrivia-inv-v1:";
  const ik = v => crypto.createHash("sha256").update(INV_SALT + "e:" + String(v).trim().toLowerCase()).digest("hex").slice(0, 40);
  Object.values(out.portal_clientdata || {}).forEach(d => { if (d && d.ownerEmail) pc[ik(d.ownerEmail)] = d; });
  if (out.portal_clientdata) out.portal_clientdata = pc;
  // 4. vérification exhaustive : plus aucune valeur personnelle d'origine
  const txt = JSON.stringify(out).toLowerCase();
  const restes = [...found.keys()].filter(v => v.length >= 4 && txt.includes(v.toLowerCase()));
  if (restes.length) throw new Error("Anonymisation incomplète : " + restes.length + " valeur(s) d'origine encore présente(s)");
  return { donnees: out, rapport: { valeurs_personnelles: found.size, champs_remplaces: champs, elements_retires: retires, valeurs_residuelles: 0 } };
}

async function anonymiserSauvegarde(backup, cle) {
  const v = await Sv.verifier(backup);
  if (!v.ok) throw new Error("Sauvegarde source invalide : " + v.erreurs.slice(0, 3).join(" | "));
  const { donnees, rapport } = anonymiser(backup, cle);
  const hashes = {};
  for (const c of Object.keys(donnees)) for (const id of Object.keys(donnees[c])) hashes[c + "/" + id] = await Sv.sha256(Sv.stable(donnees[c][id]));
  const lines = Object.keys(hashes).sort().map(k => k + ":" + hashes[k]);
  const res = Object.assign({}, backup, { anonymise: true, source_empreinte: backup.empreinte_globale, donnees, empreintes: hashes,
    empreinte_globale: await Sv.sha256(lines.join("\n")), anonymisation: rapport, auteur: "" });
  res.controle = Sv.controleGestion(res);
  return res;
}

function chiffrer(obj, phrase) {
  if (!phrase || String(phrase).length < 12) throw new Error("Phrase secrète absente ou trop courte (12 caractères minimum)");
  const salt = crypto.randomBytes(16), iv = crypto.randomBytes(12), it = 310000;
  const key = crypto.pbkdf2Sync(String(phrase), salt, it, 32, "sha256");
  const c = crypto.createCipheriv("aes-256-gcm", key, iv);
  const enc = Buffer.concat([c.update(JSON.stringify(obj), "utf8"), c.final(), c.getAuthTag()]);
  return { format: "distrivia-sauvegarde-chiffree", version: 1, kdf: { name: "PBKDF2", hash: "SHA-256", iterations: it, salt: salt.toString("base64") },
    chiffrement: { name: "AES-256-GCM", iv: iv.toString("base64") }, empreinte_globale: obj.empreinte_globale || null, anonymise: !!obj.anonymise, donnees: enc.toString("base64") };
}
function dechiffrer(f, phrase) {
  if (!f || f.format !== "distrivia-sauvegarde-chiffree") throw new Error("Fichier chiffré inconnu");
  const key = crypto.pbkdf2Sync(String(phrase || ""), Buffer.from(f.kdf.salt, "base64"), f.kdf.iterations, 32, "sha256");
  const raw = Buffer.from(f.donnees, "base64");
  const d = crypto.createDecipheriv("aes-256-gcm", key, Buffer.from(f.chiffrement.iv, "base64"));
  d.setAuthTag(raw.subarray(raw.length - 16));
  let txt;
  try { txt = Buffer.concat([d.update(raw.subarray(0, raw.length - 16)), d.final()]).toString("utf8"); }
  catch (e) { throw new Error("Déchiffrement refusé : phrase secrète fausse ou fichier altéré"); }
  return JSON.parse(txt);
}

module.exports = { anonymiser, anonymiserSauvegarde, chiffrer, dechiffrer };
if (require.main === module) {
  const [cmd, inp, out] = process.argv.slice(2);
  const run = async () => {
    if (!cmd || !inp || !out) throw new Error("usage : node proteger.js anonymiser|chiffrer|dechiffrer entree sortie");
    const src = JSON.parse(fs.readFileSync(inp, "utf8"));
    let res;
    if (cmd === "anonymiser") res = await anonymiserSauvegarde(src, process.env.DISTRIVIA_CLE_ANONYMAT);
    else if (cmd === "chiffrer") res = chiffrer(src, process.env.DISTRIVIA_PHRASE);
    else if (cmd === "dechiffrer") { res = dechiffrer(src, process.env.DISTRIVIA_PHRASE); const v = await Sv.verifier(res); if (!v.ok) throw new Error("Contenu déchiffré invalide"); }
    else throw new Error("commande inconnue : " + cmd);
    fs.writeFileSync(out, JSON.stringify(res), { mode: 0o600 });
    console.log(cmd + " : " + out + (res.anonymisation ? " — " + JSON.stringify(res.anonymisation) : "") + (res.empreinte_globale ? " — empreinte " + String(res.empreinte_globale).slice(0, 16) + "…" : ""));
  };
  run().catch(e => { console.error("ERREUR : " + e.message); process.exit(1); });
}
