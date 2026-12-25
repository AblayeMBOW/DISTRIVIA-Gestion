// Tests de la fonction serveur erpCommit + politique (Node, base en mémoire, sans réseau).
// Chaque test « contournement » joue ce qu'un employé pourrait envoyer en appelant la fonction lui-même
// (console du navigateur, script) : le serveur doit refuser, quel que soit le contenu envoyé.
import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { erpCommit } = require("../../functions/commit.js");

/* ---------- base en mémoire avec transactions sérialisées ---------- */
let DB;
const store = { runTransaction: async fn => {
  const writes = [];
  const out = await fn({ get: async p => ({ exists: DB.has(p), data: () => structuredClone(DB.get(p)) }),
                         set: (p, d) => writes.push([p, structuredClone(d)]), delete: p => writes.push([p, null]) });
  writes.forEach(([p, d]) => d === null ? DB.delete(p) : DB.set(p, d));
  return out;
} };
const OWNER = "mbow8383@gmail.com";
const ctx = (uid, email) => ({ uid, email: email || uid + "@staff.distrivia.app", provider: "password" });
const SECTIONS = ["orders","clients","products","suppliers","purchases","expenses","quotes","campaigns","employees","announcements","promos","cashMoves","cashSessions","stockMoves"];
const bucket = (sec, id) => sec + "." + Math.floor(id / (sec === "products" ? 10 : 50));
function split(state) {
  const core = {}, shards = {};
  Object.keys(state).forEach(k => { if (!SECTIONS.includes(k)) core[k] = state[k]; });
  SECTIONS.forEach(s => (state[s] || []).forEach(it => { const k = bucket(s, it.id); (shards[k] = shards[k] || []).push(it); }));
  return { core, shards };
}
function load(base = "") {
  const m = DB.get(base + "erp/meta"); const st = JSON.parse(m.core); SECTIONS.forEach(s => st[s] = []);
  for (const [p, d] of DB) if (p.startsWith(base + "erp_shards/")) { const k = p.slice((base + "erp_shards/").length); st[k.slice(0, k.indexOf("."))].push(...JSON.parse(d.items)); }
  return { st, rev: m.rev };
}
// l'application envoie l'en-tête + les blocs qui diffèrent de ce qu'elle a lu
async function save(who, mutate, opts = {}) {
  const base = opts.tenant ? "tenants/" + opts.tenant + "/" : "";
  const { st, rev } = load(base); const before = split(structuredClone(st));
  mutate(st);
  const after = split(st); const shards = {};
  new Set([...Object.keys(before.shards), ...Object.keys(after.shards)]).forEach(k => {
    const a = JSON.stringify(after.shards[k] || []), b = JSON.stringify(before.shards[k] || []);
    if (a !== b) shards[k] = (after.shards[k] || []).length ? a : null;
  });
  return erpCommit(store, who, { tenant: opts.tenant || null, baseRev: opts.baseRev ?? rev, core: JSON.stringify(after.core), shards });
}
const refuse = async (p, re) => { await assert.rejects(p, e => { assert.equal(e.code, "permission-denied", e.message); if (re) assert.match(e.message, re); return true; }); };

