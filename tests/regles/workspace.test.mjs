// Règles v2.4 — Workspace : messages privés, expéditeur, approbations, congés, notes de frais.
// Exécuté sur l'émulateur Firebase (projet demo-distrivia), y compris les REQUÊTES utilisées par le Workspace :
// une règle par document ne suffit pas, Firestore refuse toute requête qu'il ne peut pas prouver autorisée.
import { test, before, after, beforeEach } from "node:test";
import { readFileSync } from "node:fs";
import { initializeTestEnvironment, assertSucceeds, assertFails } from "@firebase/rules-unit-testing";
import firebase from "firebase/compat/app";
import "firebase/compat/firestore";

const RULES = readFileSync(process.env.RULES_FILE || new URL("../../regles/firestore-v2.4.rules", import.meta.url), "utf8");
let env;
const pw = { firebase: { sign_in_provider: "password" } };
const user = uid => env.authenticatedContext(uid, { email: uid + "@staff.distrivia.app", email_verified: true, ...pw }).firestore();
const A = () => user("awa"), B = () => user("bob"), C = () => user("cheikh"), ADM = () => user("admin1"), ADM2 = () => user("admin2");

before(async () => { env = await initializeTestEnvironment({ projectId: "demo-distrivia", firestore: { rules: RULES, host: "127.0.0.1", port: 8085 } }); });
after(async () => { await env.cleanup(); });
beforeEach(async () => {
  await env.clearFirestore();
  await env.withSecurityRulesDisabled(async ctx => {
    const db = ctx.firestore();
    await db.doc("staff/awa").set({ userId: 11, role: "staff", active: true });
    await db.doc("staff/bob").set({ userId: 12, role: "staff", active: true });
    await db.doc("staff/cheikh").set({ userId: 13, role: "staff", active: true });
    await db.doc("staff/admin1").set({ userId: 1, role: "admin", active: true });
    await db.doc("staff/admin2").set({ userId: 2, role: "admin", active: true });
    await db.doc("ws_messages/c1").set({ type: "chan", channel: "general", from: 11, text: "bonjour" });
    await db.doc("ws_messages/d1").set({ type: "dm", from: 11, to: 12, text: "secret" });
    await db.doc("ws_messages/e1").set({ type: "email", from: 12, to: [11, 1], subject: "paie", readBy: [], flaggedBy: [] });
    await db.doc("ws_messages/s1").set({ type: "signature", from: 11, text: "Awa" });
    await db.doc("ws_messages/dr1").set({ type: "email", draft: true, from: 11, draftTo: [12], subject: "brouillon" });
    await db.doc("ws_approvals/ap1").set({ title: "achat", requester: 11, approver: 12, status: "pending" });
    await db.doc("ws_approvals/ap2").set({ title: "achat admin", requester: 1, approver: null, status: "pending" });
    await db.doc("ws_leave/l1").set({ user: 11, status: "pending" });
    await db.doc("ws_leave/l2").set({ user: 1, status: "pending" });
    await db.doc("ws_expenses/x1").set({ userId: 11, amount: 5000, status: "pending" });
    await db.doc("ws_expenses/x2").set({ userId: 1, amount: 9000, status: "pending" });
    await db.doc("ws_expenses/x3").set({ userId: 11, amount: 7000, status: "approved", decidedBy: 1 });
  });
});
const mine = (db, uid) => [
  db.collection("ws_messages").where("type", "==", "chan").get(),
  db.collection("ws_messages").where("from", "==", uid).get(),
  db.collection("ws_messages").where("to", "==", uid).get(),
  db.collection("ws_messages").where("to", "array-contains", uid).get(),
];

