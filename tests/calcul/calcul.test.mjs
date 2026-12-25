// P1-2 — module de calcul partagé : résultats attendus calculés à la main sur le jeu de contrôle.
// node --test tests/calcul/calcul.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const C = require("../../partage/distrivia-calcul.js");
const J = JSON.parse(readFileSync(new URL("./jeu-controle.json", import.meta.url), "utf8"));
const A = J.attendu, O = J.orders;
const costOf = pid => (J.products.find(p => p.id === pid) || {}).cost || 0;
const byId = id => O.find(o => o.id === id);

test("Chiffre d'affaires = livré net des retours, au fil des envois (total, novembre, décembre)", () => {
  // A 15 000 (livrée avant P1-1, retour compris, au 15/11) + B 3 × 1 250 (28/11) + 7 × 1 250 (03/12)
  // + C 6 × 1 000 livrés sur 10 + F 2 000 + G 1 001 ; D pas livrée ; E annulée
  assert.equal(C.revenue(O, "", "").ca, A.chiffreAffairesTotal);
  assert.equal(C.revenue(O, "2026-11-01", "2026-11-30").ca, A.chiffreAffairesNovembre);
  const dec = C.revenue(O, "2026-12-01", "2026-12-31", costOf);
  assert.equal(dec.ca, A.chiffreAffairesDecembre);
  assert.equal(dec.cost, A.coutDecembre);
  assert.equal(C.revenue(O, "2026-11-01", "2026-11-30", costOf).cost, A.coutNovembre);
});
test("Envois partiels : la somme des envois vaut le brut au franc près (prix à 333,5 F)", () => {
  const ev = C.revenueEvents(byId(107));
  assert.deepEqual(ev.map(e => e.amount), [334, 667]);
  assert.equal(ev.reduce((a, e) => a + e.amount, 0), C.orderGross(byId(107)));
});
test("Commandes prises, encaissé, remboursements", () => {
  assert.equal(C.ordersTaken(O, "", "").amount, A.commandesPrises);
  const c = C.collected(O, "", "");
  assert.equal(c.received, A.encaisseRecu);      // versement en attente non confirmé et échec exclus
  assert.equal(c.refunds, A.remboursements);
  assert.equal(c.net, A.encaisseNet);
});
test("Reste dû, créances (marchandise livrée seulement), avoir", () => {
  for (const [id, v] of Object.entries(A.resteDuParCommande)) assert.equal(C.orderDue(byId(+id)), v, "reste dû " + id);
  for (const [id, v] of Object.entries(A.creanceParCommande)) assert.equal(C.orderReceivable(byId(+id)), v, "créance " + id);
  assert.equal(C.receivables(O).due, A.creances);
  assert.equal(C.orderCredit(byId(101)), A.avoirClientA);
});
test("Versements : en attente compté à la confirmation, échec jamais", () => {
  const b = C.payEvents(byId(102));
  assert.deepEqual(b.map(p => [p.id, p.amount, p.date]), [[202, 5000, "2026-11-28"], [204, 3000, "2026-12-04"]]);
  assert.equal(C.orderPaid(byId(106)), 0);
});
test("Retours lus par rang de ligne (état « retournée »)", () => {
  assert.deepEqual(C.returnedByProduct(byId(101)), { 1: 1 });
});
test("Marge = chiffre d'affaires hors TVA − coût ; le chiffre d'affaires ne bouge pas", () => {
  const o = { id: 1, date: "2026-12-10", status: "paid", delivered: true, lines: [{ productId: 1, qty: 10, price: 3540 }] }, cout = () => 1500;
  const r = C.revenue([o], "", "", cout, 18);                       // 35 400 TTC = 30 000 + 5 400 de TVA
  assert.deepEqual([r.ca, r.ht, r.cost, r.marge], [35400, 30000, 15000, 15000]);
  assert.equal(C.revenue([{ ...o, tvaApplicable: false }], "", "", cout, 18).marge, 20400);      // commande dispensée de TVA
  assert.equal(C.revenue([o], "", "", cout, 0).marge, 20400);                                    // entreprise non assujettie
  assert.deepEqual(C.revenueByMonth([o], ["2026-12"], cout, 18), [{ month: "2026-12", ca: 35400, ht: 30000, cost: 15000, marge: 15000 }]);
  const p = { ...o, shipments: [{ date: "2026-12-10", lines: [{ productId: 1, qty: 4 }] }, { date: "2026-12-11", lines: [{ productId: 1, qty: 6 }] }], returns: [{ date: "2026-12-12", amount: 3540, lines: [{ i: 0, qty: 1 }] }] };
  assert.equal(C.revenue([p], "", "", cout, 18).marge, 13500);      // envois puis retour : 9 × 1 500
  assert.equal(C.tauxTVA({ tvaEnabled: true, tvaRate: 18 }), 18); assert.equal(C.tauxTVA({ tvaEnabled: false, tvaRate: 18 }), 0); assert.equal(C.tauxTVA(undefined), 0);
  assert.equal(C.revenueEvents({ ...o, status: "cancelled" }, cout, 18).length, 0);
});
test("Les copies du module dans Gestion et Workspace sont identiques à la source", () => {
  const apps = [new URL("../../index.html", import.meta.url).pathname];
  const ws = process.env.WORKSPACE_HTML || new URL("../../../w/index.html", import.meta.url).pathname;
  try { readFileSync(ws); apps.push(ws); } catch { /* en CI le Workspace est extrait ailleurs : variable WORKSPACE_HTML */ }
  execFileSync("node", [new URL("../../tools/sync-calcul.mjs", import.meta.url).pathname, "--check", ...apps], { stdio: "pipe" });
});
