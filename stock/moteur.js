/* DISTRIVIA Gestion — stock vivant : places, confiance, tournée de comptage, enquête sur les écarts, rangement (aucun affichage ici).
   Une « case » = un produit, dans un entrepôt, à une place (« » = pas encore rangé). Sa quantité n'est jamais écrite : elle se déduit des
   mouvements de stock, qui portent m.pl. Trois types de mouvements ne changent pas le stock total :
   - rangement : −q d'une place, +q dans une autre ;
   - comptage (qty 0) : { cid, q:compté, th:attendu } ; q≠th ouvre une enquête, sans rien corriger ;
   - enquete (qty 0) : { enq:cid, cause, lt:type du geste fautif } ferme l'enquête ; les corrections portent le même enq.
   Un mouvement n'est jamais modifié. Les places d'un produit sont dans p.places = [{ wh, pl }], la première de chaque entrepôt sert à préparer.
   Le plan du dépôt est dans S.settings.depot = { entrepôt:[{ n:allée, c:colonnes, h:niveaux }] }, de la plus proche de la porte à la plus loin. */
const VIF = (() => {
  const n0 = x => +x||0, JOUR = 864e5;
  /* Part de gestes faux supposée au départ ; l'application la corrige ensuite avec les erreurs trouvées (voir taux) */
  const RISQUE = { achat:.02, reception:.02, vente:.012, comptoir:.012, rangement:.015, transfert:.015, retour:.02, annulation:.02, correction:.012 }, RISQUE_JOUR = .0006, POIDS = 300;
  const SORTIE = { vente:1, comptoir:1 }, ENTREE = { achat:1, reception:1 }, ARRIVE = { achat:1, reception:1, creation:1, import:1, ouverture:1, transfert:1, "réception":1 };
  const ms = m => { const t = String(m.ts||m.date||""); return Date.parse(t.length>10 ? t.replace(" ", "T")+(/Z$/.test(t) ? "" : "Z") : t)||0; };
  const quand = m => String(m.ts||m.date||"");
  const cle = (pid, wh, pl) => pid+"|"+(wh||"principal")+"|"+(pl||"");
  const produit = id => (S.products||[]).find(p => String(p.id)===String(id));
  const unCode = () => Date.now().toString(36)+Math.random().toString(36).slice(2, 8);

  /* ================== PLAN DU DÉPÔT ================== */
  const plan = wh => ((S.settings||{}).depot||{})[wh||"principal"]||[];
  const code = (a, c, h) => a.n+c+(a.h>1 ? "-"+h : "");
  /* toutes les places, avec leur éloignement de la porte (0 = la plus proche, 1 = la plus loin) : allées dans l'ordre du plan */
  let CC = {};
  function codes(wh){ const P = plan(wh), c = CC[wh||"principal"]; if(c && c.P===P) return c.L; const L = []; P.forEach((a, i) => { for(let c = 1; c<=a.c; c++) for(let h = 1; h<=a.h; h++) L.push({ code:code(a, c, h), a:a.n, c, h, d:i*3+c+(h-1)*2 }); });
    const mn = Math.min(...L.map(x => x.d)), mx = Math.max(...L.map(x => x.d)); L.forEach(x => { x.loin = mx>mn ? (x.d-mn)/(mx-mn) : 0; }); CC[wh||"principal"] = { P, L, R:new Map(L.map((x, i) => [x.code, i])) }; return L; }
  /* enregistre un nouveau plan. Passer une allée d'un seul niveau à plusieurs (A3 → A3-1) ou l'inverse renomme les places ; une place qui sert encore ne disparaît pas. */
  function dessiner(wh, al){
    const avant = plan(wh), neuf = new Set(), nom = new Map(); al.forEach(a => { for(let c = 1; c<=a.c; c++) for(let h = 1; h<=a.h; h++) neuf.add(code(a, c, h)); const v = avant.find(x => x.n===a.n); if(v && (v.h>1)!==(a.h>1)) for(let c = 1; c<=v.c; c++) nom.set(code(v, c, 1), code(a, c, 1)); });
    const perdues = [...occupation(wh)].filter(([pl]) => !neuf.has(nom.get(pl)||pl)); if(perdues.length) return { ko:"La place "+perdues[0][0]+" sert encore ("+perdues[0][1][0].name+"). Déplacez d'abord ce produit." };
    nom.forEach((b, a) => { presentes(wh).filter(u => u.pl===a).forEach(u => deplacer(produit(u.pid), wh, a, b, u.q, { note:"place "+a+" renommée "+b })); (S.products||[]).forEach(p => { if(placesDe(p, wh).includes(a)){ p.places = p.places.map(x => x.wh===wh && x.pl===a ? { wh, pl:b } : x); etiquette(p); } }); });
    S.settings = S.settings||{}; S.settings.depot = { ...(S.settings.depot||{}), [wh]:al }; return { n:neuf.size };
  }
  const placesDe = (p, wh) => ((p&&p.places)||[]).filter(x => (x.wh||"principal")===(wh||"principal")).map(x => x.pl);

  /* ================== SOLDES : une seule passe, puis seulement les nouveaux mouvements ================== */
  let IX = null;
  function poser(X, m){
    if(!m) return true; const wh = m.wh||"principal", k = cle(m.productId, wh, m.pl);
    if(m.type==="enquete"){ if(!X.clos.has(m.enq)) X.clos.set(m.enq, m); X.taux = null; return true; }
    if(m.type==="ouverture"){ if(X.ouv.has(m.productId)) return false; X.ouv.add(m.productId); }
    let u = X.U.get(k); if(!u){ u = { k, pid:m.productId, wh, pl:m.pl||"", q:0, s30:0, L:[] }; X.U.set(k, u); const P = X.P.get(String(m.productId)); if(P) P.push(u); else X.P.set(String(m.productId), [u]); }
    u.q += n0(m.qty); u.L.push(m); if(m.type==="comptage") X.cpt.set(m.cid, { m, u }); X.taux = null;
    if(SORTIE[m.type] && String(m.date||m.ts).slice(0, 10)>=X.d30){ u.s30++; X.v30.set(m.productId, (X.v30.get(m.productId)||0)-n0(m.qty)); }
    return true;
  }
  function index(){
    const M = S.stockMoves||[], j = today();
    if(IX && IX.M===M && IX.j===j && M.length>=IX.n && (!IX.n || M[IX.n-1]===IX.d)){ let bon = true; for(let i = IX.n; i<M.length; i++) bon = poser(IX, M[i]) && bon; IX.n = M.length; IX.d = M[M.length-1]; if(bon) return IX; }
    const X = { M, j, n:M.length, d:M[M.length-1], U:new Map(), P:new Map(), clos:new Map(), cpt:new Map(), ouv:new Set(), v30:new Map(), taux:null, d30:new Date(Date.parse(j)-29*JOUR).toISOString().slice(0, 10) };
    M.filter(Boolean).sort((a, b) => quand(a)<quand(b) ? -1 : quand(a)>quand(b) ? 1 : n0(a.id)-n0(b.id)).forEach(m => poser(X, m));      // comme stockByWh : un seul solde d'ouverture par produit
    return IX = X;
  }
  const unites = p => (index().P.get(String(p.id||p))||[]);
  const unite = (pid, wh, pl) => index().U.get(cle(pid, wh, pl)) || { k:cle(pid, wh, pl), pid, wh:wh||"principal", pl:pl||"", q:0, s30:0, L:[] };
  const parCle = k => index().U.get(k);
  /* cases à montrer : du stock, ou un solde faux */
  const presentes = wh => [...index().U.values()].filter(u => u.q!==0 && (!wh || u.wh===wh) && produit(u.pid));

  /* ================== OÙ VA UN MOUVEMENT SANS PLACE ================== */
  /* répartit une sortie : place de préparation, puis réserves, puis ce qui n'est pas rangé. deja : quantités déjà prises, par case */
  function repartir(p, q, wh, deja){
    const ord = placesDe(p, wh), U = unites(p).filter(u => u.wh===(wh||"principal") && u.q>0), rang = u => { const i = ord.indexOf(u.pl); return u.pl==="" ? 98 : i<0 ? 97 : i; }, R = []; let r = q;
    U.sort((a, b) => rang(a)-rang(b)).forEach(u => { const n = Math.min(r, u.q-n0(deja && deja.get(u.k))); if(n>0){ R.push([u.pl, n]); r -= n; } });
    if(r>0){ const pl = ord[0]||"", x = R.find(y => y[0]===pl); if(x) x[1] += r; else R.push([pl, r]); } return R;
  }
  /* appelé par stockMove : null = mouvement écrit tel quel */
  function placer(p, qty, type, wh){
    if(!p || !(p.places||[]).length || !qty || type==="lot") return null; const pls = placesDe(p, wh); if(!pls.length) return null;
    const R = qty>0 ? (ARRIVE[type] ? null : [[pls[0], qty]]) : repartir(p, -qty, wh).map(([pl, q]) => [pl, -q]);
    return !R || (R.length===1 && R[0][0]==="") ? null : R;
  }
  function pousser(p, wh, pl, qty, type, plus){ const m = { id:nid(), date:today(), ts:now(), productId:p.id, qty, type, ref:"", note:"", wh:wh||"principal", by:(me()&&me().name)||"", ...(pl ? { pl } : {}), ...(plus||{}) }; S.stockMoves.push(m); return m; }
  const nomPl = pl => pl || "à ranger";
  function deplacer(p, wh, de, vers, q, plus){ if(!(q>0) || de===vers) return 0; pousser(p, wh, de, -q, "rangement", { note:"vers "+nomPl(vers), ...(plus||{}) }); pousser(p, wh, vers, q, "rangement", { note:"depuis "+nomPl(de), ...(plus||{}) }); return q; }
  const etiquette = p => { const x = (p.places||[])[0]; p.place = x ? x.pl : ""; };
  /* ranger q d'un produit à une place, qui devient une de ses places. tete : elle sert désormais à préparer */
  function ranger(p, wh, pl, q, tete){ wh = wh||"principal"; const L = (p.places||[]).slice(), i = L.findIndex(x => x.wh===wh && x.pl===pl); if(i<0) L[tete?"unshift":"push"]({ wh, pl }); else if(tete) L.unshift(L.splice(i, 1)[0]); p.places = L; etiquette(p); return deplacer(p, wh, "", pl, q); }
  function oter(p, wh, pl){ const u = unite(p.id, wh, pl); if(u.q>0) deplacer(p, wh, pl, "", u.q); p.places = (p.places||[]).filter(x => !(x.wh===wh && x.pl===pl)); etiquette(p); }
  /* changement d'unité sur place : stockMove a tout ajouté à la première place, on rend à chaque place sa part */
  const photo = p => unites(p).map(u => ({ wh:u.wh, pl:u.pl, q:u.q }));
  function convertir(p, k, avant){ avant.forEach(x => { const tete = placesDe(p, x.wh)[0]||""; if(x.pl!==tete && x.q>0) deplacer(p, x.wh, tete, x.pl, x.q*(k-1)); }); unites(p).forEach(u => { const o = etat(u).ouv; if(o) fermer(o, u, "unite"); }); }

  /* ================== CE QUI EST SORTI DE L'ÉTAGÈRE SANS ÊTRE SORTI DU STOCK : commandes préparées, pas encore remises ================== */
  function prepares(){
    const R = new Map(); (S.orders||[]).forEach(o => { if(o.delivered || o.status==="cancelled" || !(o.dlv && o.dlv.history)) return; const r = prepOf(o); if(!r) return;
      Object.keys(r.ask||{}).forEach(pid => { const p = produit(pid); let q = n0(r.ask[pid])-n0((r.miss||{})[pid]); if(!p || !(q>0)) return; const met = (wh, n) => repartir(p, n, wh, R).forEach(([pl, x]) => { const k = cle(p.id, wh, pl); R.set(k, n0(R.get(k))+x); q -= x; });
        if(r.lots && r.lots[pid]) return r.lots[pid].forEach(l => met(l.wh||"principal", Math.min(q, n0(l.qty)))); prelever(p, q, R).forEach(x => R.set(cle(p.id, x.wh, x.pl), n0(R.get(cle(p.id, x.wh, x.pl)))+x.q)); }); });
    return R;
  }
  /* où prendre q d'un produit, dans le même ordre que la sortie de stock : entrepôt principal d'abord, place de préparation, puis réserves. Le manque n'apparaît pas. */
  function prelever(p, q, deja){
    const by = new Map(), L = []; unites(p).forEach(u => by.set(u.wh, n0(by.get(u.wh))+Math.max(0, u.q-n0(deja && deja.get(u.k))))); let r = q;
    warehouses().map(w => w.id).sort((a, b) => a==="principal"?-1:b==="principal"?1:0).forEach(w => { const n = Math.min(r, n0(by.get(w))); if(n>0){ repartir(p, n, w, deja).forEach(([pl, x]) => L.push({ wh:w, pl, q:x })); r -= n; } }); return L;
  }
  /* rang d'une place sur le chemin depuis la porte : allée, puis emplacement, puis niveau. Sans place ou hors du plan : à la fin */
  function chemin(wh, pl){ codes(wh); return CC[wh||"principal"].R.get(pl)??1e6; }

  /* ================== REGARNIR ==================
     Un produit a une place de préparation et des réserves. On regarnit quand la place ne couvre plus les commandes à préparer et 2 jours de sorties,
     et on apporte de quoi couvrir les commandes et 7 jours, par formats entiers. Rythme : sorties des 30 derniers jours dans cet entrepôt. */
  const SEUIL_J = 2, CIBLE_J = 7;
  function regarnir(wh, prets){
    prets = prets||prepares(); const C = new Map(), d30 = index().d30, R = []; (S.orders||[]).forEach(o => { if(o.delivered || o.status==="cancelled" || prepOf(o)) return; const Q = remainingQty(o); Object.keys(Q).forEach(k => C.set(k, n0(C.get(k))+n0(Q[k]))); });
    (S.products||[]).forEach(p => {
      const t = placesDe(p, wh)[0]; if(!t) return; const U = unites(p).filter(u => u.wh===wh), dispo = u => Math.max(0, attendu(u, prets)), ord = placesDe(p, wh), rang = u => { const i = ord.indexOf(u.pl); return i<0 ? 99 : i; };
      const res = U.filter(u => u.pl!==t && dispo(u)>0 && !etat(u).ouv).sort((a, b) => rang(a)-rang(b)); if(!res.length) return;
      const a = dispo(unite(p.id, wh, t)), tot = a+res.reduce((x, u) => x+dispo(u), 0), q = n0(C.get(String(p.id))), cmd = q ? prelever(p, q, prets).filter(x => x.wh===wh).reduce((x, y) => x+y.q, 0) : 0;
      let v = 0; U.forEach(u => { for(let i = u.L.length-1; i>=0; i--){ const m = u.L[i]; if(String(m.date||m.ts).slice(0, 10)<d30) break; if(SORTIE[m.type]) v -= n0(m.qty); } }); v = Math.max(0, v)/30; if(!(cmd+v>0) || a>=cmd+SEUIL_J*v) return;
      let r = Math.min(tot-a, Math.ceil(cmd+CIBLE_J*v)-a); const de = []; res.forEach(u => { if(r<=0) return; const d = dispo(u), g = packsOf(p).map(k => +k.size).filter(k => k>1 && k<=d).sort((x, y) => y-x)[0]||1, n = Math.min(d, Math.ceil(r/g)*g); de.push({ u, q:n }); r -= n; });
      R.push({ p, wh, t, a, cmd, v, de, q:de.reduce((x, y) => x+y.q, 0), urgent:a<cmd, jours:v>0 ? Math.max(0, a-cmd)/v : null });
    });
    return R.sort((x, y) => y.urgent-x.urgent || (x.jours??99)-(y.jours??99) || x.p.name.localeCompare(y.p.name, "fr"));
  }
  const apporter = x => x.de.forEach(({ u, q }) => deplacer(x.p, x.wh, u.pl, x.t, q));

  /* ================== CODE D'UNE PLACE ================== */
  /* imprimé sur l'étiquette, lu par la caméra ou un lecteur : « PL-A2-1 », et « PL-A2-1@entrepôt » hors de l'entrepôt principal */
  const etiquettePlace = (wh, pl) => "PL-"+pl+(wh && wh!=="principal" ? "@"+wh : "");
  function lirePlace(t, wh){ const m = /^(PL-)?([A-Z]{1,3}\d+(?:-\d+)?)(?:@(.+))?$/i.exec(String(t||"").trim()); if(!m) return null; const w = m[3] || (m[1] ? "principal" : wh||"principal"), pl = m[2].toUpperCase(); return codes(w).some(x => x.code===pl) ? { wh:w, pl } : { wh:w, pl, inconnue:true }; }

  /* ================== FEUILLE DE COMPTAGE ================== */
  const ordre = (a, b) => a.wh.localeCompare(b.wh) || chemin(a.wh, a.pl)-chemin(b.wh, b.pl) || String(a.pl).localeCompare(String(b.pl), "fr", { numeric:true }) || String((produit(a.pid)||{}).name||"").localeCompare(String((produit(b.pid)||{}).name||""), "fr");
  /* la case a-t-elle bougé depuis l'heure t (« AAAA-MM-JJ HH:MM ») ? Une commande préparée depuis a aussi vidé l'étagère. */
  function bouge(u, t){ if(u.L.some(m => n0(m.qty) && quand(m).replace("T", " ").slice(0, 16)>t)) return true;
    return (S.orders||[]).some(o => { if(o.delivered || o.status==="cancelled" || !(o.dlv && o.dlv.history)) return false; const r = prepOf(o); return !!r && String(r.ts||"").replace("T", " ").slice(0, 16)>t && n0((r.ask||{})[u.pid])>0; }); }

  /* ================== BILAN ================== */
  function bilan(de, a){
    const X = index(), dans = m => { const d = String(m.date||m.ts).slice(0, 10); return d>=de && d<=a; }, B = { n:0, justes:0, causes:{}, produits:new Map(), prouvees:0, cases:0, dort:[], perdu:0, ouverts:0 }, val = (pid, q) => q*n0((produit(pid)||{}).cost);
    X.cpt.forEach(({ m, u }) => { if(!dans(m) || m.how==="inventaire" || m.how==="premier inventaire" || !produit(u.pid)) return; B.n++; if(n0(m.q)===n0(m.th)) B.justes++; else B.produits.set(u.pid, n0(B.produits.get(u.pid))+1); });
    const V = new Map(), met = (c, v) => { const k = B.causes[c] = B.causes[c]||{ c, n:0, v:0 }; k.n++; k.v += v; };
    X.U.forEach(u => u.L.forEach(m => { const q = n0(m.qty); if(!q || !produit(m.productId)) return; if(m.enq && m.type!=="rangement" && m.type!=="transfert") V.set(m.enq, n0(V.get(m.enq))+val(m.productId, q)); if(!dans(m)) return; if(m.type==="perte"){ B.perdu -= val(m.productId, q); if(!m.enq) met("note", val(m.productId, q)); } else if(m.type==="inventaire" && !m.enq && m.note!=="premier inventaire") met("inventaire", val(m.productId, q)); }));
    X.clos.forEach((m, cid) => { if(dans(m) && m.cause!=="unite" && produit(m.productId)) met(m.cause, n0(V.get(cid))); });
    const P = presentes(); B.cases = P.length; P.forEach(u => { const e = etat(u); if(e.ouv) B.ouverts++; if(e.e && dans(e.e)) B.prouvees++; }); return B;
  }
  /* stock sans aucune sortie depuis n jours, arrivé depuis au moins n jours : [{ p, q, der, dep, U }], la plus grosse valeur d'abord */
  function dormants(n){ const lim = new Date(Date.parse(today())-n*JOUR).toISOString().slice(0, 10), R = []; (S.products||[]).forEach(p => { const U = unites(p), q = U.reduce((a, u) => a+u.q, 0); if(!(q>0)) return; let der = "", dep = "9"; U.forEach(u => u.L.forEach(m => { const d = String(m.date||m.ts).slice(0, 10); if(SORTIE[m.type] && d>der) der = d; if(n0(m.qty)>0 && m.type!=="rangement" && m.type!=="transfert" && d<dep) dep = d; }));
      if(der<lim && dep<lim) R.push({ p, q, der, dep, v:q*n0(p.cost), U:U.filter(u => u.q>0) }); }); return R.sort((a, b) => b.v-a.v || b.q-a.q); }
  const attendu = (u, prets) => u.q-n0((prets||prepares()).get(u.k));

  /* ================== CONFIANCE ================== */
  const juste = m => m.type==="comptage" ? (n0(m.q)===n0(m.th) || index().clos.has(m.cid)) : m.type==="inventaire" && !m.enq;
  const geste = m => !m.enq && RISQUE[m.type]>0;
  function taux(){ const X = index(); if(X.taux) return X.taux; const N = {}, E = {};
    X.U.forEach(u => { let b = {}; u.L.forEach(m => { if(m.type==="comptage" && juste(m)){ Object.keys(b).forEach(t => { N[t] = (N[t]||0)+b[t]; }); b = {}; } else if(geste(m)) b[m.type] = (b[m.type]||0)+1; }); });
    X.clos.forEach(m => { if(m.lt) E[m.lt] = (E[m.lt]||0)+1; }); const T = {}; Object.keys(RISQUE).forEach(t => { T[t] = (RISQUE[t]*POIDS+n0(E[t]))/(POIDS+n0(N[t])); }); return X.taux = T; }
  /* { c:confiance de 0 à 1, n:gestes, jours, e:dernière preuve, i:sa position, ouv:comptage en écart non expliqué } */
  function etat(u){
    const T = taux(); let i = u.L.length-1, x = 0, n = 0, ouv = null; for(; i>=0; i--){ const m = u.L[i]; if(juste(m)) break; if(m.type==="comptage"){ if(!ouv) ouv = m; } else if(geste(m)){ x += T[m.type]; n++; } }
    const e = i>=0 ? u.L[i] : null, d = e || u.L[0], jours = d ? Math.max(0, (Date.parse(today())-Date.parse(String(d.date||d.ts).slice(0, 10)))/JOUR) : 0;
    return { c:u.q<0 || ouv ? 0 : (e ? .998 : .9)*Math.exp(-x-jours*RISQUE_JOUR), n, jours, e, i, ouv };
  }
  const ton = c => c>=.95 ? "ok" : c>=.88 ? "att" : "ko";

  /* ================== TOURNÉE DU JOUR ================== */
  const secondes = (p, q) => { let r = Math.max(0, q), s = 20; packsOf(p).slice().sort((a, b) => b.size-a.size).forEach(k => { const n = Math.floor(r/k.size); s += 2*n; r -= n*k.size; }); return s+Math.min(r, 300)*.5; };
  function tournee(budget, prets){
    const X = index(), L = []; presentes().forEach(u => { const p = produit(u.pid), e = etat(u); if(e.ouv || e.c>=.985) return; const q = Math.max(0, attendu(u, prets)), s = secondes(p, q), enjeu = Math.max(1, n0(p.cost)||n0(p.price)*.7)*(q*.1+n0(X.v30.get(p.id))/30*7); L.push({ u, c:e.c, s, note:(1-e.c)*(enjeu+2000)/s }); });
    const R = []; let s = 0; L.sort((a, b) => b.note-a.note).forEach(x => { if(R.length && s+x.s>budget) return; R.push(x); s += x.s; });
    return { s, L:R.sort((a, b) => a.u.wh.localeCompare(b.u.wh) || !a.u.pl-!b.u.pl || a.u.pl.localeCompare(b.u.pl, "fr", { numeric:true })) };
  }
  /* écrit un comptage ; rien n'est corrigé ici. Renvoie { d, m } */
  function compter(u, q, how, prets){ const th = attendu(u, prets), m = pousser({ id:u.pid }, u.wh, u.pl, 0, "comptage", { q, th, cid:unCode(), ...(how ? { how } : {}) }); return { d:q-th, m }; }
  /* inventaire classique : la quantité vient d'être remise d'aplomb, c'est une preuve si le produit n'a qu'une case dans l'entrepôt */
  function prouver(p, wh){ const U = unites(p).filter(u => u.wh===wh && u.q!==0); if(U.length>1) return; const u = U[0]||unite(p.id, wh, placesDe(p, wh)[0]||""); pousser(p, u.wh, u.pl, 0, "comptage", { q:u.q, th:u.q, cid:unCode(), how:"inventaire" }); }

  /* ================== PRODUITS QUI SE CONFONDENT ================== */
  const MESURE = /^(\d.*|xs|s|m|l|xl|xxl|cl|ml|litres?|kg|g|cm|mm|petite?s?|moyen(ne)?s?|grande?s?|de|du|des|en|a|et|x|pour|avec)$/;
  const racine = p => normName(p.name||"").replace(/(\d)\s*(cl|ml|l|kg|g|cm|mm)\b/g, "$1$2").split(/[^a-z0-9]+/).filter(w => w && !MESURE.test(w)).map(w => w.replace(/s$/, ""));
  function sosies(p, q){ if(!p || !q || p.id===q.id) return false; const A = racine(p), B = racine(q); if(!A.length || A[0]!==B[0]) return false; const c = A.filter(w => B.includes(w)).length; return c/Math.max(A.length, B.length)>=.5; }
  function voisines(wh, a, b){ if(!a || !b) return false; if(a===b) return true; const C = codes(wh), x = C.find(y => y.code===a), z = C.find(y => y.code===b); return !!x && !!z && x.a===z.a && Math.abs(x.c-z.c)<=1; }

  /* ================== ENQUÊTE ==================
     Chaque erreur laisse une signature chiffrée. On rejoue les gestes depuis la dernière preuve et on garde ceux qui font exactement l'écart. */
  function enquete(cid){
    const X = index(), { m:C, u } = X.cpt.get(cid)||{}; if(!C || X.clos.has(cid)) return null; const P = produit(u.pid); if(!P) return null;
    const d = n0(C.q)-n0(C.th), fin = u.L.indexOf(C); let i = fin-1; while(i>=0 && !juste(u.L[i])) i--; const t0 = i>=0 ? ms(u.L[i]) : 0, t1 = ms(C), G = u.L.slice(i+1, fin).filter(geste), H = [], gros = packsOf(P).reduce((a, k) => Math.max(a, +k.size), 1);
    const T = p => [1, ...packsOf(p).map(k => +k.size).filter(s => s>1)]; let OR = null; const cmd = m => { if(!OR){ OR = new Map(); (S.orders||[]).forEach(o => { OR.set("i"+o.id, o); if(o.num) OR.set("n"+o.num, o); }); } return (m.orderId!=null && OR.get("i"+m.orderId)) || OR.get("n"+m.ref) || null; };
    /* ce qu'on sait de l'autre case : comptée après le geste, son écart confirme ou écarte la piste */
    const add = (cause, w, o) => { if(o.autre){ const A = o.autre, c = [...A.L].reverse().find(y => y.type==="comptage" && ms(y)>=(o.m ? ms(o.m) : t0)); if(c){ const da = n0(c.q)-n0(c.th); o.verifie = da===-d && !X.clos.has(c.cid); o.contre = !o.verifie; w *= o.verifie ? 25 : .03; if(o.verifie) o.cidAutre = c.cid; } } H.push({ cause, w, ...o }); };
    const ici = (q, type) => ({ pid:P.id, wh:u.wh, pl:u.pl, q, type:type||"inventaire" }), la = (v, q, type) => ({ pid:v.pid, wh:v.wh, pl:v.pl, q, type:type||"inventaire" });
    G.forEach(m => {
      const s = m.qty>0 ? 1 : -1, a = Math.abs(m.qty), o = SORTIE[m.type] && cmd(m), lp = (o ? o.lines : ENTREE[m.type] && m.ref ? ((S.purchases||[]).find(x => x.num===m.ref)||{}).lines : null)||[], su = lp.filter(l => l.productId===P.id).map(l => (l.pack && +l.pack.size)||1);
      if(SORTIE[m.type] || ENTREE[m.type]) T(P).forEach(f => { if(a%f || (su.length && !su.includes(f))) return; const n = a/f; if(n>500) return;
        T(P).forEach(g => { if(g===f) return; const w = (su.length ? .35 : .15)*(f===1 || g===1 ? .45 : 1); if(s*n*(g-f)===d) add("format", w, { m, o, n, f, g, fix:[ici(d)] }); else if(n>1 && s*(g-f)===d) add("format", w*.3, { m, o, n:1, f, g, fix:[ici(d)] }); }); });
      if(m.type==="reception" && -m.qty===d && G.some(y => y!==m && y.type===m.type && y.qty===m.qty && Math.abs(ms(m)-ms(y))<=18e5 && G.indexOf(y)<G.indexOf(m))) add("double", .5, { m, fix:[ici(d)] });
      if(m.type==="comptoir" && -m.qty===d && o){ const y = G.find(y => y!==m && y.type==="comptoir" && y.qty===m.qty && Math.abs(ms(m)-ms(y))<=9e5 && G.indexOf(y)<G.indexOf(m)), z = y && cmd(y); if(z && z!==o && z.clientId===o.clientId && (z.lines||[]).length===(o.lines||[]).length) add("double", .45, { m, o, voie:"commande" }); }
    });
    /* une autre case : même produit ailleurs, produit qui lui ressemble, produit voisin */
    X.U.forEach(v => {
      if(v===u) return; const meme = v.pid===P.id, Q = meme ? P : produit(v.pid); if(!Q) return; const so = !meme && sosies(P, Q), pres = v.wh===u.wh && voisines(u.wh, u.pl, v.pl); if(!meme && !so && !pres) return;
      const sert = v.L.some(m => SORTIE[m.type]), w = meme ? .2 : (so ? (pres ? .3 : v.wh===u.wh ? .15 : .04) : .04)*(sert ? 1 : .15), cause = meme ? "place" : "produit", fix = () => meme ? [ici(d, "rangement"), la(v, -d, "rangement")] : [ici(d), la(v, -d)];
      if(d>0) G.forEach(m => { if(SORTIE[m.type] && -m.qty===d && v.q>=d) add(cause, w, { m, o:cmd(m), autre:v, fix:fix() }); });
      else v.L.forEach(m => { const t = ms(m); if(SORTIE[m.type] && m.qty===d && t>=t0 && t<=t1) add(cause, w, { m, o:cmd(m), autre:v, inverse:true, fix:fix() }); });
      if(meme && (d<0 ? v.q>0 || placesDe(P, v.wh).includes(v.pl) : v.q>=d)) add("transfert", gros>1 && d%gros===0 ? .1 : .04, { autre:v, fix:fix() });
    });
    if(d<0){
      (S.orders||[]).forEach(o => { if(o.delivered || o.status==="cancelled" || ms({ ts:o.date })>t1 || !(o.lines||[]).some(l => l.productId===P.id) || prepOf(o)) return; if(n0(remainingQty(o)[P.id])===-d) add("oubli", .3, { o, voie:"commande" }); });
      const m = G.filter(y => ENTREE[y.type] && y.qty>=-d).pop(); if(m && (gros===1 || d%gros===0)) add("manquant", .06, { m, fix:[ici(d)] });
      add("perte", -d<=3*(packsOf(P).length ? Math.min(...packsOf(P).map(k => +k.size)) : 1) ? .06 : .02, { fix:[ici(d, "perte")] });
    } else add("inconnu", .015, { fix:[ici(d)] });
    /* plusieurs gestes peuvent porter la même signature : une seule piste, avec la liste des gestes possibles */
    const K = new Map(); H.forEach(h => { const k = h.cause+"|"+(h.autre ? h.autre.k : "")+"|"+!!h.inverse, g = K.get(k); if(!g) return K.set(k, { ...h, ms:h.m ? [h.m] : [], os:h.o ? [h.o] : [] }); g.w += h.w; if(h.m && !g.ms.includes(h.m)) g.ms.push(h.m); if(h.o && !g.os.includes(h.o)) g.os.push(h.o); if(h.m && (!g.m || ms(h.m)>=ms(g.m))) Object.assign(g, { m:h.m, o:h.o, n:h.n, f:h.f, g:h.g, fix:h.fix, voie:h.voie }); });
    const L = [...K.values()], tot = L.reduce((a, h) => a+h.w, 0); L.forEach(h => { h.pc = h.w/tot; });
    return { cid, m:C, u, p:P, d, t0:i>=0 ? u.L[i] : null, gestes:G.length, H:L.sort((a, b) => b.w-a.w) };
  }
  const ouvertes = () => { const X = index(), L = []; X.U.forEach(u => { const o = u.L.length && produit(u.pid) && etat(u).ouv; if(o) L.push(o.cid); }); return L; };
  const fermer = (c, u, cause, plus) => pousser({ id:u.pid }, u.wh, u.pl, 0, "enquete", { enq:c.cid, cause, ...(plus||{}) });
  const NOM = { format:"mauvais format noté", double:"geste validé deux fois", produit:"produit confondu", place:"pris à une autre place", transfert:"déplacement non noté", oubli:"commande partie sans être remise", manquant:"livraison fournisseur incomplète", perte:"perte sans trace", inconnu:"cause inconnue", note:"perte notée directement", inventaire:"écart corrigé à l'inventaire habituel", unite:"unité du produit changée" };
  /* applique une piste. Renvoie { ko } si le stock ne permet pas la correction */
  function resoudre(E, h){
    const note = NOM[h.cause][0].toUpperCase()+NOM[h.cause].slice(1)+(h.m && h.m.ref ? " ("+h.m.ref+")" : h.o ? " ("+h.o.num+")" : ""), F = h.voie==="commande" ? [] : h.fix;
    const parP = {}; F.forEach(f => { if(f.type!=="rangement") parP[f.pid] = n0(parP[f.pid])+f.q; }); if(F.some(f => f.q<0 && unite(f.pid, f.wh, f.pl).q+f.q<0) || Object.keys(parP).some(id => n0(produit(id).stock)+parP[id]<0)) return { ko:"Le stock enregistré ne permet plus cette correction. Recomptez la place." };
    F.slice().sort((a, b) => b.q-a.q).forEach(f => { const p = produit(f.pid), plus = { pl:f.pl, enq:E.cid, cause:h.cause };
      if(f.type==="rangement") return pousser(p, f.wh, f.pl, f.q, f.wh===h.autre.wh && f.wh===E.u.wh ? "rangement" : "transfert", { note, enq:E.cid, cause:h.cause });
      if(LOT.suivi(p)) LOT.ajuster(p, f.q, note, f.wh, plus, f.type); else stockMove(p, f.q, f.type, (h.m&&h.m.ref)||"", note, f.wh, plus); });
    fermer(E.m, E.u, h.cause, { note, ...(h.m ? { lt:h.m.type, ref:h.m.ref||"" } : h.o ? { ref:h.o.num } : {}) });
    if(h.verifie && h.cidAutre && !index().clos.has(h.cidAutre)) fermer({ cid:h.cidAutre }, h.autre, h.cause, { note });
    return { note };
  }

  /* ================== RANGEMENT ================== */
  const sorties = p => unites(p).reduce((a, u) => a+u.s30, 0);
  /* rang de chaque produit : 0 = celui qui sort le plus souvent. Sans aucune vente, tout est au milieu. */
  function rangs(){ const V = (S.products||[]).filter(p => p.active!==false).map(p => [p.id, sorties(p)]).sort((a, b) => b[1]-a[1]), R = new Map(), der = V.filter(x => x[1]>0).length; V.forEach(([id, n], i) => R.set(id, !der ? .5 : n>0 ? i/Math.max(1, V.length-1) : Math.max(.6, (der+(V.length-der)/2)/V.length))); return R; }
  /* places possibles, la meilleure d'abord : [{ code, note, R:[[bien, raison]] }]. occ : Map place → produits déjà prévus */
  function conseil(p, wh, occ, rg){
    wh = wh||"principal"; occ = occ||occupation(wh); const r = (rg||rangs()).get(p.id)??.5, siennes = placesDe(p, wh), C = codes(wh), so = new Map(); C.forEach(l => { const s = (occ.get(l.code)||[]).find(q => sosies(p, q)); if(s){ const k = l.a+"|"+l.c; so.set(k, { q:s, code:l.code }); } });
    return C.map(l => { const la = (occ.get(l.code)||[]).filter(q => q.id!==p.id), chez = siennes.includes(l.code); if(la.length && !chez) return null; const s = [l.c-1, l.c, l.c+1].map(c => so.get(l.a+"|"+c)).find(Boolean), R = []; let n = 1-Math.abs(l.loin-r);
      if(chez){ n += .6; R.push([true, "Le même produit y est déjà"]); } if(s){ n -= .8; R.push([false, s.q.name+" est juste à côté ("+s.code+"), ils se confondent"]); } else R.push([true, "Aucun produit qui lui ressemble à côté"]);
      R.push([Math.abs(l.loin-r)<.35, (l.loin<.34 ? "Près de la porte" : l.loin<.67 ? "À mi-chemin de la porte" : "Loin de la porte")+(sorties(p) ? ", "+(r<.34 ? "il sort souvent" : r<.67 ? "il sort de temps en temps" : "il sort rarement") : "")]); return { code:l.code, note:n, R }; }).filter(Boolean).sort((a, b) => b.note-a.note);
  }
  function occupation(wh){ const O = new Map(), met = (pl, p) => { const L = O.get(pl)||[]; if(!L.includes(p)){ L.push(p); O.set(pl, L); } }; (S.products||[]).forEach(p => { if(p.active!==false && p.replacedBy==null) placesDe(p, wh).forEach(pl => met(pl, p)); }); presentes(wh).forEach(u => { if(u.pl) met(u.pl, produit(u.pid)); }); return O; }
  /* propose une place à tous les produits qui n'en ont pas, du plus demandé au moins demandé : [{ p, code }] */
  function planifier(wh){ const occ = occupation(wh), rg = rangs(); return (S.products||[]).filter(p => p.active!==false && p.replacedBy==null && !placesDe(p, wh).length && (wh==="principal" || unites(p).some(u => u.wh===wh && u.q>0))).sort((a, b) => rg.get(a.id)-rg.get(b.id) || a.name.localeCompare(b.name, "fr")).map(p => { const x = conseil(p, wh, occ, rg)[0]; if(x) occ.set(x.code, [p]); return { p, code:x ? x.code : "" }; }); }
  const aRanger = wh => presentes(wh).filter(u => !u.pl && u.q>0 && codes(u.wh).length);
  /* échanges de places utiles : un produit qui sort beaucoup est loin, un autre qui sort peu est près */
  function echanges(wh){
    const C = new Map(codes(wh).map(x => [x.code, x])), O = occupation(wh), L = []; O.forEach((ps, pl) => { const l = C.get(pl); if(l && ps.length===1 && placesDe(ps[0], wh)[0]===pl) L.push({ p:ps[0], l, n:sorties(ps[0]) }); });
    const gene = (x, pl, sauf) => L.some(o => o!==x && o!==sauf && sosies(o.p, x.p) && voisines(wh, pl, o.l.code)), R = [];
    for(let i = 0; i<L.length; i++) for(let j = 0; j<L.length; j++){ const a = L[i], b = L[j]; if(a.n>b.n && a.l.h===b.l.h && a.n-b.n>=3 && a.l.d-b.l.d>=3 && !gene(a, b.l.code, b) && !gene(b, a.l.code, a)) R.push({ a, b, g:(a.n-b.n)*(a.l.d-b.l.d) }); }
    const vu = new Set(); return R.sort((x, y) => y.g-x.g).filter(r => !vu.has(r.a.p.id) && !vu.has(r.b.p.id) && vu.add(r.a.p.id) && vu.add(r.b.p.id)).slice(0, 5);
  }
  function echanger(wh, a, pa, b, pb){ const qa = unite(a.id, wh, pa).q, qb = unite(b.id, wh, pb).q, mut = (p, de, vers) => { p.places = (p.places||[]).map(x => x.wh===wh && x.pl===de ? { wh, pl:vers } : x); etiquette(p); }; deplacer(a, wh, pa, pb, qa); deplacer(b, wh, pb, pa, qb); mut(a, pa, pb); mut(b, pb, pa); }

  /* ================== DANS LE TEMPS ================== */
  /* quantités par case à la fin d'un jour (AAAA-MM-JJ) */
  function aDate(jour){ const R = new Map(); index().U.forEach(u => { let q = 0; for(const m of u.L){ if(String(m.date||m.ts).slice(0, 10)>jour) continue; q += n0(m.qty); } if(q) R.set(u.k, q); }); return R; }
  /* ce qui est entré et sorti entre deux jours : avant + entré − vendu + retours − perdu ± écart = après */
  function flux(pid, de, a){ const F = { avant:0, entre:0, vendu:0, rendu:0, perdu:0, ecart:0, apres:0 }; unites(pid).forEach(u => u.L.forEach(m => { const d = String(m.date||m.ts).slice(0, 10), q = n0(m.qty); if(d>a) return; F.apres += q; if(d<de){ F.avant += q; return; }
      if(SORTIE[m.type] || m.type==="correction") F.vendu -= q; else if(m.type==="retour" || m.type==="annulation") F.rendu += q; else if(m.type==="perte") F.perdu -= q; else if(m.type==="inventaire") F.ecart += q; else if(m.type!=="rangement" && m.type!=="transfert" && m.type!=="lot") F.entre += q; })); return F; }

  /* ================== DEUX POSTES ================== */
  /* même enquête fermée ici et ailleurs : la correction d'ici est retirée, celle du serveur reste */
  function garde(base, local, remote, merged){
    const out = []; if(!Array.isArray(merged.stockMoves)) return out; const ids = st => new Set(((st&&st.stockMoves)||[]).map(m => String(m&&m.id))), B = ids(base), R = ids(remote), k = m => cle(m.productId, m.wh, m.pl);
    const d = ((remote&&remote.stockMoves)||[]).filter(m => m && m.type==="enquete" && !B.has(String(m.id))); if(!d.length) return out; const enqs = new Set(d.map(m => m.enq)), cases = new Set(d.map(k));
    const ici = m => m && !B.has(String(m.id)) && !R.has(String(m.id)), miens = new Set(merged.stockMoves.filter(m => ici(m) && m.type==="enquete" && (enqs.has(m.enq) || cases.has(k(m)))).map(m => m.enq)); if(!miens.size) return out;
    const enMoins = new Map(); merged.stockMoves = merged.stockMoves.filter(m => { if(!ici(m) || !miens.has(m.enq)) return true; if(m.qty) enMoins.set(m.productId, n0(enMoins.get(m.productId))+n0(m.qty)); if(m.type==="enquete") out.push({ kind:"enq", num:(m.note||m.cause||""), amount:0, method:"", by:m.by||"", d:new Date().toISOString() }); return false; });
    const I = st => new Map(((st&&st.products)||[]).map(p => [p.id, p])), Pb = I(base), Pl = I(local), Pr = I(remote);
    (merged.products||[]).forEach(p => { if(!enMoins.has(p.id)) return; const b = Pb.get(p.id), l = Pl.get(p.id), r = Pr.get(p.id); if(b && l && r) p.stock = Math.max(0, n0(r.stock)+n0(l.stock)-n0(b.stock)-enMoins.get(p.id)); });
    return out;
  }
  function alertes(){ const L = ouvertes(); if(!L.length) return []; return [{ lvl:"warn", cat:"Stock", title:L.length+" écart"+(L.length>1?"s":"")+" de comptage à expliquer", detail:L.slice(0, 4).map(c => { const { u, m } = index().cpt.get(c), p = produit(u.pid); return p.name+(u.pl ? " en "+u.pl : "")+" ("+(m.q>m.th?"+":"−")+qtyTxt(p, Math.abs(m.q-m.th))+")"; }).join(" · "), go:{ tab:"products", vif:"enquetes" } }]; }

  return { RISQUE, SORTIE, plan, dessiner, codes, placesDe, index, unites, unite, parCle, presentes, repartir, placer, deplacer, ranger, oter, photo, convertir, prepares, prelever, chemin, regarnir, apporter, etiquettePlace, lirePlace, ordre, bouge, bilan, dormants, attendu, etat, taux, ton, tournee, secondes, compter, prouver, sosies, voisines, enquete, ouvertes, resoudre, fermer, NOM, conseil, occupation, rangs, planifier, aRanger, echanges, echanger, sorties, aDate, flux, garde, alertes, produit, cle };
})();
window.VIF = VIF;
