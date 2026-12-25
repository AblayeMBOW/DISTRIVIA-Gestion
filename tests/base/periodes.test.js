// Base par périodes : découpage, reprise et retour en arrière sur des données fictives. node --test tests/base/
"use strict";
const { test } = require("node:test"), assert = require("node:assert/strict");
const P = require("../../base/periodes.js"), jeu = require("./jeu.js");
const copie = x => JSON.parse(JSON.stringify(x)), AVANT = "2026-10";

/* Cas délicats ajoutés aux ventes ordinaires, tous anciens (janvier) */
function delicats(S) {
  const c = S.clients[0].id, p = S.products[0], l = [{ productId: p.id, qty: 2, price: 1000 }], d = "2026-01-10"; let id = S.seq;
  const o = (nom, x) => { const y = Object.assign({ id: id++, num: nom, clientId: c, date: d, lines: copie(l), delivered: true, status: "paid", payments: [{ id: id++, date: d, amount: 2000, method: "Wave" }], returns: [] }, x); S.orders.push(y); return y; };
  const r = {
    impayee: o("D-1", { payments: [], status: "delivered" }), aLivrer: o("D-2", { delivered: false, status: "pending" }),
    attente: o("D-3", { payments: [{ id: id++, date: d, amount: 2000, method: "Wave", status: "pending" }] }),
    avoir: o("D-4", { payments: [{ id: id++, date: d, amount: 2500, method: "Wave" }] }),
    annuleePayee: o("D-5", { status: "cancelled", delivered: false }), sansDate: o("D-6", { date: "", payments: [{ id: id++, amount: 2000, method: "Wave" }] }),
    avoirUtilise: o("D-7", { payments: [{ id: id++, date: d, amount: 2000, method: "Avoir client" }] }),
    payeeHier: o("D-8", { payments: [{ id: id++, date: "2026-12-20", amount: 2000, method: "Wave" }] }),
    annulee: o("D-9", { status: "cancelled", delivered: false, payments: [] }),
    web: o("D-10", { webRef: "WEB-77" }),
    retour: o("D-11", { returns: [{ id: id++, date: "2026-02-03", amount: 1000, refund: 1000, lines: [{ i: 0, qty: 1 }] }] })
  };
  S.seq = id; return r;
}
function base(n) { const S = jeu(n), D = delicats(S); P.RANGEES.forEach(s => S[s].sort((a, b) => a.id - b.id)); return { S, D }; }

test("Reprise puis retour en arrière : base identique à l'octet près", () => {
  const { S } = base(3000), avant = JSON.stringify(S), r = P.ranger(S, AVANT);
  assert.ok(Object.keys(r.historique).length >= 9);
  const B = {}; Object.keys(r.historique).forEach(m => Object.assign(B, P.blocs(m, r.historique[m])));
  assert.equal(JSON.stringify(P.rejoindre(copie(r.vivant), P.depuisBlocs(copie(B)))), avant);
  assert.equal(JSON.stringify(S), avant, "la base de départ n'est jamais modifiée");
});
test("Totaux identiques : chiffre d'affaires, encaissements, dépenses, stock, clients, produits", () => {
  const { S } = base(3000), r = P.ranger(S, AVANT);
  assert.deepEqual(P.totaux(r.vivant, r.reports), P.totaux(S));
});
test("Ce qui n'est pas terminé, ou a bougé récemment, reste vivant", () => {
  const { S, D } = base(50), r = P.ranger(S, AVANT), la = x => r.vivant.orders.includes(x);
  ["impayee", "aLivrer", "attente", "avoir", "annuleePayee", "sansDate", "avoirUtilise", "payeeHier"].forEach(k => assert.ok(la(D[k]), k));
  ["annulee", "web", "retour"].forEach(k => assert.ok(!la(D[k]), k));
  assert.ok(r.historique["2026-02"].orders.includes(D.retour), "rangée au mois de la dernière activité");
  assert.deepEqual(r.reports["2026-01"].webRefs, ["WEB-77"]);
});
test("Rouvrir une vente rangée : une seule copie, totaux inchangés", () => {
  const { S, D } = base(500), r = P.ranger(S, AVANT), b = P.rouvrir(r, "2026-02", "orders", D.retour.id);
  assert.ok(b.vivant.orders.includes(D.retour)); assert.deepEqual(P.totaux(b.vivant, b.reports), P.totaux(S));
  assert.equal(JSON.stringify(P.rejoindre(b.vivant, b.historique)), JSON.stringify(S));
});
test("Ranger deux fois ne change rien ; ranger plus tard complète", () => {
  const { S } = base(800), a = P.ranger(S, "2026-06"), b = P.ranger(a.vivant, "2026-06"), c = P.ranger(a.vivant, AVANT);
  assert.deepEqual(b.historique, {});
  assert.deepEqual(P.totaux(c.vivant, Object.fromEntries(Object.entries(a.reports).map(([m, r]) => ["a" + m, r]).concat(Object.entries(c.reports)))), P.totaux(S));
});
test("Un enregistrement présent deux fois est refusé", () => {
  const { S } = base(200), r = P.ranger(S, AVANT), m = Object.keys(r.historique)[0];
  assert.throws(() => P.rejoindre(Object.assign({}, r.vivant, { orders: r.vivant.orders.concat(r.historique[m].orders[0]) }), r.historique), /En double/);
});
test("Blocs d'historique : toujours sous la limite d'un document", () => {
  const { S } = base(8000), r = P.ranger(S, AVANT);
  Object.keys(r.historique).forEach(m => Object.values(P.blocs(m, r.historique[m])).forEach(L => assert.ok(Buffer.byteLength(JSON.stringify(L)) <= P.BLOC_MAX + 1024)));
});
