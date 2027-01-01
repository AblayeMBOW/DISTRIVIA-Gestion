/* ============================================================
   DISTRIVIA Gestion — Factures et factures d'avoir : règles et documents (écrans dans ecrans.js)
   La commande et son paiement restent la base : une facture ne change ni le solde, ni le stock, ni la caisse.

   Sur une commande : invoices:[{ id, num:"FAC-AAAA-0001", date, ts, by, rate, ht, tva, ttc,
       lines:[{ i, productId, nom, qte, pu, qty, amt }], client:{ nom, adresse, ninea, tel, mat }, soc:{ name, address, ninea, rccm } }]
   id : texte tiré au hasard, jamais le même sur deux postes. Jamais modifiée ni effacée. Elle copie le nom du client et des produits : un changement ultérieur ne la touche pas.
   Annulation d'une commande facturée : avoirAnnul:{ num:"AV-…", date, ts, by, motif, lines:[{ i, qty, amt }], amount }.

   Règles (Code général des impôts, art. 447) : numéro unique, chronologique et continu ; NINEA, nom et adresse du vendeur ; TVA et taux ;
   prix TTC ; un avoir cite la facture corrigée. Sans TVA (contribution globale unique), la facture n'en parle pas.
   - Facturable = livré − rapporté − déjà facturé. Une facture ne part qu'une fois son numéro confirmé par le serveur.
   ============================================================ */
