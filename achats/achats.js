/* ============================================================
   DISTRIVIA Gestion — Achats (chantier 16)
   Le coût d'un produit devient son coût RENDU : prix du fournisseur + sa part de transport, de douane et d'autres frais.
   Un achat peut arriver en plusieurs fois : chaque réception est gardée, le reste demeure attendu.

   Données ajoutées à un achat (S.purchases) — les anciens achats n'en ont pas et gardent leur sens :
   - fees     : [{ id, type, label, amount, tva, base, parts, payee, ref, date, ts, by, expenseId }]
                amount = montant payé ; tva = part récupérable, qui n'entre pas dans le coût ; expenseId = sortie de caisse déjà notée ;
   - receipts : [{ id, date, ts, by, wh, ref, scanned, lines:[{ k, productId, qty, unit, b, prev }], void }]
                la quantité reçue se déduit TOUJOURS des réceptions : la ligne commandée n'est jamais réécrite par une réception ;
                unit = coût rendu compté dans le stock ; b = stock déjà chiffré juste avant ;
   - lines[].k clé stable de la ligne ; vol (m³) et kg : totaux de la ligne, pour répartir un fret ;
   - tvaMode "ttc" : les prix du fournisseur contiennent la TVA, elle est retirée du coût ; tvaRate : taux du jour ;
   - eta      : arrivée prévue ; closed : { ts, by, billed, cut } le reste n'arrivera pas ;
   - amount   = marchandise + tous les frais, comme avant (« rendu Dakar »).

   Coût moyen du produit : à chaque réception, moyenne pondérée. Un frais ajouté APRÈS la réception corrige le coût comme s'il
   avait été connu dès le départ (valoriser) : la correction s'atténue avec les réceptions suivantes, et ne s'applique jamais
   par-dessus un coût changé à la main depuis.
   Chargé AVANT le script principal : rien n'est lu dans l'application au chargement, seulement à l'appel.
   ============================================================ */
