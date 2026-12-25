/* DISTRIVIA — base par périodes (chantier 4). Fonctions pures : ni réseau, ni variable globale.
   PAS ENCORE BRANCHÉ dans index.html : la construction attend la mise en ligne des marges, de la base d'essais et des alertes.

   VIVANT     : clients, produits, fournisseurs…, tout ce qui est en cours, et les mois récents. Chargé à l'ouverture.
   HISTORIQUE : ce qui est terminé, rangé par mois en blocs denses, lu seulement quand un écran demande la période.
   REPORT     : par mois rangé, ce que les écrans doivent savoir sans relire l'historique (soldes, stock, totaux).

   Règle : un enregistrement est à UN seul endroit. rejoindre() reconstitue donc la base d'origine, ventes récentes comprises :
   c'est le retour en arrière. */
(function (racine, usine) {
  if (typeof module === "object" && module.exports) module.exports = usine(require("../partage/distrivia-calcul.js"));
  else racine.DistriviaPeriodes = usine(racine.DistriviaCalcul);
})(typeof self !== "undefined" ? self : this, function (C) {
  "use strict";
  const RANGEES = ["orders", "stockMoves", "expenses", "cashMoves", "cashSessions", "purchases", "quotes"];
  const BLOC_MAX = 400 * 1024;                       // un bloc d'historique ne change presque jamais : dense, loin de la limite de 1 Mo
  const num = v => +v || 0, mois = d => String(d || "").slice(0, 7);
  const DATE = /^\d{4}-\d{2}/;
  const octets = s => (typeof Buffer !== "undefined" ? Buffer.byteLength(s) : new Blob([s]).size);
  const parId = (a, b) => (typeof a.id === "number" && typeof b.id === "number") ? a.id - b.id : (String(a.id) < String(b.id) ? -1 : String(a.id) > String(b.id) ? 1 : 0);

  /* Toutes les dates d'un enregistrement où il s'est passé quelque chose (pas les dates prévues ni les échéances) */
  function dates(sec, x) {
    const L = [x.date, x.ts, x.createdTs, x.deliveredDate, x.paidDate, x.receivedDate, x.closedAt];
    ["payments", "returns", "shipments", "receptions"].forEach(k => (Array.isArray(x[k]) ? x[k] : []).forEach(e => e && L.push(e.date, e.ts)));
    ((x.dlv && x.dlv.history) || []).forEach(h => h && L.push(h.ts));
    if (x.cancelSettle) L.push(x.cancelSettle.date, x.cancelSettle.ts);
    return L.filter(d => DATE.test(String(d || ""))).map(String);
  }
  /* Terminé : plus rien à livrer, à payer, à rembourser ni à confirmer. Dans le doute, l'enregistrement reste vivant. */
  function termine(sec, x) {
    if (!x || x.id == null || !dates(sec, x).length) return false;
    if (sec === "orders") {
      if ((x.payments || []).some(p => p && p.confirmOf == null && p.failOf == null && C.payResolution(x, p).state === "pending")) return false;
      if ((x.payments || []).some(p => p && p.method === "Avoir client")) return false;      // avoir utilisé : il se calcule avec l'avoir d'origine
      if (x.status === "cancelled") return C.orderNetPaid(x) <= 0;
      return !!x.delivered && C.orderDue(x) === 0 && C.orderCredit(x) === 0;
    }
    if (sec === "purchases") return x.status === "received" && !!x.closedAt;                 // clôturé : règle à fixer avec le fil Achats
    if (sec === "quotes") return ["converted", "refused", "expired"].includes(x.status);
    if (sec === "cashSessions") return !!x.closedAt;
    return true;                                                                             // mouvements et dépenses : écritures finies
  }
  /* Mois de rangement = mois de la DERNIÈRE activité ; ce qui a bougé depuis « avant » (AAAA-MM) reste vivant */
  const moisDe = (sec, x) => dates(sec, x).map(mois).sort().pop();

  function reportVide() { return { ca: 0, encaisse: {}, depenses: {}, stock: {}, clients: {}, produits: {}, webRefs: [], nb: {} }; }
  const plus = (o, k, v) => { if (v) { o[k] = num(o[k]) + v; if (!o[k]) delete o[k]; } };
  function compter(r, sec, x, s) {                                // s = 1 (rangé) ou −1 (rouvert)
    plus(r.nb, sec, s);
    if (sec === "orders") {
      const ca = C.revenueEvents(x).reduce((a, e) => a + e.amount, 0); r.ca += s * ca;
      C.payEvents(x).forEach(p => plus(r.encaisse, p.method || "?", s * num(p.amount)));
      (x.returns || []).forEach(t => plus(r.encaisse, "remboursements", -s * num(t.refund)));
      const c = r.clients[x.clientId] = r.clients[x.clientId] || { nb: 0, ca: 0 }; c.nb += s; c.ca += s * ca; if (!c.nb && !c.ca) delete r.clients[x.clientId];
      (x.lines || []).forEach(l => plus(r.produits, l.productId, s * num(l.qty)));
      if (x.webRef) r.webRefs = s > 0 ? r.webRefs.concat(x.webRef) : r.webRefs.filter(w => w !== x.webRef);
    }
    if (sec === "expenses") plus(r.depenses, x.method || "?", s * num(x.amount));
    if (sec === "stockMoves") plus(r.stock, x.productId + "|" + (x.wh || "principal"), s * num(x.qty));
  }

  /* état → { vivant, historique:{ "2026-03":{ orders:[…], … } }, reports:{ "2026-03":{…} } } */
  function ranger(etat, avant) {
    if (!/^\d{4}-\d{2}$/.test(avant)) throw new Error("Mois attendu : AAAA-MM");
    const vivant = Object.assign({}, etat), historique = {}, reports = {};
    RANGEES.forEach(sec => {
      if (!Array.isArray(etat[sec])) return;
      vivant[sec] = etat[sec].filter(x => {
        const m = x && termine(sec, x) ? moisDe(sec, x) : null; if (!m || m >= avant) return true;
        const h = historique[m] = historique[m] || {}; (h[sec] = h[sec] || []).push(x);
        compter(reports[m] = reports[m] || reportVide(), sec, x, 1); return false;
      });
    });
    return { vivant, historique, reports };
  }
  /* L'inverse exact : la base complète, triée comme StoreV2.assemble */
  function rejoindre(vivant, historique) {
    const etat = Object.assign({}, vivant);
    RANGEES.forEach(sec => {
      const L = (vivant[sec] || []).slice(); Object.keys(historique).forEach(m => { (historique[m][sec] || []).forEach(x => L.push(x)); });
      const vus = new Set(); L.forEach(x => { const k = String(x.id); if (vus.has(k)) throw new Error("En double : " + sec + " " + k); vus.add(k); });
      if (Array.isArray(vivant[sec])) etat[sec] = L.sort(parId);
    });
    return etat;
  }
  /* Une commande rangée qu'il faut modifier (retour, remboursement) revient au vivant, et son report est annulé */
  function rouvrir(base, m, sec, id) {
    const L = (base.historique[m] || {})[sec] || [], x = L.find(y => String(y.id) === String(id)); if (!x) throw new Error("Introuvable dans " + m);
    const report = JSON.parse(JSON.stringify(base.reports[m])); compter(report, sec, x, -1);
    return { vivant: Object.assign({}, base.vivant, { [sec]: base.vivant[sec].concat(x).sort(parId) }),
      historique: Object.assign({}, base.historique, { [m]: Object.assign({}, base.historique[m], { [sec]: L.filter(y => y !== x) }) }),
      reports: Object.assign({}, base.reports, { [m]: report }) };
  }
  /* Un mois d'historique → blocs denses { "2026-03.orders.0": […] } */
  function blocs(m, contenu) {
    const out = {};
    Object.keys(contenu).forEach(sec => {
      let n = 0, lot = [], taille = 2;
      const poser = () => { if (lot.length) out[m + "." + sec + "." + n++] = lot; lot = []; taille = 2; };
      contenu[sec].slice().sort(parId).forEach(x => { const t = octets(JSON.stringify(x)) + 1; if (lot.length && taille + t > BLOC_MAX) poser(); lot.push(x); taille += t; });
      poser();
    });
    return out;
  }
  function depuisBlocs(B) {
    const h = {}; Object.keys(B).forEach(k => { const [m, sec] = k.split("."); (h[m] = h[m] || {}); h[m][sec] = (h[m][sec] || []).concat(B[k]); }); return h;
  }
  /* Totaux de contrôle, calculables sur la base entière ou sur vivant + reports : ils doivent être égaux au franc et à la pièce */
  function totaux(etat, reports) {
    const T = reportVide(); RANGEES.forEach(sec => (etat[sec] || []).forEach(x => compter(T, sec, x, 1)));
    Object.keys(reports || {}).forEach(m => { const r = reports[m]; T.ca += r.ca;
      ["encaisse", "depenses", "stock", "produits", "nb"].forEach(k => Object.keys(r[k]).forEach(i => plus(T[k], i, r[k][i])));
      Object.keys(r.clients).forEach(i => { const c = T.clients[i] = T.clients[i] || { nb: 0, ca: 0 }; c.nb += r.clients[i].nb; c.ca += r.clients[i].ca; });
      T.webRefs = T.webRefs.concat(r.webRefs); });
    T.webRefs.sort(); return T;
  }
  return { RANGEES, BLOC_MAX, dates, termine, moisDe, ranger, rejoindre, rouvrir, blocs, depuisBlocs, totaux };
});
