/* ===== DISTRIVIA — module de calcul partagé (P1-2) =====
   SOURCE UNIQUE. Copié tel quel dans Gestion et Workspace par tools/sync-calcul.mjs (entre les balises
   DISTRIVIA-CALCUL) ; le test t43 vérifie que les copies sont identiques et donnent les mêmes chiffres.
   Fonctions pures : aucune variable globale, aucun accès réseau. Montants FCFA entiers, arrondis à la ligne.

   Définitions validées par la Direction le 22/12/2026 :
   - Chiffre d'affaires = marchandise LIVRÉE, nette des retours, hors commandes annulées.
     Une commande livrée en partie compte au fil des envois, à la date de chaque envoi ;
     un retour (avoir) se déduit à sa date. Une commande livrée avant le 22/12 (sans envois enregistrés)
     compte en entier à la date de la commande, comme avant.
   - Commandes prises = montant net des commandes non annulées, à la date de la commande (livrées ou non).
   - Encaissé = versements réellement reçus (en attente : à la confirmation ; échec : jamais), contrepassations
     et remboursements déduits, à leur date ; commandes annulées comprises (l'argent a bougé).
   - Reste dû = net − (encaissé − remboursé), commandes non annulées.
   - Créance = reste dû sur la marchandise LIVRÉE : commande livrée → reste dû ; livrée en partie →
     max(0, livré net − encaissé net) ; pas encore livrée → aucune créance (un acompte n'est pas une dette du client).
   Règle demandée par la Direction le 25/12/2026 :
   - Marge = chiffre d'affaires HORS TVA − coût des marchandises. La TVA comprise dans les prix revient à l'État : ce n'est
     pas un gain. Le chiffre d'affaires reste affiché TVA comprise ; le taux de marge se calcule sur le hors TVA. */
