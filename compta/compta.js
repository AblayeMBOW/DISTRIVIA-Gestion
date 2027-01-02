/* ============================================================
   DISTRIVIA Gestion — Comptabilité : règles (écrans dans ecrans.js, factures dans factures.js)
   Plan de comptes SYSCOHADA révisé. Aucune écriture n'est enregistrée : toutes se déduisent des opérations (ventes, versements,
   achats, dépenses, caisse, stock), sauf celles que l'utilisateur ajoute et les clôtures, gardées dans S.ecritures.

   S.ecritures (en-tête de la base, liste à identifiants, jamais modifiée ni effacée : on ajoute l'inverse)
   - { id, kind:"od",      date, ts, by, label, lines:[{ a:compte, l:libellé, d, c }], modele, reversalOf, motif }
   - { id, kind:"depart",  … }              situation de départ, même forme
   - { id, kind:"cloture", to, ts, by, bal:{ compte:[débit, crédit] }, tva:[[fin du mois, collectée, 4452, 4454, crédit reporté]], off:{ ts, by, motif } }   période close jusqu'au « to » inclus
   Sur un achat : pays:[{ id, date, ts, amount, method, by, ref, bil, reversalOf, motif }] règlements au fournisseur ; payDue : échéance.
   Sur un apport en caisse (S.cashMoves) : from = compte d'où vient l'argent (462 par défaut).

   Règles
   - Vente : à chaque envoi livré, à sa date (même chiffre d'affaires que les autres écrans). Retour : à sa date.
   - Argent reçu avant la livraison : avance (4191), pas encore une vente. Elle passe en 411 à la livraison.
   - Achat : dette quand la marchandise arrive, pas quand elle est commandée. Payé avant l'arrivée : avance (409).
   - Stock : à la fin de chaque mois et à la date demandée, le compte 311 est ramené à la vraie valeur du stock (quantité × coût
     moyen de ce jour) par la variation de stock 6031. Pertes et écarts d'inventaire y sont donc compris.
   - Chaque écriture est équilibrée : le bilan, tiré des écritures, l'est toujours.
   - Période close : ses soldes sont figés. Une opération ancienne changée ensuite est reportée sur la première période ouverte.
   Chargé AVANT le script principal : rien n'est lu dans l'application au chargement.
   ============================================================ */
