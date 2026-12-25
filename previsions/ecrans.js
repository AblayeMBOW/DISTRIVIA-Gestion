/* ============================================================
   DISTRIVIA Gestion — Prévoir les achats : les écrans (chantier 17)
   Partie « À commander » de Fournisseurs & achats, panneau du tableau de bord, phrase de la fiche produit. Calculs : previsions.js (PREV).
   Les actions passent par data-prv="action:valeur" et un seul écouteur. « Préparer l'achat » remplit la saisie d'achat existante (ACHV) :
   rien n'est commandé ni enregistré sans l'utilisateur. Chargé AVANT le script principal, après achats/ecrans.js.
   ============================================================ */
const PREVV = (function(){
  "use strict";
  const V = { vue:"", sel:{}, lim:25, q:"" }; let F = null, occupe = false;
  const pl = ACH.pl, n0 = v => +v||0, somme = (L, f) => L.reduce((a, x) => a+f(x), 0);
  const num = v => { const x = parseFloat(String(v??"").replace(/[\s\u00a0\u202f]/g,"").replace(",", ".")); return isFinite(x) ? x : 0; };
  const cap = s => s.charAt(0).toUpperCase()+s.slice(1);
  const court = d => { const x = new Date(d+"T00:00:00Z"), y = Math.abs(PREV.jour(d)-PREV.jour(today()))>300; return x.toLocaleDateString("fr-FR", { day:"numeric", month:"long", ...(y?{ year:"numeric" }:{}), timeZone:"UTC" }).replace(/^1 /, "1er "); };
  const quand = j => j<=0 ? "aujourd'hui" : j===1 ? "demain" : "dans "+pl(j, "jour");
  const pct = h => (h>0?"+":h<0?"−":"")+qn(Math.abs(h))+" %";
  const deux = v => { const i = v.indexOf("|"); return [v.slice(0,i), v.slice(i+1)]; };
  const qte = (p, q) => ACHV.qte(p, Math.round(q)), taille = p => (defPackOf(p)||{}).size||1, format = p => (defPackOf(p)||{}).name||unitOf(p);
  /* rythme lisible : par jour, ou par mois quand le produit se vend peu */
  const rythmeTxt = (p, r) => { const s = taille(p), a = r/s, u = n => plur(n, format(p)); return a>=1 ? qn(Math.round(a*10)/10)+" "+u(a)+" par jour" : qn(Math.round(a*300)/10)+" "+u(a*30)+" par mois"; };
  const prix = r => ACHV.dernierPrix(r.p.id, r.s && r.s.id), cout = r => Math.round(r.reco.q*prix(r));
  const recoTxt = r => r.reco.pack ? qn(r.reco.n)+" "+plur(r.reco.n, r.reco.pack.name) : qn(r.reco.q)+" "+plur(r.reco.q, unitOf(r.p));
  const SUR = { solide:["ok","Ventes régulières"], moyen:["credit","À confirmer"], mince:["credit","Peu de ventes"], estime:["delivered","Votre estimation"] };
  const pastille = r => { const x = SUR[r.sur]; return x ? `<span class="badge ${x[0]}">${x[1]}</span>` : ""; };
  async function enregistrer(fn, msg){
    if(occupe) return; if(!ACH.gere()) return toast("Droit insuffisant"); occupe = true;
    try{ const P = S.settings.prev = S.settings.prev||{}; fn(P); await save(); render(); toast(msg); } finally { occupe = false; }
  }

  /* ================== ÉCRAN « À COMMANDER » ================== */
  const VUES = [["now","À commander maintenant","cette semaine","#A33B3B"],["mois","Dans les 30 jours","à préparer","#C9962B"],["tard","Plus tard","dans l'année","#1B3D63"],["vide","À renseigner","ventes inconnues","#6B7280"]];
  const dans = { now:r => r.reco.j<=7, mois:r => r.reco.j>7 && r.reco.j<=30, tard:r => r.reco.j>30 };
  function vue(){
    const A = PREV.tout(), n = k => k==="vide" ? A.vides.length : A.O.filter(dans[k]).length, v = VUES.some(x => x[0]===V.vue) ? V.vue : (["now","mois","tard"].find(k => n(k)) || "vide");
    const cmd = new Set(); A.X.V.forEach(L => L.forEach(x => cmd.add(x.o)));
    return `<div id="prv-zone">${bandeau(A, cmd.size)}
    <div class="pipes prv-k">${VUES.map(([k, nom, aide, c]) => `<button class="pipe ${v===k?"on":""}" style="--c:${c}" data-prv="vue:${k}" aria-pressed="${v===k}"><span class="pn">${n(k)}</span><span class="pl">${nom}</span><span class="ps">${aide}</span></button>`).join("")}</div>
    ${v==="vide" ? videHTML(A) : listeHTML(A, v)}
    ${fetesHTML(A)}${argentHTML(A)}
    ${A.bas.length?`<div class="panel"><h3>Stock bas, sans vente pour calculer une quantité</h3><p class="muted" style="margin:0">${A.bas.map(r => `<button class="vt-link" data-prv="voir:${r.p.id}">${esc(r.p.name)}</button> (${esc(qte(r.p, Math.max(0, r.libre)))})`).join(", ")}</p></div>`:""}</div>`;
  }
  function bandeau(A, cmd){
    const R = A.X.R, regl = `<button class="btn sm ghost" data-prv="reglages">Réglages</button>`, solides = A.L.filter(r => r.sur==="solide").length;
    const quoi = `Marge de ${pl(R.secu,"jour")}, chaque achat couvre ${pl(R.couv,"jour")} de ventes${R.depuis?`, ventes comptées depuis le ${esc(court(R.depuis))}`:""}.`;
    return solides>=A.L.length/3 && A.L.length ? `<div class="prv-tete"><p class="muted">${quoi}</p>${regl}</div>`
      : `<div class="infobox prv-tete"><p><b>${cmd?`Seulement ${pl(cmd,"commande")} pour prévoir : ces quantités restent à confirmer.`:"Aucune vente enregistrée : la prévision part de vos estimations."}</b> Indiquez les ventes que vous attendez par mois ; vos vraies ventes les remplaceront peu à peu.${cmd&&!R.depuis?" Si ces commandes sont des essais, choisissez dans les réglages la date à partir de laquelle compter.":""}<br><span class="muted">${quoi}</span></p>${regl}</div>`;
  }
  const defaut = (r, v) => r.reco.j<=(v==="now"?7:v==="mois"?30:1e9) && r.sur!=="mince", coche = (r, v) => r.p.id in V.sel ? V.sel[r.p.id] : defaut(r, v);
  function groupes(A, v){
    const G = new Map(); A.O.filter(dans[v]).forEach(r => { const k = r.s ? r.s.id : 0; (G.get(k) || G.set(k, []).get(k)).push(r); });
    // même fournisseur, à commander dans les 3 semaines qui suivent : proposé pour partir dans le même envoi, sans être coché
    if(v!=="tard") G.forEach((L, k) => { if(k) A.O.forEach(r => { if(r.s && r.s.id===k && !L.includes(r) && r.reco.j>L[0].reco.j && r.reco.j<=L[0].reco.j+21) L.push(r); }); });
    return [...G.entries()].map(([id, L]) => ({ id, s:L[0].s, L, dl:L[0].dl })).sort((a, b) => a.L[0].reco.j-b.L[0].reco.j);
  }
  function listeHTML(A, v){
    const G = groupes(A, v); if(!G.length) return `<div class="oempty">${v==="now"?"Rien à commander cette semaine.":"Aucun achat à prévoir sur cette période."}</div>`;
    return G.map(g => groupeHTML(g, v)).join("");
  }
  const delaiTxt = (s, d) => !s ? "" : d.src==="constate" ? `Délai constaté : ${pl(d.j,"jour")}, sur ${pl(d.n,"réception")}` : d.src==="annonce" ? `Délai annoncé : ${pl(d.j,"jour")}` : "";
  function piedHTML(g, v){
    const C = g.L.filter(r => coche(r, v)), sans = C.filter(r => !(prix(r)>0)).length;
    return `<div>${C.length?`<b>${fmt(somme(C, cout))}</b> <span class="muted">au dernier prix payé, sans les frais${sans?" ; prix inconnu pour "+pl(sans,"produit"):""}</span>`:`<span class="muted">Cochez les produits à acheter.</span>`}</div><button class="btn" data-prv="preparer:${v}|${g.id}" ${C.length?"":"disabled"}>Préparer l'achat${C.length?" ("+C.length+")":""}</button>`;
  }
  function groupeHTML(g, v){
    const r0 = g.L[0], j = r0.reco.j;
    return `<div class="panel prv-g" data-prv-g="${g.id}"><div class="ds-section-head"><div><h3 style="margin:0">${g.s?`<a href="${recordHref("supplier",g.s.id)}">${esc(g.s.name)}</a>`:"Fournisseur à choisir"}</h3>
      <div class="muted">${g.s?(delaiTxt(g.s, g.dl)||`<span class="ach-ko">Délai inconnu : les dates ne le comptent pas.</span> <button class="vt-link" data-sedit="${g.s.id}">Indiquer le délai</button>`):"Jamais achetés : choisissez leur fournisseur dans « Voir le calcul », la date tiendra compte de son délai."}</div></div>
      <span class="opill" style="--c:${j<=7?"#A33B3B":j<=30?"#C9962B":"#1B3D63"}">${j<=0?"Commander aujourd'hui":"Commander avant le "+esc(court(r0.reco.date))}</span></div>
      ${r0.reco.arret?`<div class="infobox">Usines chinoises arrêtées autour du Nouvel An : ${pl(r0.reco.arret,"jour")} de plus comptés. Demandez à ce fournisseur ses dates exactes.</div>`:""}
      <div class="prv-l">${g.L.map(r => ligneHTML(r, v, r.reco.j>j+7)).join("")}</div><div class="prv-p">${piedHTML(g, v)}</div></div>`;
  }
  const routeTxt = r => r.route.length ? ` · ${esc(qte(r.p, somme(r.route, x => x.q)))} en route` : "";
  function ligneHTML(r, v, plusTard){
    const p = r.p, c = r.reco, f = c.fete>0 && c.fetes.length ? c.fetes.map(e => e.nom).filter((x, i, a) => a.indexOf(x)===i).join(", ") : "", route = r.route.find(x => x.retard||x.sansDate);
    const notes = [r.trou ? `<span class="ach-ko">${r.rupture===0?"Déjà en rupture":"Rupture vers le "+esc(court(r.trou.de))} : ${pl(r.trou.jours,"jour")} sans stock, même en commandant aujourd'hui</span>` : r.rupture!=null ? `Stock épuisé vers le ${esc(court(PREV.plus(today(), r.rupture)))}` : "", plusTard ? `Peut attendre le ${esc(court(c.date))} ; à joindre à cet envoi ?` : "",
      f ? `Dont ${esc(qte(p, c.fete))} pour ${esc(f)}` : "", r.gros ? `Un seul client fait ${r.gros.part} % des ventes` : "", c.depasse ? `<span class="ach-att">Dépasse le stock maximum de la fiche</span>` : "", route ? `<span class="ach-att">${esc(route.a.num)} ${route.retard?"est en retard":"n'a pas de date d'arrivée"} : compté dans une semaine</span>` : ""].filter(Boolean);
    return `<div class="prv-r"><label class="prv-c"><input type="checkbox" data-prv-c="${v}|${p.id}" ${coche(r, v)?"checked":""} aria-label="Acheter ${esc(p.name)}"></label>
      <div class="prv-n"><b>${esc(p.name)}</b> ${pastille(r)}<small>${r.libre<0?`<span class="ach-ko">Il manque ${esc(qte(p, -r.libre))} pour les commandes prises</span>`:"Stock libre : "+esc(qte(p, r.libre))}${routeTxt(r)} · ${esc(rythmeTxt(p, r.rate))}</small>${notes.map(x => `<small>${x}</small>`).join("")}</div>
      <div class="prv-q"><b>${esc(recoTxt(r))}</b><small>${prix(r)>0?fmt(cout(r)):"prix inconnu"}</small><button class="vt-link" data-prv="voir:${p.id}">Voir le calcul</button></div></div>`;
  }
  /* produits sans vente ni estimation : saisie groupée */
  const videL = A => { const q = normName(V.q); return A.vides.filter(r => !q || normName(r.p.name+" "+(r.p.family||"")).includes(q)); };
  function videLignes(L){ return L.length ? L.slice(0, V.lim).map(r => `<div class="prv-e"><label for="pe-${r.p.id}"><b>${esc(r.p.name)}</b><small>${esc(qte(r.p, Math.max(0, r.libre)))} en stock</small></label><input id="pe-${r.p.id}" data-prv-e="${r.p.id}" inputmode="decimal" placeholder="0" value="${esc((V.est||{})[r.p.id]||"")}" autocomplete="off"><span class="muted">${esc(plur(2, format(r.p)))} par mois</span></div>`).join("")+(L.length>V.lim?`<div style="text-align:center;margin:10px 0"><button class="btn ghost" data-prv="suite">Afficher plus (${L.length-V.lim})</button></div>`:"") : `<p class="empty">Aucun produit ne correspond.</p>`; }
  function videHTML(A){
    if(!A.vides.length) return `<div class="oempty">Tous vos produits ont des ventes ou une estimation.</div>`;
    return `<div class="panel"><div class="ds-section-head"><div><h3 style="margin:0">Combien pensez-vous en vendre par mois ?</h3><div class="muted">Une idée suffit. Laissez vide ce que vous ne savez pas.</div></div><button class="btn" data-prv="estimer">Enregistrer</button></div>
      ${A.vides.length>12?`<div class="c2-search">${mIco("search")}<input id="prv-q" type="search" aria-label="Rechercher un produit" placeholder="Rechercher un produit ou une famille…" value="${esc(V.q)}" autocomplete="off"></div>`:""}<div id="prv-vides">${videLignes(videL(A))}</div></div>`;
  }

  /* ================== FÊTES ================== */
  const effetTxt = e => { const g = e.h["*"], K = Object.keys(e.h).filter(k => k!=="*" && e.h[k]!=null && e.h[k]!==""); return [g!=null&&g!=="" ? "Ventes "+pct(n0(g)) : "", ...K.map(k => k+" "+pct(n0(e.h[k])))].filter(Boolean).join(", "); };
  function fetesHTML(A){
    const L = PREV.prochaines(A.X).slice(0, 8);
    return `<div class="panel"><div class="ds-section-head"><div><h3 style="margin:0">Fêtes et temps forts</h3><div class="muted">Dates prévues, à un jour près selon la lune. La hausse vient de vous : elle n'est jamais devinée.</div></div><button class="btn sm ghost" data-prv="fete:">Ajouter un temps fort</button></div>
    <div class="prv-f">${L.map(({ e, dans:d, regle, limites, mesure }) => { const ok = limites.filter(x => x.j>=0), tard = limites.filter(x => x.j<0), l = ok[0];
      return `<div class="prv-fc"><div class="prv-fd"><b>${esc(e.nom)}</b><span class="muted">${d>0?quand(d):"en cours"}</span></div><div>${esc(cap(court(e.date)))}${e.sur||e.fixe?"":" environ"}</div>
      <small>${regle?esc(effetTxt(e)):"Hausse non indiquée : non comptée"}${mesure?` · constaté en ${mesure.an} : ${pct(mesure.pct)}`:""}</small>
      ${l?`<small>Commander avant le <b>${esc(court(l.date))}</b> chez ${esc(l.s.name)}</small>`:""}${tard.length?`<small class="ach-att">Délai trop long désormais : ${esc(tard.map(x => x.s.name).slice(0,2).join(", "))}${tard.length>2?"…":""}</small>`:""}
      <button class="btn sm ghost" data-prv="fete:${esc(e.id)}|${e.ref}">${regle?"Modifier":"Indiquer la hausse"}</button></div>`; }).join("")}</div></div>`;
  }
  function argentHTML(A){
    const M = new Map(), T = today(); for(let i = 0; i<4; i++){ const d = new Date(T.slice(0,7)+"-01T00:00:00Z"); d.setUTCMonth(d.getUTCMonth()+i); M.set(d.toISOString().slice(0,7), 0); }
    A.O.forEach(r => { const k = r.reco.date.slice(0,7); if(M.has(k)) M.set(k, M.get(k)+cout(r)); }); const mx = Math.max(...M.values()); if(!(mx>0)) return "";
    return `<div class="panel"><h3 style="margin-bottom:4px">Argent à prévoir pour ces achats</h3><p class="muted" style="margin:0 0 12px">Prochain achat de chaque produit, au dernier prix payé, sans transport ni douane.</p><div class="prv-m">${[...M].map(([k, v]) => `<div><span>${esc(cap(new Date(k+"-01T00:00:00Z").toLocaleDateString("fr-FR", { month:"long", timeZone:"UTC" })))}</span><i><u style="width:${(v/mx*100).toFixed(1)}%"></u></i><b>${fmt(v)}</b></div>`).join("")}</div></div>`;
  }

  /* ================== FENÊTRES ================== */
  function courbe(r, X){
    if(!r.courbe) return ""; const c = r.reco, n = Math.min(PREV.HORIZON, Math.max(90, c ? c.A+X.R.couv+10 : 120)), av = [], ap = []; let u = n0(r.libre);
    const arr = {}; r.route.forEach(x => { arr[x.i] = (arr[x.i]||0)+x.q; }); for(let i = 0; i<=n; i++){ if(i){ const a = u+(arr[i]||0)+(c && i===c.A ? c.q : 0); u = a>0 ? Math.max(0, a-r.dem[i]) : a; } av.push(Math.max(0, r.courbe[i])); ap.push(Math.max(0, u)); }
    const mx = Math.max(1, ...av, ...ap)*1.06, x = i => (i/n*600).toFixed(1), y = v => (160-v/mx*156).toFixed(1), tr = L => L.map((v, i) => (i?"L":"M")+x(i)+" "+y(v)).join("");
    const E = X.E.filter(e => e.fin>=X.T && e.debut<=X.T+n && PREV.hausseDe(e, r.p.family));
    return `<figure class="prv-g2"><div class="prv-lg"><span class="a">${c?"Si vous commandez":"Stock prévu"}</span>${c?`<span class="b">Sans commander</span>`:""}${E.length?`<span class="f">${esc([...new Set(E.map(e => e.nom))].join(", "))}</span>`:""}</div>
      <svg viewBox="0 0 600 160" preserveAspectRatio="none" role="img" aria-label="Stock prévu sur ${n} jours${c?", avec et sans l'achat proposé":""}">${E.map(e => { const a = Math.max(0, e.debut-X.T), b = Math.min(n, e.fin-X.T+1); return `<rect class="f" x="${x(a)}" y="0" width="${(Math.max(1, b-a)/n*600).toFixed(1)}" height="160"/>`; }).join("")}
      <path class="z" d="M0 160H600"/>${c?`<path class="b" d="${tr(av)}"/>`:""}<path class="a" d="${tr(ap)}"/>${c?`<path class="v" d="M${x(c.A)} 0V160"/>`:""}</svg>
      <figcaption><span>Aujourd'hui</span>${c?`<span>Arrivée prévue le ${esc(court(c.arrive))}</span>`:""}<span>${esc(court(PREV.plus(today(), n)))}</span></figcaption></figure>`;
  }
  function voir(id){
    const p = S.products.find(x => x.id===id); if(!p) return; const X = PREV.contexte(), r = PREV.analyser(p, X), c = r.reco, s = taille(p), don = PREV.estimation(p, X.R), L = [];
    const source = r.sur==="rien" ? "Aucune vente ni estimation." : r.est!=null ? `${r.cmd?`Votre estimation (${esc(rythmeTxt(p, r.est))}) et ${pl(r.cmd,"commande")} en ${pl(r.obs,"jour")}`:"Votre estimation"}` : `${pl(r.cmd,"commande")} en ${pl(r.obs,"jour")} : ${esc(qte(p, r.q))}`;
    L.push(["Ventes", r.rate>0?rythmeTxt(p, r.rate)+", hors fêtes":"—", source+(r.vides?`. Jours sans stock écartés du calcul : ${r.vides}`:"")]);
    L.push(["Stock libre", r.libre<0?"−"+qte(p, -r.libre):qte(p, r.libre), r.p.stock!==r.libre?"Stock de "+esc(qte(p, n0(p.stock)))+", moins les commandes à livrer":"Aucune commande en attente"]);
    if(r.route.length) L.push(["Déjà en route", qte(p, somme(r.route, x => x.q)), r.route.map(x => esc(x.a.num)+(x.sansDate?" sans date":x.retard?" en retard":" vers le "+esc(court(PREV.plus(today(), x.i))))).join(", ")]);
    L.push(["Délai", r.dl.src==="inconnu"?"Inconnu":pl(r.dl.j+(c?c.arret:0),"jour"), r.s?esc(r.s.name)+(r.dl.src==="constate"?", constaté sur "+pl(r.dl.n,"réception"):r.dl.src==="annonce"?", annoncé":"")+(c&&c.arret?", dont "+pl(c.arret,"jour")+" d'arrêt des usines":""):"Fournisseur à choisir"]);
    if(c){ L.push(["Date limite", cap(court(c.date)), `Pour arriver ${pl(X.R.secu,"jour")} avant la rupture${r.alerte>r.rate*X.R.secu?", sans passer sous le seuil de "+esc(qte(p, r.alerte)):""}`]);
      if(c.fetes.length) L.push(["Fêtes", c.fete>0?"+ "+qte(p, c.fete):"Sans effet", c.fetes.map(e => esc(e.nom)+" "+pct(PREV.hausseDe(e, p.family))).join(", ")]);
      L.push(["Quantité", recoTxt(r), `Pour tenir jusqu'au ${esc(court(c.jusque))}${c.pack?", arrondie au format d'achat":""}`]); }
    openModal(`<div id="prv-m"><h3>${esc(p.name)}</h3><p class="prv-gros">${c?`${esc(recoTxt(r))} <span>à commander ${c.j<=0?"aujourd'hui":"avant le "+esc(court(c.date))}</span>`:r.rate>0?`<span>Rien à commander dans l'année à ce rythme.</span>`:`<span>Indiquez les ventes attendues pour obtenir une quantité.</span>`}</p>
      ${r.sur==="mince"||r.sur==="moyen"?`<div class="infobox">Calcul fait sur ${pl(r.cmd,"commande")} seulement. Vérifiez avant d'acheter, ou donnez votre estimation ci-dessous.</div>`:""}${courbe(r, X)}
      <dl class="prv-d">${L.map(([a, b, d]) => `<div><dt>${a}</dt><dd><b>${esc(b)}</b><small>${d}</small></dd></div>`).join("")}</dl>
      <div class="grid2"><div><label for="pv-n">Ventes attendues par mois (${esc(plur(2, format(p)))})</label><input id="pv-n" inputmode="decimal" value="${don?esc(String(Math.round(don.jour*30/s*100)/100).replace(".",",")):""}" placeholder="Laisser vide pour suivre les ventes"></div>
      <div><label for="pv-f">Fournisseur</label><select id="pv-f"><option value="">${r.s&&!(X.R.prod[p.id]||{}).f?"Le dernier utilisé ("+esc(r.s.name)+")":"Automatique"}</option>${S.suppliers.map(x => `<option value="${x.id}" ${+(X.R.prod[p.id]||{}).f===x.id?"selected":""}>${esc(x.name)}</option>`).join("")}</select></div></div>
      <div class="row" style="margin-top:14px;gap:8px"><button class="btn" data-prv="noter:${p.id}">Enregistrer</button><button class="btn ghost" onclick="closeModal()">Fermer</button></div></div>`);
  }
  const poser = (P, id, x) => { const p = S.products.find(y => y.id===+id), a = { ...((P.prod||{})[id]||{}), ...x }; if("n" in x){ if(x.n>0){ a.u = unitOf(p); a.le = today(); } else { delete a.n; delete a.u; delete a.le; } } if(!a.f) delete a.f; P.prod = { ...(P.prod||{}) }; if(Object.keys(a).length) P.prod[id] = a; else delete P.prod[id]; };
  function noter(id){
    const p = S.products.find(x => x.id===+id); if(!p) return; const X = PREV.contexte(), don = PREV.estimation(p, X.R), s = taille(p), n = Math.round(num(el("pv-n").value)*s*1e6)/1e6, f = +el("pv-f").value||0, x = { f }; if(n<0) return toast("Les ventes attendues ne peuvent pas être négatives");
    if(Math.abs(n-(don ? don.jour*30 : 0))>.01*s) x.n = n; closeModal(); return enregistrer(P => { poser(P, id, x); log("Prévision d'achat : "+p.name+("n" in x?" — ventes attendues "+(n?qte(p, n)+" par mois":"retirées"):"")); }, "Prévision mise à jour ✓");
  }
  function estimer(){
    const L = Object.entries(V.est||{}).map(([id, v]) => [id, num(v)]).filter(([id, v]) => v>0 && S.products.some(p => p.id===+id)); if(!L.length) return toast("Indiquez au moins une quantité");
    return enregistrer(P => { L.forEach(([id, v]) => poser(P, id, { n:v*taille(S.products.find(p => p.id===+id)) })); V.est = {}; V.vue = ""; log("Prévisions d'achat : ventes attendues indiquées pour "+pl(L.length,"produit")); }, pl(L.length,"estimation enregistrée","estimations enregistrées")+" ✓");
  }

  function feteModal(v){
    const [id, ref] = v ? deux(v) : ["", ""], X = PREV.contexte(), R = X.R, e = id ? X.E.find(x => x.id===id && x.ref===ref) : null; if(id && !e) return; const perso = !e || e.perso, c = perso && e ? R.perso.find(x => x.id===id) : null, m = e && PREV.mesurer(e, X);
    F = { id, ref, perso, h:{ ...(e?e.h:{}) }, m }; const fam = [...new Set(sellable().map(p => p.family).filter(Boolean))].sort();
    openModal(`<div id="prv-fm"><h3>${e?esc(e.nom):"Nouveau temps fort"}</h3>
      ${perso?`<div class="grid2"><div><label for="pf-nom">Nom</label><input id="pf-nom" maxlength="60" value="${c?esc(c.nom):""}" placeholder="Ex. Rentrée scolaire"></div><div><label for="pf-date">Date</label><input id="pf-date" type="date" value="${c?esc(c.date):""}"></div></div><label class="ach-ch"><input id="pf-an" type="checkbox" ${!c||c.annuel?"checked":""}><span><b>Revient chaque année</b></span></label>`
        : e.fixe?`<p class="muted">Le ${esc(court(e.date))}.</p>`:`<label for="pf-date">Date</label><input id="pf-date" type="date" value="${e.date}" style="max-width:220px"><p class="muted" style="margin:6px 0 12px">Date prévue : corrigez-la dès l'annonce officielle.</p>`}
      <label for="pf-h">De combien vos ventes changent-elles ? (%)</label><div class="prv-hh"><input id="pf-h" inputmode="numeric" value="${e&&e.h["*"]!=null?esc(String(e.h["*"])):""}" placeholder="Ex. 50"><div class="seg" role="group" aria-label="Valeurs rapides">${[0,25,50,100].map(x => `<button type="button" data-prv="fpc:${x}">${x?pct(x):"Aucune"}</button>`).join("")}</div></div>
      <p class="muted" style="margin:6px 0 12px">+100 % : deux fois plus de ventes. Une baisse s'écrit avec un moins, par exemple −30.</p>
      ${m?`<div class="infobox">En ${m.an}, vos ventes ont changé de <b>${pct(m.pct)}</b> sur cette période (${pl(m.cmd,"commande")}). <button class="vt-link" data-prv="fmes">Reprendre ce chiffre</button></div>`:""}
      <div class="grid2"><div><label for="pf-av">Les ventes changent combien de jours avant ?</label><input id="pf-av" type="number" min="0" max="90" value="${e?e.avant:14}"></div>${e&&e.id==="ramadan"?`<div><label for="pf-ap">Et combien de jours après le début ?</label><input id="pf-ap" type="number" min="0" max="60" value="${e.apres}"></div>`:""}</div>
      ${fam.length>1?`<details class="prv-fa" ${Object.keys(F.h).some(k => k!=="*")?"open":""}><summary>Une famille de produits change autrement</summary><div>${fam.map((f, i) => `<div class="prv-e"><label for="pfa-${i}"><b>${esc(f)}</b></label><input id="pfa-${i}" data-prv-fa="${esc(f)}" inputmode="numeric" placeholder="comme les autres" value="${F.h[f]!=null?esc(String(F.h[f])):""}"><span class="muted">%</span></div>`).join("")}</div></details>`:""}
      <div class="row" style="margin-top:14px;gap:8px"><button class="btn" data-prv="fok">Enregistrer</button>${c?`<button class="btn ghost" data-prv="foter">Supprimer</button>`:""}<button class="btn ghost" onclick="closeModal()">Annuler</button></div></div>`);
  }
  const pourcent = v => { const t = String(v).trim().replace(/−/g, "-").replace("%", ""); if(!t) return null; const x = Number(t.replace(/\s/g, "").replace(",", ".")); return isFinite(x) ? Math.round(x) : NaN; };
  function feteOk(){
    const h = {}, lire = (k, v) => { const x = pourcent(v); if(x==null) return true; if(isNaN(x) || x<-90 || x>1000) return false; h[k] = x; return true; };
    if(!lire("*", el("pf-h").value) || ![...document.querySelectorAll("[data-prv-fa]")].every(i => lire(i.dataset.prvFa, i.value))) return toast("Hausse : un nombre entre −90 et 1000");
    const av = Math.min(90, Math.max(0, Math.round(num(el("pf-av").value)))), d = el("pf-date") && el("pf-date").value, { id, ref, perso } = F;
    if(perso){ const nom = el("pf-nom").value.trim(); if(!nom) return toast("Donnez un nom"); if(!d) return toast("Choisissez la date"); const x = { id:id||ACH.uid("t"), nom, date:d, annuel:el("pf-an").checked, avant:av, h };
      closeModal(); return enregistrer(P => { const L = P.perso||[]; P.perso = L.some(y => y.id===x.id) ? L.map(y => y.id===x.id ? x : y) : L.concat([x]); log("Temps fort « "+nom+" » "+(id?"modifié":"ajouté")); }, "Temps fort enregistré ✓"); }
    if(d && Math.abs(PREV.jour(d)-PREV.jour(ref))>7) return toast("Cette date est à plus de 7 jours de la date prévue");
    const ap = el("pf-ap") ? Math.min(60, Math.max(0, Math.round(num(el("pf-ap").value)))) : null, nom = (PREV.FETES.find(x => x[0]===id)||[])[1]; closeModal();
    return enregistrer(P => { const c = { ...((P.fetes||{})[id]||{}), h, avant:av }; if(ap!=null) c.apres = ap; if(d){ c.d = { ...(c.d||{}) }; if(d!==ref || c.d[ref]) c.d[ref] = d; } P.fetes = { ...(P.fetes||{}), [id]:c }; log("Prévisions : "+nom+" — "+(effetTxt({ h })||"hausse non indiquée")+(d&&d!==ref?", date "+frDate(d):"")); }, nom+" enregistré ✓");
  }
  function reglagesModal(){
    const R = PREV.reglages(), chine = S.suppliers.some(s => /chine/i.test(s.zone||""));
    openModal(`<div id="prv-rg"><h3>Réglages de la prévision</h3>
      <label for="pr-d">Compter les ventes à partir du</label><input id="pr-d" type="date" max="${today()}" value="${esc(R.depuis)}" style="max-width:220px"><p class="muted" style="margin:6px 0 12px">Laissez vide pour compter les 90 derniers jours. Une date écarte les essais faits avant ; aucune commande n'est effacée.</p>
      <div class="grid2"><div><label for="pr-s">Jours de marge avant la rupture</label><input id="pr-s" type="number" min="0" max="60" value="${R.secu}"></div><div><label for="pr-c">Jours de ventes couverts par un achat</label><input id="pr-c" type="number" min="7" max="180" value="${R.couv}"></div>
      ${chine?`<div><label for="pr-a">Usines chinoises : arrêt avant le Nouvel An (jours)</label><input id="pr-a" type="number" min="0" max="45" value="${R.chine.avant}"></div><div><label for="pr-b">Et après (jours)</label><input id="pr-b" type="number" min="0" max="45" value="${R.chine.apres}"></div>`:""}</div>
      ${chine?`<p class="muted" style="margin:6px 0 0">Ces durées sont une hypothèse : chaque usine a ses dates.</p>`:""}
      <div class="row" style="margin-top:14px;gap:8px"><button class="btn" data-prv="regok">Enregistrer</button><button class="btn ghost" onclick="closeModal()">Annuler</button></div></div>`);
  }
  function regOk(){
    const b = (i, a, z) => Math.min(z, Math.max(a, Math.round(num(el(i).value)))), d = el("pr-d").value, x = { depuis:d, secu:b("pr-s", 0, 60), couv:b("pr-c", 7, 180) }; if(d>today()) return toast("Choisissez une date passée"); if(el("pr-a")) x.chine = { avant:b("pr-a", 0, 45), apres:b("pr-b", 0, 45) };
    closeModal(); return enregistrer(P => { Object.assign(P, x); log("Prévisions : marge "+x.secu+" j, couverture "+x.couv+" j"+(d?", ventes depuis le "+frDate(d):"")); }, "Réglages enregistrés ✓");
  }
  /* remplit la saisie d'achat existante ; l'utilisateur vérifie les prix et enregistre lui-même */
  function preparer(v){
    const [k, id] = deux(v), g = groupes(PREV.tout(), k).find(x => x.id===+id); if(!g) return render(); const L = g.L.filter(r => coche(r, k)); if(!L.length) return toast("Cochez au moins un produit");
    const d = ACHV.neuf(g.s ? g.s.id : null); d.lines = L.map((r, i) => ({ k:String(i+1), ...PREV.ligne(r, prix(r)||0) }));
    // arrivée prévue avec le délai constaté et l'arrêt des usines, comme dans la prévision : sinon l'achat serait compté trop tôt une fois enregistré
    if(g.s && g.dl.src!=="inconnu"){ d.eta = PREV.date(PREV.arrivee(g.s, g.dl, PREV.jour(today()), PREV.reglages())); d.etaMain = true; }
    V.sel = {}; ACHV.nouveau(d);
  }

  /* ================== AUTRES ÉCRANS ================== */
  /* Tableau de bord : aucun montant, visible comme l'ancien panneau */
  function panneau(){
    const A = PREV.tout(), L = A.O.filter(r => r.reco.j<=30), bas = A.bas; if(!L.length && !bas.length) return "";
    return `<div class="panel" id="prv-dash"><div class="ds-section-head"><h3 style="margin:0">À commander</h3>${ACH.gere()?`<button class="btn sm ghost" data-prv="ouvrir">Préparer les achats</button>`:""}</div>
    <p class="muted" style="margin:0 0 8px">D'après les ventes, le délai des fournisseurs, les achats en route et les fêtes.</p>
    ${L.length?`<div class="tablewrap"><table class="t-cartes"><tr><th>Produit</th><th class="num">Stock libre</th><th>Avant le</th><th class="num">Quantité</th></tr>${L.slice(0,8).map(r => `<tr><td class="ach-nom"><b>${esc(r.p.name)}</b> ${r.sur==="solide"?"":pastille(r)}</td><td data-l="Stock libre" class="num">${r.libre<0?"−"+esc(qte(r.p, -r.libre)):esc(qte(r.p, r.libre))}</td><td data-l="Avant le">${r.reco.j<=0?`<b class="ach-ko">Aujourd'hui</b>`:esc(court(r.reco.date))}</td><td data-l="Quantité" class="num"><b>${esc(recoTxt(r))}</b></td></tr>`).join("")}</table></div>${L.length>8?`<p class="muted" style="margin:8px 0 0">Et ${pl(L.length-8,"autre produit","autres produits")}.</p>`:""}`:""}
    ${bas.length?`<p class="muted" style="margin:8px 0 0">Stock bas, sans vente pour calculer : ${bas.slice(0,6).map(r => esc(r.p.name)).join(", ")}${bas.length>6?"…":""}.</p>`:""}</div>`;
  }
  /* fiche produit */
  function phrase(p){
    if(p.active===false) return ""; const r = PREV.analyser(p, PREV.contexte()), c = r.reco; if(!c || c.j>30) return "";
    return `À commander ${c.j<=0?"aujourd'hui":"avant le "+esc(court(c.date))} : ${esc(recoTxt(r))}${r.sur==="mince"||r.sur==="moyen"?", à confirmer car les ventes sont encore peu nombreuses":""}.${ACH.gere()?` <button class="vt-link" data-prv="voir:${p.id}">Voir le calcul</button>`:""}`;
  }

  const ACTIONS = { vue:v => { V.vue = v; V.lim = 25; render(); }, suite:() => { V.lim += 25; majVides(); }, voir:v => voir(+v), noter, estimer, fete:feteModal, fok:feteOk, reglages:reglagesModal, regok:regOk, preparer,
    fpc:v => { el("pf-h").value = v; modalSaisie = true; }, fmes:() => { el("pf-h").value = F.m.pct; document.querySelectorAll("[data-prv-fa]").forEach(i => { const x = F.m.fam[i.dataset.prvFa]; if(x!=null && x!==F.m.pct) i.value = x; }); modalSaisie = true; },
    foter:() => { const id = F.id; confirmAction({ title:"Supprimer ce temps fort ?", okLabel:"Supprimer", danger:true, message:"Il ne comptera plus dans les prévisions." }, () => { closeModal(); enregistrer(P => { P.perso = (P.perso||[]).filter(x => x.id!==id); log("Temps fort supprimé"); }, "Temps fort supprimé"); }); },
    ouvrir:() => { V.vue = ""; ACHV.etat.sec = "prevoir"; if(route) exitRecord(); tab = "suppliers"; render(); window.scrollTo(0,0); } };
  const majVides = () => { const z = el("prv-vides"); if(z) z.innerHTML = videLignes(videL(PREV.tout())); };
  document.addEventListener("click", ev => {
    const a = ev.target.closest && ev.target.closest("[data-prv]"); if(!a || a.disabled || typeof S==="undefined") return; const s = a.dataset.prv, i = s.indexOf(":"), k = i<0 ? s : s.slice(0,i), v = i<0 ? "" : s.slice(i+1);
    if(!ACTIONS[k]) return; if(!ACH.gere()) return toast("Droit insuffisant"); ACTIONS[k](v);
  });
  document.addEventListener("change", ev => { const s = (ev.target.dataset||{}).prvC; if(!s) return; const [v, id] = deux(s); V.sel[id] = ev.target.checked;
    const z = ev.target.closest("[data-prv-g]"), g = z && groupes(PREV.tout(), v).find(x => x.id===+z.dataset.prvG); if(g) z.querySelector(".prv-p").innerHTML = piedHTML(g, v); });
  document.addEventListener("input", ev => { const t = ev.target; if(t.id==="prv-q"){ V.q = t.value; V.lim = 25; return majVides(); } const id = (t.dataset||{}).prvE; if(id) (V.est = V.est||{})[id] = t.value; });
  return { vue, panneau, phrase, voir, etat:V };
})();
window.PREVV = PREVV;
