/* ============================================================
   DISTRIVIA Gestion — Prévoir les achats (chantier 17) : les calculs
   Pour chaque produit : quoi commander, combien, et avant quelle date, à partir des ventes, du stock libre, des achats déjà en
   route, du délai du fournisseur et des fêtes. Rien n'est inventé : une hausse de fête vient de l'utilisateur ou d'une mesure,
   et une prévision tirée de trop peu de ventes le dit (sur : "solide", "moyen", "mince", "estime", "rien").

   Réglages, dans S.settings.prev (aucun champ ajouté aux produits ni aux achats) :
   - depuis : date à partir de laquelle les ventes comptent (écarte les essais) ; secu : jours de marge ; couv : jours couverts par un achat ;
   - chine  : { avant, apres } arrêt des usines autour du Nouvel An chinois ;
   - fetes  : { id : { avant, apres, h:{ "*":%, famille:% }, d:{ date de référence : date réelle } } } ;
   - perso  : [{ id, nom, date, annuel, avant, h }] temps forts ajoutés à la main ;
   - prod   : { idProduit : { n, u, le, f } } ventes attendues par mois, unité et jour où elles ont été données, fournisseur choisi.

   Ventes par jour = (estimation × 30 jours + ventes constatées) ÷ (30 + jours observés) : l'estimation s'efface à mesure que les
   vraies ventes arrivent. Un jour de fête réglé à +50 % compte pour 1,5 jour ; un jour sans stock ni vente ne compte pas.
   Chargé AVANT le script principal : rien n'est lu dans l'application au chargement, seulement à l'appel.
   ============================================================ */
