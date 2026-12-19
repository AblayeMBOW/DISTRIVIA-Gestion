// Tests des règles Firestore — Firebase Emulator Suite, projet « demo-distrivia » (hors ligne, aucune base réelle).
// RULES_FILE choisit le fichier de règles testé (par défaut ../../firestore.rules de la branche).
// Chaque test « refus » vérifie que le serveur refuse ; chaque test « accord » que le fonctionnement normal passe.
import { test, before, after, beforeEach } from "node:test";
import { readFileSync } from "node:fs";
import { initializeTestEnvironment, assertSucceeds, assertFails } from "@firebase/rules-unit-testing";

const RULES = readFileSync(process.env.RULES_FILE || new URL("../../firestore.rules", import.meta.url), "utf8");
const OWNER = (RULES.match(/myEmail\(\) in \['([^']+)'\]/) || [])[1];
let env;
const pw = { firebase: { sign_in_provider: "password" } };
const staff = (uid) => env.authenticatedContext(uid, { email: uid + "@staff.distrivia.sn", email_verified: true, ...pw }).firestore();
const owner = () => env.authenticatedContext("owner", { email: OWNER, email_verified: true, ...pw }).firestore();
const client = (uid, email) => env.authenticatedContext(uid, { email, email_verified: true, ...pw }).firestore();

before(async () => {
  env = await initializeTestEnvironment({ projectId: "demo-distrivia", firestore: { rules: RULES, host: "127.0.0.1", port: 8085 } });
});
after(async () => { await env.cleanup(); });
beforeEach(async () => {
  await env.clearFirestore();
  await env.withSecurityRulesDisabled(async (ctx) => {
    const db = ctx.firestore();
    await db.doc("staff/caissier").set({ userId: 2, role: "staff", active: true });
    await db.doc("staff/ancien").set({ userId: 3, role: "staff", active: false });
    await db.doc("staff/admin1").set({ userId: 1, role: "admin", active: true });
    await db.doc("erp/meta").set({ schema: 2, rev: 10, core: "{}", shards: { "orders.0": true, "orders.1": true }, updated: 1 });
    await db.doc("erp_shards/orders.0").set({ items: "[]", rev: 10, updated: 1 });
    await db.doc("erp_shards/orders.1").set({ items: "[]", rev: 9, updated: 1 });
    await db.doc("portal_devis/d1").set({ client_id: "cliA", status: "countered", decidedPrice: 5000 });
    await db.doc("portal_appointments/r1").set({ client_id: "cliA", status: "new", date: "2026-12-20" });
    await db.doc("portal_payproofs/pp1").set({ client_id: "cliA", amount: 1000, status: "submitted", orderNum: "CMD-0001" });
    await db.doc("portal_clientdata/kA").set({ ownerEmail: "a@client.sn", orders: [] });
    await db.doc("audit_log/l1").set({ uid: "caissier", action: "x", at: new Date() });
  });
});

/* ---------- Base Gestion ---------- */
test("accord : enregistrement normal (bloc + en-tête révision +1 dans la même transaction)", async () => {
  const db = staff("caissier"); const b = db.batch();
  b.set(db.doc("erp_shards/orders.0"), { items: "[{\"id\":1}]", rev: 11, updated: 2 });
  b.set(db.doc("erp/meta"), { schema: 2, rev: 11, core: "{}", shards: { "orders.0": true, "orders.1": true }, updated: 2 });
  await assertSucceeds(b.commit());
});
test("accord : bloc vidé supprimé avec une nouvelle révision qui le retire de l'index", async () => {
  const db = staff("caissier"); const b = db.batch();
  b.delete(db.doc("erp_shards/orders.1"));
  b.set(db.doc("erp/meta"), { schema: 2, rev: 11, core: "{}", shards: { "orders.0": true }, updated: 2 });
  await assertSucceeds(b.commit());
});
test("refus : bloc modifié sans nouvelle révision de l'en-tête (écriture hors protocole)", async () => {
  await assertFails(staff("caissier").doc("erp_shards/orders.0").set({ items: "[{\"id\":99}]", rev: 10, updated: 3 }));
});
test("refus : bloc supprimé seul", async () => {
  await assertFails(staff("caissier").doc("erp_shards/orders.0").delete());
});
test("refus : bloc supprimé alors qu'il reste dans l'index", async () => {
  const db = staff("caissier"); const b = db.batch();
  b.delete(db.doc("erp_shards/orders.1"));
  b.set(db.doc("erp/meta"), { schema: 2, rev: 11, core: "{}", shards: { "orders.0": true, "orders.1": true }, updated: 2 });
  await assertFails(b.commit());
});
test("refus : suppression de l'en-tête erp/meta, même par le propriétaire", async () => {
  await assertFails(owner().doc("erp/meta").delete());
  await assertFails(staff("admin1").doc("erp/meta").delete());
});
test("refus : en-tête réécrit avec une révision inférieure ou égale (retour en arrière)", async () => {
  await assertFails(staff("caissier").doc("erp/meta").set({ schema: 2, rev: 10, core: "{}", shards: {}, updated: 3 }));
  await assertFails(staff("caissier").doc("erp/meta").set({ schema: 2, rev: 5, core: "{}", shards: {}, updated: 3 }));
});
test("refus : en-tête avec des champs inconnus", async () => {
  await assertFails(staff("caissier").doc("erp/meta").set({ schema: 2, rev: 11, core: "{}", shards: {}, updated: 3, pirate: true }));
});
test("refus : base Gestion lue par un client du Portail ou un compte désactivé", async () => {
  await assertFails(client("cliA", "a@client.sn").doc("erp/meta").get());
  await assertFails(staff("ancien").doc("erp/meta").get());
});
test("accord : première migration (blocs écrits avant que l'en-tête existe)", async () => {
  await env.withSecurityRulesDisabled(async (ctx) => { await ctx.firestore().doc("erp/meta").delete(); });
  await assertSucceeds(staff("admin1").doc("erp_shards/orders.5").set({ items: "[]", rev: 1, updated: 1 }));
});

/* ---------- Portail ---------- */
test("accord : le client accepte son devis", async () => {
  await assertSucceeds(client("cliA", "a@client.sn").doc("portal_devis/d1").update({ status: "accepted", acceptedAt: "2026-12-19T10:00:00Z" }));
});
test("refus : le client modifie le prix de son devis", async () => {
  await assertFails(client("cliA", "a@client.sn").doc("portal_devis/d1").update({ decidedPrice: 1 }));
  await assertFails(client("cliA", "a@client.sn").doc("portal_devis/d1").update({ status: "accepted", decidedPrice: 1 }));
});
test("accord / refus : le client annule son rendez-vous, mais ne le déplace pas", async () => {
  await assertSucceeds(client("cliA", "a@client.sn").doc("portal_appointments/r1").update({ status: "cancelled", cancelReason: "x", cancelledAt: "2026-12-19" }));
  await assertFails(client("cliA", "a@client.sn").doc("portal_appointments/r1").update({ date: "2027-01-01" }));
});
test("refus : création d'une réclamation (ancien module fermé)", async () => {
  await assertFails(client("cliB", "b@client.sn").collection("portal_claims").add({ text: "x" }));
});
test("refus : un client lit le paiement déclaré ou les données d'un autre client", async () => {
  await assertFails(client("cliB", "b@client.sn").doc("portal_payproofs/pp1").get());
  await assertFails(client("cliB", "b@client.sn").doc("portal_clientdata/kA").get());
  await assertSucceeds(client("cliA", "a@client.sn").doc("portal_clientdata/kA").get());
});
test("refus : un client déclare un paiement déjà « validé »", async () => {
  await assertFails(client("cliA", "a@client.sn").doc("portal_payproofs/pp2").set({ id: "pp2", client_id: "cliA", client_email: "a@client.sn", amount: 1000, orderNum: "CMD-1", status: "validated", created: "x" }));
});
test("refus : un client valide lui-même son paiement déclaré", async () => {
  await assertFails(client("cliA", "a@client.sn").doc("portal_payproofs/pp1").update({ status: "validated" }));
});

/* ---------- Journal d'audit ---------- */
test("refus : le journal d'audit ne se modifie ni ne se supprime, même par un administrateur", async () => {
  await assertFails(staff("admin1").doc("audit_log/l1").update({ action: "effacé" }));
  await assertFails(owner().doc("audit_log/l1").delete());
});
