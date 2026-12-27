/* DISTRIVIA Gestion — lots et dates de péremption : écrans. Les règles sont dans lots.js.
   Les actions passent par data-lot="action:valeur" et un seul écouteur sur la page (même principe que les achats). */
const LOTV = (() => {
  const n0 = x => +x||0, pl = (n, m) => n+" "+m+(n>1?"s":""), V = { vue:"", q:"" };
  const gere = () => can("products_manage"), compte = () => can("products_manage") || can("stock_receive");
  const nomLot = l => l.id && LOT.nom(l)!==l.id ? "Sans numéro" : "Lot "+l.id;
  const jours = j => j<0 ? "périmé depuis "+pl(-j,"jour") : j===0 ? "périme aujourd'hui" : "dans "+pl(j,"jour");
  const badge = x => x.motif==="bloqué" ? `<span class="badge alert">Bloqué</span>` : x.motif==="périmé" ? `<span class="badge alert">Périmé</span>` : x.court ? `<span class="badge pending">${pl(x.j,"jour")}</span>` : x.perdu>0 && x.rythme>0 && x.j<=365 ? `<span class="badge pending">Vente trop lente</span>` : "";
  const qte = (p, q) => packsOf(p).length ? packSplit(p, q) : qn(q)+(p.unit && !/\d/.test(p.unit) ? " "+plur(q, p.unit) : "");
  const plusieurs = () => warehouses().length>1, ou = wh => plusieurs() ? " · "+whName(wh) : "";
  let occupe = false;
  async function enregistrer(fn, msg){ if(occupe) return; occupe = true; try{ const r = fn(); if(r===false) return; await save(); render(); const m = typeof msg==="function" ? msg(r) : msg; if(m) toast(m); return r; } finally { occupe = false; } }

  /* ================== SAISIE DE LOTS (réception, stock présent) ================== */
  /* ED[i] = { pid, neuf, total(), u(), maj(), rows:[{ q, lot, exp }] } ; q est compté dans l'unité choisie (u) */
  let ED = [];
  function saisie(p, o){ ED.push({ pid:p.id, u:() => 1, maj:() => {}, ...o, rows:[{ q:0, lot:"", exp:"" }] }); return ED.length-1; }
  const saisieHTML = i => `<div class="lot-s" data-lot-ed="${i}">${lignesHTML(i)}</div>`;
  function lignesHTML(i){
    const E = ED[i], p = LOT.produit(E.pid), D = LOT.avecDate(p), n = E.rows.length>1; return E.rows.map((r, j) => `<div class="lot-l ${n?"n":""} ${D?"d":""}">
      ${n?`<label>Quantité<input data-lot-q="${i}|${j}" inputmode="decimal" value="${r.q||""}"></label>`:""}
      <label>Numéro de lot<span class="lot-duo"><input data-lot-c="${i}|${j}" autocomplete="off" autocapitalize="characters" maxlength="120" value="${esc(r.lot)}"><button class="btn ghost" data-lot="lire:${i}|${j}" aria-label="Lire le code du carton">Lire</button></span></label>
      ${D?`<label>Péremption<input data-lot-x="${i}|${j}" inputmode="numeric" autocomplete="off" placeholder="06/2028" value="${esc(r.exp)}"></label>`:""}
      ${n?`<button class="del" data-lot="oter:${i}|${j}" aria-label="Retirer ce lot">✕</button>`:""}<p class="lot-i" data-lot-i="${i}|${j}"></p></div>`).join("")+`<button class="vt-link" data-lot="ajouter:${i}">Plusieurs lots ? Ajouter un lot</button><p class="lot-i ko" data-lot-t="${i}"></p>`;
  }
  /* { rows:[{ lot, exp, qty }], sans, ko } */
  function lireSaisie(i){
    const E = ED[i], p = LOT.produit(E.pid), tot = n0(E.total()), seul = E.rows.length===1, out = []; let t = 0, sans = 0; const dates = {};
    for(const r of E.rows){ const q = seul ? tot : Math.round(n0(r.q)*E.u()*1000)/1000, c = LOT.controler(p, r, E.neuf); if(c.ko) return { ko:c.ko }; if(!(q>0)){ if(!seul && !c.vide) return { ko:"Indiquez la quantité du lot "+c.lot }; continue; }
      if(!Number.isInteger(q)) return { ko:"Quantité de lot invalide" }; t += q; if(c.vide){ sans += q; continue; } if(c.exp && dates[c.lot] && dates[c.lot]!==c.exp) return { ko:"Le lot "+c.lot+" a deux dates différentes" }; dates[c.lot] = c.exp;
      const m = out.find(x => x.lot===c.lot); if(m) m.qty += q; else out.push({ lot:c.lot, exp:c.exp, qty:q }); }
    if(!seul && t!==tot) return { ko:"Lots : "+qte(p, t)+" sur "+qte(p, tot) };
    return { rows:out, sans };
  }
  function saisieMaj(i){
    const E = ED[i], p = LOT.produit(E.pid); if(!p) return; E.rows.forEach((r, j) => { const z = document.querySelector(`[data-lot-i="${i}|${j}"]`); if(!z) return; const c = LOT.controler(p, r, E.neuf), brut = String(r.exp||"").trim(), fini = brut.length>=6 || !brut;
      z.textContent = c.vide ? "" : c.ko ? (fini && !(c.ko.startsWith("Indiquez la date")) ? c.ko+"." : "") : c.info; z.className = "lot-i"+(c.ko ? " ko" : c.ton ? " "+c.ton : ""); });
    const t = document.querySelector(`[data-lot-t="${i}"]`), x = lireSaisie(i); if(t) t.textContent = E.rows.length>1 && x.ko && x.ko.startsWith("Lots :") ? x.ko.slice(7)+" répartis." : "";
  }
  // scanPatch garde les éléments en place : un appui commencé pendant qu'un champ se valide n'est pas perdu
  const redessiner = i => { const z = document.querySelector(`[data-lot-ed="${i}"]`); if(z){ scanPatch(z, lignesHTML(i)); z.querySelectorAll("input").forEach(t => { const d = t.dataset, [, j] = (d.lotC??d.lotX??d.lotQ).split("|"), l = ED[i].rows[+j]; t.value = d.lotC!=null ? l.lot : d.lotX!=null ? l.exp : l.q||""; }); } ED[i].maj(); saisieMaj(i); modalSaisie = true; };
  /* un code GS1 (lecteur ou caméra) remplit le lot et la date d'un coup */
  function poserCode(i, j, brut){ const E = ED[i], r = E && E.rows[j]; if(!r) return false; const g = LOT.lireGS1(brut); if(!g) return false; if(g.lot) r.lot = g.lot; if(g.exp) r.exp = frDate(g.exp); redessiner(i); toast("Code lu : "+[g.lot && "lot "+g.lot, g.exp && "péremption "+frDate(g.exp)].filter(Boolean).join(", ")); return true; }

  /* ================== QUEL LOT PRENDRE (préparation guidée, remise au client) ================== */
  /* DL : fenêtre de livraison ouverte. Pour la préparation guidée, les choix sont dans SCAN.lots, gardés avec le comptage. */
  let DL = null;
  const ctx = (c, pid) => c==="g" ? { o:scanOrder(), L:SCAN.lots||(SCAN.lots = {}), ed:SCAN.lotEd||(SCAN.lotEd = {}), q:SCAN_MODES.guide.expected()[pid]||0 } : { o:S.orders.find(o => o.id===DL.oid), L:DL.L, ed:DL.ed, q:Math.round(n0((document.querySelector(`[data-dq="${pid}"]`)||{}).value)) };
  const regle = (p, o) => ({ min:LOT.miniDe(p, clientById(o.clientId)), sauf:o.id });
  const optionsLot = (p, k, min) => LOT.parts(p).map(x => ({ ...x, l:x.lot && LOT.etat(p).lots.find(l => l.id===x.lot) })).filter(x => !x.l || !LOT.interdit(x.l)).map(x => `<option value="${esc(x.lot+"|"+x.wh)}" ${x.lot===k.lot&&x.wh===k.wh?"selected":""}>${esc(x.l ? nomLot(x.l)+(x.l.exp?", "+frDate(x.l.exp):"") : "Sans lot")} (${esc(qtyTxt(p, x.qty))}${esc(ou(x.wh))})${x.l&&x.l.exp&&LOT.reste(x.l.exp)<min?" · date proche":""}</option>`).join("");
  function choixHTML(c, p){
    const X = ctx(c, p.id); if(!X.o || !(X.q>0)) return ""; const R = regle(p, X.o), r = LOT.caler(p, X.L[p.id], X.q, R), E = LOT.etat(p), ed = X.ed[p.id], L = ed ? X.L[p.id]||[] : r.picks, t = L.reduce((a, k) => a+n0(k.qty), 0);
    const mention = k => { const l = k.lot && E.lots.find(x => x.id===k.lot); return l && l.exp && LOT.reste(l.exp)<R.min ? `<small class="ko">Périme ${jours(LOT.reste(l.exp))} : ce client doit recevoir au moins ${R.min} jours.</small>` : ""; };
    return `<div class="lot-p"><span class="lot-pt">${L.length>1 ? "Lots à prendre" : "Lot à prendre"}</span>${L.map((k, i) => { const l = k.lot && E.lots.find(x => x.id===k.lot);
      return ed ? `<div class="lot-pr"><select data-lot-pk="${c}|${p.id}|${i}" aria-label="Lot">${optionsLot(p, k, R.min)}</select><input data-lot-pq="${c}|${p.id}|${i}" type="number" min="0" step="1" inputmode="numeric" value="${n0(k.qty)}" aria-label="Quantité de ce lot">${L.length>1?`<button class="del" data-lot="poter:${c}|${p.id}|${i}" aria-label="Retirer ce lot">✕</button>`:"<span></span>"}${mention(k)}</div>`
        : `<div class="lot-pl"><b>${esc(l ? nomLot(l) : "Sans lot")}</b><span>${l && l.exp ? "périme le "+esc(frDate(l.exp)) : l ? "" : "à identifier"}${esc(ou(k.wh))}</span><b class="num">${esc(qte(p, k.qty))}</b>${mention(k)}</div>`; }).join("")}
      ${ed && t!==X.q ? `<small class="ko">${esc(qte(p, t))} choisi(s) sur ${esc(qte(p, X.q))}.</small>` : ""}${!ed && r.manque>0 ? `<small class="ko">Il manque ${esc(qte(p, r.manque))} vendable(s)${r.courts>=r.manque ? " : le reste périme dans moins de "+R.min+" jours" : ""}.</small>${r.courts>0?`<button class="vt-link" data-lot="pcourt:${c}|${p.id}">Prendre quand même la date la plus proche</button>`:""}` : ""}
      <div class="lot-pb">${ed?`<button class="vt-link" data-lot="pplus:${c}|${p.id}">Ajouter un lot</button><button class="vt-link" data-lot="pfin:${c}|${p.id}">Revenir à la proposition</button>`:`<button class="vt-link" data-lot="pchanger:${c}|${p.id}">Changer de lot</button>`}</div></div>`;
  }
  const guide = p => LOT.suivi(p) ? choixHTML("g", p) : "";
  function dessinerDL(pid){ document.querySelectorAll("[data-lot-dl]").forEach(z => { if(pid==null || z.dataset.lotDl===String(pid)) scanPatch(z, choixHTML("d", LOT.produit(z.dataset.lotDl))); }); }
  function livraison(o, prets){ DL = { oid:o.id, L:prets ? JSON.parse(JSON.stringify(prets)) : {}, ed:{} }; dessinerDL(); }
  /* lots de la remise, produit par produit : ce qui est affiché */
  function lotsLivraison(o, q){ const R = {}; Object.keys(q).forEach(pid => { const p = LOT.produit(pid); if(!LOT.suivi(p) || !DL || DL.oid!==o.id) return; R[pid] = DL.ed[pid] ? (DL.L[pid]||[]).filter(k => k.qty>0).map(k => ({ ...k })) : LOT.caler(p, DL.L[pid], q[pid], regle(p, o)).picks; }); return R; }
  function refusLivraison(o, q){ const L = lotsLivraison(o, q); for(const pid in L){ const p = LOT.produit(pid), e = LOT.refus(p, q[pid], L[pid]); if(e) return e; } return ""; }
  function lotsGuide(o, ask, miss){ const R = {}; Object.keys(ask).forEach(pid => { const p = LOT.produit(pid), q = ask[pid]-(miss[pid]||0); if(!LOT.suivi(p) || !(q>0)) return; const r = LOT.caler(p, (SCAN.lots||{})[pid], q, regle(p, o)); if(r.picks.length) R[pid] = r.picks; }); return Object.keys(R).length ? { lots:R } : {}; }
  /* « Préparée » à la main : les lots affichés sont gardés pour la remise */
  function prepManuelle(o, q){ const L = lotsLivraison(o, q); if(!Object.keys(L).length || refusLivraison(o, q)) return null; const ask = remainingQty(o), miss = {}; Object.keys(ask).forEach(k => { const m = ask[k]-(q[k]||0); if(m>0) miss[k] = m; }); return { prep:{ ask, ...(Object.keys(miss).length ? { miss } : {}), lots:L } }; }

  /* ================== BON DE LIVRAISON, RETOURS ================== */
  function surBon(doc, o, y, W){
    const L = [], vus = new Set(); (o.lines||[]).forEach(l => { if(vus.has(l.productId)) return; vus.add(l.productId); const p = LOT.produit(l.productId); if(!LOT.connu(p)) return; const T = new Map(), pr = !o.delivered && prepOf(o);
      LOT.sortis(o, p).concat((pr && pr.lots && pr.lots[p.id])||[]).forEach(k => { if(k.lot) T.set(k.lot, (T.get(k.lot)||0)+n0(k.qty)); }); T.forEach((q, c) => L.push({ p, l:LOT.fiche(p, c)||{ id:c }, q })); });
    if(!L.length) return y; if(y>240){ doc.addPage(); y = 20; }
    y += 8; doc.setFont("helvetica","bold"); doc.setFontSize(9); doc.setTextColor(40,40,40); doc.text("Lots et dates de péremption", 14, y); y += 5; doc.setFont("helvetica","normal"); doc.setFontSize(8.5);
    L.forEach(x => { if(y>272){ doc.addPage(); y = 20; } doc.text(String(x.p.name).slice(0, 52), 16, y); doc.text(nomLot(x.l), 112, y); if(x.l.exp) doc.text("péremption "+frDate(x.l.exp), 152, y); doc.text(String(x.q), W-16, y, { align:"right" }); y += 5; });
    return y;
  }
  const parLot = (o, p) => { const T = new Map(); LOT.sortis(o, p).forEach(k => T.set(k.lot, (T.get(k.lot)||0)+k.qty)); return [...T].map(([lot, qty]) => ({ lot, qty })); };
  function retour(o, l, i){ const p = LOT.produit(l.productId); if(!LOT.connu(p)) return ""; const L = parLot(o, p); if(!L.some(x => x.lot)) return ""; const nom = x => x.lot ? nomLot({ id:x.lot }) : "Sans lot";
    return L.length===1 ? `<tr><td colspan="5" class="muted ln-fmt">${esc(nom(L[0]))}</td></tr>` : `<tr><td colspan="5"><select data-rt-lot="${i}" class="lot-rt" aria-label="Lot rapporté"><option value="">Quel lot est rapporté ?</option>${L.map(x => `<option value="${esc(x.lot||"-")}">${esc(nom(x))} (${qn(x.qty)} livré${x.qty>1?"s":""})</option>`).join("")}</select></td></tr>`; }
  /* note le lot sur chaque ligne du retour ; { ko } s'il faut le préciser */
  function retourLots(o, L){ const T = {}; for(const x of L){ const p = LOT.produit(o.lines[x.i].productId); delete x.lot; if(!LOT.connu(p)) continue; const P = parLot(o, p); if(!P.some(y => y.lot)) continue; const s = document.querySelector(`[data-rt-lot="${x.i}"]`), v = P.length===1 ? P[0].lot : s && s.value ? (s.value==="-" ? "" : s.value) : null;
      if(v===null) return { ko:p.name+" : choisissez le lot rapporté" }; const d = P.find(y => y.lot===v), k = p.id+"|"+v; T[k] = (T[k]||0)+x.qty; if(T[k]>d.qty) return { ko:p.name+" : "+qn(d.qty)+" seulement livré(s) de ce lot. Faites un retour par lot." }; x.lot = v; } return {}; }

  /* ================== STOCK PRÉSENT : DONNER UN LOT, INVENTAIRE, TRANSFERT ================== */
  let DN = null, suite = [];
  /* après une entrée en stock sans lot : propose aussitôt de le noter */
  function aDonner(P, wh){ suite = P.filter(p => LOT.suivi(p)).map(p => ({ pid:p.id, wh })); if(suite.length) setTimeout(suivant, 700); }
  function suivant(){ const x = suite.shift(); if(!x || el("modal").innerHTML || SCAN) return; const p = LOT.produit(x.pid); if(p && LOT.etat(p).sansTotal>0) donner(p.id, x.wh); }
  function donner(pid, wh){
    if(!compte()) return toast("Droit insuffisant"); const p = LOT.produit(pid); if(!p) return; const E = LOT.etat(p), W = Object.keys(E.sans).filter(w => E.sans[w]>0); if(!W.length) return toast("Tout le stock de ce produit a déjà un lot");
    if(!W.includes(wh)) wh = W[0]; DN = { pid:p.id, wh, q:E.sans[wh], ed:null }; ED = []; openModal(`<div id="lot-dn"></div>`); DN.ed = saisie(p, { total:() => DN.q, maj:() => dnMaj() });
    el("lot-dn").innerHTML = `<h3>Noter le lot de ${esc(p.name)}</h3><p class="muted" id="dn-max"></p>
      <div class="grid2">${W.length>1?`<div><label for="dn-wh">Entrepôt</label><select id="dn-wh">${W.map(w => `<option value="${esc(w)}" ${w===wh?"selected":""}>${esc(whName(w))}</option>`).join("")}</select></div>`:""}<div><label for="dn-q">Quantité${packsOf(p).length?" (en "+esc(plur(2,unitOf(p)))+")":""}</label><input id="dn-q" type="number" min="1" step="1" inputmode="numeric" value="${DN.q}"></div></div>
      ${saisieHTML(DN.ed)}<div class="row" style="margin-top:14px;gap:8px"><button class="btn" data-lot="dnok">Enregistrer</button><button class="btn ghost" onclick="closeModal()">Plus tard</button></div>`;
    dnMaj();
  }
  function dnMaj(){ const p = DN && LOT.produit(DN.pid), z = el("dn-max"); if(z && p) z.textContent = qte(p, LOT.etat(p).sans[DN.wh]||0)+" sans lot. Lisez le numéro sur le carton : le stock total ne change pas."; }
  function dnOk(){ const p = DN && LOT.produit(DN.pid); if(!p) return; const max = LOT.etat(p).sans[DN.wh]||0; if(!(Number.isInteger(DN.q) && DN.q>0 && DN.q<=max)) return toast("Quantité : entre 1 et "+qn(max)); const r = lireSaisie(DN.ed); if(r.ko) return toast(r.ko); if(!r.rows.length) return toast("Indiquez le numéro de lot");
    closeModal(); return enregistrer(() => { LOT.attribuer(p, DN.wh, r.rows); log("Lot noté : "+p.name+" — "+r.rows.map(x => x.lot+" × "+x.qty).join(", ")); }, "Lot enregistré ✓").then(() => suivant()); }

  let IV = null;
  function inventaire(p){
    const W = warehouses(); IV = { pid:p.id, wh:W[0].id }; ED = []; openModal(`<div id="lot-iv"></div>`); IV.ed = saisie(p, { total:() => Math.round(n0((el("iv-nq")||{}).value)), maj:() => {} });
    el("lot-iv").innerHTML = `<h3>Inventaire de ${esc(p.name)}</h3><p class="muted">Comptez lot par lot. Chaque écart est enregistré avec son motif.</p>
      ${W.length>1?`<label for="iv-wh">Entrepôt</label><select id="iv-wh">${W.map(w => `<option value="${esc(w.id)}">${esc(w.name)}</option>`).join("")}</select>`:""}<div id="iv-l"></div>
      <details class="lot-iv-n"><summary>Un lot trouvé qui n'est pas dans la liste</summary><label for="iv-nq">Quantité comptée</label><input id="iv-nq" type="number" min="0" step="1" inputmode="numeric">${saisieHTML(IV.ed)}</details>
      <label for="iv-why">Motif</label><select id="iv-why">${["Inventaire périodique","Casse / produit abîmé","Perte / vol","Erreur de saisie","Autre"].map(x => `<option>${x}</option>`).join("")}</select>
      <div class="row" style="margin-top:14px;gap:8px"><button class="btn" data-lot="ivok">Enregistrer</button><button class="btn ghost" onclick="closeModal()">Annuler</button></div>`;
    ivListe();
  }
  /* solde réel de chaque lot dans l'entrepôt, même négatif : c'est l'inventaire qui le remet d'aplomb */
  function ivSoldes(p, wh){ const b = LOT.etat(p).brut, L = LOT.etat(p).lots.map(l => ({ l, q:n0((b.lot[l.id]||{})[wh]) })).filter(x => x.q!==0); return L.concat([{ l:null, q:n0(b.wh[wh])-L.reduce((a, x) => a+x.q, 0) }]); }
  function ivListe(){ const p = LOT.produit(IV.pid); el("iv-l").innerHTML = ivSoldes(p, IV.wh).map(x => `<div class="lot-iv"><label for="iv-${esc(x.l?x.l.id:"_")}"><b>${esc(x.l?nomLot(x.l):"Sans lot")}</b><small>${x.l&&x.l.exp?"périme le "+esc(frDate(x.l.exp))+" · ":""}enregistré ${esc(qte(p, Math.max(0, x.q)))}</small></label><input id="iv-${esc(x.l?x.l.id:"_")}" data-iv="${esc(x.l?x.l.id:"")}" type="number" min="0" step="1" inputmode="numeric" value="${Math.max(0, x.q)}"></div>`).join(""); }
  function ivOk(){
    const p = LOT.produit(IV.pid), wh = IV.wh, why = el("iv-why").value, D = []; if(!p) return;
    for(const x of ivSoldes(p, wh)){ const i = document.querySelector(`[data-iv="${CSS.escape(x.l?x.l.id:"")}"]`), v = i ? +i.value : NaN; if(!i) return toast("Le stock vient de changer : rouvrez l'inventaire"); if(!(Number.isInteger(v) && v>=0) || i.value==="") return toast("Quantité invalide"); if(v!==x.q) D.push({ lot:x.l?x.l.id:"", d:v-x.q }); }
    const nq = Math.round(n0(el("iv-nq").value)); if(nq>0){ const r = lireSaisie(IV.ed); if(r.ko) return toast(r.ko); if(!r.rows.length) return toast("Indiquez le numéro du lot trouvé"); r.rows.forEach(x => D.push({ lot:x.lot, d:x.qty, neuf:x })); }
    if(!D.length){ closeModal(); return toast("Aucun écart ✓"); }
    closeModal(); return enregistrer(() => { D.sort((a, b) => b.d-a.d).forEach(x => { if(x.neuf) LOT.assurer(p, x.neuf, "Inventaire"); stockMove(p, x.d, "inventaire", "", why, wh, x.lot ? { lot:x.lot } : undefined); });
      log("Inventaire "+p.name+" ("+whName(wh)+") : "+D.map(x => (x.lot ? "lot "+x.lot : "sans lot")+" "+(x.d>0?"+":"")+x.d).join(", ")+" — "+why); }, "Inventaire enregistré ✓");
  }
  function transfert(p){
    const L = LOT.parts(p), W = warehouses(), E = LOT.etat(p); if(!L.length) return toast("Aucun stock à transférer");
    openModal(`<h3>Transfert de ${esc(p.name)}</h3><label for="lt-l">Lot</label><select id="lt-l">${L.map((x, i) => { const l = x.lot && E.lots.find(y => y.id===x.lot); return `<option value="${i}">${esc((l ? nomLot(l)+(l.exp?", "+frDate(l.exp):"") : "Sans lot")+" · "+whName(x.wh)+" · "+qtyTxt(p, x.qty))}</option>`; }).join("")}</select>
      <div class="grid2"><div><label for="lt-to">Vers</label><select id="lt-to">${W.map(w => `<option value="${esc(w.id)}">${esc(w.name)}</option>`).join("")}</select></div><div><label for="lt-q">Quantité</label><input id="lt-q" type="number" min="1" step="1" inputmode="numeric" value="1"></div></div>
      <div class="row" style="margin-top:14px;gap:8px"><button class="btn" id="lt-ok">Transférer</button><button class="btn ghost" onclick="closeModal()">Annuler</button></div>`);
    const to = el("lt-to"); to.value = (W.find(w => w.id!==L[0].wh)||W[0]).id;
    el("lt-ok").onclick = () => { const x = L[+el("lt-l").value], vers = to.value, q = Math.round(+el("lt-q").value), pr = LOT.produit(p.id); if(x.wh===vers) return toast("Choisissez deux entrepôts différents"); if(!(q>0)) return toast("Quantité invalide");
      const d = LOT.parts(pr).find(y => y.lot===x.lot && y.wh===x.wh); if(!d || q>d.qty) return toast("Quantité supérieure au stock de ce lot"); const ref = "TR-"+Date.now().toString(36).toUpperCase(), plus = x.lot ? { lot:x.lot } : {};
      closeModal(); return enregistrer(() => { stockMove(pr, -q, "transfert", ref, "vers "+whName(vers), x.wh, plus); stockMove(pr, q, "transfert", ref, "depuis "+whName(x.wh), vers, plus); log("Transfert "+pr.name+(x.lot?" lot "+x.lot:"")+" : "+q+" de "+whName(x.wh)+" vers "+whName(vers)); }, "Transfert enregistré ✓"); };
  }

  /* ================== FICHE D'UN LOT, BLOCAGE ET RAPPEL ================== */
  let FL = null;
  function fichelot(pid, code){
    const p = LOT.produit(pid), l = p && LOT.etat(p).lots.find(x => x.id===code); if(!l) return; FL = { pid:p.id, code }; const motif = LOT.interdit(l), C = LOT.clients(p, code), F = LOT.fiche(p, code), told = (F&&F.told)||{}, g = gere(), dits = C.filter(x => told[x.c.id]).length;
    openModal(`<div id="lot-f"><div class="row" style="justify-content:space-between;flex-wrap:nowrap"><h3 style="margin:0">${esc(nomLot(l))}</h3><button class="x" onclick="closeModal()" aria-label="Fermer">×</button></div>
      <p class="muted" style="margin:2px 0 12px">${esc(p.name)}</p>
      ${l.block?`<div class="alertbox">Bloqué le ${esc(frDateTime(l.block.at))} par ${esc(l.block.by)} : ${esc(l.block.why)}. Il ne peut plus être préparé ni vendu.</div>`:motif?`<div class="alertbox">Périmé depuis le ${esc(frDate(l.exp))}. Il est retiré de la vente, sortez-le du stock.</div>`:""}
      <div class="recgrid lot-g"><div class="recfield"><div class="reclbl">En stock</div><div class="recval"><b>${esc(qte(p, l.q))}</b>${plusieurs()&&l.q?`<div class="muted ln-fmt">${Object.keys(l.by).map(w => esc(whName(w)+" "+qn(l.by[w]))).join(", ")}</div>`:""}</div></div>
        ${l.exp?`<div class="recfield"><div class="reclbl">Péremption</div><div class="recval">${esc(frDate(l.exp))}<div class="muted ln-fmt">${esc(jours(LOT.reste(l.exp)))}</div></div></div>`:""}<div class="recfield"><div class="reclbl">Entré</div><div class="recval">${esc(frDate(String(l.at||"").slice(0,10))||"—")}${l.src?`<div class="muted ln-fmt">${esc(l.src)}</div>`:""}</div></div></div>
      ${g||compte()?`<div class="row" style="gap:8px;margin:12px 0;flex-wrap:wrap">${g?(l.block?`<button class="btn ghost" data-lot="debloquer">Débloquer</button>`:`<button class="btn" data-lot="bloquer">Bloquer ce lot</button>`):""}${l.q>0?`<button class="btn ghost" data-lot="perte">Sortir en perte</button>`:""}${g&&l.exp?`<button class="btn ghost" data-lot="date">Corriger la date</button>`:""}</div>`:""}
      <div class="ds-section-head"><h4 class="ds-subh" style="margin:0">Clients qui l'ont reçu (${C.length})</h4>${C.length?`<button class="btn sm ghost" data-lot="copier">Copier la liste</button>`:""}</div>
      ${l.block&&C.length?`<p class="muted" style="margin:4px 0">${dits} prévenu${dits>1?"s":""} sur ${C.length}.</p>`:""}
      ${C.length?C.map(x => `<div class="lot-c"><div><b>${esc(x.c.name||"Client")}</b><small>${x.qtes.map(y => esc(qte(y.p, y.q))).join(" + ")} · ${x.cmds.map(y => `<a href="${recordHref("order", y.o.id)}">${esc(y.o.num)}</a>`).join(", ")} · ${esc(frDate(x.date))}</small></div>
        <div class="lot-ct">${fullPhone(x.c)?`<a class="btn sm ghost" href="tel:${esc(fullPhone(x.c).replace(/[^\d+]/g,""))}">Appeler</a>`:`<span class="muted">Pas de téléphone</span>`}${l.block&&g?`<label class="lot-ok"><input type="checkbox" data-lot-told="${esc(x.c.id)}" ${told[x.c.id]?"checked":""}> Prévenu</label>`:""}</div></div>`).join(""):`<p class="empty">Personne n'a reçu ce lot.</p>`}</div>`);
    modalSaisie = false;
  }
  const revoir = () => fichelot(FL.pid, FL.code);
  function bloquer(){ const { pid, code } = FL; askMotif({ title:"Bloquer ce lot ?", okLabel:"Bloquer", message:"Il ne pourra plus être préparé ni vendu, sur aucun poste. Vous verrez ensuite les clients à prévenir." }, m => enregistrer(() => { const p = LOT.produit(pid); LOT.bloquer(p, code, m); log("Lot BLOQUÉ : "+p.name+", lot "+code+" — "+m); }, "Lot bloqué ✓").then(() => fichelot(pid, code))); }
  function debloquer(){ const { pid, code } = FL; confirmAction({ title:"Débloquer ce lot ?", okLabel:"Débloquer", message:"Il pourra de nouveau être vendu." }, () => enregistrer(() => { const p = LOT.produit(pid); LOT.debloquer(p, code); log("Lot débloqué : "+p.name+", lot "+code); }, "Lot débloqué ✓").then(() => fichelot(pid, code))); }
  function perte(){ const { pid, code } = FL, p = LOT.produit(pid), l = LOT.etat(p).lots.find(x => x.id===code), v = voitChiffre("cout") && n0(p.cost)>0 ? " Coût de la perte : <b>"+fmt(l.q*n0(p.cost))+"</b>." : "";
    askMotif({ title:"Sortir ce lot du stock ?", okLabel:"Sortir du stock", message:`${esc(qte(p, l.q))} de ${esc(p.name)} sortent du stock.${v} Indiquez ce que vous en faites (détruit, rendu au fournisseur, donné…).` }, m => enregistrer(() => { const x = LOT.etat(p).lots.find(y => y.id===code); let n = 0; Object.keys(x.by).forEach(w => { n -= stockMove(p, -x.by[w], "perte", "", m, w, { lot:code }); }); log("Sortie en PERTE : "+p.name+", lot "+code+" × "+n+" — "+m); return n; }, n => qn(n)+" sorti(s) du stock ✓").then(() => closeModal())); }
  function corrigerDate(){ const { pid, code } = FL, p = LOT.produit(pid), l = LOT.fiche(p, code); if(!l) return; openModal(`<h3>Corriger la date du lot ${esc(LOT.nom(l))}</h3><label for="ld-x">Péremption</label><input id="ld-x" inputmode="numeric" autocomplete="off" value="${esc(frDate(l.exp))}" placeholder="06/2028"><div class="row" style="margin-top:14px;gap:8px"><button class="btn" id="ld-ok">Enregistrer</button><button class="btn ghost" onclick="closeModal()">Annuler</button></div>`);
    el("ld-ok").onclick = () => { const d = LOT.lireDate(el("ld-x").value); if(!d) return toast("Date non comprise. Écrivez 06/2028 ou 15/06/2028"); const a = l.exp; if(d===a) return closeModal(); closeModal(); return enregistrer(() => { LOT.famille(p).forEach(x => { const f = LOT.fiche(x, code); if(f) f.exp = d; }); log("Date de péremption corrigée : "+p.name+", lot "+code+" — "+frDate(a)+" → "+frDate(d)); }, "Date corrigée ✓").then(() => fichelot(pid, code)); }; }
  function copier(){ const p = LOT.produit(FL.pid), t = "Lot "+FL.code+", "+p.name+"\n"+LOT.clients(p, FL.code).map(x => [x.c.name, fullPhone(x.c)||"sans téléphone", x.qtes.map(y => qte(y.p, y.q)).join(" + "), x.cmds.map(y => y.o.num).join(", ")].join(" ; ")).join("\n"); const ko = () => toast("La copie est refusée par ce navigateur"); try{ navigator.clipboard.writeText(t).then(() => toast("Liste copiée ✓"), ko); }catch(e){ ko(); } }

  /* ================== ÉCRAN ================== */
  const ouvert = () => !!V.vue && tab==="products" && !route;
  function ouvrir(v){ V.vue = v||"surveiller"; V.q = ""; }
  function aller(v){ exitRecord(); tab = "products"; ouvrir(v); render(); window.scrollTo(0, 0); }
  function panneau(){
    const n = (S.products||[]).filter(LOT.suivi).length;
    if(!n){ if(!gere()) return ""; const P = LOT.proposes(); let tard = ""; try{ tard = localStorage.getItem("distrivia-lots-plus-tard")||""; }catch(e){} if(!P.length || tard) return "";
      return `<div class="panel lot-inv"><div><b>Suivre les lots et les dates de péremption</b><div class="muted">${pl(P.length,"produit")} ${P.length>1?"peuvent":"peut"} se périmer ou être rappelé${P.length>1?"s":""} par le fabricant : ${esc(P.slice(0,3).map(p => p.name).join(", "))}${P.length>3?"…":""}</div></div><div class="row" style="gap:8px"><button class="btn sm" data-lot="choisir">Choisir les produits</button><button class="btn sm ghost" data-lot="tard">Plus tard</button></div></div>`; }
    const L = LOT.lignes(), k = f => L.filter(f).length, id = LOT.aIdentifier().length, K = [[k(x => x.motif==="périmé" && x.l.q>0), "Périmés", "surveiller", "ko"], [k(x => !x.motif && x.court), "Date proche", "surveiller", "att"], [k(x => x.motif==="bloqué" && x.l.q>0), "Bloqués", "surveiller", "ko"], [id, "Sans lot", "identifier", "att"]];
    return `<div class="panel"><div class="ds-section-head"><h3 style="margin:0">Lots et péremption</h3><button class="btn sm ghost" data-lot="voir:surveiller">Ouvrir le suivi</button></div>
      <div class="lot-k">${K.map(([q, t, v, c]) => `<button data-lot="voir:${v}" class="${q?c:""}"><b>${q}</b><span>${t}</span></button>`).join("")}</div></div>`;
  }
  const VUES = [["surveiller","À surveiller"],["tous","Tous les lots"],["identifier","Sans lot"],["produits","Produits suivis"]];
  function vue(){
    const n = LOT.aIdentifier().length; return `<div id="lot-v"><div class="ord-head"><div><h2 style="margin:0">Lots et péremption</h2><div class="muted">Le premier périmé part en premier. Un lot périmé ou bloqué ne peut plus être vendu.</div></div><button class="btn ghost" data-lot="fermer">Retour aux produits</button></div>
      <div class="fl-tabs"><div class="seg">${VUES.map(([k, t]) => `<button class="${V.vue===k?"on":""}" aria-pressed="${V.vue===k}" data-lot="voir:${k}">${t}${k==="identifier"&&n?" ("+n+")":""}</button>`).join("")}</div></div>
      <div class="panel" id="lot-z">${contenu()}</div></div>`;
  }
  function contenu(){
    if(V.vue==="produits") return vueProduits(); if(V.vue==="identifier") return vueSans(); const T = LOT.lignes();
    if(V.vue==="tous") return `<input id="lot-q" type="search" placeholder="Numéro de lot, produit ou client" aria-label="Rechercher un lot" value="${esc(V.q)}" autocomplete="off"><div id="lot-r">${trouves()}</div>`;
    const L = T.filter(x => x.l.q>0 && (x.motif || x.court || (x.perdu>0 && x.rythme>0 && x.j<=365))); return L.length ? tableau(L) : `<p class="empty">Rien à surveiller : aucun lot périmé, bloqué ou proche de sa date.</p>`;
  }
  /* tous les lots, y compris épuisés : un rappel concerne souvent un lot déjà vendu */
  /* lots sortis pour un client dont le nom correspond : une seule passe sur les mouvements */
  function chezClients(q){ const K = new Set((S.clients||[]).filter(c => normName(c.name||"").includes(q)).map(c => c.id)), O = new Set((S.orders||[]).filter(o => K.has(o.clientId)).map(o => o.id)), R = new Set(); if(O.size) (S.stockMoves||[]).forEach(m => { if(m.lot && m.qty<0 && O.has(m.orderId)) R.add(m.productId+"|"+m.lot); }); return R; }
  function trouves(){
    const q = normName(V.q), code = LOT.norme(V.q), L = []; (S.products||[]).forEach(p => { if(!LOT.connu(p)) return; LOT.etat(p).lots.forEach(l => { const j = LOT.reste(l.exp); L.push({ p, l, j, motif:LOT.interdit(l), court:j>=0 && j<=LOT.alerteDe(p), perdu:0 }); }); });
    const C = q ? chezClients(q) : new Set(), F = !q ? L.filter(x => x.l.q>0) : L.filter(x => (code && x.l.id.includes(code)) || normName(x.p.name).includes(q) || C.has(x.p.id+"|"+x.l.id));
    F.sort((a, b) => (b.l.q>0)-(a.l.q>0) || a.j-b.j); return F.length ? tableau(F.slice(0, 200))+(F.length>200?`<p class="muted">200 lots affichés sur ${F.length} : précisez la recherche.</p>`:"") : `<p class="empty">${q ? "Aucun lot ne correspond." : "Aucun lot en stock pour l'instant."}</p>`;
  }
  const tableau = L => `<div class="tablewrap"><table class="t-cartes lot-t" data-nosort><tr><th>Produit</th><th>Lot</th><th>Péremption</th><th class="num">En stock</th><th></th></tr>${L.map(x => `<tr><td class="ach-nom"><b>${esc(x.p.name)}</b>${x.perdu>0&&!x.motif&&x.rythme>0?`<div class="muted ln-fmt">Au rythme actuel, environ ${esc(qte(x.p, x.perdu))} ne partiront pas à temps.</div>`:""}</td><td data-l="Lot">${esc(LOT.nom(x.l))}</td><td data-l="Péremption">${x.l.exp?esc(frDate(x.l.exp)):"—"} ${badge(x)}</td><td class="num" data-l="En stock">${esc(qte(x.p, x.l.q))}</td><td><button class="btn sm ghost" data-lot="fiche:${x.p.id}|${esc(x.l.id)}">Ouvrir</button></td></tr>`).join("")}</table></div>`;
  function vueSans(){ const L = LOT.aIdentifier(); if(!L.length) return `<p class="empty">Tout le stock suivi a un lot.</p>`;
    return `<p class="muted" style="margin-top:0">Ce stock reste vendable, mais il part en dernier et ne peut pas être retrouvé en cas de rappel.</p>${L.map(({ p, E }) => `<div class="ach-p"><div><b>${esc(p.name)}</b><div class="muted">${E.sansTotal>0?esc(qte(p, E.sansTotal))+" sans lot":""}${E.faux?`${E.sansTotal>0?". ":""}Les lots notés dépassent le stock : faites un inventaire.`:""}</div></div>${compte()?(E.faux?`<button class="btn sm" data-lot="inventaire:${p.id}">Inventaire</button>`:`<button class="btn sm" data-lot="donner:${p.id}">Noter le lot</button>`):""}</div>`).join("")}`; }
  function vueProduits(){ const L = (S.products||[]).filter(LOT.suivi); return `<div class="ds-section-head"><h3 style="margin:0">${pl(L.length,"produit")} suivi${L.length>1?"s":""}</h3>${gere()?`<button class="btn sm" data-lot="choisir">Choisir les produits</button>`:""}</div>${L.map(p => `<div class="ach-p"><div><b><a href="${recordHref("product", p.id)}">${esc(p.name)}</a></b><div class="muted">${LOT.avecDate(p)?"Numéro et date · alerte "+pl(LOT.alerteDe(p),"jour")+" avant · au moins "+pl(LOT.miniDe(p),"jour")+" à la livraison":"Numéro de lot seulement"}</div></div>${gere()?`<button class="btn sm ghost" onclick="openProductEdit(${p.id})">Régler</button>`:""}</div>`).join("")||`<p class="empty">Aucun produit suivi.</p>`}`; }
  /* choix des produits : rien n'est coché sans que ce soit visible et confirmé */
  function choisir(){
    if(!gere()) return toast("Droit insuffisant"); const props = new Set(LOT.proposes().map(p => p.id)), A = S.products.filter(p => p.active!==false && p.replacedBy==null).sort((a, b) => (LOT.suivi(b)||props.has(b.id))-(LOT.suivi(a)||props.has(a.id)) || a.name.localeCompare(b.name, "fr"));
    openModal(`<h3>Quels produits suivre ?</h3><p class="muted">Les produits qui se périment ou qu'un fabricant peut rappeler sont proposés en premier. Relisez, changez, puis enregistrez. Vous pourrez tout modifier plus tard.</p>
      <input id="lc-q" type="search" data-libre placeholder="Rechercher un produit" aria-label="Rechercher un produit" autocomplete="off"><div class="lot-ch">${A.map(p => { const v = LOT.suivi(p) ? p.track : props.has(p.id) ? "date" : ""; return `<div class="lot-cr" data-lc-n="${esc(normName(p.name))}"><label for="lc-${p.id}">${esc(p.name)}<small>${esc(p.family||"")}</small></label><select id="lc-${p.id}" data-lc="${p.id}" class="${v?"on":""}"><option value="">Non suivi</option><option value="lot" ${v==="lot"?"selected":""}>Numéro de lot</option><option value="date" ${v==="date"?"selected":""}>Lot et péremption</option></select></div>`; }).join("")}</div>
      <div class="row" style="margin-top:14px;gap:8px;align-items:center"><button class="btn" data-lot="choisirok">Enregistrer</button><button class="btn ghost" onclick="closeModal()">Annuler</button><span class="muted" id="lc-n"></span></div>`); lcMaj();
  }
  function lcMaj(){ const n = [...document.querySelectorAll("[data-lc]")].filter(s => { s.classList.toggle("on", !!s.value); return s.value; }).length; if(el("lc-n")) el("lc-n").textContent = pl(n,"produit")+" suivi"+(n>1?"s":""); }
  function choisirOk(){ const C = [...document.querySelectorAll("[data-lc]")].map(s => ({ p:LOT.produit(s.dataset.lc), v:s.value })).filter(x => x.p && (x.p.track||"")!==x.v); if(!C.length){ closeModal(); return toast("Aucun changement"); } closeModal();
    return enregistrer(() => { C.forEach(x => applyChanges(x.p, { track:x.v }, "Produit "+x.p.name)); }, pl(C.length,"produit")+" modifié"+(C.length>1?"s":"")+" ✓").then(() => { if((S.products||[]).some(LOT.suivi)) aller(LOT.aIdentifier().length ? "identifier" : "produits"); }); }

  /* ================== DANS LES FICHES ================== */
  function fiche(p){
    if(!LOT.connu(p)) return `<div class="row" style="justify-content:space-between;gap:12px"><span class="muted">Ce produit n'est pas suivi par lot.</span>${p.active!==false?`<button class="btn sm ghost" data-lot="suivre:${p.id}">Suivre les lots et les dates</button>`:""}</div>`;
    const E = LOT.etat(p), R = LOT.suivi(p) ? LOT.risques(p) : {}, L = E.lots.filter(l => l.q>0 || l.block).map(l => { const j = LOT.reste(l.exp); return { p, l, j, motif:LOT.interdit(l), court:j>=0 && j<=LOT.alerteDe(p), perdu:(R[l.id]||{}).perdu||0, rythme:(R[l.id]||{}).rythme||0 }; }), vides = E.lots.filter(l => !(l.q>0) && !l.block);
    return `${L.length?tableau(L):`<p class="empty">Aucun lot en stock.</p>`}${E.sansTotal>0?`<div class="ach-p"><div><b>Sans lot</b><div class="muted">${esc(qte(p, E.sansTotal))}, vendus en dernier</div></div>${compte()&&LOT.suivi(p)?`<button class="btn sm" data-lot="donner:${p.id}">Noter le lot</button>`:""}</div>`:""}${E.faux?`<div class="alertbox" style="margin-top:12px">Les lots notés dépassent le stock. Faites un inventaire pour les remettre d'accord.</div>`:""}
      ${vides.length?`<details class="lot-iv-n"><summary>${pl(vides.length,"lot")} épuisé${vides.length>1?"s":""}</summary>${vides.map(l => `<button class="vt-link" data-lot="fiche:${p.id}|${esc(l.id)}">${esc(LOT.nom(l))}${l.exp?" ("+esc(frDate(l.exp))+")":""}</button>`).join(" ")}</details>`:""}`;
  }
  const champs = p => `<div class="grid2"><div><label for="pe-track">Suivi par lot</label><select id="pe-track">${[["","Non suivi"],["lot","Numéro de lot"],["date","Numéro de lot et péremption"]].map(([v, t]) => `<option value="${v}" ${(p.track||"")===v?"selected":""}>${t}</option>`).join("")}</select></div>
    <div class="lot-pe" ${LOT.avecDate(p)?"":"hidden"}><label for="pe-lotalert">Prévenir avant la péremption (jours)</label><input id="pe-lotalert" type="number" min="0" max="999" step="1" placeholder="${LOT.ALERTE}" value="${p.lotAlert??""}"></div>
    <div class="lot-pe" ${LOT.avecDate(p)?"":"hidden"}><label for="pe-lotmin">Reste minimum à la livraison (jours)</label><input id="pe-lotmin" type="number" min="0" max="999" step="1" placeholder="${LOT.MINI}" value="${p.lotMin??""}"></div></div>`;
  const entier = id => { const v = el(id) ? el(id).value : ""; return v==="" ? "" : Math.min(999, Math.max(0, Math.round(+v)||0)); };
  const lireChamps = () => el("pe-track") ? { track:el("pe-track").value, lotAlert:entier("pe-lotalert"), lotMin:entier("pe-lotmin") } : {};
  const champClient = c => (S.products||[]).some(LOT.avecDate) ? `<label for="ct-lotmin">Durée minimale avant péremption exigée (jours, facultatif)</label><input id="ct-lotmin" type="number" min="0" max="999" step="1" value="${c.lotMin||""}" placeholder="ex. 180 pour une clinique">` : "";
  const lireClient = () => el("ct-lotmin") ? { lotMin:entier("ct-lotmin")||"" } : {};

  /* ================== ACTIONS ================== */
  const deux = v => { const i = v.indexOf("|"); return [v.slice(0, i), v.slice(i+1)]; };
  const majPk = (c, pid) => { if(c==="g"){ scanKeep(); scanDraw(); } else dessinerDL(pid); };
  const pk = v => { const [c, pid, i] = v.split("|"); return { c, pid, i:+i, X:ctx(c, pid), p:LOT.produit(pid) }; };
  const A = {
    lire:v => { const [i, j] = v.split("|").map(Number); openScan("lot", { cb:code => { if(!poserCode(i, j, code)){ const r = ED[i] && ED[i].rows[j]; if(r){ r.lot = LOT.norme(code); redessiner(i); } } } }); },
    ajouter:v => { const E = ED[+v]; if(E.rows.length===1) E.rows[0].q = n0(E.total())/E.u(); E.rows.push({ q:0, lot:"", exp:"" }); redessiner(+v); const f = document.querySelector(`[data-lot-q="${v}|${E.rows.length-1}"]`); if(f) f.focus(); },
    oter:v => { const [i, j] = v.split("|").map(Number); ED[i].rows.splice(j, 1); redessiner(i); },
    pchanger:v => { const x = pk(v+"|0"); x.X.L[x.pid] = LOT.caler(x.p, x.X.L[x.pid], x.X.q, regle(x.p, x.X.o)).picks; if(!x.X.L[x.pid].length) x.X.L[x.pid] = LOT.caler(x.p, [], x.X.q, { ...regle(x.p, x.X.o), min:0 }).picks; x.X.ed[x.pid] = true; majPk(x.c, x.pid); },
    pcourt:v => { const x = pk(v+"|0"); x.X.L[x.pid] = LOT.caler(x.p, x.X.L[x.pid], x.X.q, { ...regle(x.p, x.X.o), min:0 }).picks; x.X.ed[x.pid] = false; majPk(x.c, x.pid); },
    pplus:v => { const x = pk(v+"|0"), L = x.X.L[x.pid], t = L.reduce((a, k) => a+n0(k.qty), 0), f = LOT.parts(x.p).find(y => { const l = y.lot && LOT.etat(x.p).lots.find(z => z.id===y.lot); return !(l && LOT.interdit(l)) && !L.some(k => k.lot===y.lot && k.wh===y.wh); }); if(!f) return toast("Aucun autre lot en stock"); L.push({ lot:f.lot, wh:f.wh, qty:Math.max(0, Math.min(f.qty, x.X.q-t)) }); majPk(x.c, x.pid); },
    pfin:v => { const x = pk(v+"|0"); x.X.ed[x.pid] = false; delete x.X.L[x.pid]; majPk(x.c, x.pid); },
    poter:v => { const x = pk(v); x.X.L[x.pid].splice(x.i, 1); majPk(x.c, x.pid); },
    voir:v => aller(v), fermer:() => { V.vue = ""; render(); window.scrollTo(0, 0); }, tard:() => { try{ localStorage.setItem("distrivia-lots-plus-tard", "1"); }catch(e){} render(); },
    choisir, choisirok:choisirOk, suivre:v => { openProductEdit(+v); const s = el("pe-track"); if(s){ s.value = "date"; s.dispatchEvent(new Event("change", { bubbles:true })); s.scrollIntoView({ block:"center" }); } },
    donner:v => donner(v), dnok:dnOk, ivok:ivOk, inventaire:v => openInventory(+v), fiche:v => { const [p, c] = deux(v); fichelot(p, c); }, bloquer, debloquer, perte, date:corrigerDate, copier
  };
  const GERE = ["choisir","choisirok","suivre","bloquer","debloquer","date"], COMPTE = ["dnok","ivok","perte"];
  // quitter l'écran par le menu le referme : « Produits & Stock » rouvre toujours la liste
  document.addEventListener("click", ev => { if(ev.target.closest && ev.target.closest("nav button[data-tab],[data-mgtab],[data-mggo2],[data-gotab]")) V.vue = ""; }, true);
  document.addEventListener("click", ev => {
    const b = ev.target.closest && ev.target.closest("[data-lot]"); if(!b || b.disabled || typeof S==="undefined") return; ev.preventDefault();
    const s = b.dataset.lot, i = s.indexOf(":"), k = i<0 ? s : s.slice(0, i), v = i<0 ? "" : s.slice(i+1); if(!A[k]) return;
    if((GERE.includes(k) && !gere()) || (COMPTE.includes(k) && !compte())) return toast("Droit insuffisant"); return A[k](v);
  });
  document.addEventListener("input", ev => {
    const t = ev.target, d = t.dataset||{};
    if(d.lotC!=null || d.lotX!=null || d.lotQ!=null){ const [i, j] = (d.lotC??d.lotX??d.lotQ).split("|").map(Number), E = ED[i]; if(!E || !E.rows[j]) return; if(d.lotC!=null) E.rows[j].lot = t.value; else if(d.lotX!=null) E.rows[j].exp = t.value; else E.rows[j].q = +String(t.value).replace(",", ".")||0; saisieMaj(i); return E.maj(); }
    if(t.id==="lot-q"){ V.q = t.value; el("lot-r").innerHTML = trouves(); return; }
    if(t.id==="lc-q"){ const q = normName(t.value); document.querySelectorAll("[data-lc-n]").forEach(r => { r.hidden = !!q && !r.dataset.lcN.includes(q); }); return; }
    if(t.id==="dn-q" && DN){ DN.q = +t.value; return saisieMaj(DN.ed); }
    if(d.dq!=null && DL) return dessinerDL(d.dq);
  });
  document.addEventListener("change", ev => {
    const t = ev.target, d = t.dataset||{};
    if(d.lotC!=null){ const [i, j] = d.lotC.split("|").map(Number); if(ED[i]) poserCode(i, j, t.value); return; }
    if(d.lotPk!=null || d.lotPq!=null){ const x = pk(d.lotPk??d.lotPq), k = (x.X.L[x.pid]||[])[x.i]; if(!k) return; if(d.lotPk!=null){ const i = t.value.lastIndexOf("|"); k.lot = t.value.slice(0, i); k.wh = t.value.slice(i+1); } else k.qty = Math.max(0, Math.round(+t.value||0)); return majPk(x.c, x.pid); }
    if(t.id==="dn-wh" && DN){ DN.wh = t.value; DN.q = LOT.etat(LOT.produit(DN.pid)).sans[DN.wh]||0; el("dn-q").value = DN.q; dnMaj(); return saisieMaj(DN.ed); }
    if(t.id==="iv-wh" && IV){ IV.wh = t.value; return ivListe(); }
    if(t.id==="pe-track") return document.querySelectorAll(".lot-pe").forEach(x => { x.hidden = t.value!=="date"; });
    if(d.lc!=null) return lcMaj();
    if(d.lotTold!=null && FL){ const id = d.lotTold, on = t.checked; return enregistrer(() => { LOT.famille(LOT.produit(FL.pid)).forEach(x => { const l = LOT.fiche(x, FL.code); if(l) l.told = { ...(l.told||{}), [id]:on ? now() : "" }; }); }, on ? "Noté : prévenu ✓" : "").then(revoir); }
  });
  // lecteur USB : Entrée dans le numéro de lot lit le code entier
  document.addEventListener("keydown", ev => { const t = ev.target; if(ev.key==="Enter" && t.dataset && t.dataset.lotC!=null){ ev.preventDefault(); const [i, j] = t.dataset.lotC.split("|").map(Number); if(!poserCode(i, j, t.value)){ const x = document.querySelector(`[data-lot-x="${i}|${j}"]`); if(x) x.focus(); } } });

  return { ouvert, ouvrir, vue, panneau, fiche, champs, lireChamps, champClient, lireClient, saisie, saisieHTML, saisieMaj, lireSaisie, guide, livraison, lotsLivraison, refusLivraison, lotsGuide, prepManuelle, surBon, retour, retourLots, aDonner, donner, inventaire, transfert, fichelot, etat:V };
})();
window.LOTV = LOTV;
