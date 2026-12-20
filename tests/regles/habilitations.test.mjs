// Règles Firestore v3.1 — référentiel des employés et habilitations (Firebase Emulator Suite, projet demo-, hors ligne).
// Vérifie qu'aucun navigateur, même administrateur, n'écrit une fiche, un rôle, une invitation, un rattachement
// ou l'historique ; que les lectures suivent les permissions effectives ; que le profil plateforme est séparé.
import { test, before, after, beforeEach } from "node:test";
import { readFileSync } from "node:fs";
import { initializeTestEnvironment, assertSucceeds, assertFails } from "@firebase/rules-unit-testing";

const RULES = readFileSync(process.env.RULES_FILE || new URL("../../firestore.rules", import.meta.url), "utf8");
let env;
const pw = { firebase: { sign_in_provider: "password" } };
const user = (uid, email) => env.authenticatedContext(uid, { email: email || uid + "@acme.sn", email_verified: true, ...pw }).firestore();

before(async () => { env = await initializeTestEnvironment({ projectId: "demo-distrivia", firestore: { rules: RULES, host: "127.0.0.1", port: 8085 } }); });
after(async () => { await env.cleanup(); });
beforeEach(async () => {
  await env.clearFirestore();
  await env.withSecurityRulesDisabled(async ctx => {
    const db = ctx.firestore();
    await db.doc("plateforme_admins/plat").set({ active: true });
    for (const t of ["acme", "beta"]) {
      await db.doc(`tenants/${t}`).set({ name: t });
      await db.doc(`tenants/${t}/members/admin_${t}`).set({ role: "admin", roleId: "administrateur", active: true, droits: { MANAGE_USERS: true, MANAGE_ROLES: true, "utilisateurs.consulter": true } });
      await db.doc(`tenants/${t}/members/caisse_${t}`).set({ role: "staff", roleId: "caissier", active: true, droits: { "caisse.consulter": true, ENCASH: true }, telephone: "77 000 00 00" });
      await db.doc(`tenants/${t}/members/rh_${t}`).set({ role: "staff", roleId: "directeur_exploitation", active: true, droits: { "utilisateurs.consulter": true, VIEW_AUDIT_LOG: true } });
      await db.doc(`tenants/${t}/members/ancien_${t}`).set({ role: "staff", roleId: "caissier", active: false, droits: { "utilisateurs.consulter": true } });
      for (const u of ["admin", "caisse", "rh", "ancien"]) await db.doc(`memberships/${u}_${t}`).set({ tenantId: t });
      await db.doc(`tenants/${t}/roles/caissier`).set({ nom: "Caissier", modele: true, permissions: ["caisse.consulter"] });
      await db.doc(`tenants/${t}/invitations/h1`).set({ email: "new@" + t + ".sn", roleId: "caissier", statut: "en_attente" });
      await db.doc(`tenants/${t}/habilitations_journal/j1`).set({ action: "habilitations", at: 1 });
    }
  });
});

test("écriture : aucune fiche, aucun rôle, aucune invitation, aucun rattachement, aucun historique écrit par un navigateur — même l'administrateur", async () => {
  const a = user("admin_acme");
  await assertFails(a.doc("tenants/acme/members/caisse_acme").update({ roleId: "administrateur", role: "admin" }));
  await assertFails(a.doc("tenants/acme/members/nouveau").set({ role: "staff", active: true }));
  await assertFails(a.doc("tenants/acme/members/admin_acme").update({ droits: { AUTHORIZE_NEGATIVE_STOCK: true } }));
  await assertFails(a.doc("tenants/acme/roles/caissier").update({ permissions: ["MANAGE_USERS"] }));
  await assertFails(a.doc("tenants/acme/roles/perso").set({ nom: "x", permissions: [] }));
  await assertFails(a.doc("tenants/acme/invitations/h2").set({ email: "x@acme.sn" }));
  await assertFails(a.doc("tenants/acme/habilitations_journal/j1").delete());
  await assertFails(a.doc("tenants/acme/habilitations_journal/j2").set({ action: "faux" }));
  await assertFails(a.doc("memberships/nouveau").set({ tenantId: "acme" }));
  await assertFails(a.doc("tenants/acme/members/caisse_acme").delete());
});
test("auto-attribution : le caissier ne modifie pas sa propre fiche (droits, rôle, statut, dernière connexion)", async () => {
  const c = user("caisse_acme");
  await assertFails(c.doc("tenants/acme/members/caisse_acme").update({ roleId: "administrateur" }));
  await assertFails(c.doc("tenants/acme/members/caisse_acme").update({ "droits.MANAGE_ROLES": true }));
  await assertFails(c.doc("tenants/acme/members/caisse_acme").update({ derniereConnexion: 1 }));
});
test("lecture : sa propre fiche oui ; la liste du personnel seulement avec « Consulter — Utilisateurs » ; un compte désactivé ne lit plus rien", async () => {
  await assertSucceeds(user("caisse_acme").doc("tenants/acme/members/caisse_acme").get());
  await assertFails(user("caisse_acme").doc("tenants/acme/members/rh_acme").get());
  await assertSucceeds(user("rh_acme").doc("tenants/acme/members/caisse_acme").get());
  await assertSucceeds(user("admin_acme").collection("tenants/acme/members").get());
  await assertFails(user("ancien_acme").doc("tenants/acme/members/caisse_acme").get());
  await assertFails(user("ancien_acme").doc("tenants/acme/members/ancien_acme").get());
  await assertSucceeds(user("caisse_acme").doc("tenants/acme/roles/caissier").get());
});
test("lecture : invitations réservées à « Gérer les employés » ; historique à l'administrateur, « Gérer les rôles » ou « Journal d'audit »", async () => {
  await assertSucceeds(user("admin_acme").doc("tenants/acme/invitations/h1").get());
  await assertFails(user("caisse_acme").doc("tenants/acme/invitations/h1").get());
  await assertFails(user("rh_acme").doc("tenants/acme/invitations/h1").get());
  await assertSucceeds(user("rh_acme").doc("tenants/acme/habilitations_journal/j1").get());
  await assertFails(user("caisse_acme").doc("tenants/acme/habilitations_journal/j1").get());
});
test("cloisonnement : rien n'est lisible d'une entreprise à l'autre", async () => {
  for (const p of ["tenants/beta/members/caisse_beta", "tenants/beta/roles/caissier", "tenants/beta/invitations/h1", "tenants/beta/habilitations_journal/j1"])
    await assertFails(user("admin_acme").doc(p).get());
  await assertFails(user("admin_acme").collection("tenants/beta/members").get());
});
test("plateforme : profil séparé, sans aucun accès aux entreprises ; il ne s'attribue pas de profil", async () => {
  const p = user("plat", "ops@distrivia.app");
  await assertSucceeds(p.doc("plateforme_admins/plat").get());
  await assertFails(p.doc("plateforme_admins/autre").set({ active: true }));
  await assertFails(user("admin_acme").doc("plateforme_admins/admin_acme").set({ active: true }));
  for (const x of ["tenants/acme", "tenants/acme/members/admin_acme", "tenants/acme/erp/meta", "tenants/acme/habilitations_journal/j1"]) await assertFails(p.doc(x).get());
});