beforeEach(async () => {
  DB = new Map();
  DB.set("staff/admin1", { role: "admin", active: true, userId: 1 });
  DB.set("staff/caissier", { role: "staff", active: true, userId: 2, perms: { orders_pay: true } });
  DB.set("staff/vendeur", { role: "staff", active: true, userId: 3, perms: { orders_create: true } });
  DB.set("staff/livreur", { role: "staff", active: true, userId: 4, perms: { orders_deliver: true } });
  DB.set("staff/ancien", { role: "staff", active: false, userId: 5, perms: { orders_pay: true } });
  DB.set("staff/membreA", { role: "staff", active: true, tenantId: "acme", userId: 9 });
  const st = { users: [{ id: 1, name: "Admin", role: "admin", perms: {} }, { id: 2, name: "Caissier", role: "staff", perms: { orders_pay: true } }, { id: 3, name: "Vendeur", role: "staff", perms: { orders_create: true } }, { id: 4, name: "Livreur", role: "staff", perms: { orders_deliver: true } }],
    settings: { tvaRate: 18, stockMovesInit: "2026-12-01" }, logs: [], orderSeq: 2,
    products: [{ id: 100, name: "Gobelet", price: 1000, cost: 600, stock: 10 }],
    stockMoves: [{ id: 500, productId: 100, qty: 10, type: "ouverture" }],
    clients: [{ id: 200, name: "Teranga", creditLimit: 0 }],
    orders: [{ id: 300, num: "CMD-0001", clientId: 200, lines: [{ productId: 100, qty: 4, price: 1000 }], status: "pending", delivered: false, payments: [{ id: 301, amount: 1000, method: "Espèces" }] }],
    cashSessions: [{ id: 400, openedAt: "2026-12-19 08:00", closedAt: "2026-12-19 18:00", totalIn: 1000 }], expenses: [], cashMoves: [] };
  const { core, shards } = split(st);
  DB.set("erp/meta", { schema: 2, rev: 7, core: JSON.stringify(core), shards: Object.fromEntries(Object.keys(shards).map(k => [k, true])) });
  Object.entries(shards).forEach(([k, v]) => DB.set("erp_shards/" + k, { items: JSON.stringify(v), rev: 7 }));
  // entreprise « acme » (SaaS) : copie indépendante de la même base
  DB.set("tenants/acme/members/adminA", { role: "admin", active: true, userId: 1 });
  DB.set("tenants/acme/members/caissierA", { role: "staff", active: true, userId: 2, perms: { orders_pay: true } });
  DB.set("tenants/beta/members/adminB", { role: "admin", active: true, userId: 1 });
  DB.set("tenants/acme/erp/meta", { ...DB.get("erp/meta") });
  Object.entries(shards).forEach(([k, v]) => DB.set("tenants/acme/erp_shards/" + k, { items: JSON.stringify(v), rev: 7 }));
  DB.set("tenants/beta/erp/meta", { ...DB.get("erp/meta") });
  Object.entries(shards).forEach(([k, v]) => DB.set("tenants/beta/erp_shards/" + k, { items: JSON.stringify(v), rev: 7 }));
});
const order = st => st.orders.find(o => o.id === 300);
const pay = (id, amount) => ({ id, amount, method: "Espèces", date: "2026-12-19" });

/* ---------- fonctionnement normal ---------- */
test("accord : le caissier encaisse ; révision +1 fixée par le serveur ; journal immuable écrit", async () => {
  const r = await save(ctx("caissier"), st => order(st).payments.push(pay(302, 2000)));
  assert.equal(r.rev, 8); assert.equal(load().rev, 8);
  assert.equal(DB.get("erp_journal/0000000008").uid, "caissier");
  assert.deepEqual(DB.get("erp_journal/0000000008").evenements.map(e => [e.type, e.montant]), [["versement_ajoute", 2000]]);
});
test("conservation : même l'administrateur ne peut ni retirer ni modifier un versement", async () => {
  await refuse(save(ctx("admin1"), st => { order(st).payments = []; }), /interdit pour tous les rôles/);
  await refuse(save(ctx("admin1"), st => { order(st).payments[0].amount = 500; }), /interdit pour tous les rôles/);
});
test("contrepassation : l'administrateur annule un versement par une opération inverse motivée, tracée au journal", async () => {
  const r = await save(ctx("admin1"), st => order(st).payments.push({ id: 309, amount: -1000, reversalOf: 301, motif: "Erreur de saisie", method: "Espèces", date: "2026-12-19" }));
  const e = DB.get("erp_journal/" + String(r.rev).padStart(10, "0")).evenements;
  assert.deepEqual(e.map(x => [x.type, x.commande, x.montant, x.origine]), [["versement_contrepasse", "CMD-0001", -1000, 301]]);
  assert.equal(order(load().st).payments.length, 2);
});
test("accord : le vendeur crée une commande ; le livreur livre avec la sortie de stock", async () => {
  await save(ctx("vendeur"), st => st.orders.push({ id: 310, num: "CMD-0002", clientId: 200, lines: [{ productId: 100, qty: 2, price: 1000 }], status: "pending", delivered: false, payments: [] }));
  await save(ctx("livreur"), st => { const o = order(st); o.delivered = true; st.products[0].stock -= 4; st.stockMoves.push({ id: 501, productId: 100, qty: -4, type: "vente", ref: "CMD-0001" }); });
  assert.equal(load().st.products[0].stock, 6);
});
test("conflit : révision dépassée → aucune écriture, l'application doit fusionner et renvoyer", async () => {
  const r = await save(ctx("caissier"), st => order(st).payments.push(pay(302, 2000)), { baseRev: 6 });
  assert.deepEqual(r, { conflict: true, rev: 7 }); assert.equal(load().rev, 7);
});