const PREV = (function(){
  "use strict";
  const HORIZON = 365, OBS = 90, POIDS_EST = 30, MIN_OBS = 14;
  const n0 = v => +v||0, somme = (L, f) => L.reduce((a, x) => a+f(x), 0);
  const jour = d => Math.round(Date.parse(String(d).slice(0,10)+"T00:00:00Z")/864e5), date = j => new Date(j*864e5).toISOString().slice(0,10);
  const plus = (d, n) => date(jour(d)+n), ecart = (a, b) => jour(b)-jour(a);

  /* ================== FÊTES ==================
     Fêtes musulmanes : calendrier de référence (Oumm al-Qoura) + 1 jour. C'est l'écart constaté au Sénégal pour la Tabaski 2024, 2025 et 2026
     et pour le Magal 2026. La date reste une prévision, à corriger dans l'écran quand la lune est annoncée. */
  const REF = {
    ramadan:  ["2025-03-01","2026-02-18","2027-02-08","2028-01-28","2029-01-16","2030-01-05","2030-12-26","2031-12-16"],
    korite:   ["2025-03-30","2026-03-20","2027-03-09","2028-02-26","2029-02-14","2030-02-04","2031-01-24","2032-01-14"],
    tabaski:  ["2025-06-06","2026-05-27","2027-05-16","2028-05-05","2029-04-24","2030-04-13","2031-04-02","2032-03-22"],
    tamkharit:["2025-07-05","2026-06-25","2027-06-15","2028-06-03","2029-05-23","2030-05-13","2031-05-02","2032-04-20"],
    magal:    ["2025-08-12","2026-08-01","2027-07-22","2028-07-11","2029-06-30","2030-06-20","2031-06-09","2032-05-28"],
    gamou:    ["2025-09-04","2026-08-25","2027-08-14","2028-08-03","2029-07-24","2030-07-13","2031-07-02","2032-06-20"]
  };
  // avant, apres : jours pendant lesquels les ventes bougent, autour de la date (valeurs de départ, modifiables)
  const FETES = [["ramadan","Ramadan",7,28],["korite","Korité",10,0],["tabaski","Tabaski",21,0],["tamkharit","Tamkharit",7,0],["magal","Grand Magal de Touba",14,0],["gamou","Gamou",10,0],["fin","Fêtes de fin d'année",21,0]];
  const NOUVEL_AN_CHINOIS = ["2025-01-29","2026-02-17","2027-02-06","2028-01-26","2029-02-13","2030-02-03","2031-01-23","2032-02-11"];
  const reglages = () => { const r = (S.settings && S.settings.prev) || {}, c = r.chine||{}; const ou = (v, d) => v==null || v==="" || isNaN(+v) ? d : Math.max(0, +v);
    return { depuis:r.depuis||"", secu:ou(r.secu, 7), couv:Math.max(7, ou(r.couv, 45)), chine:{ avant:ou(c.avant, 10), apres:ou(c.apres, 15) }, fetes:r.fetes||{}, perso:Array.isArray(r.perso) ? r.perso : [], prod:r.prod||{} }; };
  /* dates d'une fête entre deux jours ; au-delà du tableau, année lunaire de 354 jours */
  function datesDe(id, de, a){
    const L = [];
    if(id==="fin"){ for(let y = +date(de).slice(0,4); y<=+date(a).slice(0,4)+1; y++) L.push({ ref:y+"-12-31", fixe:true }); }
    else { REF[id].forEach(d => L.push({ ref:plus(d, 1) })); while(jour(L[L.length-1].ref)<a) L.push({ ref:plus(L[L.length-1].ref, 354) }); }
    return L;
  }
  /* toutes les fêtes et temps forts dont la période touche [de, a] : [{ id, nom, date, ref, debut, fin (n° de jour), h, sur, fixe }] */
  function evenements(R, de, a){
    const out = [];
    FETES.forEach(([id, nom, av, ap]) => { const c = R.fetes[id]||{}, avant = c.avant!=null ? n0(c.avant) : av, apres = c.apres!=null ? n0(c.apres) : ap;
      datesDe(id, de, a+avant).forEach(x => { const d = (c.d||{})[x.ref]||x.ref, j = jour(d); out.push({ id, nom, date:d, ref:x.ref, j, debut:j-avant, fin:j+apres, avant, apres, h:c.h||{}, fixe:!!x.fixe, sur:!!((c.d||{})[x.ref]) }); }); });
    R.perso.forEach(c => { if(!c || !c.date) return; const y0 = +c.date.slice(0,4), n = c.annuel ? +date(a).slice(0,4)+1-y0 : 0;
      for(let i = 0; i<=Math.max(0, n); i++){ const t = (y0+i)+c.date.slice(4), j = jour(t); if(isNaN(j)) continue; const av = n0(c.avant); out.push({ id:c.id, perso:true, nom:c.nom, date:date(j), ref:date(j), j, debut:j-av, fin:j, avant:av, apres:0, h:c.h||{}, fixe:true }); } });
    return out.filter(e => e.fin>=de && e.debut<=a).sort((x, y) => x.j-y.j);
  }
  const regle = e => Object.keys(e.h).some(k => e.h[k]!=null && e.h[k]!=="");
  const hausseDe = (e, fam) => { const v = e.h[fam]!=null && e.h[fam]!=="" ? e.h[fam] : e.h["*"]; return v==null || v==="" ? null : Math.max(-90, n0(v)); };
  /* effet d'un jour pour une famille : deux fêtes qui se chevauchent ne s'additionnent pas, la plus forte compte */
  function effet(E, j, fam){ const c = E.memo || (E.memo = new Map()), k = j+"|"+fam; if(c.has(k)) return c.get(k); let h = 0; E.forEach(e => { if(j<e.debut || j>e.fin) return; const v = hausseDe(e, fam); if(v!=null && Math.abs(v)>Math.abs(h)) h = v; }); c.set(k, h/100); return h/100; }

  /* ================== VENTES ================== */
  /* fiche fermée après un changement d'unité : ses ventes continuent sur la nouvelle, dans la nouvelle unité */
  function suivre(id){ let f = 1; const vus = new Set(); while(!vus.has(id)){ vus.add(id); const p = S.products.find(x => x.id===id); if(!p || p.replacedBy==null) break; const np = S.products.find(x => x.id===p.replacedBy), k = np && packOf(np, p.replacedPack); if(!k) break; f *= +k.size; id = np.id; } return [id, f]; }
  function contexte(){
    const R = reglages(), T = jour(today()), V = new Map(), M = new Map(), memo = new Map(), vers = id => memo.get(id) || memo.set(id, suivre(id)).get(id);
    const ajoute = (m, k, x) => { (m.get(k) || m.set(k, []).get(k)).push(x); };
    (S.orders||[]).forEach(o => { if(o.status==="cancelled" || !o.date) return; const j = jour(o.date); if(isNaN(j) || j>T || (R.depuis && j<jour(R.depuis))) return;
      netLines(o).forEach(l => { if(!(n0(l.qty)>0)) return; const [id, f] = vers(l.productId); ajoute(V, id, { j, q:l.qty*f, o:o.id, c:o.clientId }); }); });
    (S.stockMoves||[]).forEach(m => { if(m) ajoute(M, m.productId, { j:jour(m.date||m.ts), q:n0(m.qty) }); });
    const E = evenements(R, T-800, T+HORIZON+120);
    const res = {}; (S.orders||[]).forEach(o => { if(o.status==="cancelled" || o.delivered) return; const R = DistriviaCalcul.remainingQty(o); new Set((o.lines||[]).map(l => l.productId)).forEach(pid => { const [id, f] = vers(pid); if(id!==pid && R[pid]>0) res[id] = (res[id]||0)+R[pid]*f; }); });
    const jours = []; V.forEach(L => L.forEach(x => jours.push(x.j)));
    return { R, T, V, M, E, vers, ancien:res, depuisLe:j => jours.filter(x => x>=j).length };
  }
  /* estimation donnée par l'utilisateur, par jour, dans l'unité actuelle du produit ; null si absente ou devenue intraduisible */
  function estimation(p, R){
    let x = R.prod[p.id], k = 1; if(!x || x.n==null){ const a = S.products.find(y => y.replacedBy===p.id && R.prod[y.id] && R.prod[y.id].n!=null); if(!a) return null; x = R.prod[a.id]; k = suivre(a.id)[1]; }
    else if(x.u && x.u!==unitOf(p)){ const q = packsOf(p).find(y => y.name===x.u); if(!q) return null; k = +q.size; }
    return { jour:n0(x.n)*k/30, le:x.le };
  }
  function rythme(p, X){
    const { R, T, E } = X, v = X.V.get(p.id)||[], m = X.M.get(p.id)||[], don = estimation(p, R), est = don ? don.jour : null, entrees = m.filter(x => x.q>0).map(x => x.j);
    const premier = Math.min(T, ...v.map(x => x.j), ...entrees), de = Math.max(T-OBS+1, premier, R.depuis ? jour(R.depuis) : -1e9), W = v.filter(x => x.j>=de);
    // stock en fin de journée, reconstitué en remontant depuis aujourd'hui : un jour sans stock ni vente ne dit rien de la demande.
    // Avant le premier mouvement enregistré, le stock est inconnu : ces jours comptent normalement
    const parJour = {}, vendu = new Set(W.map(x => x.j)); m.forEach(x => { parJour[x.j] = (parJour[x.j]||0)+x.q; });
    const suivi = m.length ? Math.min(...m.map(x => x.j)) : 1e9; let fin = n0(p.stock), poids = 0, vides = 0, obs = 0;
    for(let j = T; j>=de; j--){ const debut = fin-(parJour[j]||0); if(j>=suivi && !vendu.has(j) && fin<=0 && debut<=0) vides++; else { obs++; poids += 1+effet(E, j, p.family); } fin = debut; }
    const q = somme(W, x => x.q), cmd = new Set(W.map(x => x.o)).size, base = Math.max(poids, MIN_OBS);
    // aucune vente du produit : l'estimation ne baisse que si l'entreprise, elle, vend depuis au moins 14 jours
    const compte = W.length>0 || (don && don.le && T-jour(don.le)>=MIN_OBS && X.depuisLe(jour(don.le))>=8);
    const rate = est!=null ? (est*POIDS_EST+q)/(POIDS_EST+(compte ? base : 0)) : W.length ? q/base : 0;
    const sur = cmd>=8 && obs>=45 ? "solide" : est!=null ? "estime" : cmd>=4 && obs>=21 ? "moyen" : cmd ? "mince" : "rien";
    const parClient = {}; W.forEach(x => { parClient[x.c] = (parClient[x.c]||0)+x.q; }); const gros = Object.entries(parClient).sort((a, b) => b[1]-a[1])[0];
    return { rate, est, q, cmd, obs, vides, sur, gros:gros && cmd>=2 && gros[1]>q*.6 ? { id:gros[0], part:Math.round(gros[1]/q*100) } : null };
  }

  /* ================== FOURNISSEUR ET DÉLAI ================== */
  function dernierAchat(p, X){ let r = null; (S.purchases||[]).forEach(a => ACH.lignes(a).forEach(l => { if(X.vers(l.productId)[0]!==p.id) return; if(!r || String(a.date||"")>String(r.a.date||"") || (a.date===r.a.date && a.id>r.a.id)) r = { a, l }; })); return r; }
  function fournisseur(p, X, d){ const c = (X.R.prod[p.id]||{}).f, L = S.suppliers||[]; return L.find(s => s.id===+c) || (d && L.find(s => s.id===d.a.supplierId)) || (L.length===1 ? L[0] : null); }
  /* délai constaté sur les dernières réceptions complètes (2 au moins), sinon délai annoncé, sinon inconnu */
  function delai(s){
    if(!s) return { j:0, src:"inconnu" };
    const L = (S.purchases||[]).filter(p => p.supplierId===s.id && p.stockApplied && p.receivedAt && p.date && !p.closed).sort((a, b) => String(b.receivedAt).localeCompare(String(a.receivedAt))).slice(0, 5).map(p => Math.max(0, ecart(p.date, p.receivedAt)));
    if(L.length>=2) return { j:Math.ceil(somme(L, x => x)/L.length), src:"constate", n:L.length, annonce:n0(s.delay) };
    return n0(s.delay)>0 ? { j:n0(s.delay), src:"annonce" } : { j:0, src:"inconnu" };
  }
  /* usines chinoises arrêtées autour du Nouvel An : jours perdus si l'arrêt tombe pendant la fabrication (première moitié du délai) */
  const arrets = R => NOUVEL_AN_CHINOIS.map(d => ({ date:d, de:jour(d)-R.chine.avant, a:jour(d)+R.chine.apres }));
  function arret(s, j, d, R){ if(!s || !/chine/i.test(s.zone||"") || !(d>0)) return 0; const f = j+Math.ceil(d/2); let n = 0; arrets(R).forEach(x => { if(x.de<=f && x.a>=j) n = Math.max(n, x.a-Math.max(j, x.de)+1); }); return n; }
  const arrivee = (s, d, j, R) => j+d.j+arret(s, j, d.j, R);

  /* ================== CE QU'IL FAUT COMMANDER ================== */
  function enRoute(p, X){
    const L = []; (S.purchases||[]).forEach(a => { if(!ACH.ouvert(a)) return; ACH.attendu(a).forEach(x => { if(!(x.reste>0)) return; const [id, f] = X.vers(x.l.productId); if(id!==p.id) return;
      const s = ACH.fourn(a), prevue = a.eta || (a.date && n0((s||{}).delay)>0 ? plus(a.date, n0(s.delay)) : ""), j = prevue ? jour(prevue) : NaN, retard = j<X.T;
      // en retard ou sans date : on ne sait pas quand il arrive, on le compte dans une semaine et on le signale
      L.push({ a, q:x.reste*f, i:isNaN(j)||retard ? 7 : j-X.T, sansDate:isNaN(j), retard }); }); });
    return L.sort((x, y) => x.i-y.i);
  }
  function analyser(p, X){
    const { R, T, E } = X, r = rythme(p, X), d = dernierAchat(p, X), s = fournisseur(p, X, d), dl = delai(s), route = enRoute(p, X), alerte = Math.max(0, n0(p.alert??p.min)), libre = availableQty(p)-(X.ancien[p.id]||0);
    const res = { p, ...r, s, dl, route, libre, alerte, reco:null, rupture:null };
    if(!(r.rate>0)){ res.bas = libre<=alerte && alerte>0; return res; }
    const N = HORIZON+R.couv+R.secu+60, dem = new Float64Array(N+1), dem0 = new Float64Array(N+1), arr = new Float64Array(N+1), st = new Float64Array(N+1);
    for(let i = 1; i<=N; i++){ dem0[i] = r.rate; dem[i] = r.rate*(1+effet(E, T+i, p.family)); } route.forEach(x => { if(x.i<=N) arr[x.i] += x.q; });
    // une vente manquée est perdue, une commande déjà prise (stock libre négatif) reste à servir
    st[0] = libre; for(let i = 1; i<=N; i++){ const a = st[i-1]+arr[i]; st[i] = a>0 ? Math.max(0, a-dem[i]) : a; }
    const marge = (D, i) => { let t = 0; for(let k = i+1; k<=Math.min(N, i+R.secu); k++) t += D[k]; return Math.max(alerte, t); };
    for(let i = 0; i<=HORIZON; i++) if(st[i]<=0){ res.rupture = i; break; }
    const tot = arrivee(s, dl, T, R)-T; let J = -1; for(let i = Math.max(1, tot); i<=HORIZON; i++) if(st[i]<marge(dem, i)){ J = i; break; }
    res.courbe = st; res.dem = dem; if(J<0) return res;
    // dernier jour où commander pour être livré à temps
    let c = 0; for(let j = J; j>=0; j--) if(arrivee(s, dl, T+j, R)-T<=J){ c = j; break; }
    const A = Math.max(1, arrivee(s, dl, T+c, R)-T), fin = Math.min(N, A+R.couv);
    const besoin = D => { let u = st[A-1]+arr[A]-D[A], q = marge(D, A)-u; for(let i = A+1; i<=fin; i++){ u += arr[i]-D[i]; q = Math.max(q, marge(D, i)-u); } return Math.max(0, q); };
    const brut = besoin(dem), sans = besoin(dem0), l = d && d.l, k = (l && l.pack && packsOf(p).find(x => x.id===l.pack.id)) || defPackOf(p), taille = k ? +k.size : 1;
    const q = Math.max(taille, Math.ceil(brut/taille-1e-9)*taille), fetes = E.filter(e => e.fin>=T+A && e.debut<=T+fin && hausseDe(e, p.family));
    res.reco = { j:c, date:date(T+c), arrive:date(T+A), A, q, pack:k||null, n:q/taille, fete:Math.max(0, Math.round(brut-sans)), fetes, jusque:date(T+fin), arret:arret(s, T+c, dl.j, R), depasse:n0(p.maxStock)>0 && Math.max(0, st[A])+q>n0(p.maxStock) };
    // manque inévitable : la rupture arrive avant la livraison d'une commande passée aujourd'hui
    if(res.rupture!=null && res.rupture<A) res.trou = { de:date(T+res.rupture), jours:(() => { let n = 0; for(let i = res.rupture; i<A; i++) if(st[i]<=0) n++; return n; })() };
    return res;
  }
  function tout(){
    const X = contexte(), L = sellable().map(p => analyser(p, X)), O = L.filter(x => x.reco).sort((a, b) => a.reco.j-b.reco.j || (a.rupture??1e9)-(b.rupture??1e9));
    return { X, L, O, vides:L.filter(x => x.sur==="rien"), bas:L.filter(x => x.bas) };
  }

  /* ================== FÊTES À VENIR ET MESURE ================== */
  /* prochaine date de chaque fête, et dernier jour pour commander à chaque fournisseur avant que les ventes ne montent */
  function prochaines(X){
    const vus = new Set(), F = (S.suppliers||[]).map(s => ({ s, d:delai(s) })).filter(x => x.d.src!=="inconnu");
    return X.E.filter(e => e.fin>=X.T && !vus.has(e.id) && vus.add(e.id)).map(e => { const but = e.debut-X.R.secu;
      const limites = F.map(({ s, d }) => { let c = null; for(let j = but-d.j; j>=but-d.j-120; j--) if(arrivee(s, d, j, X.R)<=but){ c = j; break; } return c==null ? null : { s, j:c-X.T, date:date(c) }; }).filter(Boolean).sort((a, b) => a.j-b.j);
      return { e, dans:e.j-X.T, regle:regle(e), limites, mesure:mesurer(e, X) }; });
  }
  /* effet réel de la dernière fois : ventes par jour pendant la période, comparées aux 60 jours d'avant. null si trop peu de ventes. */
  function mesurer(e, X){
    const passee = X.E.filter(x => x.id===e.id && x.fin<X.T).pop(); if(!passee) return null; const a = passee.debut-60, nb = passee.fin-passee.debut+1; let av = 0, pd = 0; const ca = new Set(), cp = new Set(), fam = {}; let premier = 1e9;
    X.V.forEach((L, id) => { const p = S.products.find(x => x.id===id), prix = n0(p && p.price); L.forEach(x => { premier = Math.min(premier, x.j); if(x.j<a || x.j>passee.fin) return; const g = fam[p&&p.family] || (fam[p&&p.family] = { av:0, pd:0, ca:new Set(), cp:new Set() });
      if(x.j<passee.debut){ av += x.q*prix; ca.add(x.o); g.av += x.q*prix; g.ca.add(x.o); } else { pd += x.q*prix; cp.add(x.o); g.pd += x.q*prix; g.cp.add(x.o); } }); });
    const jrs = passee.debut-Math.max(a, premier), pc = (x, y) => Math.max(-90, Math.round(((y/nb)/(x/jrs)-1)*20)*5); if(jrs<30 || ca.size<8 || cp.size<5 || !(av>0)) return null;
    const h = {}; Object.keys(fam).forEach(k => { const g = fam[k]; if(k!=="undefined" && g.ca.size>=8 && g.cp.size>=5 && g.av>0) h[k] = pc(g.av, g.pd); });
    return { an:passee.date.slice(0,4), pct:pc(av, pd), fam:h, cmd:cp.size };
  }
  /* ligne d'achat prête à l'emploi */
  function ligne(r, prix){ const l = { productId:r.p.id, qty:r.reco.q, cost:prix }; if(r.reco.pack) l.pack = packSnap(r.reco.pack); return l; }

  return { FETES, HORIZON, reglages, evenements, effet, hausseDe, regle, contexte, estimation, rythme, delai, arrivee, arret, arrets, analyser, tout, prochaines, mesurer, ligne, jour, date, plus };
})();
window.PREV = PREV;
