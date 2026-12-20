// Référentiel des employés et habilitations — tests serveur (Node, base en mémoire, sans réseau).
// Couvre les points 1 à 12 de la mission. Les mêmes fonctions sont rejouées sur l'émulateur Firebase en CI
// (tests/regles/integration-employes.mjs).
import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import crypto from "node:crypto";
const require = createRequire(import.meta.url);
const H = require("../../functions/habilitations.js");
const E = require("../../functions/employes.js");
const { erpCommit } = require("../../functions/commit.js");

let DB, T, REVOQUES, BLOQUES;
const store = { runTransaction: async fn => {
  const writes = [];
  const out = await fn({ get: async p => ({ exists: DB.has(p), data: () => structuredClone(DB.get(p)) }),
                         set: (p, d) => writes.push([p, structuredClone(d)]), delete: p => writes.push([p, null]) });
  writes.forEach(([p, d]) => d === null ? DB.delete(p) : DB.set(p, d));
  return out;
} };
const auth = { revoquer: async uid => { REVOQUES.push(uid); }, activer: async (uid, v) => { BLOQUES[uid] = !v; } };
const outils = { maintenant: () => T, jeton: () => crypto.randomBytes(24).toString("base64url"), hash: s => crypto.createHash("sha256").update(s).digest("hex") };
const ctx = (uid, email) => ({ uid, email: email || uid + "@acme.sn", provider: "password" });
const refuse = async (p, re, code) => { await assert.rejects(p, e => { assert.equal(e.code, code || "permission-denied", e.message); if (re) assert.match(e.message, re); return true; }); };
const fiche = (t, uid) => DB.get("tenants/" + t + "/members/" + uid);
const histo = t => [...DB.keys()].filter(k => k.startsWith("tenants/" + t + "/habilitations_journal/")).sort().map(k => DB.get(k));

async function entreprise(id, adminEmail) {
  const r = await E.creerEntreprise(store, ctx("plat"), { id, nom: id.toUpperCase(), adminEmail }, outils);
  return r.invitation.jeton;
}
/** invite + accepte : renvoie l'uid du nouvel employé */
async function embaucher(t, par, uid, roleId, accorder) {
  const inv = await E.inviter(store, ctx(par), { tenant: t, email: uid + "@acme.sn", roleId, profil: { prenom: uid, nom: "Test", matricule: "M-" + uid }, accorder }, outils);
  await E.accepterInvitation(store, ctx(uid), { tenant: t, jeton: inv.jeton }, outils);
  return uid;
}

beforeEach(async () => {
  DB = new Map(); T = Date.UTC(2026, 11, 19, 10); REVOQUES = []; BLOQUES = {};
  DB.set("plateforme_admins/plat", { active: true, email: "ops@distrivia.app" });
  DB.set("staff/legacy", { role: "staff", active: true, userId: 7, perms: { orders_pay: true } });
  const j = await entreprise("acme", "admin@acme.sn");
  await E.accepterInvitation(store, ctx("admin", "admin@acme.sn"), { tenant: "acme", jeton: j }, outils);
  const j2 = await entreprise("beta", "chef@beta.sn");
  await E.accepterInvitation(store, ctx("chefB", "chef@beta.sn"), { tenant: "beta", jeton: j2 }, outils);
});

/* ---------- référentiel ---------- */
test("référentiel : 15 rôles, 17 permissions sensibles, cohérence (aucune sensible d'office hors administrateur, auditeur en lecture seule)", () => {
  assert.deepEqual(H.coherence(), []);
  assert.equal(H.ROLES.length, 15); assert.equal(Object.keys(H.SENSIBLES).length, 17);
  assert.ok(!H.role("administrateur").permissions.includes("AUTHORIZE_NEGATIVE_STOCK"));
  assert.ok(H.PLATEFORME.permissions.every(k => !H.existe(k)), "le profil plateforme n'a aucune permission d'entreprise");
});
test("création d'entreprise : 15 modèles figés, aucun compte créé, invitation du premier administrateur ; profil plateforme obligatoire", async () => {
  const roles = [...DB.keys()].filter(k => k.startsWith("tenants/acme/roles/"));
  assert.equal(roles.length, 15);
  assert.ok(roles.every(k => DB.get(k).modele === true));
  assert.equal(fiche("acme", "admin").roleId, "administrateur");
  assert.equal(DB.get("memberships/admin").tenantId, "acme");
  await refuse(E.creerEntreprise(store, ctx("admin"), { id: "gamma", nom: "G", adminEmail: "x@g.sn" }, outils), /plateforme/);
  await refuse(E.creerEntreprise(store, ctx("plat"), { id: "acme", nom: "A", adminEmail: "x@a.sn" }, outils), /existe déjà/, "failed-precondition");
  assert.ok(![...DB.keys()].some(k => k.startsWith("tenants/") && k.includes("/members/plat")), "la plateforme n'est membre d'aucune entreprise");
});