const ACH = (function(){
  "use strict";
  const TYPES = [["transport","Transport"],["douane","Douane et transit"],["manutention","Manutention"],["autre","Autre frais"],["remise","Remise du fournisseur"]];
  const BASES = [["valeur","Valeur"],["quantite","Quantité"],["volume","Volume"],["poids","Poids"],["main","À la main"]];
  const BASE_AIDE = { valeur:"Un produit deux fois plus cher porte deux fois plus de frais. Adapté à la douane.", quantite:"Chaque unité porte la même somme. À réserver aux produits comparables.",
    volume:"Selon la place prise dans le conteneur ou le camion. Adapté au fret maritime.", poids:"Selon le poids. Adapté au fret aérien.", main:"Vous donnez la part de chaque produit." };
  const ETAPES = ["Commandé","Payé acompte","En transit"], PARTIEL = "Reçu en partie", RECU = "Reçu";
  const COUL = { "Commandé":"#C9962B", "Payé acompte":"#1B3D63", "En transit":"#2D6A8E", [PARTIEL]:"#C4622D", [RECU]:"#2E6B3E" };
  const n0 = v => +v||0, r6 = x => Math.round(x*1e6)/1e6, pl = (n, s, p) => qn(n)+" "+(Math.abs(n)>=2 ? (p||s+"s") : s);
  const uid = c => c+Date.now().toString(36)+Math.random().toString(36).slice(2,7);
  const somme = (L, f) => L.reduce((a, x) => a+f(x), 0);
  const moi = () => (me() && me().name) || "";
  const voit = () => voitChiffre("cout"), gere = () => can("suppliers"), recoit = () => can("suppliers") || can("stock_receive");
  const parId = id => (S.purchases||[]).find(p => p.id===+id), fourn = p => (S.suppliers||[]).find(s => s.id===p.supplierId);
  const nomF = p => (fourn(p)||{}).name || "Fournisseur inconnu";
  const nomFrais = f => f.label || (TYPES.find(t => t[0]===f.type)||TYPES[3])[1];

  /* ================== CALCULS ================== */
  const lignes = p => p && Array.isArray(p.lines) ? p.lines : [], frais = p => p && Array.isArray(p.fees) ? p.fees : [];
  const cle = (l, i) => String(l.k!=null ? l.k : i+1);
  const receptions = p => (p && Array.isArray(p.receipts) ? p.receipts : []).filter(r => !r.void);
  /* achat reçu avant ce chantier : une seule réception, sans détail */
  const ancien = p => !!p.stockApplied && !receptions(p).length || receptions(p).some(r => r.leg);
  /* quantité reçue, par ligne */
  function recu(p){
    const q = {}, R = receptions(p);
    if(!R.length && p.stockApplied){ lignes(p).forEach((l, i) => { q[cle(l,i)] = l.rcvQty!=null ? n0(l.rcvQty) : n0(l.qty); }); return q; }
    R.forEach(r => (r.lines||[]).forEach(x => { q[x.k] = (q[x.k]||0)+n0(x.qty); }));
    return q;
  }
  const ouvert = p => !p.stockApplied && !p.closed && p.status!==RECU;
  /* ce qui doit encore arriver : [{ l, k, qty, recu, reste }] */
  function attendu(p){ const q = recu(p), fini = !ouvert(p); return lignes(p).map((l, i) => { const k = cle(l,i), r = q[k]||0; return { l, k, qty:n0(l.qty), recu:r, reste:fini ? 0 : Math.max(0, n0(l.qty)-r) }; }); }
  const resteTotal = p => somme(attendu(p), x => x.reste);
  function avancement(p){ const A = attendu(p), t = somme(A, x => x.qty); return t ? Math.min(100, Math.round(somme(A, x => Math.min(x.qty, x.recu))/t*100)) : (p.status===RECU ? 100 : 0); }

  const fraisTotal = p => somme(frais(p), f => n0(f.amount)), fraisTVA = p => somme(frais(p), f => n0(f.tva));
  const biens = p => n0(p.amount)-fraisTotal(p);
  const valeurLigne = l => Math.round(n0(l.qty)*n0(l.cost));
  const tauxTVA = p => n0(p.tvaRate!=null ? p.tvaRate : tvaRate());
  const horsTVA = p => p.tvaMode==="ttc" ? 1/(1+tauxTVA(p)/100) : 1;
  /* quantité payée au fournisseur : le manque d'un achat clos n'est payé que s'il est facturé */
  const payee = (p, l, r) => ancien(p) ? r : p.closed && !p.closed.billed ? Math.min(r, n0(l.qty)) : n0(l.qty);
  /* Coût rendu de chaque ligne : ce qui est payé (hors TVA récupérable) ÷ ce qui est arrivé, ou doit arriver */
  function couts(p){
    const q = recu(p), fini = !!p.closed || !!p.stockApplied, h = horsTVA(p);
    const C = lignes(p).map((l, i) => { const k = cle(l,i), r = q[k]||0, Q = fini ? r : Math.max(n0(l.qty), r), pay = payee(p, l, r);
      return { l, k, qty:n0(l.qty), recu:r, Q, biens:Q>0 ? pay*n0(l.cost)*h : 0, frais:0, parts:{}, perdu:Q>0 ? 0 : pay*n0(l.cost)*h }; });
    const avertis = [];
    frais(p).forEach(f => {
      const net = n0(f.amount)-n0(f.tva);
      let W = poidsLignes(C, f.base, f.parts);
      if(!W){ avertis.push(f); W = poidsLignes(C, "valeur") || poidsLignes(C, "quantite"); }
      if(!W) return;
      const t = somme(W, x => x);
      C.forEach((c, i) => { const x = net*W[i]/t; c.parts[f.id] = x; c.frais += x; });
    });
    // prix du fournisseur inconnu : on ne devine pas, le coût du produit ne bouge pas
    C.forEach(c => { c.uBiens = c.Q>0 ? c.biens/c.Q : 0; c.uFrais = c.Q>0 ? c.frais/c.Q : 0; c.unit = c.Q>0 && n0(c.l.cost)>0 ? r6(Math.max(0, c.uBiens+c.uFrais)) : 0; });
    C.avertis = avertis; return C;
  }
  /* clé de répartition ; null si elle ne peut pas servir (volume ou poids manquant, tout à zéro) */
  function poidsLignes(C, base, parts){
    const W = C.map(c => { if(!(c.Q>0)) return 0; const part = c.qty>0 ? c.Q/c.qty : 1;
      return base==="quantite" ? c.Q : base==="volume" ? n0(c.l.vol)*part : base==="poids" ? n0(c.l.kg)*part : base==="main" ? Math.max(0, n0((parts||{})[c.k])) : n0(c.l.cost)*c.Q; });
    if((base==="volume" || base==="poids") && C.some((c, i) => c.Q>0 && !(W[i]>0))) return null;
    return somme(W, x => x)>0 ? W : null;
  }
  /* écart d'un ancien achat entre le montant total (« fret et douane compris ») et ses lignes */
  function ecart(p){ if(!lignes(p).length || p.closed) return 0; const e = Math.round(biens(p)-somme(lignes(p), valeurLigne)); return Math.abs(e)>=1 ? e : 0; }
  /* marge hors TVA : prix de vente catalogue sans la TVA, moins le coût rendu (par unité de base) */
  function marge(prod, unit, pack){
    if(!prod || !(unit>0)) return null;
    const k = pack && packOf(prod, pack.id), ttc = k ? n0(k.price!=null ? k.price : n0(prod.price)*k.size)/k.size : n0(prod.price); if(!(ttc>0)) return null;
    const ht = ttc/(1+tvaRate()/100); return { ttc, ht, m:ht-unit, pct:Math.round((ht-unit)/ht*100) };
  }

  /* ================== STOCK ET COÛT MOYEN ================== */
  const arrondi = (prod, c) => { const k = packsOf(prod).length ? 1e6 : 100; return Math.round(Math.max(0, c)*k)/k; };
  function ecrireCout(prod, c, p, r){
    const a = n0(prod.cost), b = arrondi(prod, c); if(a===b) return false;
    prod.cost = b; prod.history = (prod.history||[]).concat([{ ts:now(), by:moi(), ch:[["cost", a, b]], src:p.num||"achat", ...(r ? { rcpId:r.id } : {}) }]).slice(-150); return true;
  }
  /* entrée en stock d'une ligne reçue, au coût rendu */
  function entrer(p, r, x, unit){
    const prod = S.products.find(y => y.id===x.productId); if(!prod) return 0;
    const prev = n0(prod.cost), avant = Math.max(0, n0(prod.stock));
    x.prev = prev; x.b = prev>0 ? avant : 0; x.unit = unit;          // stock sans coût connu : il prend le coût qui arrive
    if(unit>0) ecrireCout(prod, (x.b*prev+x.qty*unit)/(x.b+x.qty), p, r);
    return LOT.suivi(prod) ? LOT.entrer(prod, x.qty, x.lots, "achat", p.num||"", nomF(p)+(r.ref ? " · bon "+r.ref : ""), r.wh, { rcpId:r.id })
      : stockMove(prod, x.qty, "achat", p.num||"", nomF(p)+(r.ref ? " · bon "+r.ref : ""), r.wh, { rcpId:r.id });
  }
  /* toutes les réceptions chiffrées, dans l'ordre où elles sont entrées */
  function journal(){ const J = []; (S.purchases||[]).forEach(p => receptions(p).forEach(r => (r.lines||[]).forEach((x, i) => J.push({ p, r, x, i })))); return J.sort((a, b) => String(a.r.ts).localeCompare(String(b.r.ts)) || (a.r===b.r ? a.i-b.i : String(a.r.id).localeCompare(String(b.r.id)))); }
  /* coût changé à la main depuis cette réception ? */
  function changeALaMain(prod, r){
    const H = prod.history||[], cout = h => !h.src && (h.ch||[]).some(c => c[0]==="cost"); let i = -1; H.forEach((h, j) => { if(h.rcpId===r.id) i = j; });
    return i>=0 ? H.slice(i+1).some(cout) : H.some(h => cout(h) && String(h.ts)>String(r.ts));
  }
  /* Remet le coût des produits d'accord avec l'achat (frais ajouté, prix corrigé, achat clos). Sans effet si rien n'a changé. */
  function valoriser(p){
    const R = receptions(p), res = { n:0, main:[] }; if(!R.length) return res;
    const C = {}; couts(p).forEach(c => { C[c.k] = c; }); let J = null;
    R.forEach(r => (r.lines||[]).forEach(x => {
      const nu = (C[x.k]||{}).unit||0; if(!(nu>0)) return;
      const ancienU = x.unit>0 ? x.unit : n0(x.prev), d = nu-ancienU, q = n0(x.qty); x.unit = nu; if(Math.abs(d)<1e-6 || !(q>0)) return;
      J = J || journal(); const suite = J.slice(J.findIndex(j => j.x===x)+1);
      let pid = x.productId, f = q/(n0(x.b)+q), vus = new Set();
      while(pid!=null && !vus.has(pid)){                               // la fiche, puis celle qui la remplace si l'unité a changé
        vus.add(pid); const prod = S.products.find(y => y.id===pid); if(!prod) break;
        if(changeALaMain(prod, r)){ if(!res.main.includes(prod.name)) res.main.push(prod.name); break; }
        suite.forEach(j => { if(j.x.productId===pid && j.x.unit>0) f *= n0(j.x.b)/(n0(j.x.b)+n0(j.x.qty)); });
        if(ecrireCout(prod, n0(prod.cost)+d*f, p, r)) res.n++;
        const k = prod.replacedBy!=null && packOf(S.products.find(y => y.id===prod.replacedBy), prod.replacedPack); if(!k) break;
        f /= k.size; pid = prod.replacedBy;
      }
    }));
    return res;
  }
  /* statut déduit des réceptions ; ne lit rien d'autre que l'achat */
  function majEtat(p){
    if(!lignes(p).length || !Array.isArray(p.receipts)) return p;
    const R = receptions(p), q = recu({ ...p, stockApplied:false }), fini = R.length>0 && (!!p.closed || lignes(p).every((l, i) => (q[cle(l,i)]||0)>=n0(l.qty))) || R.some(r => r.leg);
    const mettre = (k, v) => { if(p[k]!==v) p[k] = v; };
    if(fini){ mettre("stockApplied", true); mettre("received", true); mettre("receivedAt", R.reduce((a, r) => String(r.date)>a ? String(r.date) : a, "")); mettre("status", RECU); }
    else { mettre("stockApplied", false); mettre("received", false); if(p.receivedAt) delete p.receivedAt; mettre("status", R.length ? PARTIEL : p.status===RECU || p.status===PARTIEL ? "En transit" : p.status); }
    return p;
  }
  /* après un chargement ou une fusion entre postes */
  function recaler(){ (S.purchases||[]).forEach(majEtat); }

  /* Réception (totale ou partielle). qtes : { clé de ligne : quantité en unités de base }, o.lots : { clé de ligne : [{ lot, exp, qty }] }. Renvoie le nombre d'unités entrées. */
  function receptionner(p, qtes, o){
    if(!p || p.stockApplied || p.closed) return 0; o = o||{};
    const L = attendu(p).filter(x => n0(qtes[x.k])>0 && S.products.some(y => y.id===x.l.productId)); if(!L.length) return 0;
    const r = { id:uid("r"), date:o.date||today(), ts:now(), by:moi(), etat:p.status, wh:o.wh||p.wh||warehouses()[0].id, lines:L.map(x => ({ k:x.k, productId:x.l.productId, qty:n0(qtes[x.k]), ...(o.lots && o.lots[x.k] && o.lots[x.k].length ? { lots:o.lots[x.k] } : {}) })) };
    if(o.ref) r.ref = o.ref; if(o.scanned) r.scanned = true;
    p.receipts = (p.receipts||[]).concat([r]);
    const C = {}; couts(p).forEach(c => { C[c.k] = c.unit; });
    const u = somme(r.lines, x => entrer(p, r, x, C[x.k]||0));
    majEtat(p); valoriser(p); return u;
  }
  const toutRecevoir = (p, o) => { const q = {}; attendu(p).forEach(x => { q[x.k] = x.reste; }); return receptionner(p, q, o); };

  /* achat reçu avant ce chantier : retrouve sa réception dans les mouvements de stock, pour pouvoir y ajouter des frais */
  function detailler(p){
    if(!p.stockApplied || receptions(p).length) return;
    const M = (S.stockMoves||[]).filter(m => m.type==="achat" && m.ref && m.ref===p.num), q = recu(p);
    const r = { id:uid("r"), leg:true, date:p.receivedAt||p.date||today(), ts:(M[0]&&M[0].ts)||(p.receivedAt||p.date||today())+" 00:00", by:(M[0]&&M[0].by)||p.by||"", wh:p.wh||"principal", lines:[] }; const pris = new Set();
    lignes(p).forEach((l, i) => { const k = cle(l,i); if(!(q[k]>0)) return;
      const m = M.find(m => m.productId===l.productId && !pris.has(m)); if(m) pris.add(m);
      const b = m ? somme(S.stockMoves.filter(y => y.productId===l.productId && y.id<m.id), y => n0(y.qty)) : Math.max(0, n0((S.products.find(y => y.id===l.productId)||{}).stock)-q[k]);
      r.lines.push({ k, productId:l.productId, qty:q[k], unit:n0(l.cost), b:Math.max(0, b) }); });
    if(r.lines.length) p.receipts = [r];
  }

  /* ================== FRAIS, CLÔTURE, ANNULATION ================== */
  function poserFrais(p, f){ detailler(p); const F = frais(p), i = F.findIndex(x => x.id===f.id), a = i>=0 ? n0(F[i].amount) : 0;
    p.fees = i>=0 ? F.map(x => x.id===f.id ? f : x) : F.concat([f]); p.amount = n0(p.amount)+(f.sansTotal ? 0 : n0(f.amount)-a); delete f.sansTotal; return valoriser(p); }
  function oterFrais(p, id){ detailler(p); const f = frais(p).find(x => x.id===id); if(!f) return valoriser(p); p.fees = p.fees.filter(x => x!==f); p.amount = n0(p.amount)-n0(f.amount); return valoriser(p); }
  function clore(p, billed){
    const manque = somme(attendu(p), x => Math.round(x.reste*n0(x.l.cost)));
    p.closed = { ts:now(), by:moi(), billed:!!billed, cut:billed ? 0 : manque }; p.amount = n0(p.amount)-p.closed.cut;
    const v = valoriser(p); majEtat(p); return v;
  }
  function rouvrir(p){ if(!p.closed) return; p.amount = n0(p.amount)+n0(p.closed.cut); delete p.closed; p.stockApplied = false; const v = valoriser(p); majEtat(p); return v; }
  /* pourquoi une réception ne peut pas être annulée ("" = possible) */
  function blocage(p, r){
    if(r.void) return "Cette réception est déjà annulée"; if(r.leg || p.closed) return p.closed ? "Rouvrez d'abord cet achat" : "Réception trop ancienne pour être annulée : corrigez par un inventaire";
    const J = journal(), part = {};
    for(const x of r.lines){ const prod = S.products.find(y => y.id===x.productId); if(!prod) return "Un produit de cette réception n'existe plus";
      if(prod.replacedBy!=null) return prod.name+" a changé d'unité depuis : corrigez par un inventaire";
      const i = J.findIndex(j => j.x===x); if(J.slice(i+1).some(j => j.r!==r && j.x.productId===x.productId)) return prod.name+" a été reçu de nouveau depuis : corrigez par un inventaire";
      part[x.productId] = (part[x.productId]||0)+n0(x.qty); if((stockByWh(prod)[r.wh]||0)<part[x.productId] || n0(prod.stock)<part[x.productId]) return "Une partie de "+prod.name+" est déjà sortie du stock : corrigez par un inventaire";
      if(LOT.connu(prod)){ const E = LOT.etat(prod), L = lotsRecus(x), l = L.find(y => (y.lot ? n0(((E.lots.find(z => z.id===y.lot)||{}).by||{})[r.wh]) : n0(E.sans[r.wh]))<y.qty); if(l) return l.lot ? "Une partie du lot "+l.lot+" ("+prod.name+") est déjà sortie du stock : corrigez par un inventaire" : prod.name+" : un lot a été noté depuis, corrigez par un inventaire"; } }
    return "";
  }
  /* ce qu'une ligne a fait entrer, lot par lot (« » = sans lot) */
  function lotsRecus(x){ const L = (x.lots||[]).map(y => ({ lot:y.lot, qty:n0(y.qty) })), s = n0(x.qty)-somme(L, y => y.qty); return s>0 ? L.concat([{ lot:"", qty:s }]) : L; }
  function annulerReception(p, r, motif){
    const main = [];
    r.lines.slice().reverse().forEach(x => { const prod = S.products.find(y => y.id===x.productId), q = n0(x.qty);
      if(x.unit>0){ if(changeALaMain(prod, r)) main.push(prod.name);
        else { const apres = arrondi(prod, (n0(x.b)*n0(x.prev)+q*x.unit)/(n0(x.b)+q)); ecrireCout(prod, Math.abs(apres-n0(prod.cost))<.02 || !(x.b>0) ? n0(x.prev) : (n0(prod.cost)*(x.b+q)-q*x.unit)/x.b, p, r); } }
      lotsRecus(x).forEach(y => stockMove(prod, -y.qty, "achat", p.num||"", "Réception annulée : "+motif, r.wh, { rcpId:r.id, ...(y.lot ? { lot:y.lot } : {}) })); });
    r.void = { ts:now(), by:moi(), motif }; majEtat(p); valoriser(p); return main;
  }

  /* ================== COMPTABILITÉ ================== */
  const depenseVive = id => { const e = (S.expenses||[]).find(x => x.id===id); return e && e.correctionOf==null && !S.expenses.some(x => x.correctionOf!=null && String(x.correctionOf)===String(id)) ? e : null; };
  /* sorties de caisse déjà comptées dans le coût des produits : dépense → { m, tva } (elles ne sont plus des charges à part) */
  function liees(){ const M = new Map(); (S.purchases||[]).forEach(p => frais(p).forEach(f => { if(f.expenseId==null || !depenseVive(f.expenseId)) return; const x = M.get(f.expenseId)||{ m:0, tva:0 }; x.m += n0(f.amount); x.tva += n0(f.tva); M.set(f.expenseId, x); })); return M; }
  const libres = () => { const L = []; (S.purchases||[]).forEach(p => frais(p).forEach(f => { if(f.expenseId==null || !depenseVive(f.expenseId)) L.push({ p, f, date:f.date||p.date }); })); return L; };
  /* écritures des frais encore dus ou réglés autrement que par une dépense de caisse */
  function ecritures(ok){
    return libres().filter(x => ok(x.date) && n0(x.f.amount)).map(({ p, f, date }) => { const a = n0(f.amount), t = n0(f.tva), net = a-t, s = a<0, D = (c, l, v) => ({ account:c, label:l, debit:s ? 0 : Math.abs(v), credit:s ? Math.abs(v) : 0 });
      const L = [D("601", s ? "Remise sur achats" : "Frais sur achats", net)]; if(t) L.push(D("445", "TVA déductible", t));
      L.push({ account:"401", label:f.payee || (s ? nomF(p) : nomFrais(f)), debit:s ? Math.abs(a) : 0, credit:s ? 0 : Math.abs(a) });
      return { date, journal:"AC", num:p.num, label:nomFrais(f)+" — achat "+p.num, lines:L }; });
  }
  /* TVA récupérable des frais sur une période : { tva, ht } ; une dépense de caisse liée compte à la date de la dépense */
  function tvaFrais(ok){ let tva = 0, ht = 0; (S.purchases||[]).forEach(p => frais(p).forEach(f => { const e = f.expenseId!=null && depenseVive(f.expenseId); if(ok((e && e.date) || f.date || p.date)){ tva += n0(f.tva); ht += n0(f.amount)-n0(f.tva); } })); return { tva, ht }; }
  /* TVA de la marchandise seule */
  function tvaBiens(p){ const m = biens(p); if(p.tvaMode==="ttc") return m-m*horsTVA(p); if(!p.tvaDeductible || !tvaRate()) return 0; return m-m/(1+tvaRate()/100); }

  /* ================== FUSION ENTRE POSTES ==================
     Même marchandise reçue au même moment sur deux postes : elle n'entre qu'une fois en stock. Deux réceptions différentes : les deux
     comptent, et le coût moyen les mélange toutes les deux. N'utilise que les états donnés (appelée par DistriviaMerge). */
  function garde(base, local, remote, merged){
    const out = [], idx = (s, k) => new Map(((s && s[k])||[]).map(x => [String(x.id), x])), B = idx(base,"purchases"), L = idx(local,"purchases"), Rm = idx(remote,"purchases"), touches = new Map(), retires = new Set();
    (merged.purchases||[]).forEach(p => {
      const b = B.get(String(p.id)), l = L.get(String(p.id)), r = Rm.get(String(p.id)); if(!b || !l || !r) return;
      if(n0(l.amount)!==n0(b.amount) && n0(r.amount)!==n0(b.amount)) p.amount = n0(r.amount)+n0(l.amount)-n0(b.amount);      // un frais ajouté de chaque côté
      if(!Array.isArray(p.receipts)) return;
      const ids = x => new Set((x.receipts||[]).map(y => y.id)), kb = ids(b), kr = ids(r), miens = p.receipts.filter(x => !x.void && !kb.has(x.id) && !kr.has(x.id)), autres = p.receipts.filter(x => !x.void && !kb.has(x.id) && kr.has(x.id));
      if(miens.length && autres.length){
        const trop = x => { const q = recu({ ...p, stockApplied:false }); return x.lines.some(y => { const i = lignes(p).findIndex((z, j) => cle(z,j)===y.k); return i>=0 && q[y.k]>n0(p.lines[i].qty) && autres.some(a => a.lines.some(z => z.k===y.k)); }); };
        miens.slice().reverse().forEach(x => { if(!trop(x)) return; p.receipts = p.receipts.filter(y => y!==x); retires.add(x.id); out.push({ kind:"recep", num:p.num, amount:somme(x.lines, y => n0(y.qty)), method:"", by:x.by||"", d:x.ts||"" }); });
      }
      majEtat(p);
      miens.filter(x => !retires.has(x.id)).forEach(x => x.lines.forEach(y => { (touches.get(y.productId) || touches.set(y.productId, []).get(y.productId)).push(y); }));
      p.receipts.length || delete p.receipts;
    });
    const Pb = idx(base,"products"), Pl = idx(local,"products"), Pr = idx(remote,"products"), enMoins = new Map();
    if(retires.size && Array.isArray(merged.stockMoves)){ const connus = new Set(((remote && remote.stockMoves)||[]).concat((base && base.stockMoves)||[]).map(m => String(m.id)));
      merged.stockMoves = merged.stockMoves.filter(m => { if(!m || connus.has(String(m.id)) || !retires.has(m.rcpId)) return true; enMoins.set(m.productId, (enMoins.get(m.productId)||0)+n0(m.qty)); return false; }); }
    (merged.products||[]).forEach(p => { const id = String(p.id), b = Pb.get(id), l = Pl.get(id), r = Pr.get(id); if(!b || !l || !r) return;
      if(enMoins.has(p.id)) p.stock = Math.max(0, n0(r.stock)+n0(l.stock)-n0(b.stock)-enMoins.get(p.id));
      const T = touches.get(p.id)||[]; if(!enMoins.has(p.id) && !(T.length && n0(r.cost)!==n0(b.cost))) return;
      if(retires.size) p.history = (p.history||[]).filter(h => !retires.has(h.rcpId));
      let c = n0(r.cost), q = Math.max(0, n0(r.stock));
      T.forEach(y => { y.prev = c; y.b = c>0 ? q : 0; if(y.unit>0) c = (y.b*c+y.qty*y.unit)/(y.b+y.qty); q += n0(y.qty); });
      p.cost = T.length ? arrondi(p, c) : r.cost; });
    // même changement de stock sur les deux postes (deux arrivées, ou deux ventes, de la même quantité) : égaux ne veut pas dire « le même ».
    // Les mouvements tranchent : ceux d'ici que l'autre poste ne connaît pas s'ajoutent. Un envoi rejoué, déjà reçu, n'ajoute rien.
    const connus = new Set(((remote && remote.stockMoves)||[]).concat((base && base.stockMoves)||[]).map(m => String(m.id))), ici = new Map();
    (merged.stockMoves||[]).forEach(m => { if(m && !connus.has(String(m.id))) ici.set(m.productId, (ici.get(m.productId)||0)+n0(m.qty)); });
    (merged.products||[]).forEach(p => { const id = String(p.id), b = Pb.get(id), l = Pl.get(id), r = Pr.get(id); if(b && l && r && n0(l.stock)===n0(r.stock) && n0(l.stock)!==n0(b.stock) && ici.get(p.id)) p.stock = Math.max(0, n0(r.stock)+ici.get(p.id)); });
    return out;
  }

  /* assistant intégré : un achat reçu en partie n'annonce plus que ce qui doit encore arriver */
  const pourAssistant = etat => ({ ...etat, purchases:(etat.purchases||[]).map(p => receptions(p).length && !p.stockApplied ? { ...p, lines:attendu(p).filter(x => x.reste>0).map(x => ({ ...x.l, qty:x.reste })) } : p) });

  /* changement d'unité d'un produit : les réceptions d'un achat encore ouvert suivent ses lignes */
  function changerUnite(p, pid, npid, k){ receptions(p).forEach(r => r.lines.forEach(x => { if(x.productId!==pid) return; x.productId = npid; x.qty *= k; if(x.b!=null) x.b *= k; (x.lots||[]).forEach(y => { y.qty *= k; }); ["unit","prev"].forEach(f => { if(x[f]!=null) x[f] = r6(x[f]/k); }); })); }

  return { TYPES, BASES, BASE_AIDE, ETAPES, PARTIEL, RECU, COUL, lignes, frais, cle, receptions, recu, ouvert, attendu, resteTotal, avancement, fraisTotal, fraisTVA, biens, valeurLigne, tauxTVA, horsTVA, couts, poidsLignes, ecart, marge,
    valoriser, majEtat, recaler, receptionner, toutRecevoir, detailler, poserFrais, oterFrais, clore, rouvrir, blocage, annulerReception, liees, depenseVive, ecritures, tvaFrais, tvaBiens, garde, pourAssistant, changerUnite,
    parId, fourn, nomF, nomFrais, uid, voit, gere, recoit, pl };
})();
window.ACH = ACH;
