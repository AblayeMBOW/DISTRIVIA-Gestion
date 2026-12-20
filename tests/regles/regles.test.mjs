// Tests des règles Firestore v3 — Firebase Emulator Suite, projet « demo-distrivia » (hors ligne).
// RULES_FILE choisit le fichier de règles (par défaut ../../firestore.rules de la branche ; la CI rejoue aussi main).
import { test, before, after, beforeEach } from "node:test";
import { readFileSync } from "node:fs";
import { initializeTestEnvironment, assertSucceeds, assertFails } from "@firebase/rules-unit-testing";

const RULES = readFileSync(process.env.RULES_FILE || new URL("../../firestore.rules", import.meta.url), "utf8");
const OWNER = (RULES.match(/myEmail\(\) in \['([^']+)'\]/) || [])[1];
let env;
const pw = { firebase: { sign_in_provider: "password" } };
const user = (uid, email) => env.authenticatedContext(uid, { email: email || uid + "@staff.distrivia.app", email_verified: true, ...pw }).firestore();
const owner = () => user("owner", OWNER);

before(async () => { env = await initializeTestEnvironment({ projectId: "demo-distrivia", firestore: { rules: RULES, host: "127.0.0.1", port: 8085 } }); });
after(async () => { await env.cleanup(); });
beforeEach(async () => {
  await env.clearFirestore();
  await env.withSecurityRulesDisabled(async ctx => {
    const db = ctx.firestore();
    const meta = { schema: 2, rev: 10, core: "{}", shards: { "orders.0": true }, updated: 1 };
    await db.doc("staff/caissier").set({ userId: 2, role: "staff", active: true, perms: { orders_pay: true } });
    await db.doc("staff/vendeur").set({ userId: 3, role: "staff", active: true, perms: { orders_create: true } });
    await db.doc("staff/admin1").set({ userId: 1, role: "admin", active: true });
    await db.doc("erp/meta").set(meta); await db.doc("erp_shards/orders.0").set({ items: "[]", rev: 10, updated: 1 });
    await db.doc("erp_journal/0000000010").set({ rev: 10, uid: "admin1" });
    await db.doc("portal_payproofs/pp1").set({ client_id: "cliA", amount: 1000, status: "submitted", orderNum: "CMD-0001" });
    await db.doc("portal_devis/d1").set({ client_id: "cliA", status: "countered", decidedPrice: 5000 });
    await db.doc("distrivia/archive").set({ blob: "[]" });
    // deux entreprises clientes, chacune avec ses membres et ses données
    for (const t of ["acme", "beta"]) {
      await db.doc(`tenants/${t}`).set({ name: t });
      await db.doc(`tenants/${t}/members/admin_${t}`).set({ role: "admin", active: true, userId: 1 });
      await db.doc(`tenants/${t}/members/caisse_${t}`).set({ role: "staff", active: true, userId: 2, perms: { orders_pay: true } });
      await db.doc(`memberships/admin_${t}`).set({ tenantId: t }); await db.doc(`memberships/caisse_${t}`).set({ tenantId: t });
      await db.doc(`tenants/${t}/erp/meta`).set(meta); await db.doc(`tenants/${t}/erp_shards/orders.0`).set({ items: "[]", rev: 10, updated: 1 });
      await db.doc(`tenants/${t}/portal_clients/client_${t}`).set({ email: `client@${t}.sn` });
      await db.doc(`tenants/${t}/portal_payproofs/pp1`).set({ client_id: `client_${t}`, amount: 1000, status: "submitted", orderNum: "CMD-1" });
      await db.doc(`tenants/${t}/ws_tasks/t1`).set({ title: "tâche " + t });
      await db.doc(`tenants/${t}/audit_log/a1`).set({ uid: "x", action: "x" });
    }
  });
});

/* ---------- 1. Base Gestion : aucune écriture par un navigateur ---------- */
test("refus : écriture directe de la base, même en respectant le protocole (bloc + en-tête révision +1)", async () => {
  const db = user("admin1"); const b = db.batch();
  b.set(db.doc("erp_shards/orders.0"), { items: "[{\"id\":1}]", rev: 11, updated: 2 });
  b.set(db.doc("erp/meta"), { schema: 2, rev: 11, core: "{}", shards: { "orders.0": true }, updated: 2 });
  await assertFails(b.commit());
});
test("refus : effacement ou écriture de la base par un employé, l'administrateur ou le propriétaire", async () => {
  for (const db of [user("caissier"), user("admin1"), owner()]) {
    await assertFails(db.doc("erp/meta").delete());
    await assertFails(db.doc("erp_shards/orders.0").set({ items: "[]", rev: 99, updated: 1 }));
    await assertFails(db.doc("erp_journal/0000000011").set({ rev: 11 }));
  }
});
test("accord : le personnel lit la base ; le journal serveur est lisible par l'administrateur seulement", async () => {
  await assertSucceeds(user("caissier").doc("erp/meta").get());
  await assertFails(user("caissier").doc("erp_journal/0000000010").get());
  await assertSucceeds(user("admin1").doc("erp_journal/0000000010").get());
});

/* ---------- 2. Opérations sensibles hors base : droits de la fiche serveur ---------- */
test("paiements déclarés : validés seulement par un compte ayant « Encaisser » sur sa fiche serveur", async () => {
  await assertFails(user("vendeur").doc("portal_payproofs/pp1").update({ status: "validated" }));
  await assertSucceeds(user("caissier").doc("portal_payproofs/pp1").update({ status: "validated" }));
});
test("archive des commandes : administrateur seulement", async () => {
  await assertFails(user("caissier").doc("distrivia/archive").set({ blob: "[écrasé]" }));
  await assertSucceeds(user("admin1").doc("distrivia/archive").set({ blob: "[]" }));
});
test("fiche staff : un administrateur ne peut pas y glisser un rattachement d'entreprise", async () => {
  await assertFails(user("admin1").doc("staff/caissier").set({ role: "staff", active: true, tenantId: "acme" }));
});
test("Portail : un client ne modifie pas le prix de son devis, ne valide pas son paiement", async () => {
  await assertFails(user("cliA", "a@client.sn").doc("portal_devis/d1").update({ decidedPrice: 1 }));
  await assertSucceeds(user("cliA", "a@client.sn").doc("portal_devis/d1").update({ status: "accepted", acceptedAt: "x" }));
  await assertFails(user("cliA", "a@client.sn").doc("portal_payproofs/pp1").update({ status: "validated" }));
});

/* ---------- 3. Cloisonnement entre entreprises ---------- */
const TENANT_DOCS = ["erp/meta", "erp_shards/orders.0", "portal_payproofs/pp1", "ws_tasks/t1", "members/admin_X", "portal_clients/client_X"];
test("cloisonnement : chaque entreprise lit ses propres données", async () => {
  for (const t of ["acme", "beta"]) for (const d of TENANT_DOCS) await assertSucceeds(user("admin_" + t).doc(`tenants/${t}/${d.replace("X", t)}`).get());
});
test("cloisonnement : un administrateur d'acme ne LIT rien de beta (base, Portail, Workspace, membres, clients)", async () => {
  for (const d of TENANT_DOCS) await assertFails(user("admin_acme").doc(`tenants/beta/${d.replace("X", "beta")}`).get());
  await assertFails(user("admin_acme").doc("tenants/beta").get());
  await assertFails(user("admin_acme").collection("tenants/beta/ws_tasks").get());
});
test("cloisonnement : un administrateur d'acme ne MODIFIE rien chez beta", async () => {
  const db = user("admin_acme");
  await assertFails(db.doc("tenants/beta/erp/meta").set({ schema: 2, rev: 11, core: "{}", shards: {} }));
  await assertFails(db.doc("tenants/beta/ws_tasks/t2").set({ title: "intrus" }));
  await assertFails(db.doc("tenants/beta/portal_payproofs/pp1").update({ status: "validated" }));
  await assertFails(db.doc("tenants/beta/members/admin_acme").set({ role: "admin", active: true }));
  await assertFails(db.doc("tenants/beta/distrivia/archive").set({ blob: "[]" }));
});
test("cloisonnement : un administrateur d'acme ne se rattache pas à beta et ne rattache personne à beta", async () => {
  await assertFails(user("admin_acme").doc("memberships/admin_acme").update({ tenantId: "beta" }));
  await assertFails(user("admin_acme").doc("memberships/nouveau").set({ tenantId: "beta" }));
  // v3.1 : le rattachement est écrit par la fonction serveur accepterInvitation, jamais par un navigateur
  await assertFails(user("admin_acme").doc("memberships/nouveau").set({ tenantId: "acme" }));
});
test("cloisonnement : le propriétaire de la plateforme et le personnel DISTRIVIA n'ont aucun accès aux entreprises", async () => {
  for (const db of [owner(), user("admin1"), user("caissier")]) {
    await assertFails(db.doc("tenants/acme/erp/meta").get());
    await assertFails(db.doc("tenants/acme/ws_tasks/t1").get());
    await assertFails(db.doc("tenants/acme/members/caisse_acme").set({ role: "admin", active: true }));
  }
  await assertFails(owner().doc("tenants/nouvelle").set({ name: "créée depuis un navigateur" }));
});
test("cloisonnement : un membre d'entreprise n'accède pas à la base DISTRIVIA", async () => {
  await assertFails(user("admin_acme").doc("erp/meta").get());
  await assertFails(user("admin_acme").doc("portal_payproofs/pp1").get());
});
test("cloisonnement : un caissier d'acme valide un paiement d'acme, jamais de beta ; il ne promeut personne", async () => {
  await assertSucceeds(user("caisse_acme").doc("tenants/acme/portal_payproofs/pp1").update({ status: "validated" }));
  await assertFails(user("caisse_acme").doc("tenants/beta/portal_payproofs/pp1").update({ status: "validated" }));
  await assertFails(user("caisse_acme").doc("tenants/acme/members/caisse_acme").update({ role: "admin" }));
});
test("cloisonnement : un client d'acme ne voit pas les données de beta et ne commande pas chez beta", async () => {
  const c = user("client_acme", "client@acme.sn");
  await assertFails(c.doc("tenants/beta/portal_payproofs/pp1").get());
  await assertFails(c.doc("tenants/beta/portal_orders/o1").set({ client_id: "client_acme", status: "new" }));
  await assertSucceeds(c.doc("tenants/acme/portal_orders/o1").set({ client_id: "client_acme", status: "new" }));
});
test("journal d'audit d'entreprise : ajout seul, lu par son administrateur, invisible des autres", async () => {
  await assertFails(user("admin_acme").doc("tenants/acme/audit_log/a1").update({ action: "effacé" }));
  await assertSucceeds(user("admin_acme").doc("tenants/acme/audit_log/a1").get());
  await assertFails(user("admin_beta").doc("tenants/acme/audit_log/a1").get());
});