/* ---------- Messages ---------- */
test("les 4 requêtes du Workspace sont autorisées et ne renvoient que les messages de l'employé", async () => {
  const [ch, from, to, toList] = await Promise.all(mine(C(), 13).map(assertSucceeds));
  if (ch.size !== 1) throw new Error("canal attendu 1, reçu " + ch.size);
  if (from.size + to.size + toList.size !== 0) throw new Error("Cheikh ne doit voir aucun message privé");
  const r = await Promise.all(mine(B(), 12).map(assertSucceeds));
  const ids = new Set(r.flatMap(s => s.docs.map(d => d.id)));
  for (const k of ["c1", "d1", "e1"]) if (!ids.has(k)) throw new Error("Bob doit voir " + k);
  for (const k of ["s1", "dr1"]) if (ids.has(k)) throw new Error("Bob ne doit pas voir " + k);
});
test("refus : lire toute la collection d'un coup, ou le message privé d'un autre", async () => {
  await assertFails(C().collection("ws_messages").get());
  await assertFails(C().doc("ws_messages/d1").get());
  await assertFails(C().doc("ws_messages/e1").get());
  await assertFails(C().doc("ws_messages/s1").get());
  await assertFails(ADM().doc("ws_messages/d1").get());          // l'administrateur non plus
  await assertFails(C().collection("ws_messages").where("to", "==", 12).get());   // chercher les messages d'un autre
});
test("accord : expéditeur et destinataires lisent ; refus : usurper l'expéditeur", async () => {
  await assertSucceeds(A().doc("ws_messages/d1").get()); await assertSucceeds(B().doc("ws_messages/d1").get());
  await assertSucceeds(ADM().doc("ws_messages/e1").get());
  await assertSucceeds(A().doc("ws_messages/n1").set({ type: "dm", from: 11, to: 13, text: "salut" }));
  await assertFails(A().doc("ws_messages/n2").set({ type: "dm", from: 12, to: 13, text: "faux" }));
  await assertFails(A().doc("ws_messages/n3").set({ type: "chan", channel: "general", from: 11, to: 13, text: "canal déguisé" }));
});
test("mises à jour : réactions et lu par les participants ; texte réservé à l'auteur ; brouillon supprimable par son auteur", async () => {
  await assertSucceeds(C().doc("ws_messages/c1").update({ reactions: { "👍": [13] } }));
  await assertFails(C().doc("ws_messages/c1").update({ text: "modifié" }));
  await assertSucceeds(A().doc("ws_messages/c1").update({ recalled: true, text: "" }));
  await assertSucceeds(ADM().doc("ws_messages/e1").update({ readBy: [1] }));
  await assertFails(C().doc("ws_messages/e1").update({ readBy: [13] }));
  await assertFails(B().doc("ws_messages/d1").update({ from: 12 }));
  await assertFails(A().doc("ws_messages/dr2").set({ type: "email", draft: true, from: 11, to: [12], subject: "brouillon visible" }));
  await assertSucceeds(A().doc("ws_messages/dr1").update({ draftTo: [12, 13], subject: "brouillon v2" }));
  await assertFails(B().doc("ws_messages/dr1").get());
  await assertSucceeds(A().doc("ws_messages/dr1").delete());
  await assertFails(A().doc("ws_messages/d1").delete());
});

/* ---------- Approbations, congés, notes de frais ---------- */
test("refus : s'auto-approuver, même administrateur ; accord : l'approbateur désigné ou un autre administrateur", async () => {
  const dec = u => ({ status: "approved", decidedBy: u, decidedAt: "2026-12-21" });
  await assertFails(A().doc("ws_approvals/ap1").update(dec(11)));
  await assertFails(C().doc("ws_approvals/ap1").update(dec(13)));             // ni approbateur ni admin
  await assertFails(ADM().doc("ws_approvals/ap2").update(dec(1)));            // l'admin ne valide pas sa propre demande
  await assertFails(B().doc("ws_approvals/ap1").update(dec(11)));             // décision signée au nom d'un autre
  await assertSucceeds(B().doc("ws_approvals/ap1").update(dec(12)));
  await assertFails(ADM().doc("ws_approvals/ap1").update({ status: "rejected", decidedBy: 1 })); // déjà décidée
  await assertSucceeds(ADM2().doc("ws_approvals/ap2").update(dec(2)));
  await assertFails(ADM2().doc("ws_approvals/ap2").delete());
});
test("demandes créées seulement en son nom et « en attente »", async () => {
  await assertSucceeds(C().doc("ws_approvals/n").set({ requester: 13, status: "pending", title: "x" }));
  await assertFails(C().doc("ws_approvals/n2").set({ requester: 11, status: "pending" }));
  await assertFails(C().doc("ws_approvals/n3").set({ requester: 13, status: "approved", decidedBy: 13 }));
  await assertSucceeds(C().doc("ws_leave/n").set({ user: 13, status: "pending" }));
  await assertFails(C().doc("ws_leave/n2").set({ user: 13, status: "approved" }));
  await assertSucceeds(C().doc("ws_expenses/n").set({ userId: 13, amount: 1, status: "pending" }));
  await assertFails(C().doc("ws_expenses/n2").set({ userId: 11, amount: 1, status: "pending" }));
});
test("congés et notes de frais : décision par un administrateur autre que le demandeur, trace conservée", async () => {
  const dec = u => ({ status: "approved", decidedBy: u, decidedAt: "2026-12-21" });
  await assertFails(B().doc("ws_leave/l1").update(dec(12)));                  // pas admin
  await assertFails(ADM().doc("ws_leave/l2").update(dec(1)));                 // son propre congé
  await assertSucceeds(ADM().doc("ws_leave/l1").update(dec(1)));
  await assertFails(ADM().doc("ws_expenses/x2").update(dec(1)));              // sa propre note
  await assertSucceeds(ADM2().doc("ws_expenses/x2").update(dec(2)));
  await assertFails(ADM().doc("ws_expenses/x3").delete());                    // note approuvée : jamais effacée
  await assertSucceeds(A().doc("ws_expenses/x1").delete());                   // note en attente retirée par son auteur
  await assertFails(B().doc("ws_leave/l1").delete());
});
test("le reste du Workspace reste accessible au personnel, fermé aux autres", async () => {
  await assertSucceeds(C().collection("ws_approvals").get());
  await assertSucceeds(C().collection("ws_tasks").get());
  await assertFails(env.unauthenticatedContext().firestore().collection("ws_approvals").get());
  await assertFails(env.authenticatedContext("client", { email: "c@x.sn", email_verified: true, ...pw }).firestore().collection("ws_tasks").get());
});