/* ---------- contournements : versements ---------- */
test("contournement : le vendeur s'ajoute un versement sans le droit d'encaisser", () => refuse(save(ctx("vendeur"), st => order(st).payments.push(pay(302, 3000))), /Encaisser/));
test("contournement : le caissier efface un versement", () => refuse(save(ctx("caissier"), st => { order(st).payments = []; }), /Suppression d'un versement/));
test("contournement : le caissier modifie le montant d'un versement existant", () => refuse(save(ctx("caissier"), st => { order(st).payments[0].amount = 1; }), /modifié/));
test("contournement : versement négatif ou décimal", async () => {
  await refuse(save(ctx("caissier"), st => order(st).payments.push(pay(302, -500))), /invalide/);
  await refuse(save(ctx("caissier"), st => order(st).payments.push(pay(303, 10.5))), /invalide/);
});
test("contournement : versement ajouté sur une commande annulée", async () => {
  DB.set("staff/chef", { role: "staff", active: true, userId: 6, perms: { orders_pay: true, orders_cancel: true } });
  await save(ctx("chef"), st => { order(st).status = "cancelled"; });
  await refuse(save(ctx("chef"), st => order(st).payments.push(pay(302, 1000))), /annulée/);
});
/* ---------- contournements : commandes ---------- */
test("contournement : le caissier annule une commande, change ses lignes ou la supprime", async () => {
  await refuse(save(ctx("caissier"), st => { order(st).status = "cancelled"; }), /Annuler/);
  await refuse(save(ctx("caissier"), st => { order(st).lines[0].price = 1; }), /Modifier — Commandes/);
  await refuse(save(ctx("caissier"), st => { st.orders = []; }), /Suppression de la commande/);
});
test("contournement : le caissier marque une commande livrée", () => refuse(save(ctx("caissier"), st => { order(st).delivered = true; }), /Valider une livraison/));
/* ---------- contournements : stock ---------- */
test("contournement : stock modifié sans mouvement (même par un administrateur)", () => refuse(save(ctx("admin1"), st => { st.products[0].stock = 999; }), /sans les mouvements/));
test("contournement : stock négatif", () => refuse(save(ctx("admin1"), st => { st.products[0].stock = -2; st.stockMoves.push({ id: 502, productId: 100, qty: -12, type: "ajustement" }); }), /négatif/));
test("contournement : mouvement de stock effacé ou réécrit", async () => {
  await refuse(save(ctx("admin1"), st => { st.stockMoves = []; }), /supprimé/);
  await refuse(save(ctx("admin1"), st => { st.stockMoves[0].qty = 50; }), /modifié/);
});
test("double livraison : seconde sortie de stock pour une commande déjà livrée (identifiants de mouvement distincts) → refusée", async () => {
  await save(ctx("livreur"), st => { order(st).delivered = true; st.products[0].stock -= 4; st.stockMoves.push({ id: 601, productId: 100, qty: -4, type: "vente", ref: "CMD-0001" }); });
  // le second poste avait lu la commande NON livrée : il envoie sa propre livraison, fusionnée avec l'état serveur
  await refuse(save(ctx("livreur"), st => { order(st).delivered = true; order(st).deliveredBy = "poste 2"; st.products[0].stock -= 4; st.stockMoves.push({ id: 602, productId: 100, qty: -4, type: "vente", ref: "CMD-0001" }); }), /déjà livrée/);
  assert.equal(load().st.products[0].stock, 6);
});
/* ---------- contournements : caisse, droits, paramètres ---------- */
test("contournement : session de caisse clôturée réécrite par le caissier", () => refuse(save(ctx("caissier"), st => { st.cashSessions[0].totalIn = 0; }), /clôturée/));
test("contournement : le caissier se donne le rôle administrateur ou des droits", async () => {
  await refuse(save(ctx("caissier"), st => { st.users[1].role = "admin"; }), /propres habilitations/);
  await refuse(save(ctx("caissier"), st => { st.users[1].perms.orders_cancel = true; }), /propres habilitations/);
  await refuse(save(ctx("caissier"), st => { st.users[2].perms.orders_pay = true; }), /Gérer les rôles/);
});
test("contournement : le caissier change la TVA ou les conditions financières d'un client", async () => {
  await refuse(save(ctx("caissier"), st => { st.settings.tvaRate = 0; }), /tvaRate/);
  await refuse(save(ctx("caissier"), st => { st.clients[0].creditLimit = 9999999; }), /Conditions de crédit/);
});
test("contournement : compte désactivé, compte inconnu, sans connexion, connexion anonyme", async () => {
  await refuse(save(ctx("ancien"), st => order(st).payments.push(pay(302, 1000))));
  await refuse(save(ctx("inconnu"), st => order(st).payments.push(pay(302, 1000))));
  await assert.rejects(save(null, st => {}), e => e.code === "unauthenticated");
  await refuse(save({ uid: "anon", provider: "anonymous" }, st => {}));
});
test("contournement : requêtes malformées (bloc hors sections, section dans l'en-tête, entreprise invalide)", async () => {
  const { rev } = load();
  await assert.rejects(erpCommit(store, ctx("admin1"), { baseRev: rev, core: "{}", shards: { "pirate.0": "[]" } }), e => e.code === "invalid-argument");
  await assert.rejects(erpCommit(store, ctx("admin1"), { baseRev: rev, core: JSON.stringify({ orders: [] }), shards: {} }), e => e.code === "invalid-argument");
  await assert.rejects(erpCommit(store, ctx("admin1"), { tenant: "../erp", baseRev: rev, core: "{}", shards: {} }), e => e.code === "invalid-argument");
});

/* ---------- cloisonnement entre entreprises ---------- */
test("cloisonnement : le caissier d'acme encaisse chez acme ; rien ne change chez beta ni dans DISTRIVIA", async () => {
  const beta0 = DB.get("tenants/beta/erp/meta").rev, legacy0 = DB.get("erp/meta").rev;
  await save(ctx("caissierA"), st => order(st).payments.push(pay(302, 500)), { tenant: "acme" });
  assert.equal(DB.get("tenants/acme/erp/meta").rev, 8);
  assert.equal(DB.get("tenants/beta/erp/meta").rev, beta0); assert.equal(DB.get("erp/meta").rev, legacy0);
});
test("cloisonnement : l'administrateur d'acme ne peut pas écrire chez beta", () => refuse(save(ctx("adminA"), st => order(st).payments.push(pay(302, 500)), { tenant: "beta" }), /n'appartient pas/));
test("cloisonnement : le propriétaire de la plateforme n'a aucun droit dans une entreprise cliente", () => refuse(save(ctx("owner", OWNER), st => order(st).payments.push(pay(302, 500)), { tenant: "acme" }), /n'appartient pas/));
test("cloisonnement : un membre d'entreprise n'écrit pas dans la base DISTRIVIA, même avec une fiche staff", () => refuse(save(ctx("membreA"), st => order(st).payments.push(pay(302, 500))), /inactif ou inconnu/));
test("cloisonnement : le personnel DISTRIVIA n'écrit pas chez acme", () => refuse(save(ctx("caissier"), st => order(st).payments.push(pay(302, 500)), { tenant: "acme" }), /n'appartient pas/));

/* ---------- lot 2 (21/12) : argent juste, appliqué par le serveur ---------- */
const pend = (id, amount) => ({ id, amount, method: "Wave", date: "2026-12-21", status: "pending" });
test("versement en attente : le caissier le confirme une fois (écriture séparée, montant 0)", async () => {
  await save(ctx("caissier"), st => order(st).payments.push(pend(310, 2000)));
  await save(ctx("caissier"), st => order(st).payments.push({ id: 311, amount: 0, method: "Wave", date: "2026-12-21", confirmOf: 310 }));
  await refuse(save(ctx("caissier"), st => order(st).payments.push({ id: 312, amount: 0, method: "Wave", date: "2026-12-21", failOf: 310, motif: "Jamais reçu en fait" })), /déjà confirmé/);
  await refuse(save(ctx("caissier"), st => { order(st).payments.find(p => p.id === 310).status = undefined; }), /modifié/);
});
test("versement en attente : échec sans motif, confirmation avec montant, cible inconnue ou sans droit → refusés", async () => {
  await save(ctx("caissier"), st => order(st).payments.push(pend(310, 2000)));
  await refuse(save(ctx("caissier"), st => order(st).payments.push({ id: 312, amount: 0, failOf: 310, motif: "" })), /motif/);
  await refuse(save(ctx("caissier"), st => order(st).payments.push({ id: 312, amount: 2000, confirmOf: 310 })), /montant nul/);
  await refuse(save(ctx("caissier"), st => order(st).payments.push({ id: 312, amount: 0, confirmOf: 301 })), /introuvable/);
  await refuse(save(ctx("vendeur"), st => order(st).payments.push({ id: 312, amount: 0, confirmOf: 310 })), /Encaisser/);
  await refuse(save(ctx("caissier"), st => order(st).payments.push({ ...pend(313, 500), status: "ok" })), /statut inconnu/);
});
test("versement en attente : on ne contrepasse pas un versement non confirmé", async () => {
  await save(ctx("caissier"), st => order(st).payments.push(pend(310, 2000)));
  await refuse(save(ctx("admin1"), st => order(st).payments.push({ id: 314, amount: -2000, method: "Wave", reversalOf: 310, motif: "Erreur de saisie" })), /non confirmé/);
});
test("annulation d'une commande payée : avoir exact accepté, puis définitif", async () => {
  await save(ctx("admin1"), st => { const o = order(st); o.status = "cancelled"; o.cancelSettle = { mode: "credit", amount: 1000, motif: "Client a renoncé" }; });
  await refuse(save(ctx("admin1"), st => { order(st).cancelSettle.amount = 5000; }), /modifié ou retiré/);
  await refuse(save(ctx("admin1"), st => { delete order(st).cancelSettle; }), /modifié ou retiré/);
});
test("annulation d'une commande payée : montant faux, mode inconnu, remboursement sans droit → refusés", async () => {
  DB.set("staff/chef", { role: "staff", active: true, userId: 6, perms: { orders_cancel: true } });
  await refuse(save(ctx("admin1"), st => { const o = order(st); o.status = "cancelled"; o.cancelSettle = { mode: "credit", amount: 4000 }; }), /réellement encaissés/);
  await refuse(save(ctx("admin1"), st => { const o = order(st); o.status = "cancelled"; o.cancelSettle = { mode: "cash", amount: 1000 }; }), /avoir ou remboursement/);
  await refuse(save(ctx("chef"), st => { const o = order(st); o.status = "cancelled"; o.cancelSettle = { mode: "refund", amount: 1000, method: "Wave" }; }), /Autoriser un remboursement/);
  await save(ctx("chef"), st => { const o = order(st); o.status = "cancelled"; o.cancelSettle = { mode: "credit", amount: 1000 }; });
});
test("commande déjà payée : client verrouillé ; modification seulement avec motif tracé", async () => {
  DB.set("staff/editeur", { role: "staff", active: true, userId: 7, perms: { orders_edit: true, orders_create: true } });
  await refuse(save(ctx("admin1"), st => { order(st).clientId = 999; order(st).edits = [{ motif: "Mauvais client choisi" }]; }), /client ne peut plus/);
  await refuse(save(ctx("admin1"), st => { order(st).lines[0].qty = 3; }), /sans motif/);
  await save(ctx("admin1"), st => { order(st).lines[0].qty = 3; order(st).edits = [{ motif: "Client a réduit sa commande", before: { total: 4000 }, after: { total: 3000 } }]; });
});

/* ---------- P1-1 (22/12) : livraisons partielles et étapes logistiques ---------- */
const ship = (id, qty, by) => ({ id, date: "2026-12-22", by: by || "Livreur", driver: "Moussa", lines: [{ productId: 100, qty }] });
const vente = (id, qty, sid) => ({ id, productId: 100, qty: -qty, type: "vente", ref: "CMD-0001", shipId: sid });
test("livraison partielle : le livreur remet 1 puis 3 ; la commande devient livrée au dernier envoi", async () => {
  await save(ctx("livreur"), st => { order(st).shipments = [ship(600, 1)]; st.stockMoves.push(vente(601, 1, 600)); st.products[0].stock = 9; });
  await save(ctx("livreur"), st => { order(st).shipments.push(ship(602, 3)); st.stockMoves.push(vente(603, 3, 602)); st.products[0].stock = 6; order(st).delivered = true; });
});
test("livraison partielle : jamais plus que commandé, ni par l'envoi ni par le stock", async () => {
  await refuse(save(ctx("livreur"), st => { order(st).shipments = [ship(600, 5)]; st.stockMoves.push(vente(601, 5, 600)); st.products[0].stock = 5; }), /5 livré\(s\) pour 4/);
  await save(ctx("livreur"), st => { order(st).shipments = [ship(600, 2)]; st.stockMoves.push(vente(601, 2, 600)); st.products[0].stock = 8; });
  await refuse(save(ctx("livreur"), st => { st.stockMoves.push(vente(604, 3, 600)); st.products[0].stock = 5; }), /envoi inconnu ou déjà enregistré/);
  await refuse(save(ctx("livreur"), st => { order(st).note = "x"; st.stockMoves.push(vente(604, 1)); st.products[0].stock = 7; }), /sans envoi correspondant/);
  await refuse(save(ctx("livreur"), st => { order(st).shipments.push(ship(605, 1)); st.stockMoves.push(vente(606, 2, 605)); st.products[0].stock = 6; }), /1 remis au client mais 2 sorti/);
});
test("livraison partielle : un envoi ne se modifie ni ne s'efface ; il faut le droit de livrer", async () => {
  await save(ctx("livreur"), st => { order(st).shipments = [ship(600, 2)]; st.stockMoves.push(vente(601, 2, 600)); st.products[0].stock = 8; });
  await refuse(save(ctx("livreur"), st => { order(st).shipments[0].lines[0].qty = 1; }), /Envoi de CMD-0001 modifié/);
  await refuse(save(ctx("admin1"), st => { order(st).shipments = []; }), /Envoi de CMD-0001 modifié ou supprimé/);
  await refuse(save(ctx("caissier"), st => { order(st).shipments.push(ship(605, 1)); }), /Valider une livraison/);
  await refuse(save(ctx("livreur"), st => { order(st).shipments.push(ship(605, 1)); }), /sans sortie de stock/);
});
test("étapes logistiques : échec et report exigent un motif ; l'historique ne se réécrit pas", async () => {
  const h = (state, motif) => ({ ts: "2026-12-22T10:00", by: "Livreur", state, motif, driver: "Moussa" });
  await save(ctx("livreur"), st => { order(st).dlv = { state: "expediee", driver: "Moussa", history: [h("expediee")] }; });
  await refuse(save(ctx("livreur"), st => { const d = order(st).dlv; d.history.push(h("echouee", "")); d.state = "echouee"; }), /motif obligatoire/);
  await save(ctx("livreur"), st => { const d = order(st).dlv; d.history.push(h("echouee", "Client absent, boutique fermée")); d.state = "echouee"; });
  await refuse(save(ctx("livreur"), st => { order(st).dlv.history.shift(); }), /réécrit/);
  await refuse(save(ctx("vendeur"), st => { order(st).dlv.state = "preparee"; order(st).dlv.history.push(h("preparee")); }), /Suivi de livraison/);
});

/* ---------- achats : réception en plusieurs fois et coût rendu (chantier 16) ---------- */
const achatDeTest = async () => {
  DB.set("staff/magasin", { role: "staff", active: true, userId: 20, perms: { stock_receive: true } });
  DB.set("staff/acheteur", { role: "staff", active: true, userId: 21, perms: { suppliers: true } });
  await save(ctx("admin1"), s => { s.purchases.push({ id: 900, num: "ACH-0001", supplierId: 1, amount: 8000, status: "Commandé", lines: [{ k: "1", productId: 100, qty: 10, cost: 800 }], fees: [] }); s.products.push({ id: 101, name: "Autre", price: 500, cost: 100, stock: 0 }); });
};
const recevoir = (s, q, id) => { const p = s.purchases.find(x => x.id === 900), g = s.products.find(x => x.id === 100);
  p.receipts = (p.receipts || []).concat([{ id, date: "2026-12-25", by: "X", lines: [{ k: "1", productId: 100, qty: q, unit: 800 }] }]); p.status = "Reçu en partie"; g.stock += q; g.cost = 700;
  s.stockMoves.push({ id: 5000 + s.stockMoves.length, productId: 100, qty: q, type: "achat", ref: "ACH-0001", rcpId: id }); };
test("réception d'un achat : le magasinier et l'acheteur reçoivent, le coût moyen suit", async () => {
  await achatDeTest(); await save(ctx("magasin"), s => recevoir(s, 4, "r1")); await save(ctx("acheteur"), s => recevoir(s, 6, "r2"));
  const s = load().st; assert.equal(s.products.find(p => p.id === 100).stock, 20); assert.equal(s.purchases[0].receipts.length, 2);
});
test("réception d'un achat : le magasinier ne touche ni aux prix, ni aux frais, ni aux réceptions passées, ni au coût d'un autre produit", async () => {
  await achatDeTest(); await save(ctx("magasin"), s => recevoir(s, 4, "r1"));
  await refuse(save(ctx("magasin"), s => { recevoir(s, 1, "r2"); s.purchases[0].amount = 1; }), /purchases/);
  await refuse(save(ctx("magasin"), s => { recevoir(s, 1, "r2"); s.purchases[0].fees = [{ id: "f", amount: 5 }]; }), /purchases/);
  await refuse(save(ctx("magasin"), s => { recevoir(s, 1, "r2"); s.purchases[0].receipts[0].lines[0].qty = 1; }), /purchases/);
  await refuse(save(ctx("magasin"), s => { s.purchases[0].receipts = []; }), /purchases/);
  await refuse(save(ctx("magasin"), s => { recevoir(s, 1, "r2"); s.products.find(p => p.id === 101).cost = 1; }), /Prix/);
  await refuse(save(ctx("magasin"), s => { recevoir(s, 1, "r2"); s.products.find(p => p.id === 100).price = 1; }), /Prix/);
  await refuse(save(ctx("magasin"), s => { s.products.find(p => p.id === 100).cost = 1; }), /Prix/);
});
test("réception d'un achat : ni vendeur, ni livreur", async () => {
  await achatDeTest(); await refuse(save(ctx("vendeur"), s => recevoir(s, 4, "r1"))); await refuse(save(ctx("livreur"), s => recevoir(s, 4, "r1")));
});
