/* ============================================================
   DISTRIVIA Gestion — Factures et factures d'avoir : règles et documents (écrans dans ecrans.js)
   La commande et son paiement restent la base : une facture ne change ni le solde, ni le stock, ni la caisse.

   Sur une commande : invoices:[{ id, num:"FAC-AAAA-0001", date, ts, by, rate, ht, tva, ttc,
       lines:[{ i, productId, nom, qte, pu, qty, amt }], client:{ nom, adresse, ninea, tel, mat }, soc:{ name, address, ninea, rccm } }]
   id : texte tiré au hasard, jamais le même sur deux postes. Jamais modifiée ni effacée. Elle copie le nom du client et des produits : un changement ultérieur ne la touche pas.
   lines[].u : prix de la pièce sur la commande (retrouve la ligne si une commande livrée en partie change ensuite) ; auto:1 = émise par la livraison.
   Nom, adresse ou NINEA faux : avoirsFact:[{ id, num:"AV-…", date, ts, by, motif, sur:[{ num, date }], lines:[{ i, productId, u, qty, amt }], amount }] annule tout le facturé, puis une facture neuve (remplace:id de l'avoir).
   Annulation d'une commande facturée : avoirAnnul:{ num:"AV-…", date, ts, by, motif, lines:[{ i, qty, amt }], amount }.

   Règles (Code général des impôts, art. 447) : numéro unique, chronologique et continu ; NINEA, nom et adresse du vendeur ; TVA et taux ;
   prix TTC ; un avoir cite la facture corrigée. Sans TVA (contribution globale unique), la facture n'en parle pas.
   - Choix d'Ablaye (01/01/2027) : facture automatique à chaque livraison, comptoir compris (auto, appelée par la remise et la vente au comptoir).
     Une mention obligatoire manque : la livraison passe, la commande attend dans « À facturer ».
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
  /* ligne de commande visée par une ligne de facture : la commande livrée en partie a pu changer depuis */
  const ligneDe = (o, x) => { const ok = l => l && (x.productId==null || String(l.productId)===String(x.productId) && (x.u==null || n0(l.price)===n0(x.u))); if(ok(o.lines[x.i])) return x.i; const k = o.lines.findIndex(ok); return k<0 ? x.i : k; };
  const corrections = o => Array.isArray(o.avoirsFact) ? o.avoirsFact : [];
  /* rejoue factures et retours dans l'ordre : ce qui reste à facturer et ce que chaque retour corrige */
  function suivi(o){
    const L = o.lines||[], D = livre(o), ret = L.map(() => 0), fac = L.map(() => 0), av = [], V = [];
    const C = corrections(o), nAv = x => n0(String(x.num||"").replace(/\D/g,"")), apres = f => { const k = f.remplace ? C.findIndex(c => c.id===f.remplace) : -1; return k<0 ? 0 : 3+2*k; };   // heures à la minute près : facture, retour, avoir de correction, facture refaite
    liste(o).forEach(f => V.push({ ts:t(f.ts,f.date), k:apres(f), f })); (o.returns||[]).forEach(r => V.push({ ts:t(r.ts,r.date), k:1+2*C.filter(c => nAv(c)<nAv(r)).length, r })); C.forEach((c, i) => V.push({ ts:t(c.ts,c.date), k:2+2*i, c })); V.sort((a, b) => a.ts<b.ts ? -1 : a.ts>b.ts ? 1 : a.k!==b.k ? a.k-b.k : a.f && b.r ? -1 : a.r && b.f ? 1 : a.f && b.f ? (a.f.num<b.f.num ? -1 : 1) : 0);
    const vues = [];
    V.forEach(({ f, r, c }) => { if(f){ vues.push(f); return f.lines.forEach(x => { const i = ligneDe(o, x); if(fac[i]!=null) fac[i] += n0(x.qty); }); }
      if(c){ vues.length = 0; c.lines.forEach(x => { const i = ligneDe(o, x); if(fac[i]!=null) fac[i] -= n0(x.qty); }); return av.push({ ...c, lines:c.lines.map(x => ({ ...x, i:ligneDe(o, x) })) }); }
      const X = []; (r.lines||[]).forEach(x => { const q = n0(x.qty), libre = Math.max(0, D[x.i]-ret[x.i]-fac[x.i]), c = Math.max(0, q-libre); ret[x.i] += q; if(c>0){ X.push({ i:x.i, qty:c, amt:c===q && (r.lines||[]).length===1 ? n0(r.amount) : part(L[x.i], ret[x.i]-c, c) }); fac[x.i] -= c; } });
      if(X.length) av.push({ num:r.num, date:r.date, ts:r.ts, by:r.by, motif:r.reason||"", lines:X, amount:X.reduce((a, x) => a+x.amt, 0), sur:vues.filter(v => v.lines.some(y => X.some(x => x.i===ligneDe(o, y)))).map(v => ({ num:v.num, date:v.date })) }); });
    if(o.avoirAnnul) av.push({ ...o.avoirAnnul, sur:vues.map(v => ({ num:v.num, date:v.date })) });
    const annul = o.status==="cancelled", reste = annul ? [] : L.map((l, i) => ({ i, qty:Math.max(0, D[i]-ret[i]-fac[i]), de:fac[i] })).filter(x => x.qty>0).map(x => ({ i:x.i, qty:x.qty, amt:part(L[x.i], x.de, x.qty) }));
    return { reste, aFacturer:reste.reduce((a, x) => a+x.amt, 0), avoirs:av, encours:fac, enTrop:fac.some((q, i) => q>D[i]-ret[i]), vives:vues };
  }
  const taux = o => o.tvaApplicable===false ? 0 : tvaRate();
  const tvaDe = (ttc, tx) => tx ? r0(ttc-ttc/(1+tx/100)) : 0;
  /* mentions obligatoires qui manquent */
  function manque(){ const c = (S.settings&&S.settings.company)||{}, L = []; if(!String(c.name||"").trim()) L.push("le nom de l'entreprise"); if(!String(c.address||"").trim()) L.push("l'adresse de l'entreprise"); if(!String((S.settings||{}).ninea||"").trim()) L.push("le NINEA de l'entreprise"); return L; }
  const annee = d => String(d).slice(0,4);
  const toutes = E => (E.orders||[]).flatMap(o => liste(o).map(f => ({ f, o })));
  const rang = n => { const m = /^FAC-(\d{4})-(\d+)$/.exec(String(n||"")); return m ? [m[1], +m[2]] : null; };
  function prochain(E, an, sauf){ let max = 0, connu = false; (E.orders||[]).forEach(o => [o.invoiceNum, ...liste(o).filter(f => f!==sauf).map(f => f.num)].forEach(n => { const r = rang(n); if(!r) return; connu = true; if(r[0]===an) max = Math.max(max, r[1]); })); return Math.max(max+1, connu ? 1 : n0(E.invoiceSeq)||1); }
  const num = (an, k) => "FAC-"+an+"-"+String(k).padStart(4,"0");
  const derniere = () => toutes(S).reduce((m, x) => x.f.date>m ? x.f.date : m, "");
  function emettre(o, client, plus){
    const R = suivi(o); if(!R.reste.length) return { ko:"Rien à facturer sur cette commande" }; const M = manque(); if(M.length) return { ko:"Il manque "+M.join(", ")+" dans les paramètres" };
    const date = today(); if(derniere()>date) return { ko:"La dernière facture est datée du "+frDate(derniere())+" : vérifiez la date de cet appareil" };
    const tx = taux(o), ttc = R.aFacturer, tva = tvaDe(ttc, tx), c = S.settings.company, an = annee(date), k = prochain(S, an);
    const f = { id:"f"+Date.now().toString(36)+Math.random().toString(36).slice(2,8), num:num(an, k), date, ts:now(), by:(me()||{}).name||"", rate:tx, ht:ttc-tva, tva, ttc, client, ...(plus||{}),
      lines:R.reste.map(x => { const l = { ...o.lines[x.i], qty:x.qty }, pk = linePk(l), rond = !pk || Number.isInteger(x.qty/pk.size); return { i:x.i, productId:l.productId, u:n0(l.price), nom:rond ? docLineName(l) : lineName(l), qte:rond ? lineN(l) : x.qty, pu:rond ? lineUP(l) : n0(l.price), qty:x.qty, amt:x.amt }; }),
      soc:{ name:c.name, address:c.address, ninea:S.settings.ninea, rccm:S.settings.rccm||"" } };
    o.invoices = liste(o).concat([f]); S.invoiceSeq = k+1; return { f };
  }
  /* marchandise remise au client : sa facture part avec la livraison. Ne bloque jamais la livraison. */
  function auto(o){ try{ if(o.status==="cancelled" || !suivi(o).reste.length) return {}; const r = emettre(o, clientDe(o), { auto:1 }); if(r.f) log("Facture "+r.f.num+" émise à la livraison : "+o.num+", "+fmt(r.f.ttc)); return r; } catch(e){ console.error("facture automatique", e); return { ko:"Facture à faire depuis la commande" }; } }
  const suite = r => r && r.ko ? " · sans facture : "+r.ko.charAt(0).toLowerCase()+r.ko.slice(1) : r && r.f ? " · facture créée" : "";
  const prochainAvoir = () => { if(!S.avoirSeq) S.avoirSeq = 1; return "AV-"+String(S.avoirSeq++).padStart(4,"0"); };
  /* nom, adresse ou NINEA faux : un avoir annule le facturé, une facture neuve le remplace */
  function corriger(o, client, motif){ const s = suivi(o), q = s.encours.map((v, i) => ({ i, qty:v })).filter(x => x.qty>0); if(o.status==="cancelled" || !q.length) return { ko:"Aucune facture à corriger" }; if(s.vives.some(f => !confirmee(f))) return { ko:"Attendez le retour du réseau : le numéro de la facture n'est pas encore définitif" };
    const M = manque(); if(M.length) return { ko:"Il manque "+M.join(", ")+" dans les paramètres" }; if(derniere()>today()) return { ko:"La dernière facture est datée du "+frDate(derniere())+" : vérifiez la date de cet appareil" };
    const L = q.map(x => ({ ...x, productId:o.lines[x.i].productId, u:n0(o.lines[x.i].price), amt:part(o.lines[x.i], 0, x.qty) })), a = { id:"a"+Date.now().toString(36)+Math.random().toString(36).slice(2,8), num:prochainAvoir(), date:today(), ts:now(), by:(me()||{}).name||"", motif, sur:s.vives.map(f => ({ num:f.num, date:f.date })), lines:L, amount:L.reduce((t, x) => t+x.amt, 0) };
    o.avoirsFact = corrections(o).concat([a]); const r = emettre(o, client, { remplace:a.id }); return { ...r, a }; }
  /* commande livrée en partie que l'on modifie : chaque ligne facturée doit rester, au même prix */
  function garder(o, lignes){ const e = suivi(o).encours; for(let i = 0; i<e.length; i++){ if(!(e[i]>0)) continue; const l = o.lines[i], q = lignes.filter(x => x.productId===l.productId && n0(x.price)===n0(l.price)).reduce((a, x) => a+n0(x.qty), 0), f = o.lines.reduce((a, x, j) => a+(x.productId===l.productId && n0(x.price)===n0(l.price) ? Math.max(0, e[j]) : 0), 0);
      if(q<f) return lineName(l)+" : "+qn(f)+" déjà livré(s) et facturé(s) à ce prix. Gardez cette ligne, et ajoutez une autre ligne pour le reste."; } return ""; }
  /* commande facturée que l'on annule (appelé juste avant) : la facture reste, un avoir la corrige */
  function annulee(o, motif){ const e = suivi({ ...o, avoirAnnul:null }).encours, L = e.map((q, i) => ({ i, qty:q })).filter(x => x.qty>0).map(x => ({ ...x, amt:part(o.lines[x.i], 0, x.qty) })); if(!L.length) return null;
    o.avoirAnnul = { num:prochainAvoir(), date:today(), ts:now(), by:(me()||{}).name||"", motif, lines:L, amount:L.reduce((a, x) => a+x.amt, 0) }; return o.avoirAnnul; }
  /* numéro reçu par le serveur : avant cela, un autre poste peut encore prendre le même */
  const confirmee = f => !FB.ok || !FB.commit ? true : String((_base&&_base.blob)||"").includes('"num":"'+f.num+'"');

  /* ================== FUSION ENTRE POSTES ==================
     Même numéro pris sur deux postes : le mien, pas encore remis au client, prend le suivant. Facturé au-delà du livré (même livraison sur deux postes) : la mienne tombe.
     N'utilise que les états donnés (appelée par DistriviaMerge). */
  function garde(base, local, remote, merged){
    const ids = E => new Set(toutes(E||{}).map(x => String(x.f.id))), B = ids(base), R = ids(remote), L = ids(local), out = [], miennes = [], carte = E => new Map(((E||{}).orders||[]).map(o => [String(o.id), o])), Bo = carte(base), Ro = carte(remote), Lo = carte(local);
    (merged.orders||[]).forEach(o => { const F = liste(o); if(!F.length) return; let mi = F.filter(f => L.has(String(f.id)) && !B.has(String(f.id)) && !R.has(String(f.id)));
      const k = String(o.id), c0 = new Set([...corrections(Bo.get(k)||{}), ...corrections(Ro.get(k)||{})].map(c => c.id)), cb = new Set(corrections(Bo.get(k)||{}).map(c => c.id)), cm = corrections(o).filter(c => !c0.has(c.id)), ca = corrections(Ro.get(k)||{}).filter(c => !cb.has(c.id));
      const ote = f => { o.invoices = liste(o).filter(x => x!==f); mi = mi.filter(x => x!==f); if(!f.auto) out.push({ kind:"fact", num:o.num, amount:n0(f.ttc), method:"", by:f.by||"", d:f.ts||"" }); };
      if(cm.length && ca.length){ o.avoirsFact = corrections(o).filter(c => !cm.includes(c)); mi.slice().filter(f => cm.some(c => c.id===f.remplace)).forEach(ote); }   // corrigée sur les deux postes : une seule correction
      while(mi.length && suivi({ ...o, avoirAnnul:null }).enTrop) ote(mi[mi.length-1]);
      const ro = Ro.get(k), lo = Lo.get(k); if(mi.length && ro && ro.status==="cancelled" && !(lo && lo.status==="cancelled")) mi.slice().forEach(ote);      // annulée ailleurs pendant ce temps
      if(o.status==="cancelled" && !(ro && ro.status==="cancelled")){ const e = suivi({ ...o, avoirAnnul:null }).encours, X = e.map((q, i) => ({ i, qty:q })).filter(x => x.qty>0).map(x => ({ ...x, amt:part(o.lines[x.i], 0, x.qty) }));   // annulée ici, facturée ailleurs : l'avoir couvre tout
        if(X.length){ const a = o.avoirAnnul||{ num:"AV-"+String(n0(merged.avoirSeq)||1).padStart(4,"0"), date:String(o.cancelledAt||"").slice(0,10)||today(), ts:o.cancelledAt||now(), by:o.cancelledBy||"", motif:o.cancelReason||"" }; if(!o.avoirAnnul) merged.avoirSeq = (n0(merged.avoirSeq)||1)+1; o.avoirAnnul = { ...a, lines:X, amount:X.reduce((t, x) => t+x.amt, 0) }; } }
      miennes.push(...mi); });
    if(miennes.length){ const M = new Set(miennes), der = toutes(merged).reduce((m, x) => !M.has(x.f) && x.f.date>m ? x.f.date : m, ""); miennes.sort((a, b) => a.ts<b.ts ? -1 : a.ts>b.ts ? 1 : a.num<b.num ? -1 : 1);
      const reste = { orders:(merged.orders||[]).map(o => ({ invoiceNum:o.invoiceNum, invoices:liste(o).filter(f => !M.has(f)) })), invoiceSeq:0 }, vus = {};
      miennes.forEach(f => { if(der>f.date) f.date = der; const an = annee(f.date), r = rang(f.num), k = vus[an] ? vus[an]+1 : Math.max(prochain(reste, an), toutes(reste).length ? 0 : r ? r[1] : 0); vus[an] = k; f.num = num(an, k); merged.invoiceSeq = Math.max(n0(merged.invoiceSeq), k+1); }); }
    // mêmes numéros d'avoir sur deux postes : les miens passent à la suite
    const A = E => (E&&E.orders||[]).flatMap(o => [...(o.returns||[]), ...corrections(o), o.avoirAnnul].filter(Boolean).map(a => ({ a, o, k:o.id+"|"+(a.id||"annul") }))), Ra = new Set([...A(base), ...A(remote)].map(x => x.k)), T = A(merged), pris = new Map(); T.forEach(x => { if(Ra.has(x.k)) pris.set(x.a.num, 1); });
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

  return { liste, suivi, manque, emettre, auto, suite, corriger, garder, annulee, confirmee, garde, pdf, pdfAvoir, clientDe, taux, tvaDe, prochain:() => num(annee(today()), prochain(S, annee(today()))), toutes:() => toutes(S) };
})();
