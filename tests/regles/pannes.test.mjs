// Règles des pannes (v2.5 et v3) : le VRAI fichier partage/distrivia-pannes.js, exécuté hors navigateur, envoie ses rapports à
// l'émulateur Firestore ; puis chaque abus possible depuis le Portail, qui est public, doit être refusé.
import { test, before, after, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";
import { initializeTestEnvironment, assertSucceeds, assertFails } from "@firebase/rules-unit-testing";
import firebase from "firebase/compat/app";
import "firebase/compat/firestore";

const RULES = readFileSync(process.env.RULES_FILE || new URL("../../regles/firestore-v2.5.rules", import.meta.url), "utf8");
const CODE = readFileSync(new URL("../../partage/distrivia-pannes.js", import.meta.url), "utf8");
const J = Math.floor(Date.now() / 86400000), heure = () => firebase.firestore.FieldValue.serverTimestamp();
let env;
const pw = { email_verified: true, firebase: { sign_in_provider: "password" } };
const user = uid => env.authenticatedContext(uid, { email: uid + "@exemple.sn", ...pw }).firestore();
const anonyme = () => env.unauthenticatedContext().firestore();
const rapport = x => ({ app: "portail", genre: "ecran", sig: "0123456789abcdef", msg: "x is not defined", pile: "", lieu: "Panier", version: "2026-12-25-3", appareil: "iPhone, Safari 17", largeur: 390, profil: "visiteur", poste: "abc", uid: null, quand: Date.now(), at: heure(), ...x });

before(async () => { env = await initializeTestEnvironment({ projectId: "demo-distrivia", firestore: { rules: RULES, host: "127.0.0.1", port: 8085 } }); });
after(async () => { await env.cleanup(); });
beforeEach(async () => {
  await env.clearFirestore();
  await env.withSecurityRulesDisabled(async c => {
    const db = c.firestore();
    await db.doc("staff/admin1").set({ userId: 1, role: "admin", active: true });
    await db.doc("staff/awa").set({ userId: 11, role: "staff", active: true });
  });
});
const lire = async () => { let r; await env.withSecurityRulesDisabled(async c => { r = (await c.firestore().collection("pannes").get()).docs.map(d => ({ id: d.id, ...d.data() })); }); return r; };

/* Jeton accepté par l'émulateur : non signé */
const b64 = o => Buffer.from(JSON.stringify(o)).toString("base64url");
const jeton = uid => b64({ alg: "none", typ: "JWT" }) + "." + b64({ iss: "https://securetoken.google.com/demo-distrivia", aud: "demo-distrivia", sub: uid, user_id: uid, iat: 1, exp: 9999999999, email: uid + "@exemple.sn", ...pw }) + ".";
/* `tirage` remplace le hasard de l'appareil : la case publique vaut tirage × 500. Sans cela, deux envois tombent sur la même case une fois sur 500. */
async function appareil(app, compte, erreur, tirage, ensuite = tirage) {
  const M = new Map(), codes = [], hasard = Object.create(Math, { random: { value: () => codes.length ? ensuite : tirage } });
  const w = { DISTRIVIA_FIREBASE: { projectId: "demo-distrivia", apiKey: "x" }, innerWidth: 390, addEventListener() {},
    PANNES: { app, racine: "root", q: [[erreur, "envoi", Date.now(), 0, "Envoi d'une commande"]], serveur: "http://127.0.0.1:8085", compte: () => compte || {}, jeton: () => compte ? jeton(compte.uid) : null } };
  vm.runInNewContext(CODE, { window: w, document: { getElementById: () => null }, localStorage: { getItem: k => M.has(k) ? M.get(k) : null, setItem: (k, v) => M.set(k, v) }, location: { origin: "https://x" },
    navigator: { userAgent: "Mozilla/5.0 (Linux; Android 14) Chrome/142.0 Mobile", onLine: true }, setTimeout: (f, n) => { if (n < 3000) setTimeout(f, 0); }, Promise, Math: hasard, Date, JSON,
    fetch: async (u, o) => { const r = await fetch(u, o); codes.push(r.status); if (r.status !== 200) codes.push(await r.text()); return r; } });
  for (let i = 0; i < 60 && codes.at(-1) !== 200; i++) await new Promise(r => setTimeout(r, 50));
  await new Promise(r => setTimeout(r, 200));
  return codes;
}

test("le vrai fichier envoie, règles comprises : visiteur, client, employé", async () => {
  assert.deepEqual(await appareil("portail", null, new Error("panne visiteur"), .1), [200]);
  assert.deepEqual(await appareil("portail", { uid: "client1", profil: "client" }, new Error("panne client"), .2), [200]);
  assert.deepEqual(await appareil("gestion", { uid: "awa", profil: "employe" }, Object.assign(new Error("panne employé"), { code: "permission-denied" }), .3), [200]);
  const L = await lire(), de = m => L.find(r => r.msg.startsWith(m));
  assert.equal(L.length, 3);
  assert.equal(de("panne visiteur").uid, null); assert.match(de("panne visiteur").id, /^p\d{5}-\d{1,3}$/);
  assert.equal(de("panne client").uid, "client1");
  assert.equal(de("panne employé").uid, "awa"); assert.match(de("panne employé").id, /^e/);
  assert.ok(Math.abs(de("panne client").at.toMillis() - Date.now()) < 60000);
});
test("case publique déjà prise : le rapport part dans une autre case, sans écraser le premier", async () => {
  assert.deepEqual(await appareil("portail", null, new Error("premier"), .1), [200]);
  const codes = await appareil("portail", null, new Error("second"), .1, .2);
  assert.equal(codes[0], 409); assert.match(codes[1], /ALREADY_EXISTS/); assert.deepEqual(codes.slice(2), [200]);
  assert.deepEqual((await lire()).map(r => [r.id, r.msg]).sort(), [["p" + J + "-100", "second"], ["p" + J + "-50", "premier"]]);
});
test("lecture et état réservés aux administrateurs", async () => {
  await assertSucceeds(anonyme().doc("pannes/p" + J + "-7").set(rapport()));
  const lecture = db => db.collection("pannes").orderBy("at", "desc").limit(200).get();
  await assertSucceeds(lecture(user("admin1"))); await assertFails(lecture(user("awa"))); await assertFails(lecture(user("client1"))); await assertFails(lecture(anonyme()));
  await assertFails(anonyme().doc("pannes/p" + J + "-7").get());
  const e = db => db.doc("pannes_etat/0123456789abcdef");
  await assertSucceeds(e(user("admin1")).set({ at: heure(), par: "Ablaye" })); await assertFails(e(user("awa")).set({ at: heure(), par: "Awa" })); await assertFails(e(anonyme()).get());
  await assertSucceeds(e(user("admin1")).delete());
});
test("ajout seul : ni modification, ni remplacement, ni suppression", async () => {
  const d = db => db.doc("pannes/p" + J + "-7"); await assertSucceeds(d(anonyme()).set(rapport()));
  await assertFails(d(anonyme()).set(rapport({ msg: "autre" }))); await assertFails(d(user("admin1")).update({ msg: "autre" })); await assertFails(d(anonyme()).delete());
});
test("volume borné : cases 0 à 499, jour courant à un jour près, série du personnel fermée au public", async () => {
  const essai = (id, db) => (db || anonyme()).doc("pannes/" + id).set(rapport());
  for (const n of [0, 9, 99, 499]) await assertSucceeds(essai("p" + J + "-" + n));
  for (const id of ["p" + J + "-500", "p" + J + "-007", "p" + J + "-1000", "p" + (J - 3) + "-1", "p" + (J + 3) + "-1", "nimporte", "e" + J + "-abcdefgh1234"]) await assertFails(essai(id));
  await assertFails(essai("e" + J + "-abcdefgh1234", user("client1")));
  await assertSucceeds(essai("e" + J + "-abcdefgh1234", user("awa")));
});
test("contenu : champ en trop, texte trop long, faux identifiant, fausse heure, valeurs inconnues", async () => {
  let n = 20; const essai = (x, db) => (db || anonyme()).doc("pannes/p" + J + "-" + (n++)).set(rapport(x));
  await assertSucceeds(essai({}));
  for (const x of [{ nom: "Diop" }, { msg: "x".repeat(301) }, { pile: "x".repeat(1201) }, { lieu: "x".repeat(61) }, { uid: "admin1" }, { at: new Date() }, { app: "autre" }, { genre: "autre" }, { sig: "a/b" }, { largeur: "390" }]) await assertFails(essai(x));
  await assertFails(essai({ uid: "client2" }, user("client1"))); await assertSucceeds(essai({ uid: "client1" }, user("client1")));
});