/* ---------- Rappels (ws_messages, type « rappel ») ---------- */
const FS = firebase.firestore.FieldValue;
const rappel = (id, from, to) => ({ id, type: "rappel", from, to, text: "Appeler le transitaire", at: "2026-12-25T08:00:00.000Z", rep: "", ref: null, reactions: {}, created: "2026-12-24T08:00:00.000Z" });
test("rappel : pour soi ou un collègue, lu par eux deux seulement", async () => {
  await assertSucceeds(A().doc("ws_messages/r1").set(rappel("r1", 11, 11)));
  await assertSucceeds(A().doc("ws_messages/r2").set(rappel("r2", 11, 12)));
  await assertFails(A().doc("ws_messages/r3").set(rappel("r3", 12, 11)));
  const r = await Promise.all(mine(B(), 12).map(assertSucceeds)), ids = r.flatMap(s => s.docs.map(d => d.id));
  if (!ids.includes("r2") || ids.includes("r1")) throw new Error("Bob doit voir r2 et pas r1 : " + ids);
  await assertFails(C().doc("ws_messages/r2").get()); await assertFails(ADM().doc("ws_messages/r1").get());
});
test("rappel : le destinataire répond (fait, plus tard), sans changer le texte ; l'auteur peut le retirer", async () => {
  await A().doc("ws_messages/r1").set(rappel("r1", 11, 11)); await A().doc("ws_messages/r2").set(rappel("r2", 11, 12));
  await assertSucceeds(B().doc("ws_messages/r2").update({ "reactions.suivi": { at: "2026-12-26T08:00:00.000Z" } }));
  await assertSucceeds(A().doc("ws_messages/r1").update({ text: "Autre", at: "2026-12-27T08:00:00.000Z", "reactions.suivi": {} }));
  await assertFails(B().doc("ws_messages/r2").update({ text: "Autre chose" })); await assertFails(B().doc("ws_messages/r2").update({ annule: true }));
  await assertFails(C().doc("ws_messages/r2").update({ "reactions.suivi": { fait: "x" } })); await assertSucceeds(A().doc("ws_messages/r2").update({ annule: true }));
});

/* ---------- Historique des actions ---------- */
const action = (uid, x) => ({ uid, email: "a@b.sn", user: "Awa", userId: 11, action: "Tâche « X » : terminée", at: FS.serverTimestamp(), app: "workspace", genre: "ws_tasks", ref: "t1", ...x });
test("journal : chacun écrit en son nom, à l'heure du serveur ; seul un administrateur le lit ; personne ne le retouche", async () => {
  await assertSucceeds(A().doc("audit_log/j1").set(action("awa")));
  await assertFails(A().doc("audit_log/j2").set(action("bob"))); await assertFails(A().doc("audit_log/j3").set(action("awa", { at: new Date(2020, 1, 1) })));
  await assertFails(A().collection("audit_log").orderBy("at", "desc").limit(200).get());
  const s = await assertSucceeds(ADM().collection("audit_log").orderBy("at", "desc").limit(1).get()); await assertSucceeds(ADM().collection("audit_log").orderBy("at", "desc").startAfter(s.docs[0]).limit(200).get());
  await assertFails(ADM().doc("audit_log/j1").update({ action: "rien" })); await assertFails(ADM().doc("audit_log/j1").delete());
});
test("projets et tâches : la ligne d'historique part avec la modification", async () => {
  await assertSucceeds(A().doc("ws_announcements/p1").set({ id: "p1", type: "projet", title: "Conteneur", status: "actif", lead: 11, author: 11 })); await assertSucceeds(A().doc("ws_tasks/t1").set({ id: "t1", title: "X", projet: "p1", status: "todo" }));
  await assertSucceeds(B().doc("ws_tasks/t1").update({ status: "done", hist: FS.arrayUnion({ at: "2026-12-24T08:00:00.000Z", by: 12, txt: "Terminée" }) })); await assertSucceeds(A().doc("ws_announcements/p1").update({ status: "pause", hist: FS.arrayUnion({ at: "x", by: 11, txt: "Mis en pause" }) }));
});
