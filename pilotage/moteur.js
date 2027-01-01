/* ============================================================
   DISTRIVIA Gestion — Pilotage : les calculs (écrans dans ecrans.js)
   L'argent disponible, le stock et le résultat des 90 prochains jours, simulés jour par jour à partir des opérations de Gestion :
   ventes et habitudes de paiement, commandes à livrer, stock et prévisions d'achat (PREV), dettes et TVA (CPT), charges du mois,
   coût des voyages. Puis des décisions chiffrées, chacune avec ses raisons, et la recherche du meilleur plan.
   Aucune IA, aucun hasard : les mêmes données donnent toujours le même résultat. Ce qui est supposé est dit (sur : "solide", "moyenne",
   "hypothese"). Rien n'est enregistré par ce fichier.

   Réglages, dans S.settings.pilotage (aucun champ ajouté ailleurs) :
   - solde   : { m, ref, le, par } argent compté à la main ; ref = argent vu par la comptabilité à cet instant. Argent du jour = m + mouvements depuis ;
   - seuil   : argent à garder en sécurité ; marge : marge minimum (%) ; dormant : jours de stock au-delà desquels un produit dort ;
   - acompte : part payée à la commande pour une importation (%) ; local : surcoût d'un dépannage acheté à Dakar (%) ;
   - part, delai : part des ventes payée tout de suite (%) et délai des autres (jours), tant que Gestion n'a pas assez de ventes pour les mesurer ;
   - charges : [{ id, n, cat, j, m, off }] charges qui reviennent chaque mois, le jour j ;
   - zones   : { zone : coût d'un voyage } ;
   - choix   : [{ id, d, o, t, c, le, par, av, res, min, ref, fin }] décisions retenues ; reperes : [{ id, le, par, s:[…] }] prévisions gardées pour comparer.
   Chargé AVANT le script principal : rien n'est lu dans l'application au chargement.
   ============================================================ */
