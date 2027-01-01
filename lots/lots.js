/* DISTRIVIA Gestion — lots et dates de péremption : règles et calculs (aucun affichage ici).
   Un produit est suivi si p.track vaut « lot » (numéro seul) ou « date » (numéro et péremption). Sans ce réglage, rien ne change pour lui.
   La fiche d'un lot est dans p.lots : { id:numéro, exp, at, by, src, block:{why,by,at}, told:{client:date} }.
   Les quantités ne sont jamais écrites sur le lot : elles se déduisent des mouvements de stock, qui portent m.lot (et m.orderId pour une
   commande). Ce qui n'a pas de lot est « à identifier » : vendable, mais proposé en dernier. */
const LOT = (() => {
  const n0 = x => +x||0, ALERTE = 90, MINI = 30, JOUR = 864e5;
  const suivi = p => !!p && (p.track==="lot" || p.track==="date"), avecDate = p => !!p && p.track==="date";
  const connu = p => suivi(p) || !!(p && p.lots && p.lots.length);
  const norme = s => String(s||"").toUpperCase().replace(/\s+/g, "").replace(/[^0-9A-ZÀ-Þ._\/#+-]/g, "").slice(0, 40);
  const produit = id => (S.products||[]).find(p => String(p.id)===String(id));
  const fiche = (p, code) => (p.lots||[]).find(l => l.id===code);
  const reste = exp => exp ? Math.round((Date.parse(exp)-Date.parse(today()))/JOUR) : Infinity;      // jours avant péremption ; 0 = dernier jour bon
  const alerteDe = p => p.lotAlert===0 || +p.lotAlert>0 ? +p.lotAlert : ALERTE;
  /* durée de vie minimale au départ : celle du produit, ou celle que ce client exige si elle est plus longue */
  const miniDe = (p, c) => avecDate(p) ? Math.max(p.lotMin===0 || +p.lotMin>0 ? +p.lotMin : MINI, n0(c && c.lotMin)) : 0;
  const nom = l => /^EXP-\d{4}-\d\d-\d\d$/.test(l.id) ? "sans numéro" : l.id;
  const interdit = l => l.block ? "bloqué" : l.exp && reste(l.exp)<0 ? "périmé" : "";

  /* ================== SAISIE ================== */
  const iso = (a, m, j) => { const d = new Date(Date.UTC(a, m-1, j)); return a>=2000 && a<2100 && d.getUTCMonth()===m-1 && d.getUTCDate()===j ? d.toISOString().slice(0, 10) : null; };
  const finDeMois = (a, m) => m>=1 && m<=12 ? iso(a, m, new Date(Date.UTC(a, m, 0)).getUTCDate()) : null;
  /* « 06/2028 » vaut le dernier jour du mois, comme sur les cartons ; les chiffres seuls sont acceptés (062028, 15062028) */
  function lireDate(t){
    t = String(t||"").trim(); let m;
    if((m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(t))) return iso(+m[1], +m[2], +m[3]);
    if((m = /^(\d{1,2})[\/.\- ](\d{4}|\d\d)$/.exec(t) || /^(\d\d)(\d{4})$/.exec(t))) return finDeMois(m[2].length===2 ? 2000+ +m[2] : +m[2], +m[1]);
    if((m = /^(\d{1,2})[\/.\- ](\d{1,2})[\/.\- ](\d{4}|\d\d)$/.exec(t) || /^(\d\d)(\d\d)(\d{4})$/.exec(t))) return iso(m[3].length===2 ? 2000+ +m[3] : +m[3], +m[2], +m[1]);
    return null;
  }
  /* Code GS1 d'un carton : (01) produit, (17) péremption, (10) lot. Renvoie { gtin, lot, exp }, ou null si ce n'en est pas un. */
  const FIXES = { "00":18, "01":14, "02":14, "11":6, "12":6, "13":6, "15":6, "16":6, "17":6, "20":2 };
  function lireGS1(brut){
    let s = String(brut||"").replace(/^\][A-Za-z]\d/, "").replace(/^\x1d+/, "").trim(); const out = {};
    if(/^\(\d{2,4}\)/.test(s)){ const re = /\((\d{2,4})\)([^(]*)/g; let m; while((m = re.exec(s))) out[m[1]] = m[2].replace(/\x1d/g, "").trim(); }
    else {
      if(!/^(01|02)\d{14}/.test(s)) return null;
      for(let i = 0; i<s.length; ){ const ai = s.slice(i, i+2); i += 2; if(FIXES[ai]){ out[ai] = s.slice(i, i+FIXES[ai]); i += FIXES[ai]; if(s[i]==="\x1d") i++; }
        else if(ai==="10" || ai==="21"){ let j = s.indexOf("\x1d", i); if(j<0) j = s.length; out[ai] = s.slice(i, j); i = j+1; } else break; }
    }
    const d = out["17"], r = { gtin:out["01"]||out["02"]||"", lot:norme(out["10"]), exp:null };
    if(d && /^\d{6}$/.test(d)) r.exp = d.slice(4)==="00" ? finDeMois(2000+ +d.slice(0,2), +d.slice(2,4)) : iso(2000+ +d.slice(0,2), +d.slice(2,4), +d.slice(4));
    return r.lot || r.exp ? r : null;
  }
  /* Contrôle d'une ligne saisie { lot, exp }. neuf : marchandise qui arrive (périmée, elle est refusée).
     Renvoie { vide } , { ko } ou { lot, exp, info, ton }. */
  function controler(p, r, neuf){
    const brut = String(r.lot||"").trim(), code = norme(brut), t = String(r.exp||"").trim();
    if(!brut && !t) return { vide:true };
    if(brut && !code) return { ko:"Numéro de lot non compris" };
    let exp = null; const deja = code && fiche(p, code);
    if(avecDate(p)){
      if(!t && deja && deja.exp) exp = deja.exp; else if(!t) return { ko:"Indiquez la date de péremption" }; else if(!(exp = lireDate(t))) return { ko:"Date non comprise. Écrivez 06/2028 ou 15/06/2028" };
      if(deja && deja.exp && deja.exp!==exp) return { ko:"Ce lot est déjà noté avec la date "+frDate(deja.exp)+". Vérifiez le carton" };
      if(neuf && reste(exp)<0) return { ko:"Périmé depuis le "+frDate(exp)+" : ne l'acceptez pas" };
    } else if(!code) return { ko:"Indiquez le numéro de lot" };
    if(deja && deja.block && neuf) return { ko:"Ce lot est bloqué ("+deja.block.why+")" };
    const j = reste(exp), court = exp && j<=alerteDe(p), suite = deja ? " Lot déjà connu, la quantité s'y ajoute." : "";
    return { lot:code || "EXP-"+exp, exp, ton:court ? "att" : "", info:exp ? (j<0 ? "Périmé depuis le "+frDate(exp)+" : il ne pourra pas être vendu." : "Bon jusqu'au "+frDate(exp)+(court ? ", soit "+j+" jour"+(j>1?"s":"")+" seulement." : "."))+suite : suite.trim() };
  }
  /* fiche du lot, créée au besoin */
  function assurer(p, r, src){
    let l = fiche(p, r.lot); if(!l){ l = { id:r.lot, exp:r.exp||null, at:now(), by:(me()&&me().name)||"", src:src||"" }; p.lots = (p.lots||[]).concat([l]); }
    else if(!l.exp && r.exp) l.exp = r.exp; return l;
  }

  /* ================== SOLDES ================== */
  const VENTES = ["vente","comptoir","annulation","retour","correction"]; let IX = null;
  /* une seule passe sur les mouvements, gardée tant qu'ils ne changent pas : { produit → { wh:{entrepôt:q}, lot:{code:{entrepôt:q}}, prem:première vente, v90:vendu en 90 jours } } */
  function index(){
    const M = S.stockMoves||[], d = M[M.length-1]; if(IX && IX.M===M && IX.n===M.length && IX.d===d) return IX.P;
    const P = new Map(), ouv = new Map(), d90 = new Date(Date.parse(today())-89*JOUR).toISOString().slice(0, 10); M.forEach(m => { if(m.type==="ouverture" && !(ouv.get(m.productId)<=m.id)) ouv.set(m.productId, m.id); });      // un seul solde d'ouverture par produit, comme stockByWh
    M.forEach(m => { if(m.type==="ouverture" && ouv.get(m.productId)!==m.id) return; const k = String(m.productId), w = m.wh||"principal", q = n0(m.qty); let x = P.get(k); if(!x) P.set(k, x = { wh:{}, lot:{}, prem:"", v90:0 });
      x.wh[w] = (x.wh[w]||0)+q;
      if(VENTES.includes(m.type) && m.date){ if(q<0 && (!x.prem || m.date<x.prem)) x.prem = m.date; if(m.date>=d90) x.v90 -= q; }
      if(m.lot){ const y = x.lot[m.lot] || (x.lot[m.lot] = {}); y[w] = (y[w]||0)+q; } });
    IX = { M, n:M.length, d, P }; return P;
  }
  const depots = extra => { const L = warehouses().map(w => w.id).sort((a, b) => a==="principal" ? -1 : b==="principal" ? 1 : 0); Object.keys(extra||{}).forEach(w => { if(!L.includes(w)) L.push(w); }); return L; };
  const ordre = (a, b) => String(a.exp||"9999").localeCompare(String(b.exp||"9999")) || String(a.at||"").localeCompare(String(b.at||"")) || String(a.id).localeCompare(String(b.id));
  /* { lots:[{…fiche, by:{entrepôt:q}, q}], sans:{entrepôt:q}, sansTotal, faux } ; faux = plus de lots sortis que notés, à recompter */
  function etat(p){
    const x = index().get(String(p.id)) || { wh:{}, lot:{} }, pris = {}; let faux = false;
    const F = new Map((p.lots||[]).map(l => [l.id, l])); Object.keys(x.lot).forEach(c => { if(!F.has(c)) F.set(c, { id:c, exp:null }); });
    const lots = [...F.values()].map(l => { const by = {}, m = x.lot[l.id]||{}; let q = 0; Object.keys(m).forEach(w => { if(m[w]>0){ by[w] = m[w]; q += m[w]; pris[w] = (pris[w]||0)+m[w]; } else if(m[w]<0) faux = true; }); return { ...l, by, q }; }).sort(ordre);
    const sans = {}; let t = 0; depots(x.wh).forEach(w => { const v = (x.wh[w]||0)-(pris[w]||0); sans[w] = Math.max(0, v); t += sans[w]; if(v<0) faux = true; });
    return { lots, sans, sansTotal:t, faux, brut:x };
  }
  /* stock présent mais invendable : lots périmés ou bloqués */
  function retire(p){ if(!suivi(p) || !(p.lots||[]).length) return 0; return Math.min(n0(p.stock), etat(p).lots.reduce((a, l) => a+(interdit(l) ? l.q : 0), 0)); }
  const vendable = p => n0(p.stock)-retire(p);
  /* tout le stock présent, lot par lot et entrepôt par entrepôt (« » = sans lot) */
  function parts(p){ const E = etat(p), L = []; E.lots.forEach(l => Object.keys(l.by).forEach(w => L.push({ lot:l.id, wh:w, qty:l.by[w] }))); Object.keys(E.sans).forEach(w => { if(E.sans[w]>0) L.push({ lot:"", wh:w, qty:E.sans[w] }); }); return L; }

  /* ================== QUEL LOT PRENDRE ================== */
  const cle = k => (k.lot||"")+"|"+k.wh;
  const cumul = (L, m) => { m = m||{}; (L||[]).forEach(k => { m[cle(k)] = (m[cle(k)]||0)+n0(k.qty); }); return m; };
  /* lots déjà mis de côté par la préparation d'autres commandes */
  function misDeCote(p, sauf){ const m = {}; (S.orders||[]).forEach(o => { if(o.delivered || o.status==="cancelled" || o.id===sauf || !(o.dlv && o.dlv.history)) return; const r = prepOf(o); if(r && r.lots && r.lots[p.id]) cumul(r.lots[p.id], m); }); return m; }
  /* Premier périmé, premier sorti : entrepôt principal d'abord, le sans-lot en dernier dans chaque entrepôt.
     o : { min, sauf (commande en cours), pris (déjà choisi) }. Renvoie { picks:[{lot,wh,qty}], manque, courts (disponibles mais trop près de la date) } */
  function proposer(p, q, o){
    o = o||{}; const E = etat(p), min = n0(o.min), bons = E.lots.filter(l => l.q>0 && !interdit(l)), ok = bons.filter(l => !l.exp || reste(l.exp)>=min), R = {}; let r = n0(q);
    const tour = moins => depots(E.sans).forEach(w => { const T = ok.filter(l => l.by[w]>0).map(l => [l.id, l.by[w]]); if(E.sans[w]>0) T.push(["", E.sans[w]]);
      T.forEach(([lot, dispo]) => { if(r<=0) return; const k = lot+"|"+w, n = Math.min(r, dispo-(R[k]||0)-((o.pris||{})[k]||0)-(moins[k]||0)); if(n>0){ R[k] = (R[k]||0)+n; r -= n; } }); });
    if(r>0){ tour(misDeCote(p, o.sauf)); if(r>0) tour({}); }
    return { picks:Object.keys(R).map(k => { const i = k.lastIndexOf("|"); return { lot:k.slice(0, i), wh:k.slice(i+1), qty:R[k] }; }), manque:r, courts:bons.filter(l => !ok.includes(l)).reduce((a, l) => a+l.q, 0) };
  }
  /* garde les choix encore possibles, les ramène à la quantité voulue et complète par la proposition */
  function caler(p, picks, q, o){
    o = o||{}; const E = etat(p), pris = {}, L = []; let r = n0(q);
    (picks||[]).forEach(k => { const l = k.lot && E.lots.find(x => x.id===k.lot); if(k.lot && (!l || interdit(l))) return; const n = Math.min(r, n0(k.qty), (k.lot ? n0(l.by[k.wh]) : n0(E.sans[k.wh]))-(pris[cle(k)]||0)); if(n>0){ L.push({ lot:k.lot||"", wh:k.wh, qty:n }); pris[cle(k)] = (pris[cle(k)]||0)+n; r -= n; } });
    if(r<=0) return { picks:L, manque:0, courts:0 };
    const s = proposer(p, r, { ...o, pris }); s.picks.forEach(k => { const m = L.find(x => cle(x)===cle(k)); if(m) m.qty += k.qty; else L.push(k); }); return { ...s, picks:L };
  }
  /* pourquoi ces lots ne peuvent pas partir ("" = possible) */
  function refus(p, q, picks){
    const E = etat(p), t = (picks||[]).reduce((a, k) => a+n0(k.qty), 0), m = cumul(picks);
    if(t!==n0(q)) return p.name+" : "+qtyTxt(p, t)+" choisi(s) par lot pour "+qtyTxt(p, n0(q))+" à livrer";
    for(const k of picks){ const l = k.lot && E.lots.find(x => x.id===k.lot); if(k.lot && !l) return p.name+" : lot "+k.lot+" inconnu"; const i = l && interdit(l); if(i) return p.name+" : le lot "+nom(l)+" est "+i;
      const d = l ? n0(l.by[k.wh]) : n0(E.sans[k.wh]); if(m[cle(k)]>d) return p.name+" : il ne reste que "+qtyTxt(p, d)+(l ? " du lot "+nom(l) : " sans lot"); }
    return "";
  }

  /* ================== MOUVEMENTS ================== */
  /* Sortie d'un produit suivi. o : { picks (modifiés : ce qui est pris est retiré), orderId, min }. Même résultat que stockOut : la quantité sortie. */
  function sortir(p, qty, type, ref, note, o){
    o = o||{}; let r = Math.max(0, n0(qty)), fait = 0; const plus = o.orderId!=null ? { orderId:o.orderId } : {};
    const prendre = (lot, wh, q) => { q = Math.min(q, r); if(!(q>0)) return 0; const a = -stockMove(p, -q, type, ref, note, wh, lot ? { ...plus, lot } : plus); fait += a; r -= q; return q; };
    (o.picks||[]).forEach(k => { if(!(r>0 && k.qty>0)) return; const E = etat(p), l = k.lot && E.lots.find(x => x.id===k.lot), d = k.lot ? n0(l && l.by[k.wh]) : n0(E.sans[k.wh]); k.qty -= prendre(k.lot, k.wh, Math.min(k.qty, d)); });
    if(r>0) proposer(p, r, { min:o.min, sauf:o.orderId }).picks.forEach(k => prendre(k.lot, k.wh, k.qty));
    if(r>0 && o.min) proposer(p, r, { sauf:o.orderId }).picks.forEach(k => prendre(k.lot, k.wh, k.qty));
    if(r>0){ const by = stockByWh(p); depots(by).forEach(w => prendre("", w, Math.max(0, by[w]||0))); }
    if(r>0) prendre("", "principal", r);
    return fait;
  }
  /* mouvements d'une commande pour un produit ; les envois servent de repli si le numéro interne de la commande a changé */
  function deCommande(o, pid){ const E = new Set((o.shipments||[]).map(s => String(s.id))); return (S.stockMoves||[]).filter(m => (pid==null || String(m.productId)===String(pid)) && ((m.orderId!=null && String(m.orderId)===String(o.id)) || (m.shipId!=null && E.has(String(m.shipId))))); }
  /* ce qui est sorti pour une commande et n'est pas revenu en stock : [{ lot, wh, qty }] */
  function sortis(o, p){ const T = new Map(); deCommande(o, p.id).forEach(m => { const k = { lot:m.lot||"", wh:m.wh||"principal" }, c = cle(k), x = T.get(c)||{ ...k, qty:0 }; x.qty -= n0(m.qty); T.set(c, x); });
    // un retour revient dans l'entrepôt principal : il se déduit du même lot, d'où qu'il soit parti
    const L = [...T.values()], neg = L.filter(x => x.qty<0); neg.forEach(n => L.forEach(x => { if(x.qty>0 && x.lot===n.lot && n.qty<0){ const q = Math.min(x.qty, -n.qty); x.qty -= q; n.qty += q; } }));
    // rapporté mais non remis en stock : le client ne l'a plus
    (o.returns||[]).forEach(r => { if(!r.restock) (r.lines||[]).forEach(l => { if(((o.lines||[])[l.i]||{}).productId!==p.id) return; let q = n0(l.qty); L.forEach(x => { if(q>0 && x.qty>0 && x.lot===(l.lot||"")){ const n = Math.min(q, x.qty); x.qty -= n; q -= n; } }); }); });
    return L.filter(x => x.qty>0); }
  /* Marchandise qui revient : chaque unité retourne dans le lot d'où elle est partie. o1 : commande ; lot : celui rapporté, s'il est connu */
  function rentrer(p, qty, type, ref, note, o1, lot){
    if(!connu(p)) return stockMove(p, qty, type, ref, note);
    let r = n0(qty), n = 0; const plus = { orderId:o1.id }, L = sortis(o1, p).reverse(); if(lot!=null) L.sort((a, b) => (b.lot===lot)-(a.lot===lot));
    L.forEach(k => { const q = Math.min(r, k.qty); if(q>0){ n += stockMove(p, q, type, ref, note, type==="retour" ? "principal" : k.wh, k.lot ? { ...plus, lot:k.lot } : plus); r -= q; } });
    if(r>0) n += stockMove(p, r, type, ref, note, "principal", plus); return n;
  }
  /* donner un numéro à du stock qui n'en a pas : le total ne bouge pas. rows : [{ lot, exp, qty }] déjà contrôlées */
  function attribuer(p, wh, rows){
    rows.forEach(r => { assurer(p, r, "Stock déjà présent"); const ref = r.lot, note = "Lot noté sur le stock présent";
      stockMove(p, -r.qty, "lot", ref, note, wh); stockMove(p, r.qty, "lot", ref, note, wh, { lot:r.lot }); });
  }
  /* correction de stock sans précision de lot (comptage par scan) : le sans-lot d'abord, puis le lot le plus proche de sa date */
  function ajuster(p, d, note, wh, plus, type){
    type = type||"inventaire"; if(d>=0) return stockMove(p, d, type, "", note, wh, plus);
    let r = -d, n = 0; const E = etat(p), T = [["", n0(E.sans[wh])]].concat(E.lots.map(l => [l.id, n0(l.by[wh])]));
    T.forEach(([lot, q]) => { q = Math.min(r, q); if(q>0){ n += stockMove(p, -q, type, "", note, wh, lot ? { ...(plus||{}), lot } : plus); r -= q; } });
    if(r>0) n += stockMove(p, -r, type, "", note, wh, plus); return n;
  }
  /* entrée d'une réception, lot par lot ; ce qui n'a pas de lot entre « à identifier ». rows : [{ lot, exp, qty }] */
  function entrer(p, qty, rows, type, ref, note, wh, plus){
    let r = n0(qty), n = 0; (rows||[]).forEach(x => { const q = Math.min(r, n0(x.qty)); if(!(q>0) || !x.lot) return; assurer(p, x, ref||note); n += stockMove(p, q, type, ref, note, wh, { ...(plus||{}), lot:x.lot }); r -= q; });
    if(r>0) n += stockMove(p, r, type, ref, note, wh, plus); return n;
  }

  /* ================== RAPPEL D'UN LOT ================== */
  /* la même marchandise après un changement d'unité : l'ancienne fiche et celle qui la remplace */
  function famille(p){ const F = [p]; let a = p; while(a && a.replacedBy!=null && (a = produit(a.replacedBy)) && !F.includes(a)) F.push(a); for(let i = 0; i<F.length; i++) (S.products||[]).forEach(x => { if(x.replacedBy!=null && x.replacedBy===F[i].id && !F.includes(x)) F.push(x); }); return F; }
  /* clients qui ont encore ce lot : [{ c, qtes:[{ p, q }], cmds:[{ o, q, p }], date }] (retours déduits, remis en stock ou non) */
  function clients(p, code){
    const C = new Map(); famille(p).forEach(pr => { if(!connu(pr)) return; const parCmd = new Map(), env = new Map(); (S.orders||[]).forEach(o => (o.shipments||[]).forEach(s => env.set(String(s.id), o)));
      const O = new Map((S.orders||[]).map(o => [String(o.id), o]));
      (S.stockMoves||[]).forEach(m => { if(m.lot!==code || m.productId!==pr.id) return; const o = (m.orderId!=null && O.get(String(m.orderId))) || (m.shipId!=null && env.get(String(m.shipId))); if(!o) return; const x = parCmd.get(o)||{ q:0, d:"" }; x.q -= n0(m.qty); if(n0(m.qty)<0) x.d = String(m.date||""); parCmd.set(o, x); });
      parCmd.forEach((x, o) => { (o.returns||[]).forEach(r => { if(!r.restock) (r.lines||[]).forEach(l => { if(l.lot===code && ((o.lines||[])[l.i]||{}).productId===pr.id) x.q -= n0(l.qty); }); }); if(!(x.q>0)) return;
        const k = String(o.clientId), y = C.get(k)||{ c:clientById(o.clientId)||{ id:o.clientId, name:"Client supprimé" }, qtes:[], cmds:[], date:"" }, z = y.qtes.find(t => t.p===pr); if(z) z.q += x.q; else y.qtes.push({ p:pr, q:x.q }); y.cmds.push({ o, q:x.q, p:pr, d:x.d }); if(x.d>y.date) y.date = x.d; C.set(k, y); }); });
    return [...C.values()].sort((a, b) => b.date.localeCompare(a.date));
  }
  function bloquer(p, code, why){ famille(p).forEach(x => { const l = fiche(x, code); if(l){ l.block = { why, by:(me()&&me().name)||"", at:now() }; delete l.told; } }); }
  function debloquer(p, code){ famille(p).forEach(x => { const l = fiche(x, code); if(l) l.block = null; }); }

  /* ================== À SURVEILLER ================== */
  /* Pour chaque lot daté : combien risque de rester à sa date, au rythme des ventes des 90 derniers jours, les plus proches partant en premier */
  function risques(p){
    if(!avecDate(p)) return {}; const E = etat(p), out = {}, vu = E.brut.prem ? -reste(E.brut.prem) : 0; let av = 0;
    const rythme = vu>=30 ? Math.max(0, E.brut.v90)/Math.min(90, vu) : 0;      // moins d'un mois de ventes : aucun rythme n'est annoncé
    E.lots.forEach(l => { if(!(l.q>0) || interdit(l) || !l.exp) return; const j = Math.max(0, reste(l.exp)-miniDe(p)), peut = Math.max(0, rythme*j-av), perdu = Math.max(0, Math.ceil(l.q-peut)); out[l.id] = { perdu, rythme }; av += l.q-perdu; });
    return out;
  }
  /* tous les lots présents des produits suivis : [{ p, l, j, motif, court, perdu }] */
  function lignes(){
    const L = []; (S.products||[]).forEach(p => { if(!suivi(p)) return; const E = etat(p), R = E.lots.some(l => l.q>0 && l.exp) ? risques(p) : {};
      E.lots.forEach(l => { if(l.q>0 || l.block){ const j = reste(l.exp); L.push({ p, l, j, motif:interdit(l), court:j>=0 && j<=alerteDe(p), perdu:(R[l.id]||{}).perdu||0, rythme:(R[l.id]||{}).rythme||0 }); } }); });
    return L.sort((a, b) => a.j-b.j || a.p.name.localeCompare(b.p.name, "fr"));
  }
  const aIdentifier = () => (S.products||[]).filter(suivi).map(p => ({ p, E:etat(p) })).filter(x => x.E.sansTotal>0 || x.E.faux);
  function alertes(){
    if(!(S.products||[]).some(suivi)) return []; const L = lignes(), out = [], go = { tab:"products", lots:"surveiller" }, pl = (n, m) => n+" "+m+(n>1?"s":"");
    const dire = X => X.slice(0, 4).map(x => x.p.name+", lot "+nom(x.l)+" ("+qtyTxt(x.p, x.l.q)+")").join(" · ")+(X.length>4 ? " · et "+(X.length-4)+" autre(s)" : "");
    const per = L.filter(x => x.motif==="périmé" && x.l.q>0), blo = L.filter(x => x.motif==="bloqué" && x.l.q>0), pres = L.filter(x => !x.motif && x.l.q>0 && x.court), perte = L.filter(x => !x.motif && !x.court && x.perdu>0 && x.j<=365 && x.rythme>0), id = aIdentifier();
    if(per.length) out.push({ lvl:"crit", cat:"Stock", title:pl(per.length,"lot")+" périmé"+(per.length>1?"s":"")+" en stock", detail:dire(per)+". Retiré(s) de la vente, à sortir du stock.", go });
    if(pres.length) out.push({ lvl:"warn", cat:"Stock", title:pl(pres.length,"lot")+" proche"+(pres.length>1?"s":"")+" de la péremption", detail:dire(pres), go });
    if(perte.length) out.push({ lvl:"warn", cat:"Stock", title:pl(perte.length,"lot")+" qui risque"+(perte.length>1?"nt":"")+" de périmer avant d'être vendu"+(perte.length>1?"s":""), detail:dire(perte)+", au rythme des ventes actuel.", go });
    if(blo.length) out.push({ lvl:"info", cat:"Stock", title:pl(blo.length,"lot")+" bloqué"+(blo.length>1?"s":""), detail:dire(blo), go });
    if(id.length) out.push({ lvl:"info", cat:"Stock", title:pl(id.length,"produit")+" avec du stock sans lot", detail:id.slice(0, 5).map(x => x.p.name).join(" · "), go:{ tab:"products", lots:"identifier" } });
    return out;
  }
  /* Produits proposés au suivi, à confirmer par l'utilisateur : le médical, et ce qui se périme chez un distributeur d'hygiène */
  const MOTS = /lingette|savon|alcool|gel hydro|d[ée]sinfect|d[ée]tergent|javel|shampo|cr[èe]me|s[ée]rum|compresse|pansement|seringue|st[ée]ril|masque|(^|\s)gants?(\s|$)/i;
  const proposes = () => (S.products||[]).filter(p => p.active!==false && p.replacedBy==null && !suivi(p) && (/m[ée]dica/i.test(p.family||"") || MOTS.test(p.name||"")));

  return { ALERTE, MINI, suivi, avecDate, connu, norme, fiche, reste, alerteDe, miniDe, nom, interdit, lireDate, lireGS1, controler, assurer, etat, retire, vendable, parts, proposer, caler, refus, sortir, deCommande, sortis, rentrer, attribuer, ajuster, entrer,
    famille, clients, bloquer, debloquer, risques, lignes, aIdentifier, alertes, proposes, produit, depots };
})();
window.LOT = LOT;