/* 1 et 2 — attribution de chaque rôle et vérification de chaque permission */
for (const r of H.ROLES) {
  test("1-2. rôle « " + r.nom + " » : attribué par invitation, permissions exactes, aucune sensible active d'office", async () => {
    const uid = "u_" + r.id.slice(0, 20);
    await embaucher("acme", "admin", uid, r.id);
    const f = fiche("acme", uid);
    assert.equal(f.roleId, r.id);
    assert.deepEqual([...f.permissions].sort(), [...r.permissions].sort());
    H.TOUTES.forEach(k => assert.equal(!!f.droits[k], r.permissions.includes(k), r.id + " / " + k));
    if (!r.administrateur) assert.ok(f.permissions.every(k => !H.estSensible(k)));
    assert.equal(f.role, r.administrateur ? "admin" : "staff");
    // l'utilisateur est ajouté à la base Gestion de SON entreprise
    const core = JSON.parse(DB.get("tenants/acme/erp/meta").core);
    assert.ok(core.users.some(u => u.authUid === uid && u.roleId === r.id));
  });
}

/* 3 — accès non autorisé */
test("3. accès non autorisé : le caissier ne peut ni inviter, ni modifier des droits, ni créer un rôle", async () => {
  await embaucher("acme", "admin", "caisse1", "caissier");
  await refuse(E.inviter(store, ctx("caisse1"), { tenant: "acme", email: "x@acme.sn", roleId: "commercial" }, outils), /Gérer les employés/);
  await refuse(E.creerRole(store, ctx("caisse1"), { tenant: "acme", depuis: "caissier", nom: "Super caissier" }, outils), /Gérer les rôles/);
  await embaucher("acme", "admin", "vend1", "commercial");
  await refuse(E.modifierEmploye(store, auth, ctx("caisse1"), { tenant: "acme", uid: "vend1", roleId: "administrateur" }, outils), /Gérer les rôles/);
});
/* 4 — auto-attribution administrateur */
test("4. auto-attribution : personne ne modifie ses propres habilitations, même un administrateur ; le directeur ne peut pas devenir administrateur", async () => {
  await embaucher("acme", "admin", "dir", "directeur_exploitation");
  await refuse(E.modifierEmploye(store, auth, ctx("dir"), { tenant: "acme", uid: "dir", roleId: "administrateur" }, outils), /propres habilitations/);
  await refuse(E.modifierEmploye(store, auth, ctx("admin"), { tenant: "acme", uid: "admin", accorder: [{ cle: "AUTHORIZE_NEGATIVE_STOCK", motif: "pour moi" }] }, outils), /propres habilitations/);
  await refuse(E.modifierEmploye(store, auth, ctx("admin"), { tenant: "acme", uid: "admin", actif: false, motif: "départ" }, outils), /propre statut/);
  // via la base Gestion (erpCommit) : le caissier qui se donne le rôle administrateur est refusé
  await embaucher("acme", "admin", "caisse1", "caissier");
  const meta = DB.get("tenants/acme/erp/meta"), core = JSON.parse(meta.core);
  core.users.find(u => u.authUid === "caisse1").role = "admin";
  await refuse(erpCommit(store, ctx("caisse1"), { tenant: "acme", baseRev: meta.rev, core: JSON.stringify(core), shards: {} }), /propres habilitations/);
});
/* 5 — modification des droits par un non-autorisé / escalade */
test("5. escalade : un responsable n'attribue pas ce qu'il ne détient pas ; un rôle personnalisé ne contient pas de permission sensible", async () => {
  await embaucher("acme", "admin", "rh1", "responsable_commercial", []);
  // l'administrateur lui confie la gestion des rôles (permission sensible, motif obligatoire)
  await refuse(E.modifierEmploye(store, auth, ctx("admin"), { tenant: "acme", uid: "rh1", accorder: [{ cle: "MANAGE_ROLES", motif: "" }] }, outils), /Motif obligatoire/);
  await E.modifierEmploye(store, auth, ctx("admin"), { tenant: "acme", uid: "rh1", accorder: [{ cle: "MANAGE_ROLES", motif: "Délégation commerciale" }, { cle: "MANAGE_USERS", motif: "Délégation commerciale" }] }, outils);
  await embaucher("acme", "admin", "v2", "commercial");
  await refuse(E.modifierEmploye(store, auth, ctx("rh1"), { tenant: "acme", uid: "v2", roleId: "administrateur" }, outils), /Seul un administrateur/);
  await refuse(E.modifierEmploye(store, auth, ctx("rh1"), { tenant: "acme", uid: "v2", roleId: "comptable" }, outils), /ne détenez pas|que vous ne détenez pas/);
  await refuse(E.modifierEmploye(store, auth, ctx("rh1"), { tenant: "acme", uid: "v2", accorder: [{ cle: "REVERSE_PAYMENT", motif: "essai d'escalade" }] }, outils), /ne détenez pas/);
  await refuse(E.creerRole(store, ctx("admin"), { tenant: "acme", depuis: "caissier", nom: "Caissier+", permissions: ["caisse.creer", "ENCASH"] }, outils), /permission sensible/);
  // accord légitime : le responsable donne le rôle Commercial (qu'il couvre) à v2
  await E.modifierEmploye(store, auth, ctx("rh1"), { tenant: "acme", uid: "v2", roleId: "commercial" }, outils);
});
/* 6 — cloisonnement */
test("6. cloisonnement : l'administrateur d'acme n'agit pas chez beta ; un compte appartient à une seule entreprise", async () => {
  await refuse(E.inviter(store, ctx("admin"), { tenant: "beta", email: "x@beta.sn", roleId: "caissier" }, outils), /n'appartenant pas/);
  await refuse(E.modifierEmploye(store, auth, ctx("admin"), { tenant: "beta", uid: "chefB", actif: false, motif: "sabotage" }, outils), /n'appartenant pas/);
  const inv = await E.inviter(store, ctx("chefB"), { tenant: "beta", email: "admin@acme.sn", roleId: "caissier" }, outils);
  await refuse(E.accepterInvitation(store, ctx("admin", "admin@acme.sn"), { tenant: "beta", jeton: inv.jeton }, outils), /appartient déjà/, "failed-precondition");
  const inv2 = await E.inviter(store, ctx("chefB"), { tenant: "beta", email: "z@beta.sn", roleId: "caissier" }, outils);
  await refuse(E.accepterInvitation(store, ctx("intrus", "pirate@x.sn"), { tenant: "beta", jeton: inv2.jeton }, outils), /autre adresse/);
  await refuse(E.accepterInvitation(store, ctx("legacy", "z@beta.sn"), { tenant: "beta", jeton: inv2.jeton }, outils), /personnel DISTRIVIA/, "failed-precondition");
  await refuse(E.accepterInvitation(store, ctx("plat", "z@beta.sn"), { tenant: "beta", jeton: inv2.jeton }, outils), /plateforme/, "failed-precondition");
});
test("invitation : à usage unique, expirée après 7 jours, jeton jamais stocké en clair", async () => {
  const inv = await E.inviter(store, ctx("admin"), { tenant: "acme", email: "n@acme.sn", roleId: "magasinier" }, outils);
  assert.ok(![...DB.values()].some(v => JSON.stringify(v).includes(inv.jeton)), "jeton absent de la base");
  T += 8 * 864e5;
  await refuse(E.accepterInvitation(store, ctx("n", "n@acme.sn"), { tenant: "acme", jeton: inv.jeton }, outils), /expirée/, "failed-precondition");
  const inv2 = await E.inviter(store, ctx("admin"), { tenant: "acme", email: "n@acme.sn", roleId: "magasinier" }, outils);
  await E.accepterInvitation(store, ctx("n", "n@acme.sn"), { tenant: "acme", jeton: inv2.jeton }, outils);
  await refuse(E.accepterInvitation(store, ctx("n2", "n@acme.sn"), { tenant: "acme", jeton: inv2.jeton }, outils), /déjà utilisée/, "failed-precondition");
});
/* 7, 8, 9 — désactivation, révocation, historique */
test("7-8-9. désactivation : fiche conservée, sessions révoquées et compte bloqué, plus aucune écriture ; historique conservé ; réactivation", async () => {
  await embaucher("acme", "admin", "c1", "caissier", [{ cle: "ENCASH", motif: "Caisse principale" }]);
  await refuse(E.modifierEmploye(store, auth, ctx("admin"), { tenant: "acme", uid: "c1", actif: false }, outils), /Motif obligatoire/);
  await E.modifierEmploye(store, auth, ctx("admin"), { tenant: "acme", uid: "c1", actif: false, motif: "Fin de contrat" }, outils);
  assert.deepEqual(REVOQUES, ["c1"]); assert.equal(BLOQUES.c1, true);
  const f = fiche("acme", "c1");
  assert.equal(f.active, false); assert.equal(f.statut, "desactive"); assert.equal(f.matricule, "M-c1");
  const core = JSON.parse(DB.get("tenants/acme/erp/meta").core);
  assert.equal(core.users.find(u => u.authUid === "c1").active, false, "utilisateur conservé (désactivé) dans la base Gestion");
  const meta = DB.get("tenants/acme/erp/meta");
  await refuse(erpCommit(store, ctx("c1"), { tenant: "acme", baseRev: meta.rev, core: meta.core, shards: {} }), /n'appartient pas/);
  await refuse(E.noterConnexion(store, ctx("c1"), { tenant: "acme" }, outils), /inactif/);
  const h = histo("acme");
  assert.ok(h.some(x => x.action === "desactivation" && x.cible.uid === "c1" && x.motif === "Fin de contrat" && x.par.uid === "admin"));
  assert.ok(h.some(x => x.action === "invitation_acceptee" && x.cible.uid === "c1"));
  // l'utilisateur ne peut pas être supprimé de la base Gestion (seulement désactivé)
  const c2 = JSON.parse(meta.core); c2.users = c2.users.filter(u => u.authUid !== "c1");
  await refuse(erpCommit(store, ctx("admin"), { tenant: "acme", baseRev: meta.rev, core: JSON.stringify(c2), shards: {} }), /désactiver pour conserver/);
  await E.modifierEmploye(store, auth, ctx("admin"), { tenant: "acme", uid: "c1", actif: true }, outils);
  assert.equal(BLOQUES.c1, false); assert.equal(fiche("acme", "c1").active, true);
  assert.ok(fiche("acme", "c1").permissions.includes("ENCASH"), "les habilitations attribuées sont conservées");
});
/* 10 — permissions sensibles : attribution et révocation tracées */
test("10. permissions sensibles : attribuées une par une avec motif, révoquées avec motif, tout est historisé", async () => {
  await embaucher("acme", "admin", "rc", "responsable_caisse");
  assert.ok(!fiche("acme", "rc").permissions.includes("REVERSE_PAYMENT"));
  await E.modifierEmploye(store, auth, ctx("admin"), { tenant: "acme", uid: "rc", accorder: [{ cle: "REVERSE_PAYMENT", motif: "Contrôle de caisse" }, { cle: "CLOSE_CASH_SESSION", motif: "Clôture du soir" }] }, outils);
  let f = fiche("acme", "rc");
  assert.ok(f.permissions.includes("REVERSE_PAYMENT") && f.accordees.REVERSE_PAYMENT.par === "admin" && f.accordees.REVERSE_PAYMENT.motif === "Contrôle de caisse");
  T += 60e3;
  await refuse(E.modifierEmploye(store, auth, ctx("admin"), { tenant: "acme", uid: "rc", retirer: ["REVERSE_PAYMENT"] }, outils), /Motif obligatoire/);
  await E.modifierEmploye(store, auth, ctx("admin"), { tenant: "acme", uid: "rc", retirer: ["REVERSE_PAYMENT"], motif: "Fin de mission de contrôle" }, outils);
  f = fiche("acme", "rc");
  assert.ok(!f.permissions.includes("REVERSE_PAYMENT") && f.retirees.includes("REVERSE_PAYMENT"));
  const h = histo("acme").filter(x => x.cible && x.cible.uid === "rc" && x.action === "habilitations");
  assert.deepEqual(h.map(x => [x.accordees, x.retirees]), [[["REVERSE_PAYMENT", "CLOSE_CASH_SESSION"], []], [[], ["REVERSE_PAYMENT"]]]);
  // stock négatif : jamais d'office, même pour l'administrateur ; attribuable par un administrateur, motivé
  assert.ok(!fiche("acme", "admin").permissions.includes("AUTHORIZE_NEGATIVE_STOCK"));
  await embaucher("acme", "admin", "rs", "responsable_stock");
  await E.modifierEmploye(store, auth, ctx("admin"), { tenant: "acme", uid: "rs", accorder: [{ cle: "AUTHORIZE_NEGATIVE_STOCK", motif: "Décision de Direction n°12 : inventaire" }] }, outils);
  assert.ok(fiche("acme", "rs").permissions.includes("AUTHORIZE_NEGATIVE_STOCK"));
});

/* 11 et 12 — opérations de caisse, contrepassation et remboursement, via la base Gestion de l'entreprise */
async function preparerBase() {
  const meta = DB.get("tenants/acme/erp/meta"); const core = JSON.parse(meta.core);
  const sections = {
    products: [{ id: 100, name: "Gobelet", price: 1000, cost: 600, stock: 0 }], stockMoves: [], clients: [{ id: 200, name: "Teranga" }],
    orders: [{ id: 300, num: "CMD-0001", clientId: 200, lines: [{ productId: 100, qty: 4, price: 1000 }], status: "pending", delivered: false, payments: [], returns: [] }],
    cashSessions: [], expenses: [], cashMoves: []
  };
  const shards = {}; Object.entries(sections).forEach(([k, v]) => { shards[k + ".s0"] = JSON.stringify(v); });
  const r = await erpCommit(store, ctx("admin"), { tenant: "acme", baseRev: meta.rev, core: JSON.stringify(core), shards });
  assert.ok(r.rev);
}
async function modif(uid, sec, fn) {
  const meta = DB.get("tenants/acme/erp/meta"); const sh = DB.get("tenants/acme/erp_shards/" + sec + ".s0");
  const items = sh ? JSON.parse(sh.items) : []; fn(items);
  return erpCommit(store, ctx(uid), { tenant: "acme", baseRev: meta.rev, core: meta.core, shards: { [sec + ".s0"]: JSON.stringify(items) } });
}
test("11. caisse : le caissier sans ENCASH ne peut pas encaisser ; avec ENCASH il encaisse, ne modifie ni ne supprime un versement, ne change ni prix ni stock ni paramètres", async () => {
  await preparerBase();
  await embaucher("acme", "admin", "cs", "caissier");
  await refuse(modif("cs", "orders", o => o[0].payments.push({ id: 1, amount: 2000, method: "Espèces" })), /Encaisser un versement/);
  await E.modifierEmploye(store, auth, ctx("admin"), { tenant: "acme", uid: "cs", accorder: [{ cle: "ENCASH", motif: "Caisse principale" }, { cle: "CLOSE_CASH_SESSION", motif: "Caisse principale" }] }, outils);
  await modif("cs", "orders", o => o[0].payments.push({ id: 1, amount: 2000, method: "Espèces" }));
  await refuse(modif("cs", "orders", o => { o[0].payments[0].amount = 200; }), /interdit pour tous les rôles/);
  await refuse(modif("cs", "orders", o => { o[0].payments = []; }), /interdit pour tous les rôles/);
  await refuse(modif("cs", "products", p => { p[0].price = 1; }), /Modifier les prix/);
  await refuse(modif("cs", "products", p => { p[0].stock = 50; }), /sans les mouvements/);
  const meta = DB.get("tenants/acme/erp/meta"); const core = JSON.parse(meta.core); core.settings = { tvaRate: 0 };
  await refuse(erpCommit(store, ctx("cs"), { tenant: "acme", baseRev: meta.rev, core: JSON.stringify(core), shards: {} }), /paramètres de l'entreprise/);
  // dépenses : enregistrées, jamais supprimées ; correction réservée à « Administrer la caisse »
  await modif("cs", "expenses", e => e.push({ id: 10, amount: 5000, label: "Transport" }));
  await refuse(modif("cs", "expenses", e => { e.length = 0; }), /interdit pour tous les rôles/);
  await refuse(modif("cs", "expenses", e => e.push({ id: 11, amount: -5000, correctionOf: 10, motif: "Erreur de saisie" })), /Administrer — Caisse/);
  await modif("admin", "expenses", e => e.push({ id: 11, amount: -5000, correctionOf: 10, motif: "Erreur de saisie" }));
  // session : ouverture et clôture par le caissier habilité, réouverture refusée
  await modif("cs", "cashSessions", s => s.push({ id: 20, openedAt: "2026-12-19 08:00" }));
  await modif("cs", "cashSessions", s => { s[0].closedAt = "2026-12-19 18:00"; s[0].totalIn = 2000; });
  await refuse(modif("cs", "cashSessions", s => { delete s[0].closedAt; }), /Rouvrir/);
});
test("12. contrepassation et remboursement : permission dédiée, motif, montant exact, une seule fois ; remboursement réservé à AUTHORIZE_REFUND", async () => {
  await preparerBase();
  await embaucher("acme", "admin", "cs", "caissier", [{ cle: "ENCASH", motif: "Caisse" }]);
  await modif("cs", "orders", o => o[0].payments.push({ id: 1, amount: 2000, method: "Espèces" }));
  const contre = { id: 2, amount: -2000, reversalOf: 1, motif: "Double saisie", method: "Espèces" };
  await refuse(modif("cs", "orders", o => o[0].payments.push(contre)), /Contrepasser/);
  await embaucher("acme", "admin", "rc", "responsable_caisse", [{ cle: "REVERSE_PAYMENT", motif: "Contrôle" }]);
  await refuse(modif("rc", "orders", o => o[0].payments.push(Object.assign({}, contre, { motif: "" }))), /motif obligatoire/);
  await refuse(modif("rc", "orders", o => o[0].payments.push(Object.assign({}, contre, { amount: -500 }))), /exactement l'inverse/);
  await refuse(modif("rc", "orders", o => o[0].payments.push(Object.assign({}, contre, { amount: 2000 }))), /exactement l'inverse/);
  const r = await modif("rc", "orders", o => o[0].payments.push(contre));
  const ev = DB.get("tenants/acme/erp_journal/" + String(r.rev).padStart(10, "0")).evenements;
  assert.deepEqual(ev.map(e => [e.type, e.montant, e.motif]), [["versement_contrepasse", -2000, "Double saisie"]]);
  await refuse(modif("rc", "orders", o => o[0].payments.push(Object.assign({}, contre, { id: 3 }))), /déjà contrepassé/);
  // remboursement via un retour : avoir possible pour le responsable commercial, remboursement d'argent seulement avec AUTHORIZE_REFUND
  await embaucher("acme", "admin", "vd", "responsable_commercial");
  await refuse(modif("vd", "orders", o => o[0].returns.push({ id: 5, num: "RET-1", amount: 1000, refund: 1000, reason: "casse" })), /Autoriser un remboursement/);
  await modif("vd", "orders", o => o[0].returns.push({ id: 5, num: "RET-1", amount: 1000, refund: 0, reason: "casse" }));
  await refuse(modif("admin", "orders", o => { o[0].returns = []; }), /modifié ou supprimé/);
});
test("auditeur : lecture seule — aucune écriture opérationnelle acceptée", async () => {
  await preparerBase();
  await embaucher("acme", "admin", "aud", "auditeur");
  await refuse(modif("aud", "orders", o => o.push({ id: 301, num: "CMD-0002", clientId: 200, lines: [], payments: [] })), /Créer — Commandes/);
  await refuse(modif("aud", "clients", c => c.push({ id: 201, name: "X" })), /sans permission/);
  await refuse(E.inviter(store, ctx("aud"), { tenant: "acme", email: "y@acme.sn", roleId: "auditeur" }, outils), /Gérer les employés/);
});
test("rôle personnalisé : duplication sans toucher au modèle, attribution, historique", async () => {
  const avant = structuredClone(DB.get("tenants/acme/roles/commercial"));
  const { id } = await E.creerRole(store, ctx("admin"), { tenant: "acme", depuis: "commercial", nom: "Commercial terrain", permissions: ["clients.consulter", "clients.creer", "commandes.creer", "commandes.consulter"] }, outils);
  assert.deepEqual(DB.get("tenants/acme/roles/commercial"), avant, "le modèle d'origine est intact");
  await embaucher("acme", "admin", "terrain", id);
  assert.deepEqual(fiche("acme", "terrain").permissions.sort(), ["clients.consulter", "clients.creer", "commandes.consulter", "commandes.creer"]);
  assert.ok(histo("acme").some(x => x.action === "role_cree" && x.cible.role === id));
});
test("droits historiques : un ancien compte DISTRIVIA garde exactement ses accès (traduction du référentiel)", () => {
  const a = { perms: { orders_pay: true } };
  assert.ok(H.peut(a, "ENCASH") && H.peut(a, "CLOSE_CASH_SESSION") && !H.peut(a, "REVERSE_PAYMENT") && !H.peut(a, "MANAGE_PRICES"));
  assert.ok(H.peut({ admin: true }, "REVERSE_PAYMENT") && !H.peut({ admin: true }, "AUTHORIZE_NEGATIVE_STOCK"));
  assert.deepEqual(H.versAnciens(H.role("caissier").permissions.concat(["ENCASH"])), { orders_pay: true, cash_view: true, cash_expense: true });
});
