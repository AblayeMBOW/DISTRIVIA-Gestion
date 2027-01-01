/* ============================================================
   DISTRIVIA Gestion — Achats : les écrans (chantier 16)
   Liste des achats, saisie, fiche d'un achat, réception en plusieurs fois, frais. Tous les calculs sont dans achats.js (ACH).
   Les actions passent par data-ach="action:valeur" et un seul écouteur sur la page : un écran redessiné n'a rien à rebrancher.
   Pendant une saisie, seuls les résultats sont réécrits (data-ao) : un champ n'est jamais redessiné sous les doigts.
   Un achat nouveau est gardé sur l'appareil, par personne, jusqu'à l'enregistrement. purchaseDraft (index.html) = saisie en cours.
   Coûts et marges : seulement avec voitChiffre("cout"). Recevoir : droit « fournisseurs » ou droit « réception ».
   Chargé AVANT le script principal, comme achats.js.
   ============================================================ */
const ACHV = (function(){
  "use strict";
  const V = { sec:"achats", vue:"cours", q:"", lim:40, saisie:false, nf:false, retour:false, pq:"", pon:0, init:"", perdu:0 };
  let RC = null, FR = null, occupe = false;                         // fenêtre de réception, fenêtre de frais, enregistrement en cours
  const pl = ACH.pl, somme = (L, f) => L.reduce((a, x) => a+f(x), 0), n0 = v => +v||0;
  const prodDe = l => S.products.find(p => p.id===l.productId);
  const plus = (d, n) => { const x = new Date(d+"T00:00:00Z"); if(isNaN(x)) return ""; x.setUTCDate(x.getUTCDate()+n); return x.toISOString().slice(0,10); };
  const arrivee = p => p.eta || (p.date && n0((ACH.fourn(p)||{}).delay)>0 ? plus(p.date, n0(ACH.fourn(p).delay)) : "");
  const retard = p => { const a = arrivee(p); return ACH.ouvert(p) && a && a<today() ? daysBetween(a, today()) : 0; };
  const qte = (p, q) => packsOf(p).length ? packSplit(p, q) : qn(q)+" "+plur(q, unitOf(p));
  const taille = l => { const k = linePk(l); return k ? k.size : 1; };
  const parFormat = l => { const k = linePk(l); return k ? k.name : unitOf(prodDe(l)); };
  const droit = (ok, fn) => ok() ? fn() : toast("Droit insuffisant");
  const num = v => { const x = parseFloat(String(v??"").replace(/\s/g,"").replace(",", ".")); return isFinite(x) ? x : 0; };
  async function enregistrer(fn, msg){ if(occupe) return; occupe = true; try{ const r = fn(); if(r===false) return; await save(); render(); const m = typeof msg==="function" ? msg(r) : msg; if(m) toast(m); return r; } finally { occupe = false; } }
  const mainTxt = v => v && v.main.length ? " Coût de "+v.main.join(", ")+" non corrigé : il a été changé à la main depuis." : "";

  /* ================== LISTE ================== */
  const VUES = [["cours","En cours","à recevoir","#1B3D63",ACH.ouvert],["transit","En transit","chez le transporteur","#2D6A8E",p => ACH.ouvert(p) && p.status==="En transit"],["retard","En retard","date prévue passée","#A33B3B",p => retard(p)>0],
    ["partie","Reçus en partie","un reste attendu","#C4622D",p => ACH.ouvert(p) && p.status===ACH.PARTIEL],["recus","Reçus","","#2E6B3E",p => !ACH.ouvert(p)],["tous","Tous","","",() => true]];
  function vue(){
    if(V.saisie && ACH.gere()) return saisieHTML();
    const sec = editSupplierId || V.nf ? "fournisseurs" : V.sec;
    return `<div class="ord2" id="ach-zone">
      <div class="ord-head"><div><h2 style="margin:0">Fournisseurs & achats</h2><div class="muted">Commander, recevoir, connaître le coût rendu de chaque produit</div></div>
        <div class="row" style="gap:8px"><button class="btn ghost" data-ach="fournisseur">Nouveau fournisseur</button><button class="btn" data-ach="nouveau">Nouvel achat</button></div></div>
      <div class="seg ach-seg" role="group" aria-label="Partie affichée"><button class="${sec==="achats"?"on":""}" aria-pressed="${sec==="achats"}" data-ach="sec:achats">Achats (${S.purchases.length})</button><button class="${sec==="prevoir"?"on":""}" aria-pressed="${sec==="prevoir"}" data-ach="sec:prevoir">À commander</button><button class="${sec==="fournisseurs"?"on":""}" aria-pressed="${sec==="fournisseurs"}" data-ach="sec:fournisseurs">Fournisseurs (${S.suppliers.length})</button></div>
      ${sec==="achats" ? achatsHTML() : sec==="prevoir" ? PREVV.vue() : fournisseursHTML()}</div>`;
  }
  function trouver(){
    const f = (VUES.find(v => v[0]===V.vue)||VUES[0])[4], q = normName(V.q);
    return S.purchases.filter(p => f(p) && (!q || normName([p.num, p.ref, ACH.nomF(p), ACH.lignes(p).map(lineName).join(" "), ACH.receptions(p).map(r => r.ref).join(" ")].join(" ")).includes(q)))
      .sort((a, b) => V.vue==="cours"||V.vue==="retard" ? retard(b)-retard(a) || b.id-a.id : b.id-a.id);
  }
  function achatsHTML(){
    const b = brouillon(), L = trouver();
    return `${b?`<div class="panel vt-done wait"><div><b>Un achat n'est pas enregistré</b><div class="muted">${esc(b.d.supplierId?ACH.nomF(b.d):"Fournisseur à choisir")} · ${pl(b.d.lines.length,"produit")} · gardé sur cet appareil</div></div><button class="btn sm" data-ach="reprendre">Reprendre</button><button class="btn sm ghost" data-ach="oublier">Effacer</button></div>`:""}
    <div class="pipes">${VUES.slice(0,5).map(([k,nom,aide,c,f]) => { const X = S.purchases.filter(f); return `<button class="pipe ${V.vue===k?"on":""}" style="--c:${c}" data-ach="vue:${k}" aria-pressed="${V.vue===k}"><span class="pn">${X.length}</span><span class="pl">${nom}</span><span class="ps">${k==="cours"&&X.length ? fmt(somme(X, p => n0(p.amount))) : aide||"&nbsp;"}</span></button>`; }).join("")}</div>
    <div class="ord-tools"><div class="c2-search" style="flex:1">${mIco("search")}<input id="ach-q" type="search" aria-label="Rechercher un achat" placeholder="Rechercher : fournisseur, produit, n° d'achat, bon…" value="${esc(V.q)}" autocomplete="off"></div>
      <div class="seg"><button class="${V.vue==="tous"?"on":""}" data-ach="vue:tous">Tous</button></div>
      <button class="btn sm ghost" id="exp-purchases-xlsx">Excel</button><button class="btn sm ghost" id="exp-purchases-csv">CSV</button></div>
    <div class="olist" id="ach-liste">${listeHTML(L)}</div>`;
  }
  function listeHTML(L){
    if(!S.purchases.length) return `<div class="oempty"><b>Aucun achat pour l'instant</b><p>Notez une commande faite à un fournisseur : à l'arrivée, le stock et le coût de chaque produit se mettent à jour.</p><button class="btn" data-ach="nouveau">Nouvel achat</button></div>`;
    if(!L.length) return `<div class="oempty">${V.q?"Aucun achat ne correspond à « "+esc(V.q)+" ».":V.vue==="retard"?"Aucun achat en retard.":V.vue==="cours"?"Rien à recevoir pour le moment.":"Aucun achat ici."}</div>`;
    return L.slice(0,V.lim).map(ligneHTML).join("")+(L.length>V.lim?`<div style="text-align:center;margin:8px 0"><button class="btn ghost" data-ach="suite">Afficher plus (${L.length-V.lim})</button></div>`:"");
  }
  const jauge = p => { const a = ACH.avancement(p); return `<div class="ach-j" role="img" aria-label="${a} % reçu"><i style="width:${a}%"></i></div>`; };
  const produitsTxt = p => ACH.lignes(p).map(l => esc(lineTxt(l))).join(", ");
  function quandHTML(p){
    if(!ACH.ouvert(p)) return p.receivedAt ? `<div class="muted">reçu le ${esc(frDate(p.receivedAt))}</div>` : "";
    const r = retard(p), a = arrivee(p); return r ? `<div class="ach-ko">${pl(r,"jour")} de retard</div>` : a ? `<div class="muted">prévu le ${esc(frDate(a))}</div>` : "";
  }
  function ligneHTML(p){
    const c = ACH.COUL[p.status]||"#6B7280", f = ACH.fraisTotal(p), L = ACH.lignes(p), peut = ACH.ouvert(p) && L.length;
    return `<div class="orow ach-row" style="--c:${c}" data-ach="ouvrir:${p.id}">
      <div class="o-id"><b><a href="${recordHref("purchase",p.id)}">${esc(p.num||"Achat")}</a></b><div class="muted">${esc(frDate(p.date))}</div></div>
      <div class="o-cli"><b>${esc(ACH.nomF(p))}</b><div class="muted">${esc(p.ref||"")}</div></div>
      <div class="o-items">${L.length?produitsTxt(p):`<span class="muted">Sans détail des produits</span>`}</div>
      <div class="o-amt"><b>${fmt(p.amount)}</b>${f?`<div class="muted">dont ${fmt(f)} de frais</div>`:""}</div>
      <div class="o-st"><span class="opill" style="--c:${c}">${esc(p.closed?"Clos":p.status||"—")}</span>${quandHTML(p)}${p.status===ACH.PARTIEL?jauge(p):""}</div>
      <div class="o-act">${peut?`<button class="btn sm b" data-rcvpu="${p.id}">Réceptionner</button>`:""}<details class="omenu"><summary class="btn sm ghost" title="Plus d'actions" aria-label="Plus d'actions">⋯</summary><div>${menuHTML(p)}</div></details></div></div>`;
  }
  function menuHTML(p){
    const o = ACH.ouvert(p), L = ACH.lignes(p).length, part = ACH.receptions(p).length && !p.stockApplied;
    return `<button data-ach="ouvrir:${p.id}">Ouvrir la fiche</button>${o&&L?`<button data-ach="scan:${p.id}">Contrôler par scan</button>`:""}${o&&!part?ACH.ETAPES.filter(s => s!==p.status).map(s => `<button data-ach="etat:${p.id}|${s}">Marquer « ${s} »</button>`).join(""):""}${o&&!L?`<button data-ach="etat:${p.id}|Reçu">Marquer « Reçu »</button>`:""}
      <button data-ach="frais:${p.id}">Ajouter un frais</button>${p.closed?"":`<button data-ach="modifier:${p.id}">Modifier</button>`}${L?`<button data-ach="refaire:${p.id}">Refaire cet achat</button>`:""}${part&&!p.closed?`<button data-ach="clore:${p.id}">Le reste n'arrivera pas</button>`:""}<button data-delpu="${p.id}" style="color:var(--ds-danger)">Supprimer</button>`;
  }
  const majListe = () => { const z = el("ach-liste"); if(z) z.innerHTML = listeHTML(trouver()); };

  /* ================== FOURNISSEURS ================== */
  function fournisseursHTML(){
    const es = editSupplierId ? S.suppliers.find(s => s.id===editSupplierId) : null, v = k => es ? esc(es[k]??"") : "";
    return `${es||V.nf||!S.suppliers.length?`<div class="panel oform"><h3>${es?"Modifier : "+esc(es.name):"Nouveau fournisseur"}</h3>
      <div class="grid2"><div><label for="s-name">Nom / société</label><input id="s-name" value="${v("name")}" placeholder="Ex. Shenzhen Pack Co."></div>
        <div><label for="s-zone">Zone</label><select id="s-zone">${SUPPLIER_ZONES.map(z => `<option ${es&&es.zone===z?"selected":""}>${z}</option>`).join("")}</select></div>
        <div><label for="s-contact">Contact (email / WhatsApp)</label><input id="s-contact" value="${v("contact")}" placeholder="email ou téléphone"></div>
        <div><label for="s-cat">Catégorie de produits</label><input id="s-cat" value="${v("cat")}" placeholder="Ex. emballages kraft"></div>
        <div><label for="s-delay">Délai de livraison (jours)</label><input id="s-delay" type="number" min="0" value="${es&&es.delay?es.delay:""}" placeholder="60"></div>
        <div><label for="s-terms">Conditions de paiement</label><input id="s-terms" value="${v("terms")}" placeholder="30 % d'acompte, solde aux documents"></div></div>
      <p class="muted" style="margin:8px 0 0">Le délai sert à prévoir la date d'arrivée des achats et à signaler les retards.</p>
      <div class="row" style="margin-top:12px"><button class="btn" id="s-add">${es?"Enregistrer":"Ajouter le fournisseur"}</button>${es||S.suppliers.length||V.retour?`<button class="btn ghost" id="s-cancel">Annuler</button>`:""}</div></div>`:""}
    <div class="panel"><div class="ds-section-head"><h3 style="margin:0">Fournisseurs</h3><div class="row"><button class="btn sm ghost" id="exp-suppliers-xlsx">Excel</button><button class="btn sm ghost" id="exp-suppliers-csv">CSV</button></div></div>
      <div class="tablewrap"><table class="t-cartes ach-f"><tr><th>Nom</th><th>Zone</th><th>Délai</th><th>Conditions</th><th class="num">En cours</th><th class="num">Total des achats</th><th></th></tr>
      ${S.suppliers.length ? S.suppliers.map(s => { const P = S.purchases.filter(p => p.supplierId===s.id), o = P.filter(ACH.ouvert).length, r = P.filter(p => retard(p)).length;
        return `<tr><td class="ach-nom"><b><a href="${recordHref("supplier",s.id)}">${esc(s.name)}</a></b>${s.cat?`<div class="muted">${esc(s.cat)}</div>`:""}</td><td data-l="Zone">${esc(s.zone||"—")}</td><td data-l="Délai">${s.delay?esc(s.delay)+" j":"—"}</td><td data-l="Conditions" class="muted">${esc(s.terms||"—")}</td><td data-l="En cours" class="num">${o||"—"}${r?` <span class="ach-ko">(${r} en retard)</span>`:""}</td><td data-l="Achats" class="num">${fmt(somme(P, p => n0(p.amount)))}</td>
          <td class="row"><button class="btn sm ghost" data-ach="achatchez:${s.id}">Acheter</button><button class="btn sm ghost" data-sedit="${s.id}">Modifier</button><button class="del" data-dels="${s.id}" title="Supprimer" aria-label="Supprimer ${esc(s.name)}">✕</button></td></tr>`; }).join("") : `<tr><td colspan="7" class="empty">Aucun fournisseur.</td></tr>`}</table></div></div>`;
  }
  /* appelé par index.html après « Ajouter le fournisseur » ou « Annuler » */
  function fournisseurFait(id){ V.nf = false; if(V.retour){ V.retour = false; if(id && purchaseDraft) choisirF(purchaseDraft, id); V.saisie = !!purchaseDraft; } else V.sec = "fournisseurs"; }

  /* ================== SAISIE D'UN ACHAT ================== */
  const cleB = () => "distrivia-achat-"+(window.DISTRIVIA_TENANT||"")+(window.DISTRIVIA_PREPROD?"pre":"")+"-"+((me()&&me().id)||"");
  const photo = d => JSON.stringify([d.supplierId, d.ref, d.date, d.eta||"", d.status, d.tvaMode||"", d.lines, d.fees, d.biens||0]);
  const vide = d => !d.lines.length && !(d.fees||[]).length && !String(d.ref||"").trim() && !n0(d.biens);
  function garder(){ const d = purchaseDraft; if(!d || d.id) return; try{ if(vide(d)) localStorage.removeItem(cleB()); else localStorage.setItem(cleB(), JSON.stringify({ at:now(), d, u:d.lines.map(l => unitOf(prodDe(l))) })); }catch(e){} }
  function brouillon(){ try{ const x = JSON.parse(localStorage.getItem(cleB())||"null"); if(!x || !x.d || !Array.isArray(x.d.lines)) return null; const n = x.d.lines.length;
    x.d.lines = x.d.lines.filter((l, i) => { const p = prodDe(l); return p && p.active!==false && unitOf(p)===x.u[i]; }); x.perdu = n-x.d.lines.length; if(x.d.supplierId && !ACH.fourn(x.d)) x.d.supplierId = null; return vide(x.d) ? null : x; }catch(e){ return null; } }
  const effacer = () => { try{ localStorage.removeItem(cleB()); }catch(e){} };
  const modeTVA = s => tvaRate() && s && /local/i.test(s.zone||"") ? "ttc" : "sans";
  function neuf(sid){ const d = { supplierId:null, ref:"", date:today(), eta:"", status:"Commandé", tvaMode:"sans", tvaRate:tvaRate(), lines:[], fees:[], biens:0 }; const s = sid || (S.suppliers.length===1 ? S.suppliers[0].id : null); if(s) choisirF(d, s); return d; }
  function choisirF(d, id){ d.supplierId = id; const s = ACH.fourn(d); if(!d.id){ d.tvaMode = modeTVA(s); if(!d.etaMain) d.eta = s && n0(s.delay)>0 ? plus(d.date||today(), n0(s.delay)) : ""; } }
  function ouvrirSaisie(d){ purchaseDraft = d; V.saisie = true; V.nf = false; V.pq = ""; V.init = photo(d); closeModal(); if(route) exitRecord(); tab = "suppliers"; render(); window.scrollTo(0,0); }
  function nouveau(d){
    const b = brouillon(); if(!b) return ouvrirSaisie(d||neuf());
    if(!d) return reprendre();
    confirmAction({ title:"Remplacer l'achat en cours ?", okLabel:"Remplacer", message:"Un achat n'est pas encore enregistré ("+esc(b.d.supplierId?ACH.nomF(b.d):"fournisseur à choisir")+", "+pl(b.d.lines.length,"produit")+"). Il sera effacé." }, () => { effacer(); ouvrirSaisie(d); });
  }
  function reprendre(){ const b = brouillon(); if(!b) return ouvrirSaisie(neuf()); b.d.fees = b.d.fees||[]; ouvrirSaisie(b.d); if(b.perdu) toast(pl(b.perdu,"produit")+" retiré(s) : la fiche a changé"); }
  function modifier(id){ const p = ACH.parId(id); if(!p) return; if(p.closed) return toast("Rouvrez d'abord cet achat");
    const d = JSON.parse(JSON.stringify({ id:p.id, num:p.num, supplierId:p.supplierId, ref:p.ref||"", date:p.date||today(), eta:p.eta||"", etaMain:true, status:p.status, tvaMode:p.tvaMode||"", tvaRate:ACH.tauxTVA(p), lines:ACH.lignes(p), fees:ACH.frais(p), biens:ACH.lignes(p).length?0:ACH.biens(p) }));
    d.lines.forEach((l, i) => { l.k = ACH.cle(l, i); }); ouvrirSaisie(d); }
  function refaire(id){ const p = ACH.parId(id); if(!p) return; const d = neuf(p.supplierId); d.ref = p.ref||""; if(p.tvaMode) d.tvaMode = p.tvaMode; let k = 1, perdu = 0;
    ACH.lignes(p).forEach(l => { const x = prodDe(l); if(!x || x.active===false){ perdu++; return; } const c = { k:String(k++), productId:l.productId, qty:n0(l.qty), cost:n0(l.cost) }; ["pack","vol","kg"].forEach(f => { if(l[f]) c[f] = l[f]; }); d.lines.push(c); });
    nouveau(d); toast(perdu ? pl(perdu,"produit")+" non repris : ne se vend plus" : "Produits et prix repris : vérifiez-les"); }
  const change = () => !!purchaseDraft && photo(purchaseDraft)!==V.init;
  function fermerSaisie(){
    const d = purchaseDraft, go = () => { V.saisie = false; const id = d && d.id; purchaseDraft = null; if(id) goRecord("purchase", id); else { render(); window.scrollTo(0,0); } };
    if(d && d.id && change()) return confirmAction({ title:"Quitter sans enregistrer ?", okLabel:"Quitter", danger:true, message:"Les changements faits sur "+esc(d.num)+" seront perdus." }, go);
    garder(); go();
  }
  /* l'achat tel qu'il serait une fois enregistré */
  function virtuel(){ const d = purchaseDraft, p = d.id ? ACH.parId(d.id) : null, v = Object.assign({}, p, { supplierId:d.supplierId, lines:d.lines, fees:d.fees, tvaRate:d.tvaRate, status:d.status, amount:0 }); if(d.tvaMode) v.tvaMode = d.tvaMode; else delete v.tvaMode; v.amount = total(d); return v; }
  const marchandise = d => d.lines.length ? somme(d.lines, ACH.valeurLigne)+gardeEcart(d) : n0(d.biens);
  /* un ancien achat peut avoir un total saisi à la main, plus élevé que ses lignes : on ne le change pas en douce */
  const gardeEcart = d => { const p = d.id && ACH.parId(d.id); return p ? ACH.ecart(p) : 0; };
  const total = d => marchandise(d)+ACH.fraisTotal(d);
  const recuDe = d => d.id ? ACH.recu(ACH.parId(d.id)||{}) : {};

  function saisieHTML(){
    if(!purchaseDraft) purchaseDraft = neuf(); const d = purchaseDraft, s = ACH.fourn(d), fige = !!(d.id && (ACH.parId(d.id)||{}).stockApplied), partiel = !!(d.id && ACH.receptions(ACH.parId(d.id)).length);
    const etapes = fige||partiel ? [d.status] : [...ACH.ETAPES, ...(d.id&&d.lines.length?[]:["Reçu"])];
    return `<div class="vt ach-s" id="ach-saisie"><div class="vt-head"><button class="btn ghost" id="ord-formclose" data-ach="fermer">← Achats</button>
      <div class="vt-ttl"><h2>${d.id?"Modifier "+esc(d.num):"Nouvel achat"}</h2><span class="muted">${d.id?(fige?"Déjà reçu : corriger un prix ou un frais corrige le coût des produits.":"Rien ne change tant que vous n'enregistrez pas."):"ACH-"+String(S.poSeq||1).padStart(4,"0")+" · gardé sur cet appareil"}</span></div></div>
    <div class="vt-grid"><div>
      <div class="panel"><h3>Fournisseur</h3><div class="grid2 ach-g">
        <div><label for="pu-sup">Fournisseur</label><div class="ach-duo"><select id="pu-sup"><option value="">Choisir…</option>${S.suppliers.map(x => `<option value="${x.id}" ${x.id===d.supplierId?"selected":""}>${esc(x.name)}</option>`).join("")}</select><button class="btn ghost" data-ach="fournisseur" title="Nouveau fournisseur" aria-label="Nouveau fournisseur">+</button></div></div>
        <div><label for="pu-ref">Référence</label><input id="pu-ref" value="${esc(d.ref)}" placeholder="Ex. Conteneur 20 pieds, boîtes kraft" autocomplete="off"></div>
        <div><label for="pu-date">Date de commande</label><input id="pu-date" type="date" value="${esc(d.date)}"></div>
        <div><label for="pu-eta">Arrivée prévue</label><input id="pu-eta" type="date" value="${esc(d.eta||"")}"></div>
        <div><label for="pu-status">Où en est-il ?</label><select id="pu-status" ${etapes.length<2?"disabled":""}>${etapes.map(x => `<option value="${x}" ${x===d.status?"selected":""}>${x==="Reçu"?"Reçu (déjà arrivé)":x}</option>`).join("")}</select></div>
        ${tvaRate()&&(d.tvaMode||!d.id)?`<div><label for="pu-tva">Prix du fournisseur</label><select id="pu-tva"><option value="sans" ${d.tvaMode!=="ttc"?"selected":""}>Sans TVA (importation)</option><option value="ttc" ${d.tvaMode==="ttc"?"selected":""}>TVA ${d.tvaRate} % comprise</option></select></div>`:""}</div></div>
      <div class="panel oform"><h3>Produits</h3>
        ${fige?"":`<div class="vt-row"><div class="vt-pick"><div class="c2-search">${mIco("search")}<input id="pu-prod" role="combobox" aria-expanded="false" aria-controls="pu-drop" aria-label="Ajouter un produit" placeholder="Ajouter un produit : nom, référence, code-barres…" value="${esc(V.pq)}" autocomplete="off"></div><div class="vt-drop" id="pu-drop" role="listbox" hidden></div></div><button class="btn ghost" onclick="openScan('achat')">Scanner</button></div>`}
        <div id="pu-lines">${lignesHTML()}</div>
        ${d.lines.length?"":`<div class="ach-sansp"><label for="pu-amount">Ou un simple montant, sans détail des produits</label><input id="pu-amount" inputmode="decimal" value="${n0(d.biens)||""}" placeholder="0"><span class="muted">Le stock et les coûts ne bougeront pas.</span></div>`}</div>
      <div class="panel" id="pu-fees">${fraisSaisieHTML()}</div>
    </div>
    <aside class="panel vt-side"><h3>Total de l'achat</h3><div id="pu-sum">${totalHTML()}</div><div id="pu-block">${bloqueHTML()}</div><button class="btn vt-go" id="pu-add" style="margin-top:12px">${d.id?"Enregistrer les modifications":"Enregistrer l'achat"}</button><p class="vt-foot">${d.status==="Reçu"&&!d.id&&d.lines.length?"Les produits entreront tout de suite en stock.":"Le stock ne bouge qu'à la réception."}</p></aside></div>
    <div class="vt-bar"><div id="pu-bar">${barreHTML()}</div><button class="btn" data-ach="valider">Enregistrer</button></div></div>`;
  }
  const barreHTML = () => `<b>${fmt(total(purchaseDraft))}</b><small>${pl(purchaseDraft.lines.length,"produit")}</small>`;
  function manque(d){ return !d.supplierId ? "Choisissez le fournisseur." : !d.lines.length && !(n0(d.biens)>0) ? "Ajoutez un produit, ou un montant." : ""; }
  function bloqueHTML(){ const m = manque(purchaseDraft), z = purchaseDraft.lines.filter(l => !(n0(l.cost)>0)); return m ? `<div class="vt-msg info">${m}</div>` : z.length ? `<div class="vt-msg info">Prix manquant pour ${esc(z.map(lineName).join(", "))} : son coût ne sera pas mis à jour.</div>` : ""; }
  function totalHTML(){
    const d = purchaseDraft, v = virtuel(), f = ACH.frais(d), t = ACH.tvaBiens(v)+ACH.fraisTVA(d), L = ACH.couts(v), M = somme(L, c => c.biens+c.frais), C = L.filter(c => c.unit>0);
    const vente = somme(C, c => { const m = ACH.marge(prodDe(c.l), c.unit, linePk(c.l)); return m ? m.ht*c.Q : 0; }), cout = somme(C, c => { const m = ACH.marge(prodDe(c.l), c.unit, linePk(c.l)); return m ? c.unit*c.Q : 0; });
    return `<div class="vt-sum"><div><span>Marchandise</span><b>${fmt(marchandise(d))}</b></div>${f.map(x => `<div><span>${esc(ACH.nomFrais(x))}</span><b>${fmt(x.amount)}</b></div>`).join("")}<div class="tot"><span>À payer</span><b>${fmt(total(d))}</b></div>
      ${Math.round(t)?`<div><span>dont TVA récupérable</span><b>${fmt(t)}</b></div><div><span>Coût réel des produits</span><b>${fmt(M)}</b></div>`:""}</div>
      ${vente>0?`<div class="ach-m ${vente<cout?"ko":""}"><span>${vente<cout?"Perte":"Marge"} si tout est vendu au prix du catalogue</span><b>${fmt(vente-cout)}</b><small>${Math.round((vente-cout)/vente*100)} % du prix de vente hors TVA</small></div>`:""}`;
  }
  function lignesHTML(){
    const d = purchaseDraft, q = recuDe(d), fige = !!(d.id && (ACH.parId(d.id)||{}).stockApplied);
    if(!d.lines.length) return `<div class="vt-empty">Cherchez un produit ci-dessus pour l'ajouter.</div>`;
    return `<div class="vt-ln vt-lh"><span>Produit</span><span>Quantité</span><span>Prix du fournisseur</span><span>Montant</span><span></span></div>`+d.lines.map((l, i) => { const r = q[ACH.cle(l,i)]||0, u = parFormat(l);
      return `<div class="vt-ln" data-pl="${i}"><div class="vt-ln-p"><b>${esc(lineName(l))}</b>${r?`<span class="muted">${esc(u)}</span>`:packSelect(l, `data-pl-pack="${i}"`)}</div>
        <div class="vt-qty"><button data-ach-step="${i}|-1" aria-label="Une unité de moins" ${fige?"disabled":""}>−</button><input data-pl-qty="${i}" inputmode="decimal" value="${lineN(l)}" aria-label="Quantité de ${esc(lineName(l))}" ${fige?"disabled":""}><button data-ach-step="${i}|1" aria-label="Une unité de plus" ${fige?"disabled":""}>+</button></div>
        <div class="vt-pu"><input data-pl-cost="${i}" inputmode="decimal" value="${n0(l.cost)>0?lineCostUP(l):""}" placeholder="Prix" aria-label="Prix du fournisseur pour ${esc(lineName(l))}"></div>
        <div class="vt-amt" data-ao="amt${i}">${fmt(ACH.valeurLigne(l))}</div>${fige||r?"<span></span>":`<button class="del" data-pl-del="${i}" aria-label="Retirer ${esc(lineName(l))}">✕</button>`}<span class="vt-u">${esc(u)}</span>
        <div class="vt-note" data-ao="note${i}">${noteLigne(l, i, r)}</div></div>`; }).join("");
  }
  function noteLigne(l, i, r){
    const c = ACH.couts(virtuel())[i], s = taille(l), m = c.unit>0 ? ACH.marge(prodDe(l), c.unit, linePk(l)) : null, out = [];
    if(c.unit>0) out.push(`<span>Coût rendu <b>${fmtU(c.unit*s)}</b>${Math.abs(c.uFrais*s)>=.01?` dont ${fmtU(c.uFrais*s)} de frais`:""}</span>`);
    if(m) out.push(`<span class="${m.m<0?"vt-ko":""}">${m.m<0?"Vendu à perte":"Marge "+m.pct+" % hors TVA"} au prix de ${fmtU(m.ttc*s)}</span>`);
    if(r) out.push(`<span class="muted">${esc(qte(prodDe(l), r))} déjà reçu(s)</span>`); return out.join("");
  }
  function fraisSaisieHTML(){
    const F = purchaseDraft.fees; return `<div class="ds-section-head"><h3 style="margin:0">Transport, douane et autres frais</h3><button class="btn sm ghost" data-ach="frais:saisie">Ajouter un frais</button></div>
      ${F.length ? `<div class="ach-fl">${F.map(f => fraisLigne(f, "saisie")).join("")}</div>` : `<p class="muted" style="margin:8px 0 0">Ils sont répartis entre les produits pour donner leur vrai coût. Vous pourrez aussi les ajouter plus tard, même après la réception.</p>`}`;
  }
  const baseNom = f => (ACH.BASES.find(b => b[0]===f.base)||ACH.BASES[0])[1].toLowerCase();
  function fraisLigne(f, ctx){
    const e = f.expenseId!=null && ACH.depenseVive(f.expenseId);
    return `<div class="ach-fr"><div><b>${esc(ACH.nomFrais(f))}</b><small>${f.base==="main"?"réparti à la main":"réparti selon "+({valeur:"la valeur",quantite:"la quantité",volume:"le volume",poids:"le poids"}[f.base]||"la valeur")}${n0(f.tva)?" · dont TVA "+fmt(f.tva):""}${f.payee?" · "+esc(f.payee):""}${f.date?" · "+esc(frDate(f.date)):""}${e?" · payé en caisse":f.expenseId!=null?" · sortie de caisse corrigée":""}</small></div><b class="num">${fmt(f.amount)}</b>
      <button class="btn sm ghost" data-ach="frmod:${ctx}|${esc(f.id)}">Modifier</button></div>`;
  }
  /* réécrit seulement les résultats */
  function majSaisie(tout){
    if(!el("ach-saisie")) return; const d = purchaseDraft, q = recuDe(d);
    if(tout) el("pu-lines").innerHTML = lignesHTML();
    else d.lines.forEach((l, i) => { const a = document.querySelector(`[data-ao="amt${i}"]`), n = document.querySelector(`[data-ao="note${i}"]`); if(a) a.textContent = fmt(ACH.valeurLigne(l)); if(n) n.innerHTML = noteLigne(l, i, q[ACH.cle(l,i)]||0); });
    el("pu-sum").innerHTML = totalHTML(); el("pu-block").innerHTML = bloqueHTML(); el("pu-bar").innerHTML = barreHTML(); const z = document.querySelector(".ach-sansp"); if(z) z.hidden = d.lines.length>0; garder();
  }
  /* ajout d'un produit (recherche, scan) : même format déjà présent = une unité de plus */
  function ajouter(prod, pack, n){
    const d = purchaseDraft, k = pack===undefined ? defPackOf(prod) : pack, q = recuDe(d); let l = d.lines.find(x => x.productId===prod.id && samePack(x, k));
    if(l) l.qty += (n||1)*lineSize(l);
    else { l = purchLine(prod, n||1); if(k) l.pack = packSnap(k); else delete l.pack; l.qty = (n||1)*lineSize(l); l.cost = dernierPrix(prod.id, d.supplierId)||0; l.k = String(1+Math.max(0, ...d.lines.map((x, i) => n0(ACH.cle(x,i))), ...Object.keys(q).map(n0))); d.lines.push(l); }
    majSaisie(true); return l;
  }
  /* dernier prix payé à ce fournisseur, sinon à un autre, sinon le coût de la fiche */
  function dernierPrix(pid, sid){ let a = 0, b = 0; [...S.purchases].sort((x, y) => String(x.date||"").localeCompare(String(y.date||"")) || x.id-y.id).forEach(p => ACH.lignes(p).forEach(l => { if(l.productId!==pid || !(n0(l.cost)>0)) return; b = n0(l.cost); if(p.supplierId===sid) a = b; })); return a || b || n0((S.products.find(p => p.id===pid)||{}).cost); }
  function choix(){ const q = normName(V.pq), P = sellable(); return P.filter(p => !q || normName([p.name, p.sku, p.brand, p.barcode, p.family, ...packsOf(p).map(k => k.barcode)].join(" ")).includes(q)).slice(0,30); }
  function deroule(ouvrir){
    const z = el("pu-drop"), i = el("pu-prod"); if(!z) return; z.hidden = !ouvrir; i.setAttribute("aria-expanded", !!ouvrir); if(!ouvrir) return; const L = choix(); V.pon = Math.min(V.pon, Math.max(0, L.length-1));
    z.innerHTML = L.length ? L.map((p, j) => `<div class="vt-opt ${j===V.pon?"on":""}" role="option" aria-selected="${j===V.pon}" data-ach="prod:${p.id}"><div><b>${esc(p.name)}</b><small>${qte(p, n0(p.stock))} en stock${n0(p.stock)<=n0(p.alert??p.min)?" · à racheter":""}</small></div><div class="vt-p">${n0(p.cost)?`<small>coût actuel</small>${fmtU(n0(p.cost)*(defPackOf(p)?defPackOf(p).size:1))}`:""}</div></div>`).join("") : `<div class="vt-no">Aucun produit ne correspond.</div>`;
  }
  function prendre(p){ if(!p) return; V.pq = ""; V.pon = 0; const i = el("pu-prod"); if(i) i.value = ""; ajouter(p); deroule(false); const L = document.querySelectorAll("[data-pl-qty]"), f = L[purchaseDraft.lines.findIndex(l => l.productId===p.id)]; if(f && !isMobileG()){ f.focus(); f.select(); } }

  async function valider(){
    const d = purchaseDraft; if(!d || occupe) return; if(!ACH.gere()) return toast("Droit insuffisant");
    const m = manque(d); if(m){ const f = el(!d.supplierId ? "pu-sup" : "pu-prod"); if(f) f.focus(); return toast(m); }
    d.lines.forEach((l, i) => { l.k = ACH.cle(l, i); }); const tot = total(d), propre = d.lines.map(l => { const x = { k:l.k, productId:l.productId, qty:n0(l.qty), cost:n0(l.cost) }; if(l.pack) x.pack = l.pack; if(n0(l.vol)>0) x.vol = n0(l.vol); if(n0(l.kg)>0) x.kg = n0(l.kg); if(l.rcvQty!=null) x.rcvQty = l.rcvQty; return x; });
    if(!d.id){
      const recu = d.status==="Reçu"; let p;
      const u = await enregistrer(() => {
        p = { id:nid(), num:"ACH-"+String(S.poSeq++).padStart(4,"0"), supplierId:d.supplierId, ref:String(d.ref||"").trim(), amount:tot, status:recu&&propre.length ? "En transit" : d.status, date:d.date||today(), by:moiNom(), ts:now(), lines:propre, fees:d.fees, tvaMode:d.tvaMode, tvaRate:d.tvaRate, received:false, stockApplied:false };
        if(d.eta) p.eta = d.eta; if(recu && !propre.length) p.receivedAt = p.date; S.purchases.push(p);
        const n = recu ? ACH.toutRecevoir(p, { date:p.date }) : 0;
        log("Achat enregistré : "+p.num+" — "+ACH.nomF(p)+" — "+fmt(tot)+(propre.length?" · "+pl(propre.length,"produit"):"")+(d.fees.length?" · dont frais "+fmt(ACH.fraisTotal(p)):"")+(n?" — +"+n+" en stock":""));
        effacer(); purchaseDraft = null; V.saisie = false; V.vue = recu ? "recus" : "cours"; V.q = ""; V.sec = "achats"; return n; }, n => p.num+" enregistré ✓"+(n ? " — +"+qn(n)+" en stock" : ""));
      if(p) goRecord("purchase", p.id); return u;
    }
    const p = ACH.parId(d.id); if(!p) return toast("Cet achat n'existe plus"); if(p.closed) return toast("Cet achat a été clos entre-temps");
    const q = ACH.recu(p), trop = d.lines.find(l => n0(l.qty)<(q[l.k]||0)); if(trop) return toast(lineName(trop)+" : "+qte(prodDe(trop), q[trop.k])+" déjà reçu(s), la quantité ne peut pas être plus petite");
    if(Object.keys(q).some(k => q[k]>0 && !d.lines.some(l => l.k===k))) return toast("Un produit retiré a été reçu entre-temps : rouvrez la modification");
    await enregistrer(() => {
      const ch = [], met = (nom, k, v, f) => { const a = p[k]; if(String(a??"")!==String(v??"")){ ch.push([nom, f?f(a):a??"", f?f(v):v??""]); p[k] = v; } }, dt = x => x ? frDate(x) : "";
      ACH.detailler(p); if(d.supplierId!==p.supplierId){ ch.push(["Fournisseur", ACH.nomF(p), ACH.nomF(d)]); p.supplierId = d.supplierId; } met("Référence", "ref", String(d.ref||"").trim()); met("Date de commande", "date", d.date||p.date, dt); met("Arrivée prévue", "eta", d.eta||"", dt);
      if(!ACH.receptions(p).length) met("Statut", "status", d.status); if(d.tvaMode && d.tvaMode!==p.tvaMode){ ch.push(["Prix du fournisseur", p.tvaMode==="ttc"?"TVA comprise":"sans TVA", d.tvaMode==="ttc"?"TVA comprise":"sans TVA"]); p.tvaMode = d.tvaMode; p.tvaRate = d.tvaRate; }
      const txt = L => L.map(l => lineTxt(l)+" à "+fmtU(lineCostUP(l))).join(", "), av = txt(ACH.lignes(p)), ap = txt(propre); if(av!==ap) ch.push(["Produits", av, ap]); const fa = fmt(ACH.fraisTotal(p)), fb = fmt(ACH.fraisTotal(d)); if(fa!==fb) ch.push(["Frais", fa, fb]);
      p.lines = propre; p.fees = d.fees; met("Total", "amount", tot, x => fmt(x)); const v = ACH.valoriser(p); ACH.majEtat(p); noter(p, ch);
      log("Achat modifié : "+p.num+(ch.length?" — "+ch.map(c => c[0]+" : "+c[1]+" → "+c[2]).join(" ; "):"")); purchaseDraft = null; V.saisie = false; return v; }, v => p.num+" enregistré ✓"+mainTxt(v));
    if(!V.saisie) goRecord("purchase", p.id);
  }
  const moiNom = () => (me()&&me().name)||"";
  const noter = (p, ch) => { if(ch.length) p.history = (p.history||[]).concat([{ ts:now(), by:moiNom(), ch }]).slice(-150); };

  /* ================== RÉCEPTION ================== */
  /* o : { comptes:{ produit:quantité }, wh } quand les quantités viennent d'un comptage par scan */
  function recevoir(id, o){
    if(!ACH.recoit()) return toast("Droit insuffisant"); const p = ACH.parId(id); if(!p) return; const A = ACH.attendu(p).filter(x => x.reste>0); if(!ACH.ouvert(p) || !A.length) return toast("Cet achat n'attend plus rien");
    const lus = o && o.comptes ? repartir(p, o.comptes) : null; RC = { id:p.id, vu:ACH.receptions(p).length, q:{}, u:{}, ed:{}, scanned:!!lus }; A.forEach(x => { RC.q[x.k] = lus ? (lus[x.k]||0) : x.reste; const s = lineSize(x.l); RC.u[x.k] = s>1 && Number.isInteger(RC.q[x.k]/s) ? s : 1;
      const prod = prodDe(x.l); if(LOT.suivi(prod)) RC.ed[x.k] = LOTV.saisie(prod, { neuf:true, total:() => RC.q[x.k], u:() => RC.u[x.k], maj:() => rcMaj() }); });
    const W = warehouses(); openModal(`<div id="ach-rc"><div class="row" style="justify-content:space-between;flex-wrap:nowrap"><h3 style="margin:0">Réceptionner ${esc(p.num)}</h3><button class="x" onclick="closeModal()" aria-label="Fermer">×</button></div>
      <p class="muted" style="margin:4px 0 12px">${esc(ACH.nomF(p))}${p.ref?" · "+esc(p.ref):""}. Notez ce qui est vraiment arrivé : le reste demeure attendu.</p>
      <div class="ach-rl">${A.map(x => rcLigne(p, x)).join("")}</div>
      <div class="vt-chips" style="margin:4px 0 12px"><button class="vt-chip" data-ach="rctout:1">Tout est arrivé</button><button class="vt-chip" data-ach="rctout:0">Remettre à zéro</button><button class="vt-chip" data-ach="scan:${p.id}">Compter par scan</button></div>
      <div class="grid2 ach-g">${W.length>1?`<div><label for="rc-wh">Entrepôt</label><select id="rc-wh">${W.map(w => `<option value="${esc(w.id)}" ${o&&o.wh===w.id?"selected":""}>${esc(w.name)}</option>`).join("")}</select></div>`:""}<div><label for="rc-date">Date</label><input id="rc-date" type="date" max="${today()}" value="${today()}"></div><div><label for="rc-ref">N° du bon (facultatif)</label><input id="rc-ref" maxlength="60" autocomplete="off"></div></div>
      <div id="rc-info"></div><div class="row" style="margin-top:14px;gap:8px"><button class="btn" id="rc-ok" data-ach="rcok"></button><button class="btn ghost" onclick="closeModal()">Annuler</button></div></div>`);
    rcMaj();
  }
  function rcLigne(p, x){
    const prod = prodDe(x.l), s = lineSize(x.l), u = RC.u[x.k]; return `<div class="ach-ri" data-rk="${esc(x.k)}"><div><b>${esc(lineName(x.l))}</b><small>${x.recu?"Reste à recevoir":"Attendu"} : ${esc(qte(prod, x.reste))}${x.recu?" sur "+esc(qte(prod, x.qty)):""}</small></div>
      <div class="ach-rq"><div class="vt-qty"><button data-ach-rq="${esc(x.k)}|-1" aria-label="Moins">−</button><input data-rq="${esc(x.k)}" inputmode="decimal" value="${qv(RC.q[x.k]/u)}" aria-label="Quantité reçue de ${esc(lineName(x.l))}"><button data-ach-rq="${esc(x.k)}|1" aria-label="Plus">+</button></div>
      ${s>1?`<select data-ru="${esc(x.k)}" aria-label="Compté en"><option value="${s}" ${u===s?"selected":""}>${esc(x.l.pack.name)}</option><option value="1" ${u===1?"selected":""}>${esc(unitOf(prod))}</option></select>`:`<span class="muted">${esc(unitOf(prod))}</span>`}</div><div class="ach-re" data-re="${esc(x.k)}"></div>${RC.ed[x.k]!=null ? LOTV.saisieHTML(RC.ed[x.k]) : ""}</div>`;
  }
  const qv = x => String(Math.round(x*1000)/1000).replace(".", ",");
  function rcMaj(){
    const p = RC && ACH.parId(RC.id), b = el("rc-ok"); if(!p || !b) return; const A = ACH.attendu(p).filter(x => x.k in RC.q); let n = 0, reste = 0, plus = [];
    A.forEach(x => { const q = RC.q[x.k], d = q-x.reste, z = document.querySelector(`[data-re="${CSS.escape(x.k)}"]`), prod = prodDe(x.l); if(q>0) n++; if(d<0) reste++; if(d>0) plus.push(x);
      if(z){ z.textContent = d<0 ? "Reste attendu : "+qte(prod, -d) : d>0 ? qte(prod, d)+" de plus que commandé" : ""; z.className = "ach-re"+(d>0?" ko":""); } });
    let ko = "", sans = []; A.forEach(x => { const e = RC.ed[x.k]; if(e==null) return; LOTV.saisieMaj(e); if(!(RC.q[x.k]>0)) return; const r = LOTV.lireSaisie(e); if(r.ko) ko = ko||prodDe(x.l).name+" : "+r.ko; else if(r.sans>0) sans.push(prodDe(x.l).name); }); RC.ko = ko;
    b.disabled = !n; b.textContent = !n ? "Rien à entrer en stock" : A.length===1 ? "Entrer "+qte(prodDe(A[0].l), RC.q[A[0].k])+" en stock" : "Entrer "+pl(n,"produit")+" en stock";
    el("rc-info").innerHTML = !n ? "" : `<p class="muted" style="margin:12px 0 0">${reste ? "L'achat restera « Reçu en partie »." : "L'achat sera complet."}${sans.length ? " Sans lot noté : "+esc(sans.join(", "))+". Vous pourrez le donner plus tard." : ""}</p>`; RC.plus = plus;
  }
  function rcValider(){
    const p = RC && ACH.parId(RC.id); if(!p || !ACH.recoit()) return; const o = { date:el("rc-date").value||today(), ref:el("rc-ref").value.trim(), wh:el("rc-wh")?el("rc-wh").value:undefined }; if(o.date>today()) return toast("La date de réception est dans le futur");
    if(ACH.receptions(p).length!==RC.vu){ closeModal(); toast("Un collègue vient d'enregistrer une réception : vérifiez le reste attendu"); return recevoir(p.id); }
    const go = () => { const qs = { ...RC.q }; closeModal(); return enregistrer(() => faireReception(p, qs, o), u => "+"+qn(u)+" en stock ✓ — "+(p.stockApplied ? p.num+" est complet" : "le reste demeure attendu")); };
    if(RC.ko) return toast(RC.ko); if(RC.scanned) o.scanned = true; o.lots = {}; Object.keys(RC.ed).forEach(k => { if(RC.q[k]>0) o.lots[k] = LOTV.lireSaisie(RC.ed[k]).rows; });
    if(!RC.plus.length) return go();
    confirmAction({ title:"Plus que commandé", okLabel:"Entrer en stock", message:RC.plus.map(x => esc(lineName(x.l))+" : "+esc(qte(prodDe(x.l), RC.q[x.k]-x.reste))+" en trop").join("<br>")+".<br><br>Le surplus est compté comme offert. S'il est facturé, augmentez ensuite la quantité de l'achat." }, go);
  }
  function faireReception(p, q, o){
    const A = ACH.attendu(p), u = ACH.receptionner(p, q, o); if(!u) return false;
    log((o.scanned?"Réception contrôlée par scan : ":"Réception marchandise : ")+p.num+" — +"+u+" ("+A.filter(x => q[x.k]>0).map(x => lineName(x.l)+" "+qte(prodDe(x.l), q[x.k])).join(", ")+")"+(o.ref?" — bon "+o.ref:"")+(p.stockApplied?" — achat complet":" — reste attendu"));
    return u;
  }
  /* quantités comptées au scan, par produit → par ligne de l'achat */
  function repartir(p, comptes){ const q = {}, left = { ...comptes }, A = ACH.attendu(p); A.forEach((x, i) => { const id = x.l.productId, autre = A.slice(i+1).some(y => y.l.productId===id), n = autre ? Math.min(x.reste, left[id]||0) : (left[id]||0); left[id] = (left[id]||0)-n; if(n>0) q[x.k] = n; }); return q; }
  const parScan = (p, comptes, wh) => faireReception(p, repartir(p, comptes), { wh, scanned:true });

  function demanderAnnulation(pid, rid){
    const p = ACH.parId(pid), r = p && ACH.receptions(p).find(x => x.id===rid); if(!r || !ACH.gere()) return; const b = ACH.blocage(p, r); if(b) return toast(b);
    askMotif({ title:"Annuler cette réception ?", okLabel:"Annuler la réception", message:`Les quantités reçues le ${esc(frDate(r.date))} sortent du stock et redeviennent attendues. Le coût des produits revient à ce qu'il était.` }, motif => enregistrer(() => { const b2 = ACH.blocage(p, r); if(b2){ toast(b2); return false; }
      const m = ACH.annulerReception(p, r, motif); log("Réception ANNULÉE : "+p.num+" du "+frDate(r.date)+" — motif : "+motif); return { main:m }; }, v => "Réception annulée ✓"+mainTxt(v)));
  }
  function clore(id){
    const p = ACH.parId(id); if(!p || !ACH.receptions(p).length || !ACH.ouvert(p)) return; const A = ACH.attendu(p).filter(x => x.reste>0), v = somme(A, x => Math.round(x.reste*n0(x.l.cost)));
    openModal(`<h3>Le reste n'arrivera pas</h3><p>Manque sur ${esc(p.num)} :</p><ul class="ach-ul">${A.map(x => `<li>${esc(lineName(x.l))} : ${esc(qte(prodDe(x.l), x.reste))}</li>`).join("")}</ul>
      <label class="ach-ch"><input type="radio" name="clo" value="0" checked><span><b>Le fournisseur ne le facture pas</b><small>Le total de l'achat baisse de ${fmt(v)}.</small></span></label>
      <label class="ach-ch"><input type="radio" name="clo" value="1"><span><b>Je le paie quand même</b><small>Le prix du manque s'ajoute au coût de ce qui est arrivé.</small></span></label>
      <p class="muted">Les frais sont répartis sur ce qui est arrivé. Vous pourrez rouvrir l'achat.</p><div class="row" style="gap:8px"><button class="btn" data-ach="cloreok:${p.id}">Clore l'achat</button><button class="btn ghost" onclick="closeModal()">Annuler</button></div>`);
  }

  /* ================== FRAIS ================== */
  function ouvrirFrais(ctx, fid){
    if(!ACH.gere()) return toast("Droit insuffisant"); const p = ctx==="saisie" ? purchaseDraft : ACH.parId(ctx); if(!p) return; const f = ACH.frais(p).find(x => x.id===fid);
    FR = { ctx, neuf:!f, f:f ? JSON.parse(JSON.stringify(f)) : { id:ACH.uid("f"), type:"transport", label:"", amount:0, tva:0, base:"valeur", date:today() }, dim:{} }; if(FR.f.type==="remise") FR.f.amount = Math.abs(FR.f.amount);
    dessinerFrais();
  }
  /* ancien achat dont le total dépasse ses lignes : l'écart devient un frais, sans changer le total */
  function ecartEnFrais(id){ const p = ACH.parId(id), e = p && ACH.ecart(p); if(!e) return; FR = { ctx:p.id, neuf:true, ecart:true, f:{ id:ACH.uid("f"), type:e>0?"transport":"remise", label:e>0?"Fret et douane":"", amount:Math.abs(e), tva:0, base:"valeur", date:p.date||today() }, dim:{} }; dessinerFrais(); }
  function frVirtuel(){
    const base = FR.ctx==="saisie" ? virtuel() : ACH.parId(FR.ctx), f = frPropre(), F = ACH.frais(base), v = { ...base, fees:F.some(x => x.id===f.id) ? F.map(x => x.id===f.id ? f : x) : F.concat([f]) };
    v.lines = ACH.lignes(base).map((l, i) => { const x = FR.dim[ACH.cle(l,i)]; return x ? { ...l, ...x } : l; }); return v;
  }
  function frPropre(){ const f = { ...FR.f }; if(f.type==="remise"){ f.amount = -Math.abs(n0(f.amount)); f.tva = -Math.abs(n0(f.tva)); } if(!n0(f.tva)) f.tva = 0; if(f.base!=="main") delete f.parts; ["label","payee"].forEach(k => { if(!String(f[k]||"").trim()) delete f[k]; else f[k] = String(f[k]).trim(); }); return f; }
  const depenses = () => { if(!(can("cash_expense")||can("cash_view")||can("accounting"))) return []; const M = ACH.liees(), mien = FR.f.expenseId; const vieux = plus(today(), -180);
    return (S.expenses||[]).filter(e => (e.id===mien || (n0(e.amount)>0 && String(e.date)>=vieux && ACH.depenseVive(e.id)))).map(e => { const p = FR.ctx!=="saisie" && ACH.parId(FR.ctx), a = p && ACH.frais(p).find(x => x.id===FR.f.id && x.expenseId===e.id); return { e, reste:n0(e.amount)-((M.get(e.id)||{}).m||0)+(a?n0(a.amount):0) }; }).filter(x => x.reste>0 || x.e.id===mien).sort((a, b) => String(b.e.date).localeCompare(String(a.e.date))).slice(0,60); };
  function dessinerFrais(){
    const f = FR.f, base = FR.ctx==="saisie" ? purchaseDraft : ACH.parId(FR.ctx), L = ACH.lignes(base), D = depenses(), r = f.type==="remise", saisi = !!el("ach-fr") && modalSaisie;
    openModal(`<div id="ach-fr"><div class="row" style="justify-content:space-between;flex-wrap:nowrap"><h3 style="margin:0">${FR.neuf?"Ajouter un frais":"Modifier ce frais"}</h3><button class="x" onclick="closeModal()" aria-label="Fermer">×</button></div>
      ${FR.ecart?`<div class="infobox" style="margin-top:10px">Le total de cet achat ne change pas : ${fmt(f.amount)} étaient compris dedans sans être comptés dans le coût des produits.</div>`:""}
      <div class="vt-chips" role="group" aria-label="Type de frais">${ACH.TYPES.map(([k, n]) => `<button class="vt-chip ${f.type===k?"on":""}" aria-pressed="${f.type===k}" data-ach="frtype:${k}">${n}</button>`).join("")}</div>
      <div class="grid2 ach-g" style="margin-top:8px"><div><label for="fr-amount">Montant payé</label><input id="fr-amount" inputmode="decimal" value="${n0(f.amount)||""}" placeholder="0" ${FR.ecart?"disabled":""}></div>
        ${tvaRate()?`<div><label for="fr-tva">Dont TVA récupérable</label><div class="ach-duo"><input id="fr-tva" inputmode="decimal" value="${Math.abs(n0(f.tva))||""}" placeholder="0"><button class="btn ghost" data-ach="frtva" title="TVA de ${tvaRate()} % comprise dans le montant">${tvaRate()} %</button></div></div>`:""}
        <div><label for="fr-payee">${r?"Motif":"Payé à"} (facultatif)</label><input id="fr-payee" value="${esc(f.payee||"")}" autocomplete="off" placeholder="${r?"Ex. casse":"Ex. transitaire"}"></div><div><label for="fr-date">Date</label><input id="fr-date" type="date" value="${esc(f.date||today())}"></div>
        <div><label for="fr-label">Nom (facultatif)</label><input id="fr-label" maxlength="60" value="${esc(f.label||"")}" autocomplete="off" placeholder="${esc((ACH.TYPES.find(t => t[0]===f.type)||[])[1]||"")}"></div>
        ${D.length&&!r?`<div><label for="fr-exp">Déjà sorti de la caisse ?</label><select id="fr-exp"><option value="">Non</option>${D.map(({ e, reste }) => `<option value="${e.id}" ${f.expenseId===e.id?"selected":""}>${esc(frDate(e.date))} · ${esc(e.label)} · ${fmt(reste)}</option>`).join("")}</select></div>`:""}</div>
      ${D.length&&!r?`<p class="muted" style="margin:6px 0 0">Choisir la sortie de caisse évite de compter deux fois la même dépense.</p>`:""}
      ${L.length?`<h4 class="ds-subh" style="margin-top:16px">Répartir selon</h4><div class="vt-chips" style="margin-top:0" role="group" aria-label="Répartition">${ACH.BASES.map(([k, n]) => `<button class="vt-chip ${f.base===k?"on":""}" aria-pressed="${f.base===k}" data-ach="frbase:${k}">${n}</button>`).join("")}</div><p class="muted" style="margin:8px 0">${ACH.BASE_AIDE[f.base]}</p>
      <div class="ach-pt"><div class="ach-pl h ${["volume","poids","main"].includes(f.base)?"":"s"}"><span>Produit</span>${["volume","poids","main"].includes(f.base)?`<span>${f.base==="volume"?"Volume total (m³)":f.base==="poids"?"Poids total (kg)":"Sa part (F)"}</span>`:""}<span>Part</span><span>Coût rendu</span></div>
        ${L.map((l, i) => { const k = ACH.cle(l,i), dim = f.base==="volume"?"vol":f.base==="poids"?"kg":""; return `<div class="ach-pl ${dim||f.base==="main"?"":"s"}"><span><b>${esc(lineName(l))}</b><small>${esc(lineSold(l)||qte(prodDe(l), n0(l.qty)))}</small></span>${dim?`<input inputmode="decimal" data-fr-dim="${esc(k)}|${dim}" aria-label="${dim==="vol"?"Volume":"Poids"} de ${esc(lineName(l))}" value="${n0((FR.dim[k]||l)[dim])||""}" placeholder="0">`:f.base==="main"?`<input inputmode="decimal" data-fr-part="${esc(k)}" aria-label="Part de ${esc(lineName(l))}" value="${n0((f.parts||{})[k])||""}" placeholder="0">`:""}<span data-ao="fp${esc(k)}"></span><span data-ao="fc${esc(k)}"></span></div>`; }).join("")}</div>`:`<p class="muted" style="margin-top:12px">Cet achat n'a pas de produits détaillés : le frais s'ajoute au total, sans changer de coût.</p>`}
      <div id="fr-info"></div><div class="row" style="margin-top:14px;gap:8px"><button class="btn" id="fr-ok" data-ach="frok">${FR.neuf?"Ajouter ce frais":"Enregistrer"}</button>${FR.neuf?"":`<button class="btn ghost" data-ach="froter">Retirer ce frais</button>`}<button class="btn ghost" onclick="closeModal()">Annuler</button></div></div>`);
    modalSaisie = saisi; frMaj();
  }
  function frErreur(){
    const f = FR.f, L = ACH.lignes(FR.ctx==="saisie" ? purchaseDraft : ACH.parId(FR.ctx)); if(!(Math.abs(n0(f.amount))>0)) return "Indiquez le montant."; if(Math.abs(n0(f.tva))>=Math.abs(n0(f.amount))) return "La TVA doit être plus petite que le montant."; if(!L.length) return "";
    if(f.type==="remise" && Math.abs(n0(f.amount))>somme(L, ACH.valeurLigne)) return "La remise dépasse le prix de la marchandise.";
    if(f.expenseId!=null){ const x = depenses().find(y => y.e.id===f.expenseId); if(x && n0(f.amount)>x.reste+.5) return "Cette sortie de caisse ne couvre que "+fmt(x.reste)+"."; }
    if(f.base==="main"){ const net = Math.abs(n0(f.amount))-Math.abs(n0(f.tva)), t = somme(L.map((l, i) => n0((f.parts||{})[ACH.cle(l,i)])), x => x), d = Math.round(net-t); return Math.abs(d)>=1 ? (d>0 ? "Il reste "+fmt(d)+" à répartir." : "Vous avez réparti "+fmt(-d)+" de trop.") : ""; }
    if((f.base==="volume"||f.base==="poids") && L.some((l, i) => !(n0((FR.dim[ACH.cle(l,i)]||l)[f.base==="volume"?"vol":"kg"])>0))) return f.base==="volume" ? "Indiquez le volume de chaque produit." : "Indiquez le poids de chaque produit."; return "";
  }
  function frMaj(){
    if(!FR || !el("fr-ok")) return; const e = frErreur(), attente = e && !/dépasse|petite|couvre|de trop/.test(e), pasPret = attente && (FR.f.base==="volume"||FR.f.base==="poids") && /chaque/.test(e);
    ACH.couts(frVirtuel()).forEach(c => { const a = document.querySelector(`[data-ao="fp${CSS.escape(c.k)}"]`), b = document.querySelector(`[data-ao="fc${CSS.escape(c.k)}"]`), s = taille(c.l); if(a) a.textContent = pasPret||!n0(FR.f.amount) ? "—" : fmt(c.parts[FR.f.id]||0); if(b) b.innerHTML = c.unit>0&&!pasPret ? `<b>${fmtU(c.unit*s)}</b>` : "—"; });
    el("fr-ok").disabled = !!e; const p = FR.ctx!=="saisie" && ACH.parId(FR.ctx);
    el("fr-info").innerHTML = e ? `<div class="vt-msg ${attente?"info":""}" style="margin-top:12px">${esc(e)}</div>` : p && (p.stockApplied||ACH.receptions(p).length) ? `<p class="muted" style="margin:12px 0 0">Cet achat est déjà en stock : le coût des produits sera corrigé tout de suite.</p>` : "";
  }
  function frValider(){
    const e = frErreur(); if(e) return toast(e); const f = frPropre(), dims = FR.dim, neuf = FR.neuf, ec = FR.ecart, ctx = FR.ctx; f.ts = f.ts||now(); f.by = f.by||moiNom();
    if(ctx==="saisie"){ const d = purchaseDraft; d.lines.forEach((l, i) => Object.assign(l, dims[ACH.cle(l,i)]||{})); d.fees = neuf ? d.fees.concat([f]) : d.fees.map(x => x.id===f.id ? f : x); closeModal(); el("pu-fees").innerHTML = fraisSaisieHTML(); return majSaisie(false); }
    const p = ACH.parId(ctx); if(!p) return; closeModal();
    return enregistrer(() => { ACH.lignes(p).forEach((l, i) => { const x = dims[ACH.cle(l,i)]; if(x) Object.keys(x).forEach(k => { l[k] = x[k]; }); }); const av = ACH.frais(p).find(x => x.id===f.id); if(ec) f.sansTotal = true;
      const v = ACH.poserFrais(p, f); noter(p, [[ACH.nomFrais(f), av?fmt(av.amount):"", fmt(f.amount)]]); log("Achat "+p.num+" : "+ACH.nomFrais(f)+" "+(av?fmt(av.amount)+" → ":"")+fmt(f.amount)+(ec?" (déjà compris dans le total)":"")); return v; }, v => "Frais réparti ✓"+(v.n?" — "+pl(v.n,"coût corrigé","coûts corrigés"):"")+mainTxt(v));
  }
  function frRetirer(){ const { ctx, f } = FR; if(ctx==="saisie"){ purchaseDraft.fees = purchaseDraft.fees.filter(x => x.id!==f.id); closeModal(); el("pu-fees").innerHTML = fraisSaisieHTML(); return majSaisie(false); }
    const p = ACH.parId(ctx); if(!p) return; confirmAction({ title:"Retirer ce frais ?", okLabel:"Retirer", danger:true, message:esc(ACH.nomFrais(f))+" ("+fmt(Math.abs(f.amount))+") ne comptera plus dans le coût des produits." }, () => { closeModal(); enregistrer(() => { const v = ACH.oterFrais(p, f.id); noter(p, [[ACH.nomFrais(f), fmt(f.amount), ""]]); log("Achat "+p.num+" : frais retiré — "+ACH.nomFrais(f)+" "+fmt(f.amount)); return v; }, v => "Frais retiré ✓"+mainTxt(v)); }); }

  /* ================== FICHE D'UN ACHAT ================== */
  function fiche(id){
    const p = ACH.parId(id); if(!p) return null; const L = ACH.lignes(p), C = ACH.couts(p), A = ACH.attendu(p), F = ACH.frais(p), o = ACH.ouvert(p), voit = ACH.voit(), R = (p.receipts||[]), vives = ACH.receptions(p), e = ACH.ecart(p), part = vives.length && !p.stockApplied, r = retard(p);
    const etapes = [...ACH.ETAPES, "Reçu"], rang = p.status===ACH.PARTIEL ? 3 : etapes.indexOf(p.status);
    const acompte = p.status==="Payé acompte" || vives.some(x => x.etat==="Payé acompte") || (p.history||[]).some(h => h.ch.some(c => c[0]==="Statut" && c.includes("Payé acompte")));
    const suivi = `<ol class="ach-et">${etapes.map((s, i) => { const fait = (i<rang && (i!==1 || acompte)) || (i===rang && !o), ici = i===rang && o, clic = o && !part && (i<3 || !L.length) && i!==rang; return `<li class="${fait?"fait":ici?"ici":""}"><button ${clic?`data-ach="etat:${p.id}|${s}"`:"disabled"}><i></i>${i===3&&part?"Reçu en partie":s}</button></li>`; }).join("")}</ol>
      ${L.length&&(part||p.closed)?`<div class="ach-av">${jauge(p)}<span>${ACH.avancement(p)} % reçu</span></div>`:""}
      ${r?`<div class="alertbox" style="margin-top:12px">Attendu le ${esc(frDate(arrivee(p)))} : ${pl(r,"jour")} de retard.</div>`:""}
      ${p.closed?`<div class="infobox" style="margin-top:12px">Clos le ${esc(frDateTime(p.closed.ts))} par ${esc(p.closed.by)} : le reste n'arrivera pas${p.closed.billed?", il est payé quand même":p.closed.cut?", "+fmt(p.closed.cut)+" retirés du total":""}. <button class="vt-link" data-ach="rouvrir:${p.id}">Rouvrir</button></div>`:""}
      ${e&&voit?`<div class="infobox" style="margin-top:12px">${e>0?`Le total dépasse les lignes de <b>${fmt(e)}</b> (fret, douane ?). Cette somme n'est pas dans le coût des produits.`:`Le total est plus petit que les lignes de <b>${fmt(-e)}</b>.`} <button class="vt-link" data-ach="ecart:${p.id}">Répartir sur les produits</button></div>`:""}
      ${p.ref?`<p class="muted" style="margin:12px 0 0">${esc(p.ref)}</p>`:""}`;
    const produits = L.length ? `<div class="tablewrap"><table class="t-cartes ach-t"><tr><th>Produit</th><th class="num">Commandé</th><th class="num">Reçu</th><th class="num">Reste</th>${voit?`<th class="num">Prix fournisseur</th><th class="num">Frais</th><th class="num">Coût rendu</th><th class="num">Marge hors TVA</th>`:""}</tr>
      ${C.map((c, i) => { const s = taille(c.l), prod = prodDe(c.l), m = ACH.marge(prod, c.unit, linePk(c.l)), x = A[i]; return `<tr><td class="ach-nom"><a href="${recordHref("product",c.l.productId)}"><b>${esc(lineName(c.l))}</b></a>${lineSub(c.l)}</td><td data-l="Commandé" class="num">${esc(qn(lineN(c.l)))}</td><td data-l="Reçu" class="num">${esc(qn(c.recu/s))}</td><td data-l="Reste" class="num ${x.reste?"ach-att":""}">${x.reste?esc(qn(x.reste/s)):p.closed&&c.recu<c.qty?`<span class="muted">manque ${esc(qn((c.qty-c.recu)/s))}</span>`:"—"}</td>
        ${voit?`<td data-l="Prix fournisseur" class="num">${n0(c.l.cost)>0?fmtU(c.uBiens*s||n0(c.l.cost)*s):`<span class="ach-ko">à saisir</span>`}</td><td data-l="Frais" class="num">${Math.abs(c.uFrais)>1e-9?fmtU(c.uFrais*s):"—"}</td><td data-l="Coût rendu" class="num"><b>${c.unit>0?fmtU(c.unit*s):"—"}</b></td><td data-l="Marge hors TVA" class="num ${m&&m.m<0?"ach-ko":""}">${m?m.pct+" %":"—"}</td>`:""}</tr>`; }).join("")}</table></div>`
      : `<p class="empty">Cet achat est un simple montant, sans détail des produits : il ne change ni le stock ni les coûts.</p>`;
    const barres = voit ? C.map(c => { const s = taille(c.l), m = c.unit>0 && ACH.marge(prodDe(c.l), c.unit, linePk(c.l)); if(!m) return ""; const ref = Math.max(m.ht, c.unit), w = x => Math.max(0, x/ref*100).toFixed(1); return `<div class="ach-b"><div class="ach-bh"><b>${esc(lineName(c.l))}</b><span>${fmtU(m.ht*s)} hors TVA <small>${esc(parFormat(c.l))}</small></span></div>
      <div class="ach-bb" role="img" aria-label="Prix du fournisseur ${fmtU(c.uBiens*s)}, frais ${fmtU(c.uFrais*s)}, ${m.m<0?"perte":"marge"} ${fmtU(Math.abs(m.m)*s)}"><i class="a" style="width:${w(c.unit-Math.max(0,c.uFrais))}%"></i><i class="f" style="width:${w(c.uFrais)}%"></i><i class="m" style="width:${w(m.m)}%"></i></div>
      <div class="ach-bl"><span class="a">Fournisseur ${fmtU(c.uBiens*s)}</span>${Math.abs(c.uFrais)>1e-9?`<span class="f">Frais ${fmtU(c.uFrais*s)}</span>`:""}<span class="m ${m.m<0?"ach-ko":""}">${m.m<0?"Perte":"Marge"} ${fmtU(Math.abs(m.m)*s)}</span></div></div>`; }).join("") : "";
    const avert = C.avertis.length ? `<div class="alertbox" style="margin-bottom:12px">${C.avertis.map(f => esc(ACH.nomFrais(f))).join(", ")} : ${C.avertis.length>1?"répartis":"réparti"} selon la valeur, car il manque le volume, le poids ou la part d'un produit.</div>` : "";
    const fraisH = `${avert}${F.length?`<div class="ach-fl">${F.map(f => fraisLigne(f, p.id)).join("")}</div>`:`<p class="muted" style="margin:0 0 12px">Aucun frais noté : le coût des produits est le prix du fournisseur. Ajoutez le transport et la douane pour voir la vraie marge.</p>`}<div class="row" style="margin-top:12px"><button class="btn sm ghost" data-ach="frais:${p.id}">Ajouter un frais</button></div>`;
    const recep = R.length ? R.slice().reverse().map(x => `<div class="ach-rx ${x.void?"off":""}"><div class="ach-rh"><div><b>${esc(frDate(x.date))}</b><small>${esc(x.by||"")}${x.wh&&warehouses().length>1?" · "+esc(whName(x.wh)):""}${x.ref?" · bon "+esc(x.ref):""}${x.scanned?" · comptée par scan":""}</small></div>${x.void?`<span class="badge off">Annulée</span>`:x.leg?"":`<button class="btn sm ghost" data-ach="rcann:${p.id}|${esc(x.id)}">Annuler</button>`}</div>
      <ul class="ach-ul">${x.lines.map(y => { const prod = S.products.find(z => z.id===y.productId); return `<li><span>${esc(prodName(y.productId))}</span><b>${esc(prod?qte(prod, y.qty):qn(y.qty))}</b></li>`; }).join("")}</ul>${x.void?`<p class="muted" style="margin:0">Motif : ${esc(x.void.motif)} (${esc(x.void.by)})</p>`:""}</div>`).join("") : `<p class="empty">${p.stockApplied||p.status===ACH.RECU?"Reçu"+(p.receivedAt?" le "+esc(frDate(p.receivedAt)):"")+(p.scanned?", compté par scan":"")+".":"Rien n'est encore arrivé."}</p>`;
    const T = []; if(o && L.length) T.push(`<button class="btn" data-rcvpu="${p.id}">Réceptionner</button>`); if(!p.closed) T.push(`<button class="btn ghost" data-ach="modifier:${p.id}">Modifier</button>`); T.push(`<details class="omenu"><summary class="btn ghost" aria-label="Plus d'actions">⋯</summary><div>${menuHTML(p).replace(/<button data-ach="ouvrir:[^<]*<\/button>/, "").replace(/<button data-ach="modifier:[^<]*<\/button>/, "")}</div></details>`);
    const tva = ACH.tvaBiens(p)+ACH.fraisTVA(p), a = arrivee(p);
    return recShell({ type:"purchase", id:p.id, title:p.num||"Achat", sub:`<a href="${recordHref("supplier",p.supplierId)}">${esc(ACH.nomF(p))}</a> · commandé le ${esc(frDate(p.date))}`, status:{ label:p.closed?"Clos":p.status, kind:r?"bad":!o?"ok":p.status==="En transit"?"info":"warn" }, actions:T,
      tabCounts:{ "Réceptions":vives.length, "Notes":(p.notes||[]).length },
      sections:[{ tab:"Achat", title:"Où en est cet achat", html:suivi }, { tab:"Achat", title:"Produits", html:produits }, { tab:"Achat", title:"Transport, douane et autres frais", html:fraisH }, ...(voit?[{ tab:"Achat", title:"Règlement du fournisseur", html:CPTV.surAchat(p) }]:[]), ...(barres?[{ tab:"Achat", title:"Ce que contient le prix de vente", html:`<p class="muted" style="margin:0 0 12px">Prix du catalogue, sans la TVA${tvaRate()?" de "+tvaRate()+" %":""}.</p>`+barres }]:[]),
        { tab:"Réceptions", title:"Réceptions", html:recep }, { tab:"Notes", title:"Notes internes", html:notesHTML("purchase", p) }, { tab:"Historique", title:"Historique des modifications", html:historyHTML(p) }],
      summary:[{ k:"Marchandise", v:fmt(ACH.biens(p)) }, ...F.map(f => ({ k:esc(ACH.nomFrais(f)), v:fmt(f.amount) })), { k:"Total à payer", v:fmt(p.amount), cls:"total" }, ...(Math.round(tva)?[{ k:"dont TVA récupérable", v:fmt(tva) }]:[]), { k:o?"Arrivée prévue":"Reçu le", v:esc(frDate(o?a:p.receivedAt)||"—"), cls:r?"due":"" }, ...(L.length?[{ k:"Reçu", v:ACH.avancement(p)+" %" }]:[]), { k:"Noté par", v:esc(p.by||"—") }], summaryTitle:"Total de l'achat" });
  }

  /* ================== PANNEAUX DES AUTRES ÉCRANS ================== */
  /* Produits & Stock : ce qui doit arriver. Aucun montant : visible par qui reçoit la marchandise. */
  function panneau(){
    if(!ACH.recoit()) return ""; const P = S.purchases.filter(p => ACH.ouvert(p) && ACH.resteTotal(p)>0).sort((a, b) => String(arrivee(a)||"9").localeCompare(String(arrivee(b)||"9"))); if(!P.length) return "";
    return `<div class="panel" id="ach-arrive"><div class="ds-section-head"><h3 style="margin:0">À recevoir</h3><span class="muted">${pl(P.length,"achat")}</span></div><div class="ach-pa">${P.slice(0,6).map(p => `<div class="ach-p"><div><b>${esc(ACH.nomF(p))}</b> <span class="muted">${ACH.gere()?`<a href="${recordHref("purchase",p.id)}">${esc(p.num)}</a>`:esc(p.num)}</span>${quandHTML(p)}<small>${ACH.attendu(p).filter(x => x.reste).map(x => esc(qte(prodDe(x.l)||{}, x.reste)+" "+lineName(x.l))).join(", ")}</small></div><button class="btn sm b" data-rcvpu="${p.id}">Réceptionner</button></div>`).join("")}</div>
      ${P.length>6&&ACH.gere()?`<div class="row" style="margin-top:10px"><button class="btn sm ghost" data-gotab="suppliers">Voir les ${P.length} achats</button></div>`:""}</div>`;
  }
  function logistique(){
    const O = S.purchases.filter(ACH.ouvert), voit = ACH.voit(), lien = p => ACH.gere() ? `<a href="${recordHref("purchase",p.id)}"><b>${esc(p.num)}</b></a>` : `<b>${esc(p.num)}</b>`, M = [];
    S.purchases.forEach(p => { const R = ACH.receptions(p); if(R.length) R.forEach(r => M.push({ p, date:r.date, r })); else if(p.status===ACH.RECU) M.push({ p, date:p.receivedAt||p.date }); }); M.sort((a, b) => String(b.date).localeCompare(String(a.date)) || b.p.id-a.p.id);
    return `<div class="panel"><h3>Approvisionnements en cours</h3><div class="tablewrap"><table class="t-cartes"><tr><th>N°</th><th>Fournisseur</th><th>Reste à recevoir</th><th>Statut</th>${voit?`<th class="num">Montant</th>`:""}<th></th></tr>
      ${O.length?O.map(p => `<tr><td>${lien(p)}</td><td>${esc(ACH.nomF(p))}<div class="muted">${esc(p.ref||"")}</div></td><td>${ACH.attendu(p).filter(x => x.reste).map(x => esc(qte(prodDe(x.l)||{}, x.reste)+" "+lineName(x.l))).join(", ")||"—"}</td><td><span class="badge ${p.status===ACH.PARTIEL?"credit":"delivered"}">${esc(p.status)}</span>${quandHTML(p)}</td>${voit?`<td data-l="Montant" class="num">${fmt(p.amount)}</td>`:""}<td>${ACH.recoit()&&ACH.resteTotal(p)>0?`<button class="btn sm b" data-rcvpu="${p.id}">Réceptionner</button>`:""}</td></tr>`).join(""):`<tr><td colspan="6" class="empty">Aucun approvisionnement en cours.</td></tr>`}</table></div></div>
    <div class="panel"><div class="ds-section-head"><h3>Réceptions effectuées (${M.length})</h3>${can("suppliers")?`<button class="btn sm ghost" data-gotab="suppliers">Historique complet des achats</button>`:""}</div><div class="tablewrap"><table class="t-cartes"><tr><th>Date</th><th>N°</th><th>Fournisseur</th><th>Référence</th><th>Produits reçus</th><th>Stock</th>${voit?`<th class="num">Montant</th>`:""}</tr>
      ${M.length?M.map(({ p, date, r }) => `<tr><td>${esc(frDate(date))}</td><td>${lien(p)}</td><td>${esc(ACH.nomF(p))}</td><td class="muted">${esc([p.ref, r&&r.ref?"bon "+r.ref:""].filter(Boolean).join(" · "))}</td><td class="muted">${r?r.lines.map(x => esc(qte(S.products.find(y => y.id===x.productId)||{}, x.qty)+" "+prodName(x.productId))).join(", "):produitsTxt(p)||"—"}</td><td>${r||p.stockApplied?'<span class="badge ok">Entré en stock</span>':ACH.lignes(p).length?'<span class="badge credit">À réceptionner</span>':'<span class="badge pending">Sans lignes</span>'}</td>${voit?`<td data-l="Montant" class="num">${fmt(p.amount)}</td>`:""}</tr>`).join(""):`<tr><td colspan="7" class="empty">Aucune réception enregistrée.</td></tr>`}</table></div></div>`;
  }
  /* fiche produit : ses achats, avec le coût rendu */
  function achatsProduit(pid){
    const voit = ACH.voit(), B = []; S.purchases.forEach(p => ACH.couts(p).forEach(c => { if(c.l.productId===pid) B.push({ p, c }); })); B.sort((a, b) => String(b.p.date).localeCompare(String(a.p.date)) || b.p.id-a.p.id); if(!B.length) return `<p class="empty">Aucun achat enregistré avec ce produit.</p>`;
    return `<div class="tablewrap"><table class="t-cartes"><tr><th>N°</th><th>Date</th><th>Fournisseur</th><th class="num">Qté</th>${voit?`<th class="num">Prix fournisseur</th><th class="num">Frais</th><th class="num">Coût rendu</th>`:""}<th>Statut</th></tr>
      ${B.map(({ p, c }) => { const s = taille(c.l); return `<tr><td>${ACH.gere()?`<a href="${recordHref("purchase",p.id)}"><b>${esc(p.num)}</b></a>`:`<b>${esc(p.num)}</b>`}</td><td>${esc(frDate(p.date))}</td><td>${esc(ACH.nomF(p))}</td><td data-l="Qté" class="num">${esc(qn(lineN(c.l)))}${lineFmt(c.l)?" "+esc(plur(lineN(c.l), lineFmt(c.l))):""}${c.recu!==c.qty&&(c.recu>0||p.stockApplied)?`<div class="muted">reçu ${esc(qn(c.recu/s))}</div>`:""}</td>${voit?`<td data-l="Prix fournisseur" class="num">${fmtU((c.uBiens||n0(c.l.cost))*s)}</td><td data-l="Frais" class="num">${Math.abs(c.uFrais)>1e-9?fmtU(c.uFrais*s):"—"}</td><td data-l="Coût rendu" class="num"><b>${c.unit>0?fmtU(c.unit*s):"—"}</b></td>`:""}<td>${esc(p.closed?"Clos":p.status||"")}</td></tr>`; }).join("")}</table></div>`;
  }

  /* ================== ACTIONS ================== */
  async function changerEtat(id, s){ const p = ACH.parId(id); if(!p || !ACH.ouvert(p) || p.status===s || ACH.receptions(p).length || (s==="Reçu" && ACH.lignes(p).length)) return;
    await enregistrer(() => { noter(p, [["Statut", p.status, s]]); p.status = s; if(s==="Reçu"){ p.receivedAt = today(); p.received = true; } log("Achat "+p.num+" : "+s); }, p.num+" : "+s+" ✓"); }
  function supprimer(id){ const p = ACH.parId(id); if(!p) return; if((p.pays||[]).length) return toast("Achat "+p.num+" : un règlement est noté, la suppression est impossible."); if(p.stockApplied || ACH.receptions(p).length) return toast("Achat "+p.num+" déjà réceptionné : suppression impossible, le stock a été mis à jour. Annulez d'abord la réception ou corrigez par un inventaire.");
    confirmAction({ title:"Supprimer "+p.num+" ?", okLabel:"Supprimer", danger:true, message:esc(ACH.nomF(p))+", "+fmt(p.amount)+"." }, () => enregistrer(() => { S.purchases = S.purchases.filter(x => x.id!==p.id); log("Achat supprimé : "+p.num+" — "+fmt(p.amount)); if(route && route.type==="purchase") exitRecord(); }, p.num+" supprimé")); }
  const deux = v => { const i = v.indexOf("|"); return [v.slice(0,i), v.slice(i+1)]; };
  const ACTIONS = {
    sec:v => { V.sec = v; V.nf = false; editSupplierId = null; render(); }, vue:v => { V.vue = V.vue===v&&v!=="cours" ? "cours" : v; V.lim = 40; render(); }, suite:() => { V.lim += 40; majListe(); },
    ouvrir:v => goRecord("purchase", +v), nouveau:() => nouveau(), achatchez:v => nouveau(neuf(+v)), reprendre, oublier:() => confirmAction({ title:"Effacer cet achat non enregistré ?", okLabel:"Effacer", danger:true, message:"Rien n'a été enregistré : cette saisie sera perdue." }, () => { effacer(); render(); }),
    fournisseur:() => { V.retour = V.saisie; if(V.saisie) garder(); V.saisie = false; V.nf = true; editSupplierId = null; render(); window.scrollTo(0,0); const f = el("s-name"); if(f) f.focus(); },
    fermer:fermerSaisie, valider, prod:v => prendre(S.products.find(p => p.id===+v)), modifier:v => modifier(+v), refaire:v => refaire(+v),
    frais:v => ouvrirFrais(v==="saisie" ? v : +v), frmod:v => { const [c, f] = deux(v); ouvrirFrais(c==="saisie" ? c : +c, f); }, ecart:v => ecartEnFrais(+v),
    frtype:v => { FR.f.type = v; if(v==="remise") delete FR.f.expenseId; dessinerFrais(); }, frbase:v => { FR.f.base = v; dessinerFrais(); }, frtva:() => { const a = Math.abs(n0(FR.f.amount)); FR.f.tva = Math.round(a-a/(1+tvaRate()/100)); el("fr-tva").value = FR.f.tva||""; frMaj(); }, frok:frValider, froter:frRetirer,
    scan:v => { closeModal(); openScan("purch", { id:+v }); }, rcok:rcValider, rctout:v => { ACH.attendu(ACH.parId(RC.id)).forEach(x => { if(x.k in RC.q){ RC.q[x.k] = +v ? x.reste : 0; const i = document.querySelector(`[data-rq="${CSS.escape(x.k)}"]`); if(i) i.value = qv(RC.q[x.k]/RC.u[x.k]); } }); rcMaj(); },
    rcann:v => { const [p, r] = deux(v); demanderAnnulation(+p, r); }, clore:v => clore(+v), cloreok:v => { const p = ACH.parId(v), b = (document.querySelector('[name="clo"]:checked')||{}).value==="1"; if(!p || !ACH.ouvert(p)) return; closeModal(); return enregistrer(() => { const r = ACH.clore(p, b); noter(p, [["Reste attendu", "", b?"n'arrivera pas, payé quand même":"n'arrivera pas, non facturé"]]); log("Achat clos : "+p.num+" — le reste n'arrivera pas"+(b?" (payé quand même)":" (non facturé, "+fmt(p.closed.cut)+" en moins)")); return r; }, r => p.num+" clos ✓"+mainTxt(r)); },
    rouvrir:v => { const p = ACH.parId(v); if(p && p.closed) return enregistrer(() => { const r = ACH.rouvrir(p); noter(p, [["Reste attendu", "n'arrivera pas", "attendu de nouveau"]]); log("Achat rouvert : "+p.num); return r; }, r => p.num+" rouvert ✓"+mainTxt(r)); }, etat:v => { const [p, s] = deux(v); return changerEtat(+p, s); }
  };
  const LIBRES = ["ouvrir"];      // consultation : pas de droit à vérifier ici, la fiche a sa garde
  const RECEPTION = ["rcok","rctout","scan"];
  document.addEventListener("click", ev => {
    const t = ev.target; if(!t.closest || typeof S==="undefined") return;
    if(!t.closest(".vt-pick")) deroule(false);
    const b = t.closest("[data-rcvpu]"); if(b) return recevoir(+b.dataset.rcvpu);
    const d = t.closest("[data-delpu]"); if(d) return droit(ACH.gere, () => supprimer(+d.dataset.delpu));
    const st = t.closest("[data-ach-step]"); if(st && purchaseDraft){ const [i, x] = st.dataset.achStep.split("|").map(Number), l = purchaseDraft.lines[i]; if(l){ poserQte(l, i, lineN(l)+x); const f = document.querySelector(`[data-pl-qty="${i}"]`); if(f) f.value = lineN(l); majSaisie(false); } return; }
    const rq = t.closest("[data-ach-rq]"); if(rq && RC){ const [k, x] = deux(rq.dataset.achRq); RC.q[k] = Math.max(0, RC.q[k]+(+x)*RC.u[k]); document.querySelector(`[data-rq="${CSS.escape(k)}"]`).value = qv(RC.q[k]/RC.u[k]); modalSaisie = true; return rcMaj(); }
    const pd = t.closest("[data-pl-del]"); if(pd && purchaseDraft){ purchaseDraft.lines.splice(+pd.dataset.plDel, 1); return majSaisie(true); }
    if(t.closest("#pu-add")) return valider();
    const a = t.closest("[data-ach]"); if(!a || a.disabled) return; if(a.matches(".orow") && t.closest("a,button,summary,details,.o-act")) return;
    const [k, v] = (s => { const i = s.indexOf(":"); return i<0 ? [s, ""] : [s.slice(0,i), s.slice(i+1)]; })(a.dataset.ach); if(!ACTIONS[k]) return;
    if(LIBRES.includes(k)) return ACTIONS[k](v); droit(RECEPTION.includes(k) ? ACH.recoit : ACH.gere, () => ACTIONS[k](v));
  });
  /* quantité d'une ligne saisie dans son format ; jamais sous ce qui est déjà reçu */
  function poserQte(l, i, n){ const min = (recuDe(purchaseDraft)[ACH.cle(l,i)]||0), s = lineSize(l); if(!linePk(l) && s>1) delete l.pack; l.qty = Math.max(min || (s>1 ? s : 1), (s>1 && l.pack ? Math.round(n) : n)*(l.pack ? s : 1)); }
  document.addEventListener("input", ev => {
    const t = ev.target, s = t.dataset||{}; if(t.id==="ach-q"){ V.q = t.value; V.lim = 40; return majListe(); }
    if(RC && s.rq!=null){ RC.q[s.rq] = Math.max(0, num(t.value)*RC.u[s.rq]); return rcMaj(); }
    if(FR && t.closest("#ach-fr")){ const f = FR.f; if(t.id==="fr-amount") f.amount = Math.round(num(t.value)); else if(t.id==="fr-tva") f.tva = Math.round(num(t.value)); else if(t.id==="fr-payee") f.payee = t.value; else if(t.id==="fr-label") f.label = t.value; else if(t.id==="fr-date") f.date = t.value;
      else if(s.frDim){ const [k, d] = deux(s.frDim); FR.dim[k] = { ...(FR.dim[k]||{}), [d]:num(t.value) }; } else if(s.frPart!=null) f.parts = { ...(f.parts||{}), [s.frPart]:Math.round(num(t.value)) }; else return; return frMaj(); }
    const d = purchaseDraft0(); if(!d || !t.closest("#ach-saisie")) return;
    if(t.id==="pu-prod"){ V.pq = t.value; V.pon = 0; return deroule(true); }
    if(t.id==="pu-ref"){ d.ref = t.value; return garder(); } if(t.id==="pu-amount"){ d.biens = Math.round(num(t.value)); return majSaisie(false); }
    if(s.plQty!=null){ const l = d.lines[+s.plQty]; if(num(t.value)>0){ poserQte(l, +s.plQty, num(t.value)); majSaisie(false); } return; }
    if(s.plCost!=null){ const l = d.lines[+s.plCost]; l.cost = Math.max(0, num(t.value))/taille(l); return majSaisie(false); }
  });
  const purchaseDraft0 = () => V.saisie && el("ach-saisie") ? purchaseDraft : null;
  document.addEventListener("change", ev => {
    const t = ev.target, s = t.dataset||{}; if(RC && s.ru!=null){ const k = s.ru, u = +t.value; RC.u[k] = u; document.querySelector(`[data-rq="${CSS.escape(k)}"]`).value = qv(RC.q[k]/u); return rcMaj(); }
    if(FR && t.id==="fr-exp"){ const e = t.value && S.expenses.find(x => x.id===+t.value); if(!e) delete FR.f.expenseId; else { const x = depenses().find(y => y.e.id===e.id); FR.f.expenseId = e.id; if(!FR.ecart) FR.f.amount = x ? x.reste : n0(e.amount); FR.f.date = e.date; if(!FR.f.label) FR.f.label = e.label.slice(0,60); } dessinerFrais(); modalSaisie = true; return; }
    const d = purchaseDraft0(); if(!d || !t.closest("#ach-saisie")) return;
    if(t.id==="pu-sup"){ const e = d.eta, m = d.tvaMode; choisirF(d, +t.value||null); if(d.eta!==e) el("pu-eta").value = d.eta; if(d.tvaMode!==m && el("pu-tva")) el("pu-tva").value = d.tvaMode; return majSaisie(false); }
    if(t.id==="pu-date"){ d.date = t.value||today(); if(!d.etaMain){ choisirF(d, d.supplierId); el("pu-eta").value = d.eta; } return garder(); }
    if(t.id==="pu-eta"){ d.eta = t.value; d.etaMain = true; return garder(); } if(t.id==="pu-status"){ d.status = t.value; document.querySelector("#ach-saisie .vt-foot").textContent = t.value==="Reçu"&&d.lines.length ? "Les produits entreront tout de suite en stock." : "Le stock ne bouge qu'à la réception."; return garder(); }
    if(t.id==="pu-tva"){ d.tvaMode = t.value; return majSaisie(false); }
    if(s.plPack!=null){ const l = d.lines[+s.plPack], n = lineN(l), up = lineCostUP(l), av = taille(l), k = packOf(prodDe(l), t.value); if(k) l.pack = packSnap(k); else delete l.pack; l.qty = Math.max(1, Math.round(n))*lineSize(l); if(!(n0(l.cost)>0) && up) l.cost = up/av; return majSaisie(true); }
    if(s.plQty!=null){ const l = d.lines[+s.plQty]; t.value = lineN(l); return majSaisie(false); }
  });
  document.addEventListener("focusin", ev => { const t = ev.target; if(t.id==="pu-prod" && V.pq) deroule(true); if(t.matches && t.matches("[data-pl-qty],[data-pl-cost],[data-rq],[data-fr-dim],[data-fr-part]")) t.select(); });
  document.addEventListener("click", ev => { if(ev.target.id==="pu-prod") deroule(true); });
  document.addEventListener("keydown", ev => {
    const t = ev.target; if(t.id==="pu-prod"){ const L = choix();
      if(ev.key==="ArrowDown"||ev.key==="ArrowUp"){ ev.preventDefault(); V.pon = L.length ? (V.pon+(ev.key==="ArrowDown"?1:L.length-1))%L.length : 0; deroule(true); const o = document.querySelector("#pu-drop .on"); if(o) o.scrollIntoView({ block:"nearest" }); }
      else if(ev.key==="Enter"){ ev.preventDefault(); if(V.pq.trim() || !el("pu-drop").hidden) prendre(L[V.pon]); } else if(ev.key==="Escape" && !el("pu-drop").hidden){ ev.preventDefault(); ev.stopPropagation(); deroule(false); } return; }
    if(ev.key==="Enter" && t.matches && t.matches("[data-pl-qty],[data-pl-cost]")){ ev.preventDefault(); if(t.dataset.plQty!=null){ const c = document.querySelector(`[data-pl-cost="${t.dataset.plQty}"]`); if(c) c.focus(); } else { const f = el("pu-prod"); if(f) f.focus(); } }
  });

  const saisieOuverte = () => V.saisie && tab==="suppliers" && !route;
  return { vue, fiche, panneau, logistique, achatsProduit, recevoir, parScan, ajouter, saisieOuverte, fermerSaisie, fournisseurFait, nouveau, neuf, retard, arrivee, qte, dernierPrix, etat:V };
})();
window.ACHV = ACHV;
