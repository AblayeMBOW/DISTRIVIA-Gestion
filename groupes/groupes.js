/* ============================================================
   DISTRIVIA Gestion — commandes groupées de quartier (02/01/2027)
   Des clients voisins réunissent leurs commandes sur le Portail (groupe/groupe.js) ; un palier atteint donne une remise à tous.
   Documents : portal_groupes/{code} (public pour qui a le lien) et portal_groupes_parts/{code_uid} (produits d'un client). Règles Firestore v2.6.
   L'équipe clôture : les montants sont recomptés ici au prix catalogue, puis chaque part devient une commande ordinaire
   (webRef = réf. de la part, grp = { c:code, n:nom, r:remise }), livrée au point commun. Rien n'est créé sans cette confirmation.
   La remise de groupe ne se cumule pas : prix client, négocié, promotion, quantité ou groupe, le plus bas est retenu.
   Réglages : S.settings.groupes = { on, v, R:{ version:{ pal, min, fin } }, inc:"choix"|"garder"|"annuler", jours }. Un groupe garde les paliers du jour
   de sa création : changer les paliers ouvre une version, l'ancienne reste publiée le temps que ses groupes finissent.
   ============================================================ */
const GRPG = (function(){
  "use strict";
  const COL = "portal_groupes", PARTS = "portal_groupes_parts", DEFAUT = { on:false, v:1, R:{ 1:{ pal:[{ m:200000, r:3 }, { m:400000, r:5 }, { m:800000, r:8 }], min:3 } }, inc:"choix", jours:3 }, JOUR = 864e5;
  let G = [], P = [], clot = null, occupe = false, vus = null, avant = 0;
  const A = s => esc(String(s==null?"":s)), pl = (n, s) => n+" "+s+(n>1?"s":""), base = n => firebase.firestore().collection(colPath(n));
  const regl = () => { const r = (S.settings||{}).groupes; return r && r.R && r.R[r.v] ? r : DEFAUT; };
  /* La version vient d'un document écrit par le client : une version déjà fermée à la création du groupe ne compte pas */
  const regle = g => { const s = regl(), x = s.R[g.v]; return x && (!x.fin || x.fin>=String(g.created||"")) ? x : s.R[s.v]; };
  const fini = g => g.st==="cloture" || Date.now()>=+g.fin, parts = c => P.filter(p => p.g===c && p.status!=="retire" && Array.isArray(p.items) && p.items.length);
  const aClore = () => G.filter(g => g.st==="cloture" || (g.st==="ouvert" && fini(g))).sort((a, b) => a.fin-b.fin), ouverts = () => G.filter(g => g.st==="ouvert" && !fini(g)).sort((a, b) => a.fin-b.fin);
  const heure = ms => new Date(+ms).toLocaleString("fr-FR", { weekday:"long", day:"numeric", month:"long", hour:"2-digit", minute:"2-digit" });

  /* ---------- produits hors remise : vendus sous leur coût au palier le plus fort ---------- */
  const rMax = R => GROUPES.paliers(R).reduce((a, p) => Math.max(a, +p.r), 0);
  const horsRemise = R => { const r = rMax(R); return S.products.filter(p => p.active!==false && +p.cost>0 && [{ size:1, price:p.price }, ...packsOf(p)].some(k => +k.price>0 && prixHT(GROUPES.prix(k.price, r)) < +p.cost*(+k.size||1)-.005)); };
  function publier(){
    const s = (S.settings||{}).groupes; if(!s || !s.R) return undefined; const il = new Date(Date.now()-20*JOUR).toISOString(), R = {};
    Object.keys(s.R).forEach(v => { if(+v===+s.v || (s.R[v].fin||"")>=il) R[v] = { pal:s.R[v].pal, min:s.R[v].min }; });
    return { on:!!s.on, v:s.v, R, inc:s.inc||"choix", jours:+s.jours||3, non:horsRemise(s.R[s.v]).map(p => p.id) };
  }

  /* ---------- recompte ---------- */
  function calcule(g, L){
    const R = regle(g), non = new Set(horsRemise(R).map(p => p.id));
    const X = (L||parts(g.code)).map(p => { const cli = findWebClient(p), { lines, unknown } = webOrderLines({ items:p.items, created:p.updated||p.created }, cli); let cat = 0;
      lines.forEach(l => { const pr = lineProd(l); if(pr && l.productId!=null) cat += Math.round(priceFor(pr, null, linePk(l), lineN(l)).list*lineN(l)); }); return { p, cli, lines, unknown, cat, normal:lines.reduce((a, l) => a+lineAmt(l), 0) }; });
    const total = X.reduce((a, x) => a+x.cat, 0), faites = new Map((S.orders||[]).filter(o => o.grp && o.grp.c===g.code).map(o => [o.webRef, o])), deja = [...faites.values()][0];
    const r = deja ? +deja.grp.r||0 : GROUPES.remise(R, total, X.length), stock = new Map();
    X.forEach(x => { x.o = faites.get(x.p.ref)||null; const s = regl().inc; x.garde = r>0 || (s==="garder" || s==="annuler" ? s : x.p.inc)==="garder"; x.hors = [];
      if(r>0) x.lines.forEach(l => { const pr = l.productId!=null && lineProd(l); if(!pr) return; if(non.has(pr.id)) return x.hors.push(pr.name); const c = GROUPES.prix(priceFor(pr, null, linePk(l), lineN(l)).list, r); if(c>0 && c<lineUP(l)) setLineUP(l, c); });
      x.total = x.lines.reduce((a, l) => a+lineAmt(l), 0); if(x.garde && !x.o) x.lines.forEach(l => { if(l.productId!=null) stock.set(l.productId, (stock.get(l.productId)||0)+(+l.qty||0)); }); });
    const manque = [...stock].map(([id, q]) => ({ p:S.products.find(p => p.id===id), q })).filter(x => x.p && x.q>Math.max(0, availableQty(x.p)));
    return { X, total, r, R, manque, n:X.length, nx:GROUPES.suivant(R, total), affiche:GROUPES.somme(g.m), signe:JSON.stringify([r, X.map(x => [x.p.ref, x.p.updated, x.total, x.garde])]) };
  }
  const etatPalier = C => C.r ? `<b class="gr-ok">−${C.r} % pour tous</b>` : GROUPES.montant(C.R, C.total) ? `Palier atteint, il manque ${pl(Math.max(1, C.R.min-C.n), "participant")}` : C.nx ? `Encore ${fmt(C.nx.m-C.total)} pour −${C.nx.r} %` : "";

  /* ---------- écran Commandes ---------- */
  function carte(g){
    const C = calcule(g), f = fini(g), ok = can("orders_create"), max = (GROUPES.paliers(C.R).slice(-1)[0]||{ m:1 }).m;
    return `<div class="gr-c ${f?"fin":""}"><div class="gr-h"><div><b>${A(g.n)}</b><small>${A(g.lieu)}</small></div><span class="badge ${f?"alert":"pending"}">${g.st==="cloture"?"Clôture à terminer":f?"À clôturer":"Jusqu'à "+A(heure(g.fin))}</span></div>
      <progress max="${max}" value="${Math.min(max, C.total)}" aria-label="Total du groupe"></progress><p>${pl(C.n, "participant")} · ${fmt(C.total)} au prix catalogue · ${etatPalier(C)}</p>
      <details><summary>Voir les participants</summary><ul>${C.X.map(x => `<li><span>${x.cli?`<a href="${recordHref("client", x.cli.id)}">${A(x.cli.name)}</a>`:A(x.p.client_name)}<small>${A(x.p.client_phone)}</small></span><span>${x.lines.map(l => esc(lineTxt(l))).join(", ")}</span><b>${fmt(x.total)}</b></li>`).join("")||"<li>Plus aucun participant.</li>"}</ul></details>
      ${ok?`<div class="gr-a"><button class="btn sm ghost" data-gr="annuler:${A(g.code)}">Annuler le groupe</button><button class="btn sm ${f?"":"ghost"}" data-gr="clore:${A(g.code)}">${f?"Clôturer":"Clôturer maintenant"}</button></div>`:""}</div>`;
  }
  function vue(){
    const X = aClore(), O = ouverts(), T = G.filter(g => g.st==="clos").sort((a, b) => String(b.closAt).localeCompare(String(a.closAt))).slice(0, 10); if(!X.length && !O.length && !T.length) return "";
    return `<div class="panel gr" id="gr"><h3>Commandes groupées</h3>${X.length||O.length?`<div class="gr-l">${X.concat(O).map(carte).join("")}</div>`:`<p class="muted">Aucun groupe en cours.</p>`}
      ${T.length?`<details class="gr-t"><summary>Groupes terminés (${T.length})</summary><div class="tablewrap"><table data-nosort><tr><th>Groupe</th><th>Clôturé le</th><th class="num">Commandes</th><th class="num">Total facturé</th><th class="num">Remise</th></tr>${T.map(g => `<tr><td>${A(g.n)}</td><td>${frDate(String(g.closAt||"").slice(0, 10))}</td><td class="num">${+g.nb||0}</td><td class="num">${fmt(+g.total||0)}</td><td class="num">${+g.r?"−"+(+g.r)+" %":"aucune"}</td></tr>`).join("")}</table></div></details>`:""}</div>`;
  }

  /* ---------- clôture ---------- */
  function fenetre(avis){
    const { g, C } = clot, garde = C.X.filter(x => x.garde), non = C.X.filter(x => !x.garde), eco = garde.reduce((a, x) => a+Math.max(0, x.normal-x.total), 0), hors = [...new Set(garde.flatMap(x => x.hors))], inc = garde.filter(x => x.unknown.length);
    const box = t => `<div class="infobox gr-w">${t}</div>`;
    openModal(`<h3>Clôturer « ${A(g.n)} »</h3>${avis?box(avis):""}<dl class="gr-k"><div><dt>Total au prix catalogue</dt><dd>${fmt(C.total)}</dd></div><div><dt>Remise du groupe</dt><dd>${C.r?"−"+C.r+" %":"aucune"}</dd></div><div><dt>Total à facturer</dt><dd>${fmt(garde.reduce((a, x) => a+x.total, 0))}</dd></div>${eco?`<div><dt>Économie des clients</dt><dd>${fmt(eco)}</dd></div>`:""}</dl>
      ${C.r?"":`<p>${GROUPES.montant(C.R, C.total)?`Il faut ${C.R.min} participants, le groupe en compte ${C.n}.`:"Aucun palier n'est atteint."} Chaque part suit le choix du client.</p>`}
      <div class="tablewrap"><table data-nosort><tr><th>Client</th><th>Produits</th><th class="num">Prix habituel</th><th class="num">À facturer</th></tr>${C.X.map(x => `<tr><td>${A(x.cli?x.cli.name:x.p.client_name)}${x.cli?"":'<small class="gr-n">nouveau client, créé à la clôture</small>'}</td><td>${x.lines.map(l => esc(lineTxt(l))).join("<br>")}</td><td class="num">${fmt(x.normal)}</td><td class="num">${x.garde?`<b>${fmt(x.total)}</b>`:"Part annulée"}</td></tr>`).join("")}</table></div>
      ${C.manque.length?box(`<b>Stock insuffisant</b> : ${C.manque.map(m => A(m.p.name)+" ("+qn(Math.max(0, availableQty(m.p)))+" pour "+qn(m.q)+")").join(", ")}. Les commandes peuvent être créées, prévoyez une livraison partielle.`):""}
      ${hors.length?box(`Gardés au prix habituel, car la remise les ferait passer sous le prix d'achat : ${A(hors.join(", "))}.`):""}${inc.length?box(`<b>Produits non reconnus</b> : ${A(inc.flatMap(x => x.unknown).join(", "))}. À compléter dans la commande.`):""}
      ${Math.abs(C.affiche-C.total)>1?box(`Les clients ont vu un total de ${fmt(C.affiche)} sur le Portail. Le total recompté fait foi.`):""}
      <p class="muted">Livraison commune : ${A(g.lieu)}.${!fini(g)?" Le groupe se ferme tout de suite, plus personne ne pourra le rejoindre.":""}</p>
      <div class="gr-p"><button class="btn ghost" data-gr="fermer">Retour</button><button class="btn" data-gr="confirmer">${garde.length?"Créer "+pl(garde.length, "commande"):"Fermer le groupe"}</button></div>`);
  }
  function clore(c){ if(!can("orders_create")) return toast("Droit insuffisant"); const g = G.find(g => g.code===c); if(!g || occupe) return; clot = { g, C:calcule(g) }; fenetre(); }
  /* Un seul poste à la fois : le verrou est posé sur le serveur, et repris après deux minutes si ce poste s'est arrêté en route */
  async function verrou(c){
    const moi = me().id, ref = base(COL).doc(c); let g = null; await firebase.firestore().runTransaction(async t => { const s = await t.get(ref), d = s.exists ? s.data() : null;
      if(!d || !["ouvert", "cloture"].includes(d.st)) throw new Error("Ce groupe est déjà fermé."); if(d.st==="cloture" && d.clotPar!==moi && Date.now()-(+d.clotA||0)<12e4) throw new Error("Un collègue clôture ce groupe en ce moment.");
      const p = { st:"cloture", clotPar:moi, clotA:Date.now() }; t.update(ref, p); g = Object.assign({ _id:c }, d, p); }); return g;
  }
  async function confirmer(){
    if(!clot || occupe) return; if(!can("orders_create")) return toast("Droit insuffisant"); if(navigator.onLine===false) return toast("La clôture demande internet."); occupe = true; const b = document.querySelector('[data-gr="confirmer"]'); if(b) b.disabled = true;
    try{
      const g = await verrou(clot.g.code), s = await base(PARTS).where("g", "==", g.code).get(), L = s.docs.map(d => Object.assign({ _id:d.id }, d.data())).filter(p => p.status!=="retire" && Array.isArray(p.items) && p.items.length);
      const C = calcule(g, L); G = G.map(x => x.code===g.code ? g : x); if(C.signe!==clot.C.signe){ clot = { g, C }; fenetre("<b>Le groupe a changé pendant votre lecture.</b> Il est maintenant fermé : relisez, puis confirmez."); return; }
      const cree = C.X.filter(x => x.garde && !x.o); cree.forEach(x => { const cli = webClient(Object.assign({}, x.p, { zone:g.lieu }));
        S.orders.push({ id:nid(), num:"CMD-"+String(S.orderSeq++).padStart(4, "0"), date:today(), clientId:cli.id, payMode:"comptant", dueDate:null, lines:x.lines, status:"pending", delivered:false, payments:[], createdBy:me().name+" (web)", webRef:x.p.ref, grp:{ c:g.code, n:g.n, r:C.r },
          needsReview:x.unknown.length?true:undefined, note:x.p.note||"", deliveryMode:"delivery", deliveryAddr:g.lieu, deliveryPhone:x.p.client_phone||cli.phone||"" }); });
      if(cree.length){ log("Commande groupée « "+g.n+" » clôturée : "+pl(cree.length, "commande")+(C.r?", remise de "+C.r+" %":", sans remise")); if(!(await save())){ clot = null; closeModal(); render(); return toast("Commandes gardées sur cet appareil. Terminez la clôture au retour du réseau."); } }
      await terminer(g, C); clot = null; closeModal(); ordStage = "active"; render(); toast(cree.length ? pl(cree.length, "commande")+(cree.length>1?" créées ✓":" créée ✓") : "Groupe fermé ✓");
    }catch(e){ console.warn("clôture:", e); toast(e && e.message || "La clôture n'a pas abouti. Réessayez."); } finally{ occupe = false; const b = document.querySelector('[data-gr="confirmer"]'); if(b) b.disabled = false; }
  }
  /* Le client est prévenu une fois ses commandes vraiment enregistrées */
  async function terminer(g, C){
    const at = new Date().toISOString(), O = new Map(S.orders.filter(o => o.grp && o.grp.c===g.code).map(o => [o.webRef, o])); let ok = true;
    for(const x of C.X){ const o = O.get(x.p.ref); ok = await FB.updateDoc(PARTS, x.p._id, o ? { status:"accepted", orderNum:o.num, decidedAt:at } : { status:"cancelled", decidedAt:at }) && ok; }
    const p = { st:"clos", r:C.r, total:[...O.values()].reduce((a, o) => a+orderTotal(o), 0), nb:O.size, closAt:at }; if(!ok || !(await FB.updateDoc(COL, g.code, p))) throw new Error("Commandes créées, mais le Portail n'est pas prévenu. Cliquez de nouveau sur Clôturer pour terminer."); G = G.map(y => y.code===g.code ? Object.assign({}, y, p) : y); refreshWebBadge();
  }
  function annuler(c){
    const g = G.find(g => g.code===c); if(!g || !can("orders_create")) return; if(S.orders.some(o => o.grp && o.grp.c===c)) return toast("Ses commandes sont déjà créées : terminez la clôture.");
    confirmAction({ title:"Annuler ce groupe ?", message:"« "+A(g.n)+" » : aucune commande ne sera créée et "+(parts(c).length>1?"les "+parts(c).length+" participants seront prévenus":"le participant sera prévenu")+" sur le Portail.", okLabel:"Annuler le groupe", danger:true }, async () => {
      try{ await verrou(c); const at = new Date().toISOString(), s = await base(PARTS).where("g", "==", c).get(); let ok = true; for(const d of s.docs) if(d.data().status==="new") ok = await FB.updateDoc(PARTS, d.id, { status:"cancelled", decidedAt:at }) && ok; if(!ok || !(await FB.updateDoc(COL, c, { st:"annule", closAt:at }))) throw new Error("L'annulation n'a pas abouti. Réessayez.");
        log("Commande groupée « "+g.n+" » annulée"); await save(); render(); toast("Groupe annulé"); }catch(e){ toast(e && e.message || "L'annulation n'a pas abouti."); } });
  }

  /* ---------- réglages (administrateur) ---------- */
  function reglages(){
    if(!isAdmin()) return ""; const s = regl(), R = s.R[s.v], B = [0, 1, 2].map(i => R.pal[i]||{}), h = horsRemise(R), sans = S.products.filter(p => p.active!==false && !(+p.cost>0)).length, c = (id, l, v, x) => `<div><label for="${id}">${l}</label><input id="${id}" type="number" inputmode="numeric" value="${v==null?"":v}" ${x||""}></div>`;
    return `<div class="panel gr" id="gr-reg"><h3>Commandes groupées</h3><p class="muted">Des clients voisins réunissent leurs commandes sur le Portail. Le total du groupe, au prix catalogue, donne une remise à tous. Elle ne s'ajoute pas aux autres prix : chaque client garde le plus bas.</p>
      <div class="gr-g"><div><label for="gr-on">Proposer sur le Portail</label><select id="gr-on"><option value="0" ${s.on?"":"selected"}>Non</option><option value="1" ${s.on?"selected":""}>Oui</option></select></div>${c("gr-min", "Participants au minimum", R.min, 'min="1" max="40"')}${c("gr-j", "Durée maximum, en jours", s.jours, 'min="1" max="14"')}
        <div><label for="gr-inc">Si aucun palier n'est atteint</label><select id="gr-inc">${[["choix", "Chaque client choisit"], ["garder", "Commandes gardées au prix habituel"], ["annuler", "Parts annulées"]].map(([v, l]) => `<option value="${v}" ${s.inc===v?"selected":""}>${l}</option>`).join("")}</select></div></div>
      ${B.map((p, i) => `<div class="gr-g">${c("gr-m"+i, "Palier "+(i+1)+" : total du groupe (FCFA)", p.m, 'min="0" step="1000"')}${c("gr-r"+i, "Remise (%)", p.r, 'min="0" max="50" step="0.5"')}</div>`).join("")}
      ${h.length?`<p>${pl(h.length, "produit")} ${h.length>1?"gardent":"garde"} le prix habituel, car −${rMax(R)} % ${h.length>1?"les":"le"} ferait passer sous le prix d'achat : ${A(h.slice(0, 6).map(p => p.name).join(", "))}${h.length>6?"…":""}.</p>`:""}${sans?`<p class="gr-ko">${pl(sans, "produit")} sans prix d'achat : la remise peut ${sans>1?"les":"le"} vendre à perte sans alerte.</p>`:""}
      <div class="gr-a g"><button class="btn" data-gr="regler">Enregistrer</button></div></div>`;
  }
  async function regler(){
    if(!isAdmin() || occupe) return; const v = k => String((el(k)||{}).value||"").trim(), n = k => +v(k), s = regl(), pal = [0, 1, 2].map(i => ({ m:Math.round(n("gr-m"+i)), r:n("gr-r"+i) })).filter(p => p.m || p.r), on = v("gr-on")==="1", min = n("gr-min"), jours = n("gr-j");
    if(!pal.length || pal.some(p => !(p.m>0 && p.r>0 && p.r<=50))) return toast("Chaque palier demande un total et une remise de 50 % au plus."); if(pal.some((p, i) => i && !(p.m>pal[i-1].m && p.r>pal[i-1].r))) return toast("Chaque palier doit dépasser le précédent, en total et en remise.");
    if(!(Number.isInteger(min) && min>=1 && min<=40)) return toast("Le minimum va de 1 à 40 participants."); if(!(Number.isInteger(jours) && jours>=1 && jours<=14)) return toast("La durée va de 1 à 14 jours.");
    occupe = true; try{ if(on && FB.ok){ try{ await base(COL).limit(1).get(); }catch(e){ return toast(e && e.code==="permission-denied" ? "Publiez d'abord les règles Firestore v2.6, puis réessayez." : "Vérification impossible, réessayez avec internet."); } }
      const R = JSON.parse(JSON.stringify(s.R)), il = new Date(Date.now()-60*JOUR).toISOString(); let ver = s.v; Object.keys(R).forEach(k => { if(R[k].fin && R[k].fin<il) delete R[k]; });
      if(JSON.stringify([pal, min])!==JSON.stringify([R[ver].pal, R[ver].min])){ if(S.settings.groupes) R[ver].fin = new Date().toISOString(); else delete R[ver]; ver++; R[ver] = { pal, min }; }
      S.settings.groupes = { on, v:ver, R, inc:v("gr-inc"), jours }; log("Commandes groupées : réglages modifiés"); await save(); render(); toast("Réglages enregistrés ✓"); } finally{ occupe = false; }
  }

  /* ---------- écoute, alerte, rappel ---------- */
  const redessine = () => { if(tab==="orders" && !flowTab && me() && !modalContent && !document.activeElement?.matches?.("input,select,textarea")) render(); refreshWebBadge(); };
  function ecouter(){
    if(!FB.ok) return; FB.ecouter(COL, { champ:"created", ouverts:[["st", "in", ["ouvert", "cloture"]]] }, r => { G = r.filter(g => g && GROUPES.CODE.test(g.code||"") && g._id===g.code); const c = new Set(G.map(g => g.code)); if(vus && [...c].some(x => !vus.has(x))) toast("Nouveau groupe sur le Portail, à suivre dans Commandes"); vus = c; redessine(); });
    FB.ecouter(PARTS, { champ:"created", ouverts:[["status", "==", "new"]] }, r => { P = r; redessine(); });
    setInterval(() => { const n = aClore().length; if(n!==avant){ if(n>avant) toast(n===1 ? "Un groupe est à clôturer" : n+" groupes sont à clôturer"); avant = n; redessine(); } }, 30000);
  }
  function alerte(){ const X = aClore(); return X.length ? ["warn", "Commandes", X.length===1 ? "Commande groupée à clôturer : "+X[0].n : X.length+" commandes groupées à clôturer", X.slice(0, 4).map(g => g.n+" ("+pl(parts(g.code).length, "participant")+")").join(" · "), { tab:"orders" }] : null; }
  const texte = o => o.grp ? "Groupe « "+o.grp.n+" »"+(+o.grp.r ? ", remise de "+o.grp.r+" % déjà déduite" : "") : "";
  document.addEventListener("click", e => { const b = e.target.closest && e.target.closest("[data-gr]"); if(!b || b.disabled) return; const k = b.dataset.gr, i = k.indexOf(":"), a = i<0 ? k : k.slice(0, i), v = i<0 ? "" : k.slice(i+1), F = { clore, annuler, confirmer, regler, fermer:() => { if(occupe) return; clot = null; closeModal(); } }; if(F[a]){ e.preventDefault(); F[a](v); } });
  return { vue, reglages, publier, ecouter, alerte, aClore, calcule, texte, regl };
})();
