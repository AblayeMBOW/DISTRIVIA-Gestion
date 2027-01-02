/* ============================================================
   DISTRIVIA Gestion — tournées de livraison (02/01/2027)
   Jours de passage par zone, journée préparée d'avance, arrêts ordonnés, itinéraire complet, feuille de route, argent à rapporter, clôture.
   Aucune nouvelle collection : une tournée est l'ensemble des commandes parties ensemble.
   o.dlv.tour = identifiant de la dernière tournée, o.dlv.rang = ordre de passage ; dans l'historique, l'étape « expediee » garde
   { tour, rang, du : somme à encaisser au départ }, ce qui permet de relire une tournée finie.
   Réglages : S.settings.tournees = { h, sans, z } (voir partage/distrivia-passages.js), publiés sur le Portail.
   ============================================================ */
const TOUR = (function(){
  "use strict";
  const J = ["dim.","lun.","mar.","mer.","jeu.","ven.","sam."], JL = ["dimanche","lundi","mardi","mercredi","jeudi","vendredi","samedi"], ORDRE = [1,2,3,4,5,6,0];
  const RAISONS = ["Client absent","Temps insuffisant","Adresse introuvable","Refusée par le client","Panne ou accident","Autre"];
  let sel = "", reg = null, clot = null, ouvert = false, occupe = false;
  const de = n => (/^[aeiouyhâàéèêëîïôû]/i.test(n) ? "d'" : "de ")+n;
  const A = s => esc(String(s==null?"":s)), pl = (n, s) => n+" "+s+(n>1?"s":"");
  const P = () => { const r = (S.settings||{}).tournees||{}; return { h:r.h==null ? 16 : +r.h, sans:Array.isArray(r.sans) ? r.sans : [], z:Array.isArray(r.z) ? r.z : [] }; };
  const jourTxt = d => d===today() ? "aujourd'hui" : d===PASSAGES.plus(today(), 1) ? "demain" : JL[PASSAGES.jour(d)]+" "+frDate(d).slice(0, 5);
  const client = o => clientById(o.clientId)||{}, retrait = o => o.deliveryMode==="pickup" || o.channel==="comptoir";
  const adresse = o => { const c = client(o); return [c.address, o.deliveryAddr||c.zone].filter(Boolean).filter((x, i, L) => L.indexOf(x)===i).join(", "); };
  const vive = o => o && o.status!=="cancelled" && !o.delivered && !retrait(o);
  const comptant = o => o.payMode==="credit" ? 0 : orderDue(o);
  /* L'adresse de la commande d'abord, puis le quartier du client. Hors zone réglée : le quartier lui-même, sans jour. */
  function zone(o, p){ p = p||P(); const c = client(o), z = PASSAGES.zone(p, o.deliveryAddr)||PASSAGES.zone(p, c.zone)||PASSAGES.zone(p, c.address); return z || { n:String(c.zone||"").trim()||"Zone à préciser", j:[], libre:true }; }
  /* Jour où livrer : la date prévue (un retard revient à aujourd'hui), sinon le prochain passage de la zone. */
  function quand(o, p){ const d = o.dlv&&o.dlv.planned, t = today(); if(d) return { d:d<t ? t : d, sur:true, retard:d<t }; const x = PASSAGES.aPartir(p||P(), zone(o, p), t); return { d:x, sur:false }; }

  /* ---------- journée à préparer ---------- */
  function journees(){
    const p = P(), m = {}; (S.orders||[]).forEach(o => { if(!vive(o) || deliveryState(o)==="expediee") return; const q = quand(o, p), z = zone(o, p), k = q.d||"sans"; const g = (m[k] = m[k]||{})[z.n] = (m[k][z.n]||{ z, L:[] }); g.L.push({ o, q, st:flowStage(o) }); });
    return m;
  }
  const nb = g => Object.values(g||{}).reduce((a, x) => a+x.L.length, 0);
  function vueJour(){
    const M = journees(), t = today(), D = [...new Set([...Array(7)].map((x, i) => PASSAGES.plus(t, i)).concat(Object.keys(M).filter(k => k!=="sans").sort()))], p = P();
    if(!sel || (sel!=="sans" && !D.includes(sel)) || (sel==="sans" && !M.sans)) sel = D.find(d => nb(M[d])) || t;
    const G = Object.values(M[sel]||{}).sort((a, b) => b.L.length-a.L.length||a.z.n.localeCompare(b.z.n)), passent = sel==="sans" ? [] : p.z.filter(z => PASSAGES.passe(p, z, sel)), ok = can("orders_deliver"), T = G.flatMap(g => g.L);
    const prop = T.filter(x => !x.q.sur && sel!=="sans"), pretes = T.filter(x => x.st==="ready"), enc = T.reduce((a, x) => a+comptant(x.o), 0);
    return `<div class="panel tn"><h3>Livraisons à prévoir</h3><div class="tn-j" role="group" aria-label="Jour">${D.map(d => `<button class="tn-d ${sel===d?"on":""}" aria-pressed="${sel===d}" data-tn="jour:${d}"><b>${d===t?"Auj.":J[PASSAGES.jour(d)]}</b><span>${frDate(d).slice(0, 5)}</span><em>${nb(M[d])||"·"}</em></button>`).join("")}${M.sans?`<button class="tn-d ${sel==="sans"?"on":""}" aria-pressed="${sel==="sans"}" data-tn="jour:sans"><b>Sans</b><span>jour fixé</span><em>${nb(M.sans)}</em></button>`:""}</div>
      ${passent.length?`<p class="muted">Zones desservies ${jourTxt(sel)} : ${A(passent.map(z => z.n).join(", "))}.</p>`:""}
      ${!T.length?`<p class="oempty">${sel==="sans"?"Toutes les commandes ont un jour.":"Aucune livraison ce jour."}</p>`:`<div class="tn-r"><p><b>${pl(T.length,"livraison")}</b> · ${pl(pretes.length,"prête")} · ${enc>0?fmt(enc)+" à encaisser":"rien à encaisser"}</p>
        ${ok?`<div>${prop.length?`<button class="btn ghost" data-tn="prevoir">Confirmer ce jour pour ${prop.length===1?"1 commande":prop.length+" commandes"}</button>`:""}${pretes.length?`<button class="btn" data-tn="composer">Composer la tournée (${pretes.length})</button>`:""}</div>`:""}</div>
      ${G.map(g => `<h4>${A(g.z.n)} <small>${pl(g.L.length,"livraison")}</small></h4><ul>${g.L.map(({ o, q, st }) => `<li><div><b><a href="${recordHref("order",o.id)}">${A(clientName(o.clientId))}</a></b><small>${A(o.num)} · ${A(adresse(o)||"Adresse non renseignée")}</small></div>
        <span class="${q.retard?"tn-ko":""}">${q.retard?"Prévue le "+frDate(o.dlv.planned):q.sur?"Jour confirmé":sel==="sans"?"Zone sans jour de passage":"Jour proposé"}<small>${st==="ready"?"Prête":"À préparer"}${comptant(o)>0?" · "+fmt(comptant(o)):""}</small></span>
        ${ok?`<label class="tn-c">Jour<input type="date" min="${t}" value="${A(q.d)}" data-tnd="${o.id}"></label>`:""}</li>`).join("")}</ul>`).join("")}`}</div>`;
  }
  async function dater(L, d){                 // une date prévue n'est pas une étape : elle ne change pas l'état de la livraison
    L.forEach(o => { o.dlv = o.dlv||{ state:"a_preparer", history:[] }; o.dlv.planned = d; }); log("Livraison prévue le "+frDate(d)+" : "+L.map(o => o.num).join(", ")); await save(); render();
  }
  async function prevoir(){ if(!can("orders_deliver")) return toast("Droit insuffisant"); const L = Object.values(journees()[sel]||{}).flatMap(g => g.L).filter(x => !x.q.sur).map(x => x.o); if(!L.length || sel==="sans") return; await dater(L, sel); toast(pl(L.length,"livraison")+" prévue"+(L.length>1?"s ":" ")+jourTxt(sel)+" ✓"); }

  /* ---------- ordre de passage ----------
     L'habitude compte : la place du client dans les dernières tournées. Sinon les zones restent groupées. */
  function habitude(){
    const m = new Map(); toutes().sort((a, b) => a.ts.localeCompare(b.ts)).forEach(t => t.L.forEach(x => { if(x.rang) m.set(x.o.clientId, t.L.length>1 ? (x.rang-1)/(t.L.length-1) : .5); })); return m;
  }
  function ranger(tous){ let L = tous;
    const H = habitude(), p = P(), Z = {}; L = L.filter(o => !(o.grp && L.some(x => x!==o && x.grp && x.grp.c===o.grp.c && x.id<o.id)));        // une commande groupée = un seul arrêt, placé une fois
    const suite = o => o.grp ? tous.filter(x => x.grp && x.grp.c===o.grp.c).sort((a, b) => a.id-b.id) : [o]; L.forEach(o => { const z = zone(o, p).n, h = H.has(o.clientId) ? H.get(o.clientId) : .5; (Z[z] = Z[z]||[]).push(h); });
    const moy = z => Z[z].reduce((a, b) => a+b, 0)/Z[z].length, h = o => H.has(o.clientId) ? H.get(o.clientId) : .5;
    return L.slice().sort((a, b) => { const x = zone(a, p).n, y = zone(b, p).n; return x!==y ? moy(x)-moy(y)||x.localeCompare(y) : h(a)-h(b) || PASSAGES.sobre(adresse(a)).localeCompare(PASSAGES.sobre(adresse(b))) || a.clientId-b.clientId || a.id-b.id; }).flatMap(suite);
  }
  /* Appelé au départ (flowDepart) : renvoie ce que l'historique garde, commande par commande. */
  function depart(L){
    const id = "T"+today().replace(/-/g, "")+"-"+Math.random().toString(36).slice(2, 8), R = ranger(L.filter(o => !retrait(o))); return o => { const i = R.indexOf(o); if(i<0) return {}; o.dlv = o.dlv||{ state:"a_preparer", history:[] }; o.dlv.tour = id; o.dlv.rang = i+1; return { tour:id, rang:i+1, du:comptant(o) }; };
  }
  function composer(){
    const L = Object.values(journees()[sel]||{}).flatMap(g => g.L).filter(x => x.st==="ready").map(x => x.o); if(!L.length) return; flowGo("ready"); L.forEach(o => _flowSel.add(o.id)); render(); toast("Choisissez le livreur, puis partez. "+pl(L.length,"commande")+" sélectionnée"+(L.length>1?"s":"")+".");
  }

  /* ---------- tournées, en cours ou finies ---------- */
  const horo = s => String(s||"").replace("T", " ").slice(0, 16);
  function toutes(jours){
    const m = new Map(), min = jours ? PASSAGES.plus(today(), -jours) : "";
    (S.orders||[]).forEach(o => { const H = (o.dlv&&o.dlv.history)||[]; H.forEach((h, i) => { if(h.state!=="expediee" || !h.tour || horo(h.ts)<min) return;
      let fin = null, apres = "9999"; for(let k = i+1; k<H.length; k++){ if(H[k].state==="expediee" && H[k].tour!==h.tour){ apres = horo(H[k].ts); break; } if(["livree","partielle","echouee","reportee"].includes(H[k].state)) fin = H[k]; }
      const t = m.get(h.tour)||{ id:h.tour, driver:h.driver||"", ts:horo(h.ts), L:[] }; m.set(h.tour, t); if(t.L.some(x => x.o===o)) return;
      const de = horo(h.ts), recu = DistriviaCalcul.payEvents(o).reduce((a, p) => { const d = p.ts ? horo(p.ts) : String(p.date||""); return a+((p.ts ? d>=de : d>=de.slice(0, 10)) && d<=apres ? +p.amount||0 : 0); }, 0);
      t.L.push({ o, h, fin, rang:o.dlv.tour===h.tour ? o.dlv.rang||h.rang : h.rang, route:!fin && o.status!=="cancelled" && deliveryState(o)==="expediee" && o.dlv.tour===h.tour, recu }); }); });
    m.forEach(t => { t.L.sort((a, b) => a.rang-b.rang||a.o.id-b.o.id); t.reste = t.L.filter(x => x.route); t.du = t.L.reduce((a, x) => a+(+x.h.du||0), 0); t.recu = t.L.reduce((a, x) => a+x.recu, 0); });
    return [...m.values()];
  }
  const tournee = id => toutes().find(t => t.id===id);
  const lieu = o => { const a = adresse(o); return a ? a+(/dakar/i.test(a) ? "" : ", Dakar")+", Sénégal" : ""; };
  /* Google Maps : 3 étapes et une arrivée sur téléphone, 9 et une arrivée ailleurs, adresse de 2 048 caractères au plus.
     Sans point de départ : Maps part de l'endroit où se trouve le livreur. */
  function trajets(t){
    const max = matchMedia("(max-width:900px),(pointer:coarse)").matches ? 4 : 10, L = []; t.reste.forEach(x => { const a = lieu(x.o); if(a && (!L.length || L[L.length-1]!==a)) L.push(a); });
    const url = A => "https://www.google.com/maps/dir/?api=1&travelmode=driving&destination="+encodeURIComponent(A[A.length-1])+(A.length>1 ? "&waypoints="+encodeURIComponent(A.slice(0, -1).join("|")) : ""), out = [];
    for(let i = 0; i<L.length;){ let n = Math.min(max, L.length-i); while(n>1 && url(L.slice(i, i+n)).length>2000) n--; out.push({ de:i+1, a:i+n, url:url(L.slice(i, i+n)) }); i += n; }
    return out;
  }
  function carteTour(t){
    const ok = can("orders_deliver"), fait = t.L.length-t.reste.length, R = trajets(t);
    return `<div class="panel tn"><div class="tn-r"><div><h3>Tournée ${A(de(t.driver||"…"))}</h3><p class="muted">Partie ${A(jourTxt(t.ts.slice(0, 10)))} à ${A(t.ts.slice(11))} · ${fait} sur ${pl(t.L.length,"arrêt")} · ${fmt(t.recu)} encaissés${t.du>0?" sur "+fmt(t.du):""}</p></div>
      <div>${R.map(r => `<a class="btn ghost" target="_blank" rel="noopener" href="${A(r.url)}">${R.length>1?"Itinéraire "+(r.de===r.a?"arrêt "+r.de:r.de+" à "+r.a):"Itinéraire"}</a>`).join("")}<button class="btn ghost" data-tn="feuille:${A(t.id)}">Feuille de route</button>${ok?`<button class="btn" data-tn="cloturer:${A(t.id)}">Clôturer</button>`:""}</div></div>
      <progress max="${t.L.length}" value="${fait}" aria-label="Arrêts terminés"></progress>
      <ol>${t.reste.map((x, i) => `<li><div><b>${A(clientName(x.o.clientId))}</b><small>${A(x.o.num)} · ${A(adresse(x.o)||"Adresse non renseignée")}${comptant(x.o)>0?" · "+fmt(comptant(x.o))+" à encaisser":""}</small></div>${ok&&t.reste.length>1?`<div class="tn-o"><button class="btn sm ghost" id="tn-haut-${x.o.id}" data-tn="haut:${x.o.id}" aria-label="Passer plus tôt : ${A(clientName(x.o.clientId))}" ${i?"":"disabled"}>↑</button><button class="btn sm ghost" id="tn-bas-${x.o.id}" data-tn="bas:${x.o.id}" aria-label="Passer plus tard : ${A(clientName(x.o.clientId))}" ${i<t.reste.length-1?"":"disabled"}>↓</button></div>`:""}</li>`).join("")}</ol></div>`;
  }
  const enCours = miennes => toutes().filter(t => t.reste.length && (!miennes || t.driver===me().name)).sort((a, b) => a.ts.localeCompare(b.ts));
  async function bouger(id, d){
    if(!can("orders_deliver") || occupe) return; const t = toutes().find(t => t.reste.some(x => x.o.id===+id)); if(!t) return; const R = t.reste.slice(), i = R.findIndex(x => x.o.id===+id), j = i+d; if(j<0 || j>=R.length) return;
    occupe = true; try{ R.splice(j, 0, R.splice(i, 1)[0]); const faits = t.L.length-R.length; R.forEach((x, k) => { x.o.dlv.rang = faits+k+1; }); await save(); render(); const b = document.querySelector(`[data-tn="${d<0?"haut":"bas"}:${id}"]`); if(b) (b.disabled ? document.querySelector(`[data-tn="${d<0?"bas":"haut"}:${id}"]`) : b).focus(); } finally{ occupe = false; }
  }
  const trier = L => L.sort((a, b) => { const x = a.o.dlv||{}, y = b.o.dlv||{}; return x.tour && x.tour===y.tour ? (x.rang||0)-(y.rang||0) : 0; });

  /* ---------- feuille de route ---------- */
  function feuille(id){
    const t = tournee(id); if(!t) return; const L = t.reste.length ? t.reste : t.L, Q = {}; L.forEach(x => { const r = remainingQty(x.o); Object.keys(r).forEach(k => { Q[k] = (Q[k]||0)+r[k]; }); });
    const D = pdfDoc({ titre:"Feuille de route", ref:frDate(t.ts.slice(0, 10)) }), prod = k => S.products.find(p => String(p.id)===String(k)), cols = k => { const p = prod(k); return p ? packSplit(p, Q[k]) : ""; };
    D.infos([["Livreur", t.driver||""], ["Départ", frDateTime(t.ts)], ["Arrêts", String(L.length)], ["À encaisser", DOC.montant(L.reduce((a, x) => a+comptant(x.o), 0))]]);
    const K = Object.keys(Q).filter(k => Q[k]>0); if(K.length){ D.titre("À charger"); D.tableau({ cols:[{ t:"Produit" },{ t:"En colis" },{ t:"Quantité", d:1 }], lignes:K.map(k => [prodName(isNaN(+k) ? k : +k), cols(k)||"", qn(Q[k])]) }); }
    D.titre("Arrêts, dans l'ordre"); D.tableau({ cols:[{ t:"N°" },{ t:"Client" },{ t:"Adresse" },{ t:"Téléphone" },{ t:"À encaisser", d:1 },{ t:"Signature du client" }], lignes:L.map((x, i) => [String(i+1), clientName(x.o.clientId)+" ("+x.o.num+")", adresse(x.o)||"", x.o.deliveryPhone||fullPhone(client(x.o))||"", comptant(x.o)>0 ? DOC.montant(comptant(x.o)) : "", " "]) });
    D.signatures(["Le livreur","L'entrepôt"]); D.fin().save(DOC.nom("Feuille de route", t.ts.slice(0, 10), t.driver)+".pdf"); toast("Feuille de route ✓");
  }

  /* ---------- clôture ---------- */
  function cloturer(id){
    if(!can("orders_deliver")) return toast("Droit insuffisant"); const t = tournee(id); if(!t) return; const p = P(), dem = PASSAGES.plus(today(), 1); clot = { id };
    const livrees = t.L.filter(x => x.fin && (x.fin.state==="livree" || x.fin.state==="partielle")).length, autres = t.L.filter(x => x.fin && (x.fin.state==="echouee" || x.fin.state==="reportee")).length;
    openModal(`<h3>Clôturer la tournée ${A(de(t.driver))}</h3><dl class="tn-k"><div><dt>Livrées</dt><dd>${livrees} sur ${t.L.length}</dd></div>${autres?`<div><dt>Échouées ou reportées</dt><dd>${autres}</dd></div>`:""}<div><dt>Encaissé depuis le départ</dt><dd>${fmt(t.recu)}</dd></div>${t.du-t.recu>0?`<div><dt>Pas encore encaissé</dt><dd class="tn-ko">${fmt(t.du-t.recu)}</dd></div>`:""}</dl>
      ${t.reste.length?`<p>${t.reste.length===1?"1 commande revient":t.reste.length+" commandes reviennent"} à l'entrepôt. Le stock n'a pas bougé. Le client verra la nouvelle date.</p><ul class="tn-cl">${t.reste.map(x => `<li><b>${A(clientName(x.o.clientId))}</b><small>${A(x.o.num)}</small><div><label>Raison<select data-tnr="${x.o.id}">${RAISONS.map(r => `<option>${r}</option>`).join("")}</select></label><label>Nouveau jour<input type="date" min="${today()}" data-tnp="${x.o.id}" value="${A(PASSAGES.aPartir(p, zone(x.o, p), dem)||dem)}"></label></div></li>`).join("")}</ul>`:""}
      <div class="dv-pied"><button class="btn ghost" data-tn="fermer">Annuler</button><button class="btn" data-tn="clore">${t.reste.length?"Reporter et clôturer":"Terminer"}</button></div>`);
  }
  async function clore(){
    const t = clot&&tournee(clot.id); if(!t || occupe) return; if(!can("orders_deliver")) return toast("Droit insuffisant"); const V = t.reste.map(x => ({ x, r:(document.querySelector(`[data-tnr="${x.o.id}"]`)||{}).value, d:(document.querySelector(`[data-tnp="${x.o.id}"]`)||{}).value }));
    if(V.some(v => !v.d || v.d<today())) return toast("Choisissez un jour pour chaque commande, aujourd'hui ou plus tard."); occupe = true;
    try{ V.forEach(({ x, r, d }) => { dlvLog(x.o, "reportee", { motif:r, planned:d, driver:t.driver }); log("Livraison "+x.o.num+" reportée au "+frDate(d)+" : "+r); }); log("Tournée "+de(t.driver)+" clôturée : "+(t.L.length-V.length)+" arrêts sur "+t.L.length+", "+fmt(t.recu)+" encaissés"); clot = null; closeModal(); await save(); render(); toast("Tournée clôturée ✓"); } finally{ occupe = false; }
  }
  function historique(){
    const T = toutes(30).filter(t => !t.reste.length).sort((a, b) => b.ts.localeCompare(a.ts)).slice(0, 15); if(!T.length) return "";
    return `<details class="panel tn"><summary><b>Tournées terminées</b><span class="muted">${T.length} sur 30 jours</span></summary><div class="tablewrap"><table data-nosort><tr><th>Départ</th><th>Livreur</th><th class="num">Livrées</th><th class="num">À encaisser</th><th class="num">Encaissé</th></tr>${T.map(t => `<tr><td>${A(frDateTime(t.ts))}</td><td>${A(t.driver)}</td><td class="num">${t.L.filter(x => x.fin&&(x.fin.state==="livree"||x.fin.state==="partielle")).length} sur ${t.L.length}</td><td class="num">${fmt(t.du)}</td><td class="num">${fmt(t.recu)}</td></tr>`).join("")}</table></div></details>`;
  }

  /* ---------- réglages ---------- */
  function libres(p){ const m = {}; (S.clients||[]).forEach(c => { const z = String(c.zone||"").trim(); if(z && !c.walkin && !PASSAGES.zone(p, z)) m[z] = (m[z]||0)+1; }); return Object.keys(m).sort((a, b) => m[b]-m[a]||a.localeCompare(b)); }
  function vueReglages(){
    if(!isAdmin()) return ""; const p = reg||P(), F = libres(p).slice(0, 30);
    return `<details class="panel tn" id="tn-reg" ${ouvert||reg?"open":""}><summary><b>Zones et jours de passage</b><span class="muted">${P().z.length?pl(P().z.length,"zone")+" réglée"+(P().z.length>1?"s":""):"à régler"}</span></summary>
      <p class="muted">Ces jours sont annoncés sur le Portail. Chaque client voit le prochain passage dans son quartier.</p>
      ${p.z.map((z, i) => `<fieldset><legend>Zone ${i+1}</legend><div class="tn-z"><div><label for="tn-n${i}">Nom</label><input id="tn-n${i}" maxlength="60" value="${A(z.n)}"></div><div><label for="tn-q${i}">Quartiers, séparés par une virgule</label><input id="tn-q${i}" maxlength="600" value="${A((z.q||[]).join(", "))}"></div><button class="btn sm ghost" data-tn="oter:${i}" aria-label="Retirer la zone ${A(z.n||i+1)}">Retirer</button></div>
        <div class="vt-chips" role="group" aria-label="Jours de passage">${ORDRE.map(d => `<button class="vt-chip ${(z.j||[]).includes(d)?"on":""}" aria-pressed="${(z.j||[]).includes(d)}" data-tn="passage:${i}-${d}">${JL[d]}</button>`).join("")}</div></fieldset>`).join("")}
      <div class="tn-a"><button class="btn sm ghost" data-tn="zone:">Ajouter une zone</button></div>
      ${F.length?`<p class="tn-f">Quartiers de vos clients sans zone : touchez pour en faire une zone.</p><div class="vt-chips">${F.map(z => `<button class="vt-chip" data-tn="zone:${A(encodeURIComponent(z))}">${A(z)}</button>`).join("")}</div>`:""}
      <div class="tn-z tn-g"><div><label for="tn-h">Heure limite, la veille</label><input id="tn-h" type="number" inputmode="numeric" min="0" max="23" value="${p.h}"></div><div><label for="tn-s">Jours sans tournée, séparés par une virgule (JJ/MM/AAAA)</label><input id="tn-s" value="${A(p.sans.filter(d => d>=today()).map(frDate).join(", "))}"></div><button class="btn" data-tn="regler">Enregistrer</button></div></details>`;
  }
  function lire(){                            // l'écran ne perd rien quand on ajoute ou retire une zone
    const p = reg||JSON.parse(JSON.stringify(P())), v = k => (el(k)||{}).value; p.z.forEach((z, i) => { if(v("tn-n"+i)!=null){ z.n = v("tn-n"+i).trim(); z.q = v("tn-q"+i).split(/[,;\n]/).map(x => x.trim()).filter(Boolean); } });
    if(v("tn-h")!=null){ p.h = v("tn-h"); p._s = v("tn-s"); } return reg = p;
  }
  async function regler(){
    if(!isAdmin()) return toast("Réservé à l'administrateur"); const p = lire(), h = Math.round(+p.h), s = String(p._s||"").split(/[,;]/).map(x => x.trim()).filter(Boolean).map(x => { const m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(x), d = m ? m[3]+"-"+m[2].padStart(2,"0")+"-"+m[1].padStart(2,"0") : ""; return d && !isNaN(Date.parse(d)) && new Date(d+"T00:00:00Z").toISOString().slice(0,10)===d ? d : null; });
    if(p.h==="" || !(h>=0 && h<=23)) return toast("L'heure limite va de 0 à 23."); if(s.includes(null)) return toast("Écrivez les jours sans tournée ainsi : 25/12/2027.");
    const Z = p.z.filter(z => z.n||z.q.length); if(Z.some(z => !z.n)) return toast("Donnez un nom à chaque zone."); const vus = new Map(); for(const z of Z) for(const q of new Set([z.n, ...z.q].map(PASSAGES.sobre))){ if(vus.has(q) && vus.get(q)!==z) return toast("« "+q.trim()+" » est dans deux zones."); vus.set(q, z); }
    S.settings.tournees = { h, sans:[...new Set(s)].sort(), z:Z.map(z => ({ n:z.n, q:z.q, j:(z.j||[]).slice().sort() })) }; reg = null; ouvert = true; log("Zones et jours de passage modifiés"); await save(); render(); toast("Jours de passage enregistrés ✓");
  }
  const publier = () => { const p = P(), z = p.z.filter(z => (z.j||[]).length); return z.length ? { h:p.h, sans:p.sans.filter(d => d>=today()), z } : null; };

  const vue = () => { const E = enCours(); return (E.length?E.map(carteTour).join(""):"")+vueJour()+historique()+vueReglages(); };
  const n = () => Object.entries(journees()).reduce((a, [d, g]) => a+(d===today() ? nb(g) : 0), 0);
  /* Logistique : même regroupement par zone, avec le jour */
  function parZone(L){ const p = P(), m = new Map(); L.forEach(o => { const z = retrait(o) ? { n:"Retrait à l'entrepôt", j:[] } : zone(o, p); (m.get(z.n)||m.set(z.n, { z, L:[] }).get(z.n)).L.push(o); }); return [...m.values()].map(g => ({ nom:g.z.n, L:g.L, jours:(g.z.j||[]).length ? "le "+ORDRE.filter(d => g.z.j.includes(d)).map(d => JL[d]).join(", ") : "" })); }
  document.addEventListener("toggle", e => { if(e.target.id==="tn-reg") ouvert = e.target.open; }, true);
  document.addEventListener("change", e => { const x = e.target; if(!x.dataset || x.dataset.tnd==null) return; if(!can("orders_deliver")) return toast("Droit insuffisant"); const o = S.orders.find(o => o.id===+x.dataset.tnd); if(o && vive(o) && x.value>=today()) dater([o], x.value).then(() => toast(o.num+" : livraison "+jourTxt(x.value)+" ✓")); });
  document.addEventListener("click", e => {
    const b = e.target.closest && e.target.closest("[data-tn]"); if(!b || b.disabled) return; const k = b.dataset.tn, i = k.indexOf(":"), a = i<0 ? k : k.slice(0, i), v = i<0 ? "" : k.slice(i+1);
    const F = { jour:() => { sel = v; render(); }, prevoir, composer, feuille:() => feuille(v), cloturer:() => cloturer(v), clore, fermer:() => { clot = null; closeModal(); }, haut:() => bouger(v, -1), bas:() => bouger(v, 1), regler,
      zone:() => { lire().z.push({ n:decodeURIComponent(v), q:[], j:[] }); render(); const x = el("tn-n"+(reg.z.length-1)); if(x) x.focus(); }, oter:() => { lire().z.splice(+v, 1); render(); }, passage:() => { const [z, d] = v.split("-").map(Number), Z = lire().z[z]; Z.j = (Z.j||[]).includes(d) ? Z.j.filter(x => x!==d) : [...(Z.j||[]), d]; render(); } };
    if(F[a]){ e.preventDefault(); F[a](); }
  });
  return { vue, adresse, depart, enCours, carteTour, trier, toutes, trajets, zone, quand, journees, ranger, publier, parZone, n, reglages:P };
})();