var DistriviaCalcul = (function(){
  "use strict";
  const VERSION = "2026-12-25-1";
  const num = v => (+v || 0);
  const lineAmt       = l => Math.round(num(l.qty) * num(l.price));
  const orderGross    = o => ((o && o.lines) || []).reduce((a, l) => a + lineAmt(l), 0);
  const orderReturned = o => ((o && o.returns) || []).reduce((a, r) => a + num(r.amount), 0);
  const orderRefunded = o => ((o && o.returns) || []).reduce((a, r) => a + num(r.refund), 0);
  const orderTotal    = o => orderGross(o) - orderReturned(o);
  const lineReturned  = (o, i) => ((o && o.returns) || []).reduce((a, r) => a + (r.lines || []).filter(x => x.i === i).reduce((s, x) => s + num(x.qty), 0), 0);

  function payResolution(o, p){
    const L = (o && o.payments) || [];
    const c = L.find(x => x && x.confirmOf != null && String(x.confirmOf) === String(p.id)); if (c) return { state: "confirmed", ev: c };
    const f = L.find(x => x && x.failOf != null && String(x.failOf) === String(p.id)); if (f) return { state: "failed", ev: f };
    return { state: p.status === "pending" ? "pending" : "ok", ev: null };
  }
  function payEvents(o){
    const out = [];
    ((o && o.payments) || []).forEach(p => {
      if (!p || p.confirmOf != null || p.failOf != null) return;
      if (p.status !== "pending") { out.push(p); return; }
      const r = payResolution(o, p); if (r.state !== "confirmed") return;
      out.push(Object.assign({}, p, { date: r.ev.date || p.date, ts: r.ev.ts || p.ts, confirmedBy: r.ev.by, by: p.by }));
    });
    return out;
  }
  const orderPaid    = o => payEvents(o).reduce((a, p) => a + num(p.amount), 0);
  const orderNetPaid = o => orderPaid(o) - orderRefunded(o);
  const orderDue     = o => Math.max(0, orderTotal(o) - orderNetPaid(o));       // les écrans écartent les annulées
  const orderCredit  = o => Math.max(0, orderNetPaid(o) - orderTotal(o));       // trop-perçu laissé en avoir

  /* Quantités retournées par produit (les lignes de retour désignent la ligne de commande par son rang i) */
  function returnedByProduct(o){
    const q = {};
    ((o && o.returns) || []).forEach(r => (r.lines || []).forEach(x => {
      const l = (o.lines || [])[x.i]; const pid = l ? l.productId : x.productId; if (pid == null) return;
      q[pid] = (q[pid] || 0) + num(x.qty);
    }));
    return q;
  }

  /* TVA comprise dans les prix. taux en %, 0 si l'entreprise n'est pas assujettie ; une commande peut en être dispensée. */
  const tauxTVA = settings => (settings && settings.tvaEnabled !== false && +settings.tvaEnabled !== 0) ? num(settings.tvaRate) : 0;
  const horsTVA = (ttc, taux, o) => (num(taux) > 0 && !(o && o.tvaApplicable === false)) ? num(ttc) / (1 + num(taux) / 100) : num(ttc);

  /* Écritures de chiffre d'affaires d'une commande : [{ date, amount, ht, cost, kind }]
     costOf(productId) → coût unitaire (facultatif) ; taux → TVA en % (facultatif : sans lui, ht = amount). */
  function revenueEvents(o, costOf, taux){
    return ecritures(o, costOf).map(e => Object.assign(e, { ht: e.amount - Math.round(e.amount - horsTVA(e.amount, taux, o)) }));
  }
  function ecritures(o, costOf){
    if (!o || o.status === "cancelled") return [];
    const cu = pid => (costOf ? num(costOf(pid)) : 0);
    const lines = o.lines || [];
    const ships = Array.isArray(o.shipments) ? o.shipments : [];
    if (!ships.length){
      if (!o.delivered) return [];
      // livrée avant le 22/12 : en entier, retours compris, à la date de la commande (règle inchangée)
      const cost = lines.reduce((a, l, i) => a + Math.max(0, num(l.qty) - lineReturned(o, i)) * cu(l.productId), 0);
      return [{ date: o.date, amount: orderTotal(o), cost, kind: "livraison" }];
    }
    // au fil des envois : chaque envoi consomme les lignes du même produit dans l'ordre ; montant télescopique
    // (arrondi(fait+q) − arrondi(fait)) pour que la somme des envois soit exactement le brut au franc près
    const done = lines.map(() => 0), out = [];
    ships.forEach(sh => {
      let amount = 0, cost = 0;
      (sh.lines || []).forEach(sl => {
        let q = num(sl.qty);
        for (let i = 0; i < lines.length && q > 0; i++){
          if (String(lines[i].productId) !== String(sl.productId)) continue;
          const room = Math.max(0, num(lines[i].qty) - done[i]); if (!room) continue;
          const take = Math.min(room, q), p = num(lines[i].price);
          amount += Math.round((done[i] + take) * p) - Math.round(done[i] * p);
          cost += take * cu(lines[i].productId);
          done[i] += take; q -= take;
        }
      });
      out.push({ date: sh.date || o.date, amount, cost, kind: "envoi" });
    });
    (o.returns || []).forEach(r => {
      const cost = (r.lines || []).reduce((a, x) => { const l = lines[x.i]; return a + num(x.qty) * (l ? cu(l.productId) : 0); }, 0);
      out.push({ date: r.date || o.date, amount: -num(r.amount), cost: -cost, kind: "retour" });
    });
    return out;
  }

  /* ===== Livraison (P1-1, partagé depuis P1-3) ===== */
  function orderedQty(o){ const q = {}; ((o && o.lines) || []).forEach(l => { q[l.productId] = (q[l.productId] || 0) + num(l.qty); }); return q; }
  function shippedQty(o){
    const q = {};
    if (o && Array.isArray(o.shipments) && o.shipments.length){ o.shipments.forEach(sh => (sh.lines || []).forEach(l => { q[l.productId] = (q[l.productId] || 0) + num(l.qty); })); return q; }
    return (o && o.delivered) ? orderedQty(o) : q;      // commandes livrées avant le 22/12 : tout est livré
  }
  function remainingQty(o){ const O = orderedQty(o), Sh = shippedQty(o), r = {}; Object.keys(O).forEach(k => { const v = Math.max(0, O[k] - (Sh[k] || 0)); if (v > 0) r[k] = v; }); return r; }
  /* État de livraison : a_preparer, preparee, expediee, partielle, echouee, reportee, livree, retournee, annulee */
  function deliveryState(o){
    if (!o) return "a_preparer";
    if (o.status === "cancelled") return "annulee";
    if (o.delivered){
      const ret = returnedByProduct(o), O = orderedQty(o);
      const all = Object.keys(O).length && Object.keys(O).every(k => (ret[k] || 0) >= O[k]);
      return all ? "retournee" : "livree";
    }
    const st = (o.dlv && o.dlv.state) || "a_preparer";
    const partial = Array.isArray(o.shipments) && o.shipments.length > 0;
    if (partial && (st === "a_preparer" || st === "preparee")) return "partielle";
    return st;
  }

  const inRange = (d, from, to) => { const s = String(d || "").slice(0, 10); return (!from || s >= from) && (!to || s <= to); };

  /* Chiffre d'affaires sur une période (bornes « AAAA-MM-JJ » incluses, vides = sans borne) */
  function revenue(orders, from, to, costOf, taux){
    let ca = 0, ht = 0, cost = 0; const ids = new Set();
    (orders || []).forEach(o => revenueEvents(o, costOf, taux).forEach(e => {
      if (!inRange(e.date, from, to)) return;
      ca += e.amount; ht += e.ht; cost += e.cost; if (e.kind !== "retour") ids.add(o.id);
    }));
    return { ca, ht, cost, marge: ht - cost, orders: ids.size };
  }
  /* Commandes prises sur la période (date de commande, non annulées) */
  function ordersTaken(orders, from, to){
    let amount = 0, n = 0;
    (orders || []).forEach(o => { if (!o || o.status === "cancelled" || !inRange(o.date, from, to)) return; amount += orderTotal(o); n++; });
    return { amount, orders: n };
  }
  /* Encaissé sur la période : versements reçus − remboursements (retours et annulations remboursées) */
  function collected(orders, from, to){
    let inn = 0, refunds = 0;
    (orders || []).forEach(o => {
      payEvents(o).forEach(p => { if (inRange(p.date, from, to)) inn += num(p.amount); });
      (o.returns || []).forEach(r => { if (num(r.refund) && inRange(r.date || o.date, from, to)) refunds += num(r.refund); });
      const cs = o.cancelSettle; if (cs && cs.mode === "refund" && inRange(cs.date || o.date, from, to)) refunds += num(cs.amount);
    });
    return { received: inn, refunds, net: inn - refunds };
  }
  /* Créance d'une commande (voir définition en tête) */
  function orderReceivable(o){
    if (!o || o.status === "cancelled") return 0;
    if (o.delivered) return orderDue(o);
    if (!(Array.isArray(o.shipments) && o.shipments.length)) return 0;
    const delivered = revenueEvents(o).reduce((a, e) => a + e.amount, 0);
    return Math.max(0, delivered - orderNetPaid(o));
  }
  function receivables(orders){
    let due = 0, n = 0;
    (orders || []).forEach(o => { const d = orderReceivable(o); if (d > 0){ due += d; n++; } });
    return { due, orders: n };
  }
  /* Revenus par mois « AAAA-MM » */
  function revenueByMonth(orders, months, costOf, taux){
    const m = {}; months.forEach(k => { m[k] = { ca: 0, ht: 0, cost: 0 }; });
    (orders || []).forEach(o => revenueEvents(o, costOf, taux).forEach(e => { const k = String(e.date || "").slice(0, 7); if (m[k]){ m[k].ca += e.amount; m[k].ht += e.ht; m[k].cost += e.cost; } }));
    return months.map(k => ({ month: k, ca: m[k].ca, ht: m[k].ht, cost: m[k].cost, marge: m[k].ht - m[k].cost }));
  }

  return { VERSION, lineAmt, lineReturned, orderGross, orderReturned, orderRefunded, orderTotal, payResolution, payEvents,
           orderPaid, orderNetPaid, orderDue, orderCredit, returnedByProduct, tauxTVA, horsTVA, revenueEvents, revenue, ordersTaken, collected,
           orderReceivable, receivables, revenueByMonth, orderedQty, shippedQty, remainingQty, deliveryState, inRange };
})();
if (typeof module !== "undefined" && module.exports) module.exports = DistriviaCalcul;