const FACT = (function(){
  "use strict";
  const n0 = v => +v||0, r0 = Math.round, liste = o => Array.isArray(o.invoices) ? o.invoices : [];
  const t = (x, d) => String(x||"").replace("T"," ") || (d ? d+" 12:00" : "");
  /* quantités livrées, ligne par ligne */
  function livre(o){ if(o.delivered || o.status==="cancelled" && !(o.shipments||[]).length && liste(o).length) return o.lines.map(l => n0(l.qty)); const q = { ...DistriviaCalcul.shippedQty(o) }; return o.lines.map(l => { const a = Math.min(n0(l.qty), n0(q[l.productId])); if(a) q[l.productId] -= a; return a; }); }
  /* montant d'une part de ligne, arrondi sur le cumul : la somme des parts fait toujours le montant de la ligne */
  const part = (l, de, q) => r0((de+q)*n0(l.price))-r0(de*n0(l.price));
  /* rejoue factures et retours dans l'ordre : ce qui reste à facturer et ce que chaque retour corrige */
  function suivi(o){
    const L = o.lines||[], D = livre(o), ret = L.map(() => 0), fac = L.map(() => 0), av = [], V = [];
    liste(o).forEach(f => V.push({ ts:t(f.ts,f.date), f })); (o.returns||[]).forEach(r => V.push({ ts:t(r.ts,r.date), r })); V.sort((a, b) => a.ts<b.ts ? -1 : a.ts>b.ts ? 1 : a.r ? (b.r ? 0 : 1) : b.r ? -1 : a.f.num<b.f.num ? -1 : 1);
    const vues = [];
    V.forEach(({ f, r }) => { if(f){ vues.push(f); return f.lines.forEach(x => { if(fac[x.i]!=null) fac[x.i] += n0(x.qty); }); }
      const X = []; (r.lines||[]).forEach(x => { const q = n0(x.qty), libre = Math.max(0, D[x.i]-ret[x.i]-fac[x.i]), c = Math.max(0, q-libre); ret[x.i] += q; if(c>0){ X.push({ i:x.i, qty:c, amt:c===q && (r.lines||[]).length===1 ? n0(r.amount) : part(L[x.i], ret[x.i]-c, c) }); fac[x.i] -= c; } });
      if(X.length) av.push({ num:r.num, date:r.date, ts:r.ts, by:r.by, motif:r.reason||"", lines:X, amount:X.reduce((a, x) => a+x.amt, 0), sur:vues.filter(v => v.lines.some(y => X.some(x => x.i===y.i))).map(v => ({ num:v.num, date:v.date })) }); });
    if(o.avoirAnnul) av.push({ ...o.avoirAnnul, sur:vues.map(v => ({ num:v.num, date:v.date })) });
    const annul = o.status==="cancelled", reste = annul ? [] : L.map((l, i) => ({ i, qty:Math.max(0, D[i]-ret[i]-fac[i]), de:fac[i] })).filter(x => x.qty>0).map(x => ({ i:x.i, qty:x.qty, amt:part(L[x.i], x.de, x.qty) }));
    return { reste, aFacturer:reste.reduce((a, x) => a+x.amt, 0), avoirs:av, encours:fac };
  }
  const taux = o => o.tvaApplicable===false ? 0 : tvaRate();
  const tvaDe = (ttc, tx) => tx ? r0(ttc-ttc/(1+tx/100)) : 0;
  /* mentions obligatoires qui manquent */
  function manque(){ const c = (S.settings&&S.settings.company)||{}, L = []; if(!String(c.name||"").trim()) L.push("le nom de l'entreprise"); if(!String(c.address||"").trim()) L.push("son adresse"); if(!String((S.settings||{}).ninea||"").trim()) L.push("son NINEA"); return L; }
  const annee = d => String(d).slice(0,4);
  const toutes = E => (E.orders||[]).flatMap(o => liste(o).map(f => ({ f, o })));
  const rang = n => { const m = /^FAC-(\d{4})-(\d+)$/.exec(String(n||"")); return m ? [m[1], +m[2]] : null; };
  function prochain(E, an, sauf){ let max = 0, connu = false; (E.orders||[]).forEach(o => [o.invoiceNum, ...liste(o).filter(f => f!==sauf).map(f => f.num)].forEach(n => { const r = rang(n); if(!r) return; connu = true; if(r[0]===an) max = Math.max(max, r[1]); })); return Math.max(max+1, connu ? 1 : n0(E.invoiceSeq)||1); }
  const num = (an, k) => "FAC-"+an+"-"+String(k).padStart(4,"0");
  const derniere = () => toutes(S).reduce((m, x) => x.f.date>m ? x.f.date : m, "");
  function emettre(o, client){
    const R = suivi(o); if(!R.reste.length) return { ko:"Rien à facturer sur cette commande" }; const M = manque(); if(M.length) return { ko:"Il manque "+M.join(", ")+" dans les paramètres" };
    const date = today(); if(derniere()>date) return { ko:"La dernière facture est datée du "+frDate(derniere())+" : vérifiez la date de cet appareil" };
    const tx = taux(o), ttc = R.aFacturer, tva = tvaDe(ttc, tx), c = S.settings.company, an = annee(date), k = prochain(S, an);
    const f = { id:"f"+Date.now().toString(36)+Math.random().toString(36).slice(2,8), num:num(an, k), date, ts:now(), by:(me()||{}).name||"", rate:tx, ht:ttc-tva, tva, ttc, client,
      lines:R.reste.map(x => { const l = { ...o.lines[x.i], qty:x.qty }, pk = linePk(l), rond = !pk || Number.isInteger(x.qty/pk.size); return { i:x.i, productId:l.productId, nom:rond ? docLineName(l) : lineName(l), qte:rond ? lineN(l) : x.qty, pu:rond ? lineUP(l) : n0(l.price), qty:x.qty, amt:x.amt }; }),
      soc:{ name:c.name, address:c.address, ninea:S.settings.ninea, rccm:S.settings.rccm||"" } };
    o.invoices = liste(o).concat([f]); S.invoiceSeq = k+1; return { f };
  }
  /* commande facturée que l'on annule (appelé juste avant) : la facture reste, un avoir la corrige */
  function annulee(o, motif){ const e = suivi({ ...o, avoirAnnul:null }).encours, L = e.map((q, i) => ({ i, qty:q })).filter(x => x.qty>0).map(x => ({ ...x, amt:part(o.lines[x.i], 0, x.qty) })); if(!L.length) return null;
    if(!S.avoirSeq) S.avoirSeq = 1; o.avoirAnnul = { num:"AV-"+String(S.avoirSeq++).padStart(4,"0"), date:today(), ts:now(), by:(me()||{}).name||"", motif, lines:L, amount:L.reduce((a, x) => a+x.amt, 0) }; return o.avoirAnnul; }
  /* numéro reçu par le serveur : avant cela, un autre poste peut encore prendre le même */
  const confirmee = f => !FB.ok || !FB.commit ? true : String((_base&&_base.blob)||"").includes('"num":"'+f.num+'"');

  /* ================== FUSION ENTRE POSTES ==================
     Même numéro pris sur deux postes : le mien, pas encore remis au client, prend le suivant. Même commande facturée deux fois : la mienne tombe.
     N'utilise que les états donnés (appelée par DistriviaMerge). */
  function garde(base, local, remote, merged){
    const ids = E => new Set(toutes(E||{}).map(x => String(x.f.id))), B = ids(base), R = ids(remote), L = ids(local), out = [], miennes = [];
    (merged.orders||[]).forEach(o => { const F = liste(o); if(!F.length) return; const mi = F.filter(f => L.has(String(f.id)) && !B.has(String(f.id)) && !R.has(String(f.id))), au = F.filter(f => !B.has(String(f.id)) && R.has(String(f.id)));
      if(mi.length && au.length){ o.invoices = F.filter(f => !mi.includes(f)); mi.forEach(f => out.push({ kind:"fact", num:o.num, amount:n0(f.ttc), method:"", by:f.by||"", d:f.ts||"" })); } else miennes.push(...mi); });
    if(miennes.length){ const M = new Set(miennes), der = toutes(merged).reduce((m, x) => !M.has(x.f) && x.f.date>m ? x.f.date : m, ""); miennes.sort((a, b) => a.ts<b.ts ? -1 : a.ts>b.ts ? 1 : a.num<b.num ? -1 : 1);
      const reste = { orders:(merged.orders||[]).map(o => ({ invoiceNum:o.invoiceNum, invoices:liste(o).filter(f => !M.has(f)) })), invoiceSeq:0 }, vus = {};
      miennes.forEach(f => { if(der>f.date) f.date = der; const an = annee(f.date), r = rang(f.num), k = vus[an] ? vus[an]+1 : Math.max(prochain(reste, an), toutes(reste).length ? 0 : r ? r[1] : 0); vus[an] = k; f.num = num(an, k); merged.invoiceSeq = Math.max(n0(merged.invoiceSeq), k+1); }); }
    // mêmes numéros d'avoir sur deux postes : les miens passent à la suite
    const A = E => (E&&E.orders||[]).flatMap(o => [...(o.returns||[]), o.avoirAnnul].filter(Boolean).map(a => ({ a, o, k:o.id+"|"+(a.id||"annul") }))), Ra = new Set([...A(base), ...A(remote)].map(x => x.k)), T = A(merged), pris = new Map(); T.forEach(x => { if(Ra.has(x.k)) pris.set(x.a.num, 1); });
    const no = v => { const m = /^AV-(\d+)$/.exec(String(v||"")); return m ? +m[1] : 0; }; let max = T.reduce((m, x) => Math.max(m, no(x.a.num)), 0); const connus = new Set(((remote&&remote.stockMoves)||[]).concat((base&&base.stockMoves)||[]).map(m => String(m.id)));
    T.forEach(x => { if(Ra.has(x.k)) return; if(!pris.has(x.a.num)) return pris.set(x.a.num, 1); const old = x.a.num; x.a.num = "AV-"+String(++max).padStart(4,"0"); pris.set(x.a.num, 1); (merged.stockMoves||[]).forEach(m => { if(m.ref===old && !connus.has(String(m.id)) && (m.orderId==null || m.orderId===x.o.id)) m.ref = x.a.num; }); });
    if(T.length) merged.avoirSeq = Math.max(n0(merged.avoirSeq), max+1);
    return out;
  }

  /* ================== DOCUMENTS ================== */
  const avecSociete = (soc, f) => { const D = docLib(), old = D.config; if(soc) D.config = () => { const c = old(); return { ...c, societe:{ ...c.societe, name:soc.name, address:soc.address }, ninea:soc.ninea, rccm:soc.rccm }; }; try{ return f(); } finally{ D.config = old; } };
  const partie = (lib, c) => ({ libelle:lib, nom:c.nom||"Client", lignes:[c.adresse, c.ninea?"NINEA "+c.ninea:"", c.mat?"N° client "+c.mat:"", c.tel] });
  const clientDe = o => { const c = S.clients.find(x => x.id===o.clientId)||{}; return { nom:c.factNom||c.name||"Client", adresse:c.address||c.zone||"", ninea:c.ninea||"", tel:fullPhone(c), mat:c.matricule||"" }; };
  function lignesDoc(D, L, tx, ht, tva, ttc, avoir){ const k = 1+tx/100, h = tx ? " HT" : "";
    D.tableau({ cols:[{ t:"Désignation" },{ t:"Qté", d:1 },{ t:"Prix unitaire"+h, d:1 },{ t:"Montant"+h, d:1 }], lignes:L.map(l => [l.nom, qn(l.qte), pdfMoney(l.pu/k), pdfMoney(l.amt/k)]) });
    D.totaux(tx ? [["Total HT", pdfMoney(ht)], ["TVA "+qn(tx)+" %", pdfMoney(tva)], [avoir?"Total TTC de l'avoir":"Total TTC", pdfMoney(ttc), { fort:true }]] : [[avoir?"Total de l'avoir":"Total à payer", pdfMoney(ttc), { fort:true }]]); }
  function pdf(o, f){ return avecSociete(f.soc, () => {
    const D = pdfDoc({ titre:"Facture", ref:f.num, public:true });
    D.parties(partie("Facturé à", f.client), [["Date", frDate(f.date)], ["Commande", o.num+" du "+frDate(o.date)], ["Livraison", o.deliveredDate?frDate(o.deliveredDate):(o.shipments||[]).length?frDate(o.shipments[o.shipments.length-1].date):""], ["Paiement", o.payMode==="credit" ? "À crédit"+(o.dueDate?", échéance le "+frDate(o.dueDate):"") : "Comptant"]]);
    lignesDoc(D, f.lines, f.rate, f.ht, f.tva, f.ttc);
    D.note("Arrêtée la présente facture à la somme de "+DOC.somme(f.ttc)+(f.rate?", toutes taxes comprises":"")+".", { gras:true });
    D.note("Règlement par espèces, Wave, Orange Money, virement ou chèque à l'ordre de "+f.soc.name+".", { apres:6 });
    D.signatures(["Pour "+f.soc.name]); return D.fin(); }); }
  function pdfAvoir(o, a){ const fs = liste(o), f = fs.find(x => a.sur.some(s => s.num===x.num))||fs[0]; return avecSociete(f&&f.soc, () => {
    const tx = f ? f.rate : taux(o), tva = tvaDe(a.amount, tx), D = pdfDoc({ titre:"Facture d'avoir", ref:a.num, public:true });
    D.parties(partie("Avoir accordé à", f ? f.client : clientDe(o)), [["Date", frDate(a.date)], [a.sur.length>1?"Corrige les factures":"Corrige la facture", a.sur.map(s => s.num).join(", ")], [a.sur.length>1?"Datées du":"Datée du", a.sur.map(s => frDate(s.date)).join(", ")], ["Commande", o.num]]);
    lignesDoc(D, a.lines.map(x => { const l = o.lines[x.i]; return { nom:lineName(l), qte:x.qty, pu:n0(l.price), amt:x.amt }; }), tx, a.amount-tva, tva, a.amount, true);
    D.note("Arrêtée la présente facture d'avoir à la somme de "+DOC.somme(a.amount)+".", { gras:true }); if(a.motif) D.note("Motif : "+a.motif+".", { apres:6 });
    D.signatures(["Pour "+((f&&f.soc)||{}).name]); return D.fin(); }); }

  return { liste, suivi, manque, emettre, annulee, confirmee, garde, pdf, pdfAvoir, clientDe, taux, tvaDe, prochain:() => num(annee(today()), prochain(S, annee(today()))), toutes:() => toutes(S) };
})();