const PIL = (function(){
  "use strict";
  const H = 90, N = 620, n0 = v => +v||0, r0 = Math.round, somme = (L, f) => L.reduce((a, x) => a+f(x), 0), j10 = d => String(d||"").slice(0,10);
  const borne = (v, a, z) => Math.max(a, Math.min(z, v)), TRESO = ["571","521","5521","5522","5523"];
  const treso = au => { if(!CPT.soldes) return 0; const s = CPT.soldes(au||today()); return somme(TRESO, a => n0(s[a])); };
  const livre = o => o.status!=="cancelled" && (o.delivered || (o.shipments||[]).length>0);
  const memeCat = (a, b) => a===b || (/^Salaires/.test(a||"") && /^Salaires/.test(b||""));
  const importe = s => !!s && !/s[ée]n[ée]gal|dakar|local/i.test(s.zone||"");

  function reglages(){
    const r = (S.settings && S.settings.pilotage) || {}, ou = (v, d) => v==null || v==="" || isNaN(+v) ? d : +v;
    return { brut:r, solde:r.solde||null, seuil:r.seuil==null || r.seuil==="" ? null : Math.max(0, +r.seuil), marge:ou(r.marge, 15), dormant:Math.max(30, ou(r.dormant, 120)), acompte:borne(ou(r.acompte, 30), 0, 100), local:Math.max(0, ou(r.local, 15)),
      part:borne(ou(r.part, 50), 0, 100), delai:Math.max(0, ou(r.delai, 30)), charges:(Array.isArray(r.charges) ? r.charges : []).filter(c => c && !c.off), zones:r.zones||{}, choix:Array.isArray(r.choix) ? r.choix : [], reperes:Array.isArray(r.reperes) ? r.reperes : [] };
  }
  const SCENARIO = { ventes:0, paie:0, retard:0, cout:0 };

  /* ================== CE QUE GESTION SAIT ================== */
  /* voyages : une zone livrée un jour donné = un voyage ; les retraits à l'entrepôt ne comptent pas */
  function zoneDe(o){ const c = clientDe(o); return o.deliveryMode==="pickup" || o.channel==="comptoir" ? "" : (c && String(c.zone||"").trim()) || "Zone non précisée"; }
  let parId = null; const clientDe = o => { if(!parId || parId.L!==S.clients || parId.n!==S.clients.length){ parId = new Map(S.clients.map(c => [c.id, c])); parId.L = S.clients; parId.n = S.clients.length; } return parId.get(o.clientId); };
  const envois = o => (o.shipments||[]).length ? o.shipments.map(s => j10(s.date||o.date)) : o.delivered ? [j10(o.deliveredDate||o.date)] : [];
  function voyages(T, jours){
    const Z = {}; let premier = T; const vus = new Map();
    (S.orders||[]).forEach(o => { if(!livre(o)) return; const z = zoneDe(o); if(!z) return; envois(o).forEach(d => { const j = PREV.jour(d); if(isNaN(j) || j>T || j<=T-jours) return; premier = Math.min(premier, j); const k = z+"|"+d; (vus.get(k) || vus.set(k, new Set()).get(k)).add(o.id); }); });
    vus.forEach((s, k) => { const z = k.slice(0, k.lastIndexOf("|")), x = Z[z] || (Z[z] = { z, voy:0, cmd:0 }); x.voy++; x.cmd += s.size; });
    const obs = Math.max(14, T-premier+1); Object.values(Z).forEach(x => { x.sem = x.voy/obs*7; }); return { Z, vus, obs };
  }
  /* habitudes de paiement d'un client : jours entre l'échéance et le dernier versement, sur ses commandes soldées */
  function habitudes(T){
    const C = new Map(), tous = []; let tot = 0, vite = 0, ret = 0, poids = 0, n = 0;
    (S.orders||[]).forEach(o => { if(!livre(o) || o.status==="cancelled") return; const j0 = PREV.jour(j10(o.deliveredDate||o.date)); if(isNaN(j0) || j0<T-365) return;
      const E = DistriviaCalcul.payEvents(o).filter(p => n0(p.amount)>0), m = DistriviaCalcul.orderTotal(o); if(!(m>0)) return;
      if(j0>=T-180){ n++; tot += m; E.forEach(p => { const d = Math.max(0, PREV.jour(j10(p.date))-j0), a = Math.min(m, n0(p.amount)); if(d<=3) vite += a; else { ret += a*d; poids += a; } }); const du = orderDue(o); if(du>0 && T-j0>3){ ret += du*(T-j0); poids += du; } }
      if(o.payMode!=="credit" || orderDue(o)>0 || !E.length) return;
      const ech = o.dueDate ? PREV.jour(o.dueDate) : j0, der = Math.max(...E.map(p => PREV.jour(j10(p.date)))), x = Math.max(0, der-ech); tous.push(x); (C.get(o.clientId) || C.set(o.clientId, []).get(o.clientId)).push({ j:j0, x }); });
    const moy = L => L.length ? somme(L, x => x)/L.length : 0, gen = tous.length>=5 ? moy(tous) : null;
    return { n, part:n>=8 && tot>0 ? Math.min(1, vite/tot) : null, delai:n>=8 && poids>0 ? r0(ret/poids) : null,
      de:id => { const L = (C.get(id)||[]).sort((a, b) => b.j-a.j); return L.length>=2 ? { j:r0(moy(L.slice(0, 8).map(x => x.x))), n:L.length, recent:L.length>=5 ? r0(moy(L.slice(0, 2).map(x => x.x))) : null, avant:L.length>=5 ? r0(moy(L.slice(2, 8).map(x => x.x))) : null } : { j:gen==null ? 0 : r0(gen), n:0 }; } };
  }

  /* tout ce dont la simulation a besoin, lu une seule fois */
  function lire(){
    const R = reglages(), A = PREV.tout(), X = A.X, T = X.T, taux = tvaRate(), h = habitudes(T), jourDe = d => PREV.jour(d)-T;
    const vu = treso(), D = { R, T, X, A, taux, h, vu, connu:!!R.solde || !!(CPT.depart && (CPT.depart() || CPT.closJusqua())), solde:R.solde ? n0(R.solde.m)+vu-n0(R.solde.ref) : vu };
    D.comptant = h.part!=null ? h.part : R.part/100; D.delaiV = h.delai!=null ? h.delai : R.delai; D.mesure = h.part!=null;

    // ventes encore à encaisser : échéance + retard habituel du client ; au-delà de ce retard : 21 jours, et 30 s'il est dépassé de plus de 15 jours
    D.creances = []; D.alivrer = [];
    (S.orders||[]).forEach(o => { if(o.status==="cancelled") return; const du = orderReceivable(o), hc = () => h.de(o.clientId);
      if(du>0){ const e = jourDe(o.payMode==="credit" && o.dueDate ? o.dueDate : j10(o.deliveredDate||o.date)), lag = hc().j; D.creances.push({ o, c:o.clientId, n:o.num, m:du, e, lag, credit:o.payMode==="credit", tard:e<0, perdu:-e>lag+15, j:-e>lag+15 ? 30 : -e>lag ? 21 : Math.max(3, e+lag) }); }
      if(!o.delivered){ const reste = Math.max(0, orderDue(o)-du), prevue = o.dlv && o.dlv.planned, p = prevue ? jourDe(prevue) : null, age = -jourDe(o.date); const q = DistriviaCalcul.remainingQty(o); let cout = 0, val = 0; (o.lines||[]).forEach(l => { const k = q[l.productId]; if(!(k>0)) return; const v = Math.min(k, n0(l.qty)); q[l.productId] -= v; val += v*n0(l.price); cout += v*n0((PROD().get(l.productId)||{}).cost); });
        if(!(val>0)) return; const retard = p!=null ? p<0 : age>3; D.alivrer.push({ o, c:o.clientId, n:o.num, m:reste, val, ht:taux>0 && o.tvaApplicable!==false ? val/(1+taux/100) : val, cout, retard, depuis:p!=null ? Math.max(0, -p) : age, liv:p!=null && p>=1 ? p : retard ? 7 : 2, credit:o.payMode==="credit", ech:o.dueDate ? jourDe(o.dueDate) : null, terme:n0((clientDe(o)||{}).payTerms)||30, lag:hc().j }); } });

    // achats : ce qui reste dû, et la marchandise en route
    D.dettes = []; (S.purchases||[]).forEach(p => { const d = CPT.dette ? CPT.dette(p) : null; if(!d) return; const ouvert = ACH.ouvert(p), s = ACH.fourn(p), eta = p.eta || (p.date && n0((s||{}).delay)>0 ? PREV.plus(p.date, n0(s.delay)) : ""), a = eta ? jourDe(eta) : null, arr = a==null || a<1 ? 7 : a, nf = s ? s.name : ACH.nomF(p), L = [];
      const reste = ouvert ? Math.max(0, d.total-d.paye) : d.reste; if(!(reste>0)) return;
      if(p.payDue) L.push([Math.max(1, jourDe(p.payDue)), reste]); else { const recu = Math.min(reste, d.reste), a2 = reste-recu; if(recu>0) L.push([7, recu]); if(a2>0) L.push([arr, a2]); }
      L.forEach(([j, m], i) => D.dettes.push({ id:p.id, k:p.id+":"+i, p, s, n:p.num, nf, m, j, route:ouvert && !(d.reste>0 && !i && L.length>1), imp:importe(s), sansDate:!p.payDue, date:!!p.payDue, echue:!!p.payDue && p.payDue<today() })); });

    // produits : demande de chaque jour (fêtes comprises), délai, format, prix vraiment pratiqué
    const PV = new Map(); (S.orders||[]).forEach(o => { if(o.status==="cancelled" || !o.date || PREV.jour(o.date)<T-90) return; (o.lines||[]).forEach(l => { const q = n0(l.qty), v = PV.get(l.productId) || PV.set(l.productId, { q:0, v:0 }).get(l.productId); v.q += q; v.v += q*n0(l.price); }); });
    D.produits = A.L.filter(r => r.rate>0).map(r => { const p = r.p, pv = PV.get(p.id), prix = pv && pv.q>0 && pv.v>0 ? pv.v/pv.q : n0(p.price), dem = new Float64Array(N+1), cum = new Float64Array(N+1); for(let i = 1; i<=N; i++){ dem[i] = r.rate*(1+PREV.effet(X.E, T+i, p.family)); cum[i] = cum[i-1]+dem[i]; }
      const dl = r.dl.src==="inconnu" ? { j:15, src:"suppose" } : r.dl, k = r.reco && r.reco.pack || defPackOf(p), arrive = new Int16Array(H+2); for(let j = 1; j<=H+1; j++) arrive[j] = Math.max(j+1, PREV.arrivee(r.s, dl, T+j, X.R)-T);
      let tv = 0, der = null; (S.purchases||[]).forEach(a => { if(!der || String(a.date)>=String(der.date)) if(ACH.lignes(a).some(l => l.productId===p.id)) der = a; }); if(der){ const t = ACH.tvaBiens(der)+ACH.fraisTVA(der), m = n0(der.amount)-t; if(t>0 && m>0) tv = t/m; }
      return { p, r, rate:r.rate, prix, ht:taux>0 ? prix/(1+taux/100) : prix, cout:n0(p.cost), stock:Math.max(0, r.libre), manque:Math.max(0, -r.libre), dem, cum, route:r.route, s:r.s, sid:r.s ? r.s.id : 0, imp:importe(r.s), dl, arrive, taille:k ? +k.size : 1, pack:k||null, alerte:r.alerte, tv, sur:r.sur }; });
    D.secu = X.R.secu; D.couv = X.R.couv;
    const M = somme(D.produits, x => x.rate*x.ht); D.tauxMarge = M>0 ? somme(D.produits, x => x.rate*(x.ht-x.cout))/M : 0;

    // charges du mois : celles déjà payées ce mois-ci (dépense de la même nature, au moins la moitié) ne sont pas comptées deux fois
    const mois = today().slice(0,7), lie = ACH.liees ? ACH.liees() : new Map(), dep = (S.expenses||[]).filter(e => !lie.has(e.id)); D.charges = [];
    const fait = new Map(); R.charges.slice().sort((a, b) => n0(b.m)-n0(a.m)).forEach(c => { const dispo = somme(dep.filter(e => j10(e.date).slice(0,7)===mois && memeCat(e.category, c.cat)), e => n0(e.amount))-(fait.get(c.cat)||0), paye = dispo>=n0(c.m)*.5 && n0(c.m)>0; if(paye) fait.set(c.cat, (fait.get(c.cat)||0)+Math.min(dispo, n0(c.m)));
      const L = []; for(let i = 0; i<5; i++){ const d = new Date(Date.UTC(+mois.slice(0,4), +mois.slice(5)-1+i+1, 0)), dernier = d.getUTCDate(), iso = d.toISOString().slice(0,8)+String(Math.min(dernier, Math.max(1, n0(c.j)))).padStart(2,"0"), j = jourDe(iso); if(j>=1 && j<=H && !(i===0 && paye)) L.push(j); else if(i===0 && j<1 && !paye && j>-10) L.push(1); } D.charges.push({ ...c, L, paye }); });
    // autres dépenses : moyenne des 90 derniers jours, sans ce qui est déjà compté ailleurs
    const zonesCh = Object.keys(R.zones).some(z => n0(R.zones[z])>0), autres = dep.filter(e => { const j = jourDe(j10(e.date)); return j<=0 && j>-90 && e.category!=="Achat marchandise" && e.category!=="Douane / transit" && !(zonesCh && e.category==="Transport / carburant") && !R.charges.some(c => memeCat(c.cat, e.category)); });
    const prem = autres.length ? Math.min(...autres.map(e => jourDe(j10(e.date)))) : 0; D.divers = autres.length ? Math.max(0, somme(autres, e => n0(e.amount)))/Math.max(30, 1-prem) : 0;
    D.reperees = reperees(dep, R, mois);

    // voyages et TVA
    const V = voyages(T, 90); D.obs = V.obs; D.zones = Object.values(V.Z).map(z => ({ ...z, cout:n0(R.zones[z.z]), connu:R.zones[z.z]!=null && R.zones[z.z]!=="" })).sort((a, b) => b.voy-a.voy);
    D.tva0 = 0; D.tvaDue = 0; if(taux>0 && CPT.tva){ const d = new Date(Date.UTC(+mois.slice(0,4), +mois.slice(5)-2, 1)).toISOString().slice(0,7), c = CPT.tva(mois+"-01", today()); D.tva0 = c.collectee-c.deductible-c.report; if(+today().slice(8)<15) D.tvaDue = Math.max(0, CPT.tva(d+"-01", d+"-31").aPayer); }
    D.seuil = R.seuil!=null ? R.seuil : Math.ceil((somme(D.charges, c => n0(c.m))+D.divers*30)/1e5)*1e5; D.auto = R.seuil==null;
    return D;
  }
  let mP = null; const PROD = () => { if(!mP || mP.L!==S.products || mP.n!==S.products.length){ mP = new Map(S.products.map(p => [p.id, p])); mP.L = S.products; mP.n = S.products.length; } return mP; };
  /* charges vues plusieurs mois de suite dans les dépenses, pas encore déclarées */
  function reperees(dep, R, mois){
    const G = {}; dep.forEach(e => { const m = j10(e.date).slice(0,7); if(!e.category || m>=mois || n0(e.amount)<=0 || !/Loyer|Salaires|lectricit|Administratif/.test(e.category)) return; const k = /^Salaires/.test(e.category) ? "Salaires" : e.category, g = G[k] || (G[k] = {}); (g[m] || (g[m] = { m:0, j:[] })).m += n0(e.amount); g[m].j.push(+j10(e.date).slice(8)); });
    return Object.keys(G).map(k => { const L = Object.keys(G[k]).sort().slice(-3); return { cat:k, mois:L.length, m:r0(somme(L, x => G[k][x].m)/L.length), j:Math.max(...G[k][L[L.length-1]].j) }; }).filter(x => x.mois>=2 && !R.charges.some(c => memeCat(c.cat, x.cat)));
  }

  /* ================== SIMULATION, JOUR PAR JOUR ==================
     F = effets des décisions choisies : [{ paie:{ commande:[[jour, part]] }, livrer:jour, achat:[{ i:produit, j, q, k }], couv:{ fournisseur:part }, etaler:{ dette:jours },
     prix:{ produit:[prix, effet sur les ventes] }, solder:{ produit:[remise, par jour] }, ca:{ jour, de }, voy:{ zone:voyages par semaine } }] */
  function simuler(D, X, F){
    X = { ...SCENARIO, ...X }; F = F||[]; const E = { paie:{}, couv:{}, etaler:{}, prix:{}, solder:{}, voy:{}, achat:[], ca:[], livrer:0 };
    F.forEach(f => { ["paie","couv","etaler","prix","solder","voy"].forEach(k => Object.assign(E[k], f[k])); if(f.livrer) E.livrer = f.livrer; if(f.achat) E.achat.push(...f.achat); if(f.ca) E.ca.push(f.ca); });
    const ent = new Float64Array(H+1), sor = new Float64Array(H+1), solde = new Float64Array(H+1), ev = [], plan = new Map(), taux = D.taux/100;
    const recu = (j, m, t, g) => { j = Math.max(1, r0(j)); if(j>H || !(m>0)) return; ent[j] += m; ev.push({ j, m, t, g }); }, paye = (j, m, t, g) => { j = Math.max(1, r0(j)); if(j>H || !(m>0)) return; sor[j] += m; ev.push({ j, m:-m, t, g }); };
    const nom = c => clientName(c); let ca = 0, caHT = 0, marge = 0, perte = 0, liv = 0, charges = 0, divers = 0; const coll = new Float64Array(H+1), ded = new Float64Array(H+1), surcout = 1+X.cout/100;
    D.creances.forEach(k => { const L = E.paie[k.o.id], t = k.n+", "+nom(k.c); if(L) L.forEach(([j, p]) => recu(j+X.paie, k.m*p, t, "client")); else recu(k.j+X.paie, k.m, t, "client"); });
    D.alivrer.forEach(k => { const j = k.retard && E.livrer ? E.livrer : k.liv; if(j>H) return; const t = k.n+", "+nom(k.c); recu(k.credit ? Math.max(j, k.ech!=null ? k.ech : j+k.terme)+k.lag+X.paie : j, k.m, t, "livrer"); ca += k.val; caHT += k.ht; marge += k.ht-k.cout; coll[j] += k.val-k.ht; });
    D.dettes.forEach(d => { const e = E.etaler[d.k], t = (d.route ? "Achat " : "Dette ")+d.n+", "+d.nf, j = d.j+(d.route && d.imp && !d.date ? X.retard : 0); if(e){ paye(j, d.m/2, t+", première moitié", "achat"); paye(j+e, d.m/2, t+", seconde moitié", "achat"); } else paye(j, d.m, t, "achat"); });
    D.charges.forEach(c => c.L.forEach(j => { paye(j, n0(c.m), c.n, "charge"); charges += n0(c.m); }));
    // un achat à prévoir : acompte à la commande pour une importation, le reste à l'arrivée
    const commande = (x, j, a, q, k, urgent) => { const ht = q*x.cout*k, m = ht*(1+x.tv), ac = x.imp && !urgent ? D.R.acompte/100 : 0, g = j+"|"+a+"|"+(urgent ? "u" : x.sid); let c = plan.get(g); if(!c) plan.set(g, c = { j, a, s:urgent ? null : x.s, urgent:!!urgent, m:0, ac, L:[] }); c.m += m; c.L.push({ p:x.p, q, pack:x.pack, taille:x.taille }); if(a<=H) ded[a] += m-ht; };
    const P = D.produits.map((x, i) => { const pr = E.prix[x.p.id], so = E.solder[x.p.id], st = new Float64Array(H+1); let u = x.stock, route = 0, du = x.manque, cu = x.cout, man = 0; const arr = new Float64Array(H+1), val = new Float64Array(H+1), f = E.couv[x.sid], vte = 1+X.ventes/100; st[0] = u;
      const entre = (j, q, k) => { if(j<=H){ arr[j] += q; val[j] += q*x.cout*k; } };
      x.route.forEach(r => { entre(Math.max(1, r.i+(x.imp ? X.retard : 0)), r.q, 1); route += r.q; }); E.achat.forEach(a => { if(a.id!==x.p.id) return; entre(a.j, a.q, a.k); route += a.q; commande(x, 1, a.j, a.q, a.k, true); });
      let premiere = true;
      for(let j = 1; j<=H; j++){
        // réassort : commander le dernier jour qui évite de passer sous la marge de sécurité, comme l'écran « Prévoir »
        const A = x.arrive[j], A2 = x.arrive[j+1], pos = u+route-du, besoin = (a, b) => (x.cum[Math.min(N, b)]-x.cum[a])*vte;
        if(x.cout>0 && pos<besoin(j-1, A2)+Math.max(x.alerte, besoin(A2, A2+D.secu))){ const part = premiere && f!=null ? f : 1; premiere = false;
          const q = Math.ceil(Math.max(1, (c => besoin(j-1, c)+Math.max(x.alerte, besoin(c, c+D.secu)))(A+Math.max(7, r0(D.couv*part)))-pos)/x.taille-1e-9)*x.taille, k = (x.imp ? surcout : 1)*(part<1 ? 1.05 : 1), a = A+(x.imp ? X.retard : 0); entre(a, q, k); route += q; commande(x, j, a, q, k); }
        if(arr[j]){ cu = (u*cu+val[j])/(u+arr[j]); u += arr[j]; route -= arr[j]; const s = Math.min(u, du); u -= s; du -= s; }
        let d = x.dem[j]*vte, prix = x.ht, ttc = x.prix; if(pr && j>3){ prix *= pr[0]/x.prix; ttc = pr[0]; d *= 1+pr[1]; } if(so && j>3){ d += so[1]; prix *= 1-so[0]; ttc *= 1-so[0]; }
        const v = Math.min(d, u); u -= v; if(d-v>1e-9){ perte += (d-v)*(prix-cu); man++; } st[j] = u; const t = v*ttc, n = v*prix; ca += t; caHT += n; marge += v*(prix-cu); coll[j] += t-n; ent[j] += t*D.comptant; const k = j+D.delaiV+X.paie; if(k<=H) ent[k] += t*(1-D.comptant);
      }
      return { x, st, man, arr }; });
    // stock sans vente récente qu'on décide d'écouler
    Object.keys(E.solder).forEach(id => { if(D.produits.some(x => x.p.id===+id)) return; const p = PROD().get(+id), s = E.solder[id]; if(!p) return; let u = Math.max(0, availableQty(p)); const ttc = n0(p.price)*(1-s[0]), ht = ttc/(1+taux); for(let j = 4; j<=H && u>0; j++){ const v = Math.min(u, s[1]); u -= v; ca += v*ttc; caHT += v*ht; marge += v*(ht-n0(p.cost)); coll[j] += v*(ttc-ht); ent[j] += v*ttc*D.comptant; const k = j+D.delaiV+X.paie; if(k<=H) ent[k] += v*ttc*(1-D.comptant); } });
    E.ca.forEach(c => { for(let j = c.de; j<=H; j++){ const t = c.jour*(1+X.ventes/100), h = t/(1+taux); ca += t; caHT += h; marge += h*c.taux; coll[j] += t-h; ent[j] += t*D.comptant; sor[j] += h*(1-c.taux); const k = j+D.delaiV+X.paie; if(k<=H) ent[k] += t*(1-D.comptant); } });
    plan.forEach(c => { const n = c.urgent ? "Dépannage à Dakar" : "Achat à prévoir"+(c.s ? ", "+c.s.name : ""); if(c.ac>0) paye(c.j, c.m*c.ac, "Acompte, "+n[0].toLowerCase()+n.slice(1), "prevu"); paye(c.a, c.m*(1-c.ac), n, "prevu"); });
    D.zones.forEach(z => { const v = (E.voy[z.z]!=null ? E.voy[z.z] : z.sem)/7*z.cout; if(v) for(let j = 1; j<=H; j++){ sor[j] += v; liv += v; } });
    if(D.divers) for(let j = 1; j<=H; j++){ sor[j] += D.divers; divers += D.divers; }
    // TVA : collectée moins récupérable, mois par mois, payée le 15 du mois suivant ; un crédit se reporte
    if(taux>0){ let c = D.tva0, du = D.tvaDue; for(let j = 1; j<=H; j++){ const d = new Date((D.T+j)*864e5).getUTCDate(); if(d===1){ du += Math.max(0, c); c = Math.min(0, c); } if(d===15 && du>0){ paye(j, du, "TVA à reverser", "tva"); du = 0; } c += coll[j]-ded[j]; } }
    solde[0] = D.solde; let bas = 1, sous = 0; for(let j = 1; j<=H; j++){ solde[j] = solde[j-1]+ent[j]-sor[j]; if(solde[j]<solde[bas]) bas = j; if(!sous && solde[j]<D.seuil) sous = j; }
    return { solde, ent, sor, ev, P, plan:[...plan.values()].sort((a, b) => a.j-b.j), ca, caHT, marge, perte, liv, charges, divers, resultat:marge-liv-charges-divers, bas, min:solde[bas], sous, fin:solde[H] };
  }
  /* périodes sans stock d'un produit : [[du, au]] */
  function ruptures(x){ const L = []; let d = 0; for(let j = 1; j<=H; j++){ const v = x.st[j]<.5; if(v && !d) d = j; if(!v && d){ L.push([d, j-1]); d = 0; } } if(d) L.push([d, H]); return L; }

  /* ================== DÉCISIONS ==================
     { id, dom, t, av (jour limite), sur, pq:[raisons], ch:[{ id, t, d, f:effet }], libre (sans coût : toujours à faire), ref (mesure de départ pour le suivi), act } */
  const arrondiPrix = v => { const p = v>=5000 ? 100 : v>=500 ? 25 : 5; return Math.ceil(v/p)*p; };
  function decisions(D, b){
    const L = [], R = D.R, fm = fmt, le = j => frDate(PREV.date(D.T+j)), pl = (n, a, z) => qn(n)+" "+(n>1 ? z||a+"s" : a), pc = x => String(r0(x*10)/10).replace(".", ",")+" %";
    // 1. faire payer les clients en retard
    const G = new Map(); D.creances.filter(k => k.tard).forEach(k => (G.get(k.c) || G.set(k.c, []).get(k.c)).push(k));
    [...G].map(([c, K]) => ({ c, K, m:somme(K, k => k.m) })).sort((a, z) => z.m-a.m).slice(0, 5).forEach(g => { const h = D.h.de(g.c), p = {}; g.K.forEach(k => { p[k.o.id] = [[7, .5], [14, .5]]; });
      if(g.K.every(k => !k.perdu && k.j<=7)) return;
      L.push({ id:"rel:"+g.c, dom:"Finance", t:"Faire payer "+clientName(g.c), av:1, sur:"moyenne", libre:true, m:g.m, pq:[`${pl(g.K.length,"commande")} en retard de paiement : ${g.K.slice(0,4).map(k => `${k.n}, ${fm(k.m)}, depuis ${pl(-k.e,"jour")}`).join(" ; ")}${g.K.length>4?"…":""}.`, h.n ? `Ce client règle d'habitude ${h.j ? pl(h.j,"jour")+" après l'échéance" : "à l'échéance"} (${pl(h.n,"commande")} soldées).`+(h.recent!=null && h.recent-h.avant>=7 ? ` Il ralentit : ${pl(h.recent,"jour")} de retard sur les deux dernières, contre ${h.avant} avant.` : "") : "Pas encore assez de commandes soldées pour connaître ses habitudes.", "Sans relance, le calcul compte cet argent dans "+pl(Math.max(...g.K.map(k => k.j)),"jour")+"."].filter(Boolean),
        ch:[{ id:"oui", t:"Relancer maintenant", d:"Le calcul compte la moitié sous 7 jours, le reste sous 14 jours.", f:{ paie:p } }], ref:{ oids:g.K.map(k => k.o.id), m:g.m }, act:["Ouvrir la fiche du client", "client:"+g.c] }); });
    // 2. livrer ce qui attend
    const RL = D.alivrer.filter(k => k.retard); if(RL.length){ const m = somme(RL, k => k.m); L.push({ id:"liv", dom:"Logistique", t:RL.length>1 ? `Livrer les ${RL.length} commandes qui attendent` : "Livrer "+RL[0].n, av:1, sur:"solide", libre:true, m, pq:[RL.slice().sort((a, z) => z.depuis-a.depuis).slice(0,5).map(k => `${k.n}, ${clientName(k.c)} : ${fm(k.val)}, attend depuis ${pl(k.depuis,"jour")}`).join(" ; ")+(RL.length>5?"…":"")+".", m>0 ? `${fm(m)} restent à payer par ces clients. Plus la livraison tarde, plus l'argent rentre tard.` : "Ces commandes sont déjà payées : le client attend sa marchandise."],
      ch:[{ id:"oui", t:"Livrer sous 2 jours", d:"Sans cela, le calcul les compte livrées dans une semaine.", f:{ livrer:2 } }], ref:{ oids:RL.map(k => k.o.id) }, act:["Ouvrir la logistique", "onglet:logistics"] }); }
    // 3. rupture avant l'arrivée : dépanner sur place
    b.P.map(x => ({ x, r:ruptures(x)[0] })).filter(({ x, r }) => r && r[0]<Math.max(x.x.arrive[1], x.x.route.length ? x.x.route[0].i : 0) && r[0]<60).map(({ x, r }) => { const d = r[0], a = r[1], q = Math.ceil((x.x.cum[a]-x.x.cum[d-1])/x.x.taille)*x.x.taille, mq = (x.x.cum[a]-x.x.cum[d-1])*(x.x.ht-x.x.cout); return { x:x.x, d, a, q, mq }; }).filter(y => y.mq>0 && y.a>y.d && y.x.imp).sort((a, z) => z.mq-a.mq).slice(0, 3)
      .forEach(y => { const k = 1+R.local/100, reste = y.x.ht-y.x.cout*k; L.push({ id:"dep:"+y.x.p.id, dom:"Logistique", t:"Dépanner "+y.x.p.name, av:Math.max(1, y.d-3), sur:y.x.sur==="solide" ? "moyenne" : "hypothese", pq:[`Plus de stock vers le ${le(y.d)}. La marchandise suivante n'arrive pas avant le ${le(Math.min(H, y.a+1))}.`, `Sans dépannage, environ ${fm(y.mq)} de marge perdue.`, `Le calcul suppose qu'on en trouve à Dakar ${R.local} % plus cher. ${reste>0 ? "Il reste "+fm(reste)+" de marge par "+unitOf(y.x.p)+"." : "À ce prix, la vente se fait à perte : seulement pour garder le client."}`],
        ch:[{ id:"oui", t:"Acheter à Dakar", d:`${qn(y.q)} ${plur(y.q, unitOf(y.x.p))} pour tenir jusqu'à l'arrivée, environ ${fm(y.q*y.x.cout*k)}.`, f:{ achat:[{ id:y.x.p.id, j:Math.max(2, y.d-1), q:y.q, k }] } }], ref:{ pid:y.x.p.id }, act:["Voir la prévision du produit", "produit:"+y.x.p.id] }); });
    // 4. achats à passer bientôt : quantité entière ou réduite
    const S1 = new Map(); b.plan.filter(c => !c.urgent && c.j<=30).forEach(c => { const k = c.s ? c.s.id : 0, g = S1.get(k) || S1.set(k, { s:c.s, j:c.j, m:0, L:[] }).get(k); g.m += c.m; g.j = Math.min(g.j, c.j); c.L.forEach(l => { if(!g.L.some(z => z.p.id===l.p.id)) g.L.push(l); }); });
    [...S1].map(([k, g]) => ({ k, ...g })).sort((a, z) => z.m-a.m).slice(0, 4).forEach(g => { const mince = g.L.some(l => { const x = D.produits.find(y => y.p.id===l.p.id); return x && x.sur!=="solide"; }); L.push({ id:"ach:"+g.k, dom:"Logistique", t:"Préparer l'achat"+(g.s ? " à "+g.s.name : " : fournisseur à choisir"), av:g.j, sur:mince ? "moyenne" : "solide", compte:"plein", m:g.m, pq:[`${pl(g.L.length,"produit")} à recommander : ${g.L.slice(0,5).map(l => `${l.p.name}, ${qn(l.q)} ${plur(l.q, unitOf(l.p))}`).join(" ; ")}${g.L.length>5?"…":""}.`, `Environ ${fm(g.m)} au coût actuel, frais compris.${g.s && importe(g.s) && R.acompte ? ` ${R.acompte} % comptés à la commande, le reste à l'arrivée.` : " Payé à l'arrivée."}`, "La quantité habituelle est déjà comptée dans la prévision, à la dernière date possible.", mince ? "Certaines ventes sont encore peu nombreuses : vérifiez les quantités." : ""].filter(Boolean),
      ch:[{ id:"demi", t:"Commander la moitié", d:`Moins d'argent bloqué d'un coup, mais un nouvel achat plus tôt et un coût 5 % plus haut (hypothèse).`, f:{ couv:{ [g.k]:.5 } } }], ref:{ sid:g.k }, act:["Préparer l'achat", "prevoir:"] }); });
    // 5. étaler une grosse dette
    const gros = Math.max(D.seuil*.5, Math.abs(D.solde)*.2, 1); D.dettes.filter(d => d.j<=60 && d.m>=gros).sort((a, z) => z.m-a.m).slice(0, 3).forEach(d => L.push({ id:"eta:"+d.k, dom:"Finance", t:"Étaler "+d.n+", "+d.nf, av:Math.max(1, d.j-7), sur:"hypothese", m:d.m, pq:[`${fm(d.m)} à payer ${d.echue ? "depuis le "+frDate(d.p.payDue) : "vers le "+le(d.j)}${d.sansDate ? ". L'échéance n'est pas notée dans Gestion : la date est supposée" : ""}.`, "Le fournisseur doit accepter : demandez-le avant la date."],
      ch:[{ id:"oui", t:"Payer en deux fois", d:"La moitié à la date prévue, l'autre 30 jours plus tard.", f:{ etaler:{ [d.k]:30 } } }], ref:{ pid:d.id, paye:n0(d.p && CPT.dette(d.p).paye), due:d.p.payDue||"" }, act:["Ouvrir l'achat", "achat:"+d.id] }));
    // 6. prix trop bas
    D.produits.map(x => ({ x, t:x.ht>0 ? (x.ht-x.cout)/x.ht*100 : 0 })).filter(y => y.x.cout>0 && y.t<R.marge && R.marge<95).map(y => ({ ...y, g:y.x.rate*(y.x.cout/(1-R.marge/100)-y.x.ht) })).sort((a, z) => z.g-a.g).slice(0, 4).forEach(({ x, t }) => { const voulu = arrondiPrix(x.cout/(1-R.marge/100)*(1+D.taux/100)), prix = Math.min(voulu, arrondiPrix(x.prix*1.15)), h = prix/(1+D.taux/100); if(!(prix>x.prix)) return;
      L.push({ id:"prx:"+x.p.id, dom:"Commercial", t:"Relever le prix de "+x.p.name, av:7, sur:"hypothese", pq:[`Vendu ${fm(x.prix)} en moyenne${D.taux ? ", soit "+fm(x.ht)+" hors TVA" : ""}, pour un coût de ${fm(x.cout)}. ${t<0 ? "Chaque vente fait perdre "+fm(x.cout-x.ht) : "Il reste "+pc(t)+" de marge"} ; votre minimum est ${R.marge} %.`, "Le calcul retire 5 % de ventes après la hausse (hypothèse).", prix<voulu ? `Il faudrait ${fm(voulu)} pour atteindre votre minimum : une hausse de plus de 15 % d'un coup ferait fuir des clients.` : ""].filter(Boolean),
        ch:[{ id:"oui", t:"Passer à "+fm(prix), d:`La marge passe à ${pc((h-x.cout)/h*100)}.`, f:{ prix:{ [x.p.id]:[prix, -.05] } } }], ref:{ pid:x.p.id, prix, avant:x.prix }, act:["Ouvrir la fiche du produit", "produitf:"+x.p.id] }); });
    // 7. stock qui dort
    const V90 = new Map(); D.X.V.forEach((l, id) => V90.set(id, somme(l.filter(x => x.j>D.T-90), x => x.q)));
    const recent = new Set(); (S.stockMoves||[]).forEach(m => { if(n0(m.qty)>0 && PREV.jour(j10(m.date))>D.T-60) recent.add(m.productId); });
    sellable().map(p => { const q = Math.max(0, availableQty(p)), v = (V90.get(p.id)||0)/90, j = v>0 ? q/v : Infinity; return { p, q, v, j, val:q*n0(p.cost) }; }).map(y => { const plein = n0(y.p.price)/(1+D.taux/100), rem = y.v>0 && n0(y.p.cost)>0 ? Math.min(.15, Math.floor((1-n0(y.p.cost)/plein)*20)/20) : .15; return { ...y, rem, plein }; }).filter(y => y.val>0 && y.j>R.dormant && y.rem>=.05 && !recent.has(y.p.id) && y.plein>0).sort((a, z) => z.val-a.val).slice(0, 3).forEach(y => { const ht = (1-y.rem)*y.plein, exces = y.v>0 ? y.q-y.v*R.dormant : y.q;
      L.push({ id:"dor:"+y.p.id, dom:"Commercial", t:"Écouler "+y.p.name, av:14, sur:"hypothese", pq:[`${qn(y.q)} ${plur(y.q, unitOf(y.p))} en stock, ${y.v>0 ? "soit "+pl(r0(y.j),"jour")+" de ventes" : "aucune vente depuis 90 jours"}. Votre limite est ${R.dormant} jours.`, `${fm(y.val)} immobilisés au coût d'achat.`, "Le calcul suppose que la moitié du surplus part en 60 jours avec la remise."],
        ch:[{ id:"oui", t:`Remise de ${r0(y.rem*100)} %`, d:ht>=n0(y.p.cost) ? `Marge encore positive : ${pc((ht-n0(y.p.cost))/ht*100)}.` : `Vendu ${fm(n0(y.p.cost)-ht)} sous le coût, mais l'argent rentre.`, f:{ solder:{ [y.p.id]:[y.rem, exces/2/60] } } }], ref:{ pid:y.p.id, q:y.q }, act:["Ouvrir la fiche du produit", "produitf:"+y.p.id] }); });
    // 8. bon client silencieux
    silencieux(D).slice(0, 3).forEach(c => L.push({ id:"rap:"+c.c, dom:"Commercial", t:"Rappeler "+clientName(c.c), av:3, sur:"hypothese", libre:true, m:c.mois, pq:[`Commandait tous les ${pl(c.ryt,"jour")} environ. Aucune commande depuis ${pl(c.der,"jour")}.`, `Achetait pour environ ${fm(c.mois)} par mois.`, "Le calcul compte une chance sur deux de retrouver ce client."],
      ch:[{ id:"oui", t:"Appeler cette semaine", d:"Un appel ne coûte rien. Le gain suppose que le stock suit.", f:{ ca:{ jour:c.mois/30*.5, de:10, taux:D.tauxMarge } } }], ref:{ cid:c.c }, act:["Ouvrir la fiche du client", "client:"+c.c] }));
    // 9. voyages à regrouper
    const Z = D.zones.filter(z => z.cout>0 && z.sem>=1.5 && z.cmd/z.voy<3); if(Z.length){ const v = {}; Z.forEach(z => { v[z.z] = Math.max(1, z.sem/2); }); const eco = somme(Z, z => (z.sem-v[z.z])*z.cout); L.push({ id:"tou", dom:"Logistique", t:"Regrouper les voyages : "+Z.slice(0,3).map(z => z.z).join(", "), av:7, sur:"moyenne", pq:[Z.slice(0,4).map(z => `${z.z} : ${qn(r0(z.sem*10)/10)} voyages par semaine, ${qn(r0(z.cmd/z.voy*10)/10)} commande par voyage, ${fm(z.cout)} le voyage`).join(" ; ")+".", "Le calcul suppose que les clients acceptent des jours fixes. Aucune vente perdue n'est comptée : à vérifier avec eux."],
      ch:[{ id:"oui", t:"Jours fixes par zone", d:`Deux fois moins de voyages : environ ${fm(eco*52/12)} de moins par mois.`, f:{ voy:v } }], ref:{ sem:Object.fromEntries(Z.map(z => [z.z, r0(z.sem*100)/100])) }, act:["Ouvrir la logistique", "onglet:logistics"] }); }
    const dort = new Set(L.filter(d => d.id.startsWith("dor:")).map(d => d.ref.pid)); return L.filter(d => !(d.id.startsWith("prx:") && dort.has(d.ref.pid))).sort((a, z) => a.av-z.av);
  }
  function silencieux(D){
    const C = new Map(); (S.orders||[]).forEach(o => { if(o.status==="cancelled" || !o.date || o.clientId==null) return; const j = PREV.jour(o.date); if(j>D.T || j<D.T-365) return; (C.get(o.clientId) || C.set(o.clientId, []).get(o.clientId)).push([j, DistriviaCalcul.orderTotal(o)]); });
    const L = []; C.forEach((l, c) => { const J = [...new Set(l.map(x => x[0]))].sort((a, z) => a-z); if(J.length<4) return; const ryt = (J[J.length-1]-J[0])/(J.length-1), der = D.T-J[J.length-1]; if(!(der>Math.max(10, ryt*2)) || der>180) return; const duree = Math.max(30, J[J.length-1]-J[0]+ryt); L.push({ c, ryt:Math.max(1, r0(ryt)), der, mois:somme(l, x => x[1])/duree*30 }); });
    return L.filter(x => x.mois>0).sort((a, z) => z.mois-a.mois);
  }

  /* effets des choix P = { décision : option } */
  const effets = (L, P) => L.filter(d => P[d.id]).map(d => (d.ch.find(c => c.id===P[d.id])||{}).f).filter(Boolean);
  /* meilleur plan : ne jamais passer sous le seuil, puis le meilleur résultat, puis le moins de décisions. Les gestes sans coût sont toujours pris.
     Peu de choix : toutes les combinaisons. Beaucoup : on améliore le plan un choix, puis deux choix à la fois, jusqu'à ce que rien ne le change. */
  function meilleur(D, X, L){
    const libre = {}, C = []; L.forEach(d => { if(d.libre) libre[d.id] = d.ch[0].id; else C.push(d); }); let n = 0;
    const note = P => { n++; const s = simuler(D, X, effets(L, P)), nb = Object.keys(P).length; return { P, s, ok:s.min>=D.seuil, sc:(s.min>=D.seuil ? 1e13 : s.min*1e3)+s.resultat-nb*2e4 }; };
    const opts = d => [null].concat(d.ch.map(c => c.id)), poser = (P, d, o) => { const Q = { ...P }; if(o==null) delete Q[d.id]; else Q[d.id] = o; return Q; }, total = C.reduce((a, d) => a*(d.ch.length+1), 1); let best = note(libre);
    if(total<=256) (function rec(i, P){ if(i===C.length){ const x = note(P); if(x.sc>best.sc) best = x; return; } opts(C[i]).forEach(o => rec(i+1, poser(P, C[i], o))); })(0, libre);
    else for(let tour = 0; tour<12; tour++){ const avant = best.sc; C.forEach(d => opts(d).forEach(o => { if((best.P[d.id]||null)===o) return; const x = note(poser(best.P, d, o)); if(x.sc>best.sc) best = x; }));
      if(best.sc===avant){ for(let i = 0; i<C.length; i++) for(let k = i+1; k<C.length; k++) opts(C[i]).forEach(a => opts(C[k]).forEach(z => { if((best.P[C[i].id]||null)===a || (best.P[C[k].id]||null)===z) return; const x = note(poser(poser(best.P, C[i], a), C[k], z)); if(x.sc>best.sc) best = x; })); if(best.sc===avant) break; } }
    best.n = n; return best;
  }
  /* décision qui repose sur une hypothèse et dont l'échec ferait passer sous le seuil */
  function fragile(D, X, L, P, s){ if(s.min<D.seuil) return null; return L.filter(d => P[d.id] && d.sur!=="solide").map(d => { const Q = { ...P }; delete Q[d.id]; return { d, s:simuler(D, X, effets(L, Q)) }; }).filter(x => x.s.min<D.seuil).sort((a, z) => a.s.min-z.s.min)[0]||null; }

  /* ================== GAIN RÉEL ================== */
  /* ventes livrées hors TVA − coût des produits − part du voyage, par client et par zone */
  function gains(D, jours){
    const de = PREV.date(D.T-jours+1), a = today(), cout = id => n0((PROD().get(id)||{}).cost), V = voyages(D.T, jours), C = new Map(), Z = {};
    (S.orders||[]).forEach(o => { let ht = 0, c = 0, ok = false; DistriviaCalcul.revenueEvents(o, cout, D.taux).forEach(e => { if(DistriviaCalcul.inRange(e.date, de, a)){ ht += e.ht; c += e.cost; ok = true; } }); if(!ok) return;
      const z = zoneDe(o), k = z||"Retrait et comptoir"; let t = 0, nv = 0; if(z) envois(o).forEach(d => { const s = V.vus.get(z+"|"+d); if(s){ nv++; t += n0(D.R.zones[z])/s.size; } });
      const x = C.get(o.clientId) || C.set(o.clientId, { c:o.clientId, ht:0, cout:0, voy:0, n:0, du:0 }).get(o.clientId); x.ht += ht; x.cout += c; x.voy += t; x.n++;
      const y = Z[k] || (Z[k] = { z:k, ht:0, cout:0, voy:0, n:0, livre:!!z }); y.ht += ht; y.cout += c; y.voy += t; y.n++; });
    D.creances.forEach(k => { const x = C.get(k.c); if(x) x.du += k.m; }); const fin = x => ({ ...x, marge:x.ht-x.cout, gain:x.ht-x.cout-x.voy, taux:x.ht>0 ? (x.ht-x.cout-x.voy)/x.ht*100 : 0 });
    return { C:[...C.values()].map(fin).sort((p, q) => q.gain-p.gain), Z:Object.values(Z).map(x => { const v = V.Z[x.z]; return { ...fin(x), v:v ? v.voy : 0, sem:v ? v.sem : 0, connu:!x.livre || (D.R.zones[x.z]!=null && D.R.zones[x.z]!=="") }; }).sort((p, q) => q.ht-p.ht) };
  }

  /* ================== PRÉVU, PUIS CONSTATÉ ================== */
  /* avancement d'une décision retenue, lu dans les opérations : { p:0 à 1, t } ; null si rien ne permet de le mesurer */
  function constat(c, D){
    const r = c.ref||{}, k = String(c.d).split(":")[0], O = ids => (ids||[]).map(i => S.orders.find(o => o.id===i)).filter(Boolean), dep = j10(c.le), part = (a, b) => b>0 ? borne(a/b, 0, 1) : 0;
    if(k==="rel"){ const du = somme(O(r.oids), o => orderReceivable(o)), m = n0(r.m), e = Math.max(0, m-du); return { p:part(e, m), t:fmt(e)+" reçus sur "+fmt(m) }; }
    if(k==="liv"){ const L = O(r.oids), n = L.filter(o => o.delivered || o.status==="cancelled").length; return { p:part(n, L.length), t:qn(n)+" sur "+qn(L.length)+" livrées" }; }
    if(k==="dep" || k==="ach"){ const P = (S.purchases||[]).filter(p => p.date>=dep && (k==="dep" ? ACH.lignes(p).some(l => l.productId===r.pid) : !r.sid || p.supplierId===r.sid)); return { p:P.length ? 1 : 0, t:P.length ? "Achat "+P.map(p => p.num).slice(0,2).join(", ")+" enregistré" : "Aucun achat enregistré depuis" }; }
    if(k==="eta"){ const p = ACH.parId ? ACH.parId(+r.pid) : (S.purchases||[]).find(x => x.id===+r.pid); if(!p) return null; const d = CPT.dette(p), bouge = (p.payDue||"")>(r.due||"") && (!!r.due || !!p.payDue); return { p:bouge ? 1 : 0, t:(bouge ? "Nouvelle échéance : "+frDate(p.payDue) : "Échéance inchangée")+(d.paye>n0(r.paye) ? ", "+fmt(d.paye-n0(r.paye))+" réglés depuis" : "") }; }
    if(k==="prx"){ const p = PROD().get(r.pid); if(!p) return null; const fait = n0(p.price)>=n0(r.prix); return { p:fait ? 1 : 0, t:"Prix actuel : "+fmt(p.price) }; }
    if(k==="dor"){ const p = PROD().get(r.pid); if(!p) return null; const v = somme((D.X.V.get(r.pid)||[]).filter(x => x.j>=PREV.jour(dep)), x => x.q); return { p:part(v, n0(r.q)/2), t:qn(v)+" "+plur(v, unitOf(p))+" vendus depuis" }; }
    if(k==="rap"){ const L = S.orders.filter(o => o.clientId===r.cid && o.status!=="cancelled" && o.date>=dep), m = somme(L, o => DistriviaCalcul.orderTotal(o)); return { p:L.length ? 1 : 0, t:L.length ? qn(L.length)+" commande"+(L.length>1?"s":"")+", "+fmt(m) : "Aucune commande depuis" }; }
    if(k==="tou"){ const j = D.T-PREV.jour(dep); if(j<7) return { p:0, t:"Mesuré après une semaine" }; const V = voyages(D.T, j), av = somme(Object.values(r.sem||{}), x => x), ap = somme(Object.keys(r.sem||{}), z => V.Z[z] ? V.Z[z].voy/j*7 : 0); return { p:av>0 ? borne((av-ap)/(av/2), 0, 1) : 0, t:qn(r0(ap*10)/10)+" voyages par semaine, contre "+qn(r0(av*10)/10) }; }
    return null;
  }
  /* argent prévu dans une prévision gardée, comparé à l'argent constaté depuis */
  function compare(rep, D){ const j0 = PREV.jour(rep.le), ec = D.solde-D.vu; return (rep.s||[]).map((v, i) => { const j = j0+i*7; return { date:PREV.date(j), prevu:v, constate:j<=D.T ? treso(PREV.date(j))+ec : null }; }); }
  const jalons = s => { const L = []; for(let j = 0; j<=H; j += 7) L.push(r0(s.solde[j])); return L; };

  /* ce qui manque pour que la prévision soit juste : [[clé, texte, explication, action]] */
  function manques(D){
    const L = []; if(!D.connu) L.push(["solde","Indiquer l'argent disponible aujourd'hui","Banque, caisse et mobile money. Sans ce chiffre, la courbe part de ce que Gestion a vu passer.","solde:"]);
    if(!D.R.charges.length) L.push(["charges","Ajouter les charges du mois","Loyer, salaires, électricité : elles ne sont comptées que si elles sont déclarées.","charge:"]);
    const z = D.zones.filter(x => !x.connu); if(z.length) L.push(["zones","Donner le coût d'un voyage"+(z.length>1 ? " pour "+z.length+" zones" : " pour "+z[0].z),"Carburant, chauffeur, péage. Sert au gain réel par client et par zone.","vue:regles"]);
    const d = new Set(D.dettes.filter(x => x.sansDate).map(x => x.id)); if(d.size) L.push(["dettes",d.size>1 ? "Noter l'échéance de "+d.size+" achats" : "Noter l'échéance d'un achat","Sans échéance, la dette est comptée dans 7 jours ou à l'arrivée.","onglet:suppliers"]);
    if(D.A.vides.length) L.push(["ventes",D.A.vides.length>1 ? "Estimer les ventes de "+D.A.vides.length+" produits" : "Estimer les ventes d'un produit","Aucune vente ni estimation : ces produits ne comptent pas dans la prévision.","prevoir:vide"]);
    return L;
  }
  return { H, SCENARIO, reglages, treso, lire, simuler, ruptures, decisions, effets, meilleur, fragile, gains, silencieux, constat, compare, jalons, manques, importe, zoneDe, voyages };
})();
window.PIL = PIL;