const CPT = (function(){
  "use strict";
  const COMPTES = [
    ["101","Capital social"],["12","Report à nouveau"],["13","Résultat net de l'exercice"],["162","Emprunts auprès des banques"],
    ["244","Matériel et mobilier"],["245","Matériel de transport"],["284","Amortissements du matériel"],
    ["311","Stocks de marchandises"],["38","Stocks en cours de route"],
    ["401","Fournisseurs"],["409","Fournisseurs, avances versées"],["411","Clients"],["4191","Clients, avances et avoirs"],
    ["422","Personnel, rémunérations dues"],["431","Sécurité sociale"],["442","État, autres impôts et taxes"],["4431","TVA facturée sur ventes"],["4441","État, TVA due"],["4449","État, crédit de TVA à reporter"],
    ["4452","TVA récupérable sur achats"],["4454","TVA récupérable sur services et charges"],["462","Associés, comptes courants"],["471","Comptes d'attente, à justifier"],
    ["521","Banque"],["5521","Wave"],["5522","Orange Money"],["5523","Free Money"],["571","Caisse"],["585","Virements de fonds en cours"],
    ["601","Achats de marchandises"],["6015","Frais sur achats"],["6031","Variation des stocks de marchandises"],["605","Autres achats (eau, électricité, fournitures)"],
    ["612","Transports sur ventes"],["622","Locations et charges locatives"],["624","Entretien et réparations"],["625","Primes d'assurance"],["627","Publicité et relations publiques"],["628","Télécommunications"],
    ["631","Frais bancaires"],["632","Honoraires et conseils"],["638","Autres charges externes"],["641","Impôts et taxes directs"],["647","Pénalités et amendes fiscales"],["651","Pertes sur créances clients"],
    ["6588","Autres charges diverses"],["661","Appointements et salaires"],["664","Charges sociales"],["671","Intérêts des emprunts"],["681","Dotations aux amortissements"],["891","Impôt sur le bénéfice"],
    ["701","Ventes de marchandises"],["707","Produits accessoires"],["7588","Autres produits divers"]
  ];
  const NOMS = new Map(COMPTES);
  const JOURNAUX = { AN:"À nouveau", VE:"Ventes", AC:"Achats", BQ:"Banque", MM:"Argent mobile", CA:"Caisse", ST:"Stock", OD:"Opérations diverses" };
  const MOYENS = { "Espèces":"571", "Wave":"5521", "Orange Money":"5522", "Free Money":"5523" };
  const CHARGES = { "Loyer":"622", "Salaires":"661", "Salaires / avances":"661", "Transport / carburant":"612", "Manutention":"638", "Achat marchandise":"601", "Douane / transit":"6015", "Marketing":"627",
    "Fournitures":"605", "Électricité / eau / tél.":"605", "Administratif":"638" };
  const n0 = v => +v||0, r0 = Math.round, j10 = d => String(d||"").slice(0,10);
  const nom = a => NOMS.get(a) || (a==="627p" ? "Publicité" : a);
  const tiers = m => MOYENS[m||"Espèces"] || "521", jrn = a => a==="571" ? "CA" : a==="521" ? "BQ" : "MM";
  const D = (a, l, v) => ({ account:a, label:l, debit:v>0?v:0, credit:v<0?-v:0 }), C = (a, l, v) => D(a, l, -v);
  const plein = L => L.filter(x => x.debit || x.credit);
  const plus1 = d => { const x = new Date(d+"T00:00:00Z"); x.setUTCDate(x.getUTCDate()+1); return x.toISOString().slice(0,10); };
  const finMois = d => { const [y, m] = d.split("-").map(Number); return new Date(Date.UTC(y, m, 0)).toISOString().slice(0,10); };
  const od = () => (S.ecritures||[]).filter(e => e.kind==="od" || e.kind==="depart");
  const clotures = () => (S.ecritures||[]).filter(e => e.kind==="cloture" && !e.off).sort((a, b) => a.to<b.to ? -1 : 1);
  const closJusqua = () => { const L = clotures(); return L.length ? L[L.length-1].to : ""; };
  const depart = () => (S.ecritures||[]).find(e => e.kind==="depart" && !(S.ecritures||[]).some(x => x.reversalOf===e.id)) || null;

  /* ================== VENTES ET VERSEMENTS ================== */
  /* une commande = un solde : positif, le client doit (411) ; négatif, il a payé d'avance ou garde un avoir (4191) */
  function ventes(E){
    const taux = tvaRate();
    (S.orders||[]).forEach(o => {
      const qui = clientName(o.clientId), ko = o.status==="cancelled", V = [], R = o.returns||[], Sh = Array.isArray(o.shipments) ? o.shipments : [];
      let nr = 0, ns = 0;
      const vifs = DistriviaCalcul.revenueEvents(ko && Sh.length ? { ...o, status:"", delivered:false } : o, null, taux);
      vifs.forEach(e => { const ret = e.kind==="retour", r = ret ? R[nr++] : null, sh = !ret ? Sh[ns++] : null;
        V.push({ rang:ret?1:0, date:j10(e.date), ts:(r&&r.ts)||(sh&&sh.ts)||"", v:e.amount, ht:r0(e.ht), num:ret?r.num:o.num, t:ret?"Avoir "+r.num+" sur "+o.num:"Vente "+o.num, exo:!(taux>0) || o.tvaApplicable===false }); });
      if(ko && V.length){ const v = V.reduce((a, x) => a+x.v, 0), ht = V.reduce((a, x) => a+x.ht, 0); if(v) V.push({ rang:1, date:j10(o.cancelledAt||V[V.length-1].date), ts:o.cancelledAt||"", v:-v, ht:-ht, num:o.num, t:"Annulation de "+o.num, exo:V[0].exo }); }
      R.forEach(r => { if(n0(r.refund)) V.push({ rang:3, date:j10(r.date), ts:r.ts||"", p:-n0(r.refund), m:r.refundMethod, num:r.num, t:"Remboursement "+r.num }); });
      DistriviaCalcul.payEvents(o).forEach(p => V.push({ rang:2, date:j10(p.date), ts:p.ts||"", p:n0(p.amount), m:p.method, num:o.num+"/P"+p.id, t:(p.reversalOf!=null?"Contrepassation ":"Versement ")+o.num }));
      const cs = o.cancelSettle; if(cs && cs.mode==="refund" && n0(cs.amount)) V.push({ rang:4, date:j10(cs.date), ts:cs.ts||"", p:-n0(cs.amount), m:cs.method, num:o.num+"/R", t:"Remboursement de "+o.num });
      V.sort((a, b) => a.date<b.date ? -1 : a.date>b.date ? 1 : a.rang-b.rang || (String(a.ts)<String(b.ts) ? -1 : 1));
      let pos = 0;
      const bouger = d => { const a = pos, b = pos+d; pos = b; return [Math.max(0,b)-Math.max(0,a), Math.max(0,-b)-Math.max(0,-a)]; };   // [411, 4191]
      V.forEach(x => {
        if(x.v!=null){ const [cl, av] = bouger(x.v), tva = x.v-x.ht; if(!x.v) return;
          E.push({ date:x.date, ts:x.ts, journal:"VE", num:x.num, label:x.t+", "+qui, oid:o.id, sorte:"vente", exo:x.exo, ht:x.ht, tva, lines:plein([D("411",qui,cl), C("4191",qui,av), C("701","Ventes de marchandises",x.ht), C("4431","TVA facturée",tva)]) }); }
        else { const [cl, av] = bouger(-x.p), avoir = x.m==="Avoir client", a = avoir ? "4191" : tiers(x.m);
          E.push({ date:x.date, ts:x.ts, journal:avoir?"OD":jrn(a), num:x.num, label:x.t+", "+qui, oid:o.id, lines:plein([D(a, avoir?"Avoir utilisé":x.m||"Espèces", x.p), D("411",qui,cl), C("4191",qui,av)]) }); }
      });
    });
  }

  /* ================== ACHATS ET RÈGLEMENTS ================== */
  /* dates auxquelles la marchandise d'un achat est due : [{ date, part cumulée 0 → 1, num }] */
  function arrivees(p){
    const L = ACH.lignes(p), R = ACH.receptions(p), cout = new Map(L.map((l, i) => [ACH.cle(l,i), n0(l.cost)]));
    if(!R.length) return p.stockApplied || p.status===ACH.RECU || p.received ? [{ date:j10(p.receivedAt||p.date), part:1, ts:"" }] : [];
    const val = r => (r.lines||[]).reduce((a, x) => a+n0(x.qty)*(cout.get(String(x.k))||0), 0);
    const recu = R.reduce((a, r) => a+val(r), 0), cmd = L.reduce((a, l) => a+n0(l.qty)*n0(l.cost), 0), leg = R.some(r => r.leg), coupe = p.closed && !p.closed.billed;
    const tot = leg || coupe ? recu : Math.max(cmd, recu); let c = 0;
    const A = R.slice().sort((a, b) => String(a.ts)<String(b.ts)?-1:1).map(r => { c += val(r); return { date:j10(r.date), ts:r.ts||"", part:tot>0 ? Math.min(1, c/tot) : 1 }; });
    if(p.closed && A[A.length-1].part<1) A.push({ date:j10(p.closed.ts), ts:p.closed.ts||"", part:1 });
    return A;
  }
  const regles = p => (p.pays||[]), paye = p => regles(p).reduce((a, x) => a+n0(x.amount), 0);
  /* frais qui ne sont pas déjà une sortie de caisse : ils restent dus */
  const fraisDus = p => ACH.frais(p).filter(f => n0(f.amount) && (f.expenseId==null || !ACH.depenseVive(f.expenseId)));
  function dette(p, au){ const A = arrivees(p).filter(a => !au || a.date<=au), part = A.length ? A[A.length-1].part : 0;
    const du = r0(ACH.biens(p)*part)+fraisDus(p).filter(f => !au || j10(f.date||p.date)<=au).reduce((a, f) => a+n0(f.amount), 0), py = regles(p).filter(x => !au || j10(x.date)<=au).reduce((a, x) => a+n0(x.amount), 0);
    return { du, paye:py, reste:Math.max(0, du-py), avance:Math.max(0, py-du), total:n0(p.amount)-ACH.frais(p).reduce((a, f) => a+(f.expenseId!=null && ACH.depenseVive(f.expenseId) ? n0(f.amount) : 0), 0) }; }
  function achats(E){
    (S.purchases||[]).forEach(p => {
      const qui = ACH.nomF(p), V = []; let a0 = 0, t0 = 0; const B = ACH.biens(p), T = ACH.tvaBiens(p);
      arrivees(p).forEach(x => { const a = r0(B*x.part), t = r0(T*x.part); if(a-a0) V.push({ rang:0, date:x.date, ts:x.ts, v:a-a0, tva:t-t0, c:"601", t:"Achat "+p.num, l:"Achats de marchandises" }); a0 = a; t0 = t; });
      fraisDus(p).forEach(f => V.push({ rang:1, date:j10(f.date||p.date), ts:f.ts||"", v:n0(f.amount), tva:n0(f.tva), c:"6015", t:ACH.nomFrais(f)+", achat "+p.num, l:f.payee||ACH.nomFrais(f) }));
      regles(p).forEach(x => V.push({ rang:2, date:j10(x.date), ts:x.ts||"", p:n0(x.amount), m:x.method, t:(x.reversalOf!=null?"Annulation du règlement ":"Règlement ")+p.num, id:x.id }));
      V.sort((a, b) => a.date<b.date ? -1 : a.date>b.date ? 1 : a.rang-b.rang || (String(a.ts)<String(b.ts) ? -1 : 1));
      let pos = 0; const bouger = d => { const a = pos, b = pos+d; pos = b; return [Math.max(0,b)-Math.max(0,a), Math.max(0,-b)-Math.max(0,-a)]; };   // [401, 409]
      V.forEach(x => {
        if(x.v!=null){ const [du, av] = bouger(x.v); E.push({ date:x.date, ts:x.ts, journal:"AC", num:p.num, label:x.t+", "+qui, pid:p.id, sorte:"achat", ht:x.v-x.tva, tva:x.tva, lines:plein([D(x.c,x.l,x.v-x.tva), D("4452","TVA récupérable",x.tva), C("401",qui,du), D("409",qui,av)]) }); }
        else { const [du, av] = bouger(-x.p), a = tiers(x.m); E.push({ date:x.date, ts:x.ts, journal:jrn(a), num:p.num+"/R"+x.id, label:x.t+", "+qui, pid:p.id, lines:plein([C("401",qui,du), D("409",qui,av), C(a, x.m||"Espèces", x.p)]) }); }
      });
    });
  }

  /* ================== DÉPENSES ET CAISSE ================== */
  function depenses(E){
    const lie = ACH.liees();
    (S.expenses||[]).forEach(e => { const a = n0(e.amount); if(!a) return; const l = lie.get(e.id), c = tiers(e.method), L = [];
      if(l){ L.push(D("6015","Frais sur achats",l.m-l.tva), D("4452","TVA récupérable",l.tva)); }
      L.push(D(CHARGES[e.category]||"6588", e.label||e.category||"", l ? a-l.m : a), C(c, e.method||"Espèces", a));
      E.push({ date:j10(e.date), ts:e.ts||"", journal:jrn(c), num:"DEP"+e.id, label:e.label||"", sorte:l&&l.tva?"achat":"", ht:l?l.m-l.tva:0, tva:l?l.tva:0, lines:plein(L) }); });
  }
  function caisse(E){
    (S.cashMoves||[]).forEach(m => { const a = n0(m.amount); if(!a) return;
      E.push({ date:j10(m.date), ts:m.ts||"", journal:"CA", num:(m.kind==="deposit"?"VB":"AP")+m.id, label:(m.kind==="deposit"?"Versement en banque":"Apport en caisse")+(m.label?", "+m.label:""),
        lines:plein(m.kind==="deposit" ? [D("521","Banque",a), C("571","Caisse",a)] : [D("571","Caisse",a), C(m.from||"462",nom(m.from||"462"),a)]) }); });
    // ouverture et clôture du tiroir : le compte 571 suit les espèces vraiment comptées
    const SS = (S.cashSessions||[]).filter(s => s.openedAt).slice().sort((a, b) => String(a.openedAt)<String(b.openedAt)?-1:1); if(!SS.length) return;
    const t = x => String(x||"").replace("T"," "), M = E.flatMap(e => e.lines.filter(l => l.account==="571").map(l => [e.journal==="AN" ? e.date+" 00:00" : t(e.ts)||e.date+" 12:00", l.debit-l.credit])).sort((a, b) => a[0]<b[0]?-1:1);
    let i = 0, sol = 0; const avancer = x => { while(i<M.length && M[i][0]<t(x)) sol += M[i++][1]; };
    SS.forEach((s, k) => { avancer(s.openedAt); const f = n0(s.openingFloatSnap!=null ? s.openingFloatSnap : s.openingFloat), e = f-sol; sol = f;
      const neuf = !k && e>0; if(e) E.push({ date:j10(s.openedAt), ts:s.openedAt, journal:"CA", num:"FC"+s.id, label:neuf ? "Fonds de caisse de départ" : "Espèces sorties ou ajoutées entre deux caisses", lines:plein([D("571","Caisse",e), C(neuf?"462":"585", neuf?"Associés":"Virements de fonds", e)]) });
      if(s.closedAt && s.countedAmount!=null && n0(s.gap)){ const g = n0(s.gap); sol += g;
        E.push({ date:j10(s.closedAt), ts:s.closedAt, journal:"CA", num:"EC"+s.id, label:g>0?"Excédent de caisse":"Manquant de caisse", lines:plein([D("571","Caisse",g), C(g>0?"7588":"6588", g>0?"Excédent de caisse":"Manquant de caisse", g)]) }); } });
  }

  /* ================== STOCK ================== */
  const DEPART = { ouverture:1, creation:1, import:1, inventaire:1 };
  /* coût moyen d'un produit à la fin d'un jour, d'après son historique ; un coût d'abord inconnu vaut le premier coût connu */
  /* avec ts : coût au moment ts, avant les réceptions d'achat arrivées plus tard le même jour */
  function coutAu(p, jour, ts){ let c = n0(p.cost); const H = p.history||[]; for(let i = H.length-1; i>=0; i--){ if(j10(H[i].ts)<=jour && !(ts && H[i].src && String(H[i].ts)>String(ts))) break; (H[i].ch||[]).forEach(x => { if(x[0]==="cost" && n0(x[1])>0) c = n0(x[1]); }); } return c; }
  /* valeur du stock à plusieurs dates (croissantes) : quantité du jour − mouvements postérieurs */
  function valeurs(jours){
    const par = new Map(); (S.stockMoves||[]).forEach(m => { let L = par.get(m.productId); if(!L) par.set(m.productId, L = []); L.push(m); });
    const V = jours.map(() => 0);
    (S.products||[]).forEach(p => { const L = (par.get(p.id)||[]).slice().sort((a, b) => j10(a.date)<j10(b.date)?-1:1); let q = n0(p.stock), k = L.length-1;
      for(let i = jours.length-1; i>=0; i--){ while(k>=0 && j10(L[k].date)>jours[i]) q -= n0(L[k--].qty); if(q) V[i] += q*coutAu(p, jours[i]); } });
    return V.map(r0);
  }
  /* marchandise présente avant le premier achat ou la première vente : apportée au départ, ce n'est pas un bénéfice */
  function stockDepart(){
    const J = new Map(), vus = new Set(), P = new Map((S.products||[]).map(p => [p.id, p]));
    (S.stockMoves||[]).slice().sort((a, b) => String(a.ts||a.date)<String(b.ts||b.date)?-1:String(a.ts||a.date)>String(b.ts||b.date)?1:a.id-b.id).forEach(m => { const p = P.get(m.productId); if(!p || vus.has(p.id)) return;
      if(!DEPART[m.type]){ if(!/^(transfert|lot|rangement|comptage|enquete)$/.test(m.type)) vus.add(p.id); return; } const d = j10(m.date); J.set(d, (J.get(d)||0)+n0(m.qty)*coutAu(p, d, m.ts)); });
    return J;
  }
  /* frais déjà payés pour de la marchandise pas encore arrivée */
  function enRoute(jour){ return r0((S.purchases||[]).reduce((t, p) => { const F = ACH.frais(p); if(!F.length) return t; const A = arrivees(p).filter(a => a.date<=jour), part = A.length ? A[A.length-1].part : 0; if(part>=1) return t;
      return t+(1-part)*F.reduce((a, f) => { const e = f.expenseId!=null && ACH.depenseVive(f.expenseId); return a+(j10((e&&e.date)||f.date||p.date)<=jour ? n0(f.amount)-n0(f.tva) : 0); }, 0); }, 0)); }
  function stock(E, H){
    const dep = depart(), a311 = dep && dep.lines.some(l => l.a==="311") ? dep.date : "", J = [];
    stockDepart().forEach((v, d) => { v = r0(v); if(v>0 && d<=H && !(a311 && d<=a311)) J.push({ date:d, ts:d+" 00:00", journal:"ST", num:"STOCK", label:"Stock de départ", lines:[D("311","Stock de départ",v), C("101","Apport en marchandises",v)] }); });
    J.forEach(e => E.push(e));
    let d0 = ""; (S.stockMoves||[]).forEach(m => { const d = j10(m.date); if(d && (!d0 || d<d0)) d0 = d; }); (S.purchases||[]).forEach(p => { const d = j10(p.date); if(d && (!d0 || d<d0)) d0 = d; }); E.forEach(e => e.lines.forEach(l => { if((l.account==="311"||l.account==="38") && (!d0 || e.date<d0)) d0 = e.date; }));
    if(!d0 || d0>H) return;
    const jours = []; for(let f = finMois(d0); f<H; f = finMois(plus1(f))) jours.push(f); jours.push(H);
    const V = valeurs(jours), mv = { "311":[], "38":[] }; E.forEach(e => e.lines.forEach(l => { if(mv[l.account]) mv[l.account].push([e.date, l.debit-l.credit]); }));
    let s = 0, r = 0, av = ""; jours.forEach((f, i) => { const entre = k => mv[k].reduce((a, x) => a+(x[0]>av && x[0]<=f ? x[1] : 0), 0), R = enRoute(f); s += entre("311"); r += entre("38"); const a = V[i]-s, b = R-r; s = V[i]; r = R; av = f;
      if(a || b) E.push({ date:f, ts:f+" 23:59", journal:"ST", num:"VAR-"+f.slice(0,7), label:"Variation de stock", lines:plein([D("311","Valeur du stock",a), D("38","Frais sur marchandise en route",b), C("6031","Variation de stock",a+b)]) }); });
  }

  /* ================== ÉCRITURES ================== */
  const cumul = (E, au, dès) => { const B = {}; E.forEach(e => { if((au && e.date>au) || (dès && e.date<dès)) return; e.lines.forEach(l => { const b = B[l.account] = B[l.account]||[0,0]; b[0] += l.debit; b[1] += l.credit; }); }); return B; };
  const sol = (B, a) => B[a] ? B[a][0]-B[a][1] : 0;
  const ordre = { AN:0, VE:1, AC:2, CA:3, BQ:4, MM:5, OD:6, ST:7 };
  const trier = E => E.sort((a, b) => a.date<b.date ? -1 : a.date>b.date ? 1 : (ordre[a.journal]-ordre[b.journal]) || (String(a.ts)<String(b.ts) ? -1 : String(a.ts)>String(b.ts) ? 1 : 0));
  /* fin de mois close : la TVA du mois passe en TVA due ou en crédit à reporter */
  function liquider(E, f){
    const B = cumul(E, f), col = -sol(B,"4431"), ded = sol(B,"4452")+sol(B,"4454"), rep = sol(B,"4449"), net = col-ded-rep; if(!col && !ded) return null;
    const e = { date:f, ts:f+" 23:59", journal:"OD", num:"TVA-"+f.slice(0,7), label:"Déclaration de TVA de "+monthLabelFr(f.slice(0,7)), sorte:"liquidation", lines:plein([D("4431","TVA facturée",col), C("4452","TVA récupérable",sol(B,"4452")), C("4454","TVA récupérable",sol(B,"4454")), C("4449","Crédit reporté",rep), ...(net>=0 ? [C("4441","TVA à payer",net)] : [D("4449","Crédit à reporter",-net)])]) };
    E.push(e); return [f, col, sol(B,"4452"), sol(B,"4454"), rep];
  }
  /* la déclaration d'un mois clos ne bouge plus : un changement ultérieur ira dans la prochaine */
  function liquidee(E, [f, col, d1, d2, rep]){ const X = []; [["4431",-col],["4452",d1],["4454",d2],["4449",rep]].forEach(([a, v]) => { if(v) X.push({ date:f, lines:[D(a,"",v)] }); }); const n = X.length && liquider(X, f); if(n) E.push(X[X.length-1]); }
  /* soldes figés à la clôture : ce qui a changé depuis est reporté au lendemain */
  function figer(E, c){
    const B = cumul(E, c.to), L = []; new Set([...Object.keys(B), ...Object.keys(c.bal)]).forEach(a => { const v = (c.bal[a] ? c.bal[a][0]-c.bal[a][1] : 0)-sol(B, a); if(v) L.push([a, v]); });
    if(!L.length) return; changes.add(c.to); L.sort((a, b) => a[0]<b[0]?-1:1);
    const t = "Changement après la clôture du "+frDate(c.to);
    E.push({ date:c.to, ts:c.to+" 23:59", journal:"OD", num:"FIGE-"+c.to.slice(0,7), label:"Solde figé à la clôture", sorte:"fige", lines:L.map(([a, v]) => D(a, "Solde figé", v)) },
      { date:plus1(c.to), ts:plus1(c.to)+" 00:00", journal:"OD", num:"REG-"+c.to.slice(0,7), label:t, sorte:"fige", lines:L.map(([a, v]) => C(a, t, v)) });
  }
  /* mémoire le temps d'un affichage : vidée dès que le code en cours rend la main */
  let mem = new Map(), prevu = false; const changes = new Set();
  function construire(H){
    if(mem.has(H)) return mem.get(H);
    const E = [];
    od().forEach(e => E.push({ date:e.date, ts:e.ts||"", journal:e.kind==="depart"?"AN":"OD", num:(e.kind==="depart"?"DEPART":"OD")+(e.kind==="depart"?"":e.id), label:e.label||"", odId:e.id, sorte:e.modele==="tvacharge"?"achat":"", ht:0, tva:e.modele==="tvacharge" ? e.lines.reduce((a, l) => a+(l.a==="4454" ? n0(l.d)-n0(l.c) : 0), 0) : 0, lines:plein(e.lines.map(l => D(l.a, l.l||e.label||"", n0(l.d)-n0(l.c)))) }));
    ventes(E); achats(E); depenses(E); caisse(E); stock(E, H);
    let G = E.filter(e => e.date && e.date<=H && e.lines.length);
    clotures().filter(c => c.to<=H).forEach(c => { (c.tva||[]).forEach(t => liquidee(G, t)); figer(G, c); });
    G = trier(G.filter(e => e.date<=H)); mem.set(H, G);
    if(!prevu){ prevu = true; queueMicrotask(() => { mem = new Map(); prevu = false; }); }
    return G;
  }
  const horizon = to => to && to<today() ? to : today();
  const ecritures = (from, to) => construire(horizon(to)).filter(e => (!from || e.date>=from) && (!to || e.date<=to));
  /* première opération, la situation de départ mise à part */
  const debut = () => { const E = construire(today()), e = E.find(x => x.journal!=="AN"); return e ? e.date : E.length ? plus1(E[0].date) : today(); };

  /* ================== ÉTATS ================== */
  /* soldes d'ouverture d'une période : les charges et produits des années d'avant sont dans le report à nouveau */
  function ouverture(from){ const B = {}; if(!from) return B; const an = from.slice(0,4)+"-01-01"; construire(horizon("")).forEach(e => { if(e.date>=from) return; e.lines.forEach(l => { const g = /^[678]/.test(l.account), a = g && e.date<an ? "12" : l.account, b = B[a] = B[a]||[0,0]; b[0] += l.debit; b[1] += l.credit; }); }); return B; }
  function balance(from, to){
    const O = ouverture(from), M = cumul(ecritures(from, to)), L = [...new Set([...Object.keys(O), ...Object.keys(M)])].sort().map(a => { const o = sol(O, a), m = M[a]||[0,0]; return { a, nom:nom(a), o, d:m[0], c:m[1], s:o+m[0]-m[1] }; }).filter(x => x.o || x.d || x.c);
    return { L, d:L.reduce((t, x) => t+x.d, 0), c:L.reduce((t, x) => t+x.c, 0), o:L.reduce((t, x) => t+x.o, 0), s:L.reduce((t, x) => t+x.s, 0) };
  }
  const soldes = au => { const B = cumul(construire(horizon(au))), r = {}; Object.keys(B).forEach(a => { r[a] = sol(B, a); }); return r; };
  function resultat(from, to){
    const B = cumul(ecritures(from, to)), ch = [], pr = []; Object.keys(B).sort().forEach(a => { const v = sol(B, a); if(!v) return; if(/^7/.test(a)) pr.push([a, nom(a), -v]); else if(/^[68]/.test(a)) ch.push([a, nom(a), v]); });
    const g = (L, f) => L.filter(x => f(x[0])).reduce((t, x) => t+x[2], 0), ventes = g(pr, a => a==="701"), achatsNets = g(ch, a => /^60(1|3)/.test(a)||a==="6015");
    return { pr, ch, ventes, achatsNets, marge:ventes-achatsNets, produits:g(pr, () => 1), charges:g(ch, () => 1), net:g(pr, () => 1)-g(ch, () => 1), autresCh:ch.filter(x => !/^60(1|3)/.test(x[0])), autresPr:pr.filter(x => x[0]!=="701") };
  }
  /* Bilan à une date. Chaque compte va du côté de son solde : les deux totaux sont égaux parce que chaque écriture l'est. */
  function bilan(au){
    const H = horizon(au), E = construire(H), an = H.slice(0,4)+"-01-01", A = {}, P = {}, B = {}; let res = 0, ran = 0;
    E.forEach(e => e.lines.forEach(l => { const v = l.debit-l.credit; if(/^[678]/.test(l.account)){ if(e.date<an) ran -= v; else res -= v; } else B[l.account] = (B[l.account]||0)+v; }));
    const met = (v, a, p) => { if(v>0) A[a] = (A[a]||0)+v; else if(v<0) P[p] = (P[p]||0)-v; }; let etat = 0, immo = 0;
    Object.keys(B).forEach(a => { const v = B[a]; if(/^44/.test(a)) etat += v; else if(/^2/.test(a)) immo += v; else if(/^10/.test(a)) P["Capital"] = (P["Capital"]||0)-v; else if(/^12/.test(a)) ran -= v; else if(/^1/.test(a)) met(v, "Autres créances", "Emprunts"); else if(a==="38") met(v, "Frais sur marchandise en route", "Frais sur marchandise en route");
      else if(/^3/.test(a)) met(v, "Stocks de marchandises", "Stocks de marchandises"); else if(a==="411") met(v, "Clients", "Clients"); else if(a==="4191") met(v, "Clients, avances", "Clients, avances et avoirs"); else if(a==="409") met(v, "Avances aux fournisseurs", "Avances aux fournisseurs"); else if(a==="401") met(v, "Fournisseurs", "Fournisseurs");
      else if(a==="462") met(v, "Associés, comptes courants", "Associés, comptes courants"); else if(/^4/.test(a)) met(v, "Autres créances", "Autres dettes"); else met(v, nom(a), nom(a)+" à découvert"); });
    met(immo, "Matériel et équipements", "Matériel et équipements"); met(etat, "État (TVA et impôts à récupérer)", "État (TVA et impôts à payer)");
    P["Report à nouveau"] = ran; P["Résultat de l'exercice"] = res;
    const OA = ["Matériel et équipements","Stocks de marchandises","Frais sur marchandise en route","Clients","Avances aux fournisseurs","État (TVA et impôts à récupérer)"], OP = ["Capital","Report à nouveau","Résultat de l'exercice","Associés, comptes courants","Emprunts","Fournisseurs","Clients, avances et avoirs","État (TVA et impôts à payer)"];
    const rg = (O, k) => { const i = O.indexOf(k); return i<0 ? 99 : i; }, tri = (O, M) => Object.keys(M).filter(k => M[k] || k==="Résultat de l'exercice").sort((a, b) => rg(O,a)-rg(O,b)).map(k => [k, M[k]]);
    const a = tri(OA, A), p = tri(OP, P), t = L => L.reduce((s, x) => s+x[1], 0);
    return { au:H, actif:a, passif:p, totalActif:t(a), totalPassif:t(p), resultat:res };
  }
  /* TVA d'une période, tirée des mêmes écritures que le reste */
  function tva(from, to){
    const r = { baseHT:0, collectee:0, ventesExo:0, deductible:0, achatsHT:0, report:0 };
    ecritures(from, to).forEach(e => { if(e.sorte==="vente"){ if(e.exo) r.ventesExo += e.ht; else { r.baseHT += e.ht; r.collectee += e.tva; } } else if(e.sorte==="achat"){ r.deductible += e.tva; if(e.tva) r.achatsHT += e.ht; }
      else if(e.sorte==="fige") e.lines.forEach(l => { const v = l.debit-l.credit; if(l.account==="4431") r.collectee -= v; else if(l.account==="4452" || l.account==="4454") r.deductible += v; else if(l.account==="701" && tvaRate()>0) r.baseHT -= v; else if(tvaRate()>0 && /^60(1|15)$/.test(l.account)) r.achatsHT += v; }); });
    if(from) r.report = credit(from);
    r.aPayer = r.collectee-r.deductible-r.report; return r;
  }
  /* crédit de TVA qui reste au début d'une période : celui de la dernière déclaration close, puis mois par mois */
  function credit(from){
    const c = closJusqua()<from ? closJusqua() : "", O = ouverture(c ? plus1(c) : ""), E = construire(horizon("")), M = new Map(); let k = c ? Math.max(0, sol(O, "4449")) : 0;
    if(closJusqua()>=from) return Math.max(0, sol(ouverture(from), "4449"));
    E.forEach(e => { if(e.date<=c || e.date>=from || e.sorte==="liquidation") return; e.lines.forEach(l => { if(/^44(31|52|54|49)$/.test(l.account)){ const m = e.date.slice(0,7); M.set(m, (M.get(m)||0)+l.debit-l.credit); } }); });
    [...M.keys()].sort().forEach(m => { k = Math.max(0, k+M.get(m)); }); return k;
  }
  /* pertes et écarts d'inventaire de la période, au coût du jour : déjà compris dans la variation de stock */
  function pertes(from, to){ const P = new Map((S.products||[]).map(p => [p.id, p])), dep = new Set(), r = { perte:0, inventaire:0 }, debutP = new Map();
    (S.stockMoves||[]).slice().sort((a, b) => a.id-b.id).forEach(m => { const p = P.get(m.productId); if(!p || !n0(m.qty) || m.type==="rangement") return; if(!debutP.has(p.id) && DEPART[m.type]){ dep.add(m.id); return; } debutP.set(p.id, 1); if(dep.has(m.id)) return; const d = j10(m.date); if((from && d<from) || (to && d>to)) return; if(m.type==="perte") r.perte -= n0(m.qty)*coutAu(p, d); else if(m.type==="inventaire") r.inventaire -= n0(m.qty)*coutAu(p, d); });
    return { perte:r0(r.perte), inventaire:r0(r.inventaire) }; }

  /* ================== CLÔTURE ================== */
  const moisPret = () => { const d = closJusqua(), f = d ? finMois(plus1(d)) : finMois(debut()); return f<today() ? f : ""; };
  function clore(to){
    if(!to || to>=today() || finMois(to)!==to) return { ko:"Seul un mois terminé peut être clos" }; if(closJusqua()>=to) return { ko:"Cette période est déjà close" };
    let c; for(let f = closJusqua() ? finMois(plus1(closJusqua())) : finMois(debut()); f<=to; f = finMois(plus1(f))) c = clore1(f);      // un mois à la fois : chacun garde ses chiffres
    return { c };
  }
  function clore1(to){
    const c = { id:nid(), kind:"cloture", to, ts:now(), by:(me()||{}).name||"", bal:{}, tva:[] }, G = construire(to).slice(), t = liquider(G, to); if(t) c.tva.push(t);
    const B = cumul(G, to); Object.keys(B).forEach(a => { const v = sol(B, a); if(v) c.bal[a] = v>0 ? [v,0] : [0,-v]; });
    S.ecritures = (S.ecritures||[]).concat([c]); mem = new Map(); return c;
  }
  function rouvrir(motif){ const L = clotures(), c = L[L.length-1]; if(!c) return null; c.off = { ts:now(), by:(me()||{}).name||"", motif }; mem = new Map(); return c; }
  const ecarts = () => { changes.clear(); mem = new Map(); construire(today()); return [...changes].sort(); };
  /* une écriture ajoutée à la main : équilibrée, hors période close, jamais sur la caisse (elle passe par l'écran Caisse) */
  function verifierOD(x){ const L = (x.lines||[]).filter(l => n0(l.d) || n0(l.c)), d = L.reduce((a, l) => a+n0(l.d), 0), c = L.reduce((a, l) => a+n0(l.c), 0);
    if(!x.date || x.date>today()) return "Indiquez une date, au plus tard aujourd'hui"; if(x.date<=closJusqua()) return "Le mois de cette date est clos : choisissez une date après le "+frDate(closJusqua());
    if(!String(x.label||"").trim()) return "Indiquez à quoi correspond cette écriture"; if(L.length<2) return "Il faut au moins deux lignes"; if(L.some(l => !/^\d{2,8}$/.test(l.a||""))) return "Choisissez un compte sur chaque ligne"; if(L.some(l => n0(l.d)<0 || n0(l.c)<0 || (n0(l.d) && n0(l.c)))) return "Chaque ligne porte un débit ou un crédit, positif";
    if(d!==c) return "Débit "+fmt(d)+" et crédit "+fmt(c)+" : il manque "+fmt(Math.abs(d-c)); if(x.kind!=="depart" && L.some(l => l.a==="571")) return "Les espèces passent par l'écran Caisse, pour que le tiroir reste juste"; return ""; }
  function ajouter(x){ const ko = verifierOD(x); if(ko) return { ko }; const e = { id:nid(), kind:x.kind||"od", date:x.date, ts:now(), by:(me()||{}).name||"", label:String(x.label).trim(), lines:x.lines.filter(l => n0(l.d) || n0(l.c)).map(l => ({ a:l.a, l:l.l||"", d:r0(n0(l.d)), c:r0(n0(l.c)) })), ...(x.modele?{ modele:x.modele }:{}) }; S.ecritures = (S.ecritures||[]).concat([e]); mem = new Map(); return { e }; }
  function inverser(id, motif){ const o = (S.ecritures||[]).find(e => e.id===id); if(!o || o.kind==="cloture" || o.reversalOf!=null || S.ecritures.some(e => e.reversalOf===id)) return null;
    const e = { id:nid(), kind:"od", date:o.date>closJusqua() ? o.date : today(), ts:now(), by:(me()||{}).name||"", label:"Annulation : "+o.label, lines:o.lines.map(l => ({ a:l.a, l:l.l, d:l.c, c:l.d })), reversalOf:id, motif, ...(o.modele?{ modele:o.modele }:{}) }; S.ecritures = S.ecritures.concat([e]); mem = new Map(); return e; }
  /* règlement d'un fournisseur */
  function regler(p, x){ const a = r0(n0(x.amount)); if(!(a>0)) return { ko:"Indiquez le montant" }; if(!x.date || x.date>today()) return { ko:"La date ne peut pas être dans le futur" }; if(x.date<=closJusqua()) return { ko:"Ce mois est clos : choisissez une date après le "+frDate(closJusqua()) };
    const d = dette(p), max = d.total-d.paye; if(a>max) return { ko:"Il reste au plus "+fmt(Math.max(0,max))+" à régler sur cet achat" };
    const r = { id:nid(), date:x.date, ts:x.date===today() ? now() : x.date+" 12:00", amount:a, method:x.method||"Virement bancaire", by:(me()||{}).name||"", ...(x.ref?{ ref:x.ref }:{}), ...(x.bil?{ bil:x.bil }:{}) }; p.pays = (p.pays||[]).concat([r]); mem = new Map(); return { r }; }
  function annulerReglement(p, id, motif){ const r = regles(p).find(x => x.id===id); if(!r || r.reversalOf!=null || regles(p).some(x => x.reversalOf===id)) return null; const e = { id:nid(), date:today(), ts:now(), amount:-r.amount, method:r.method, by:(me()||{}).name||"", reversalOf:id, motif, ...BIL.inverse(r) }; p.pays = p.pays.concat([e]); mem = new Map(); return e; }

  return { COMPTES, JOURNAUX, nom, ecritures, balance, resultat, bilan, tva, soldes, pertes, dette, paye, arrivees, clotures, closJusqua, moisPret, clore, rouvrir, ecarts, verifierOD, ajouter, inverser, regler, annulerReglement, depart, debut, finMois, plus1, valeurs, tiers, oublier:() => { mem = new Map(); } };
})();
