/* ============================================================
   DISTRIVIA Gestion — Terrain
   Prendre une commande chez le client avec un téléphone, avec ou sans réseau : client → articles → vérification → suite.

   Ce n'est pas une seconde application : mêmes clients, prix, stock, droits et règles de vente que Gestion (venteControle,
   venteCreer, priceFor…). Une vente est d'abord écrite sur l'appareil (keepPendingNow), puis envoyée en arrière-plan par le
   système d'enregistrement de Gestion : le vendeur n'attend jamais le réseau.
   - commande : S.orders, avec « uid » (identifiant définitif) et « terrain » = { at, hors } ; « note » = consigne de livraison ;
   - visite sans commande : client.visites = [{ id, ts, by, motif, note, repasser }], les 40 dernières.
   Le numéro d'une commande et l'identifiant d'un client créés sans réseau peuvent changer à l'envoi : on les retrouve par uid,
   et aucun numéro n'est montré ni donné au client avant l'envoi.
   Chargé AVANT le script principal : rien n'est lu dans l'application au chargement, seulement à l'appel.
   ============================================================ */
const TR = (function(){
  "use strict";
  const MOTIFS = ["Absent ou fermé", "A encore du stock", "Prix trop élevé", "Décide plus tard", "Autre"];
  const PAGE = 30;
  let E = null, compte = null, foyer = null, occupe = false, pretTxt = null, attente = 0;
  const vierge = () => ({ ecran:"liste", cid:null, cuid:null, d:null, q:"", zone:"", fam:"", lim:PAGE, fini:null, neuf:null, visite:null });
  const pl = (n, s) => n+" "+(n>1 ? s+"s" : s);
  const jours = d => Math.round((new Date(today())-new Date(String(d).slice(0,10)))/864e5);
  const ico = (n) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${{
    tel:'<path d="M22 16.9v3a2 2 0 0 1-2.2 2A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7l.6 2.8a2 2 0 0 1-.6 1.9L8 9.7a16 16 0 0 0 6 6l1.3-1.1a2 2 0 0 1 1.9-.6l2.8.6a2 2 0 0 1 2 2.3z"/>',
    ok:'<path d="M5 12.5l4.5 4.5L19 7.5"/>', tele:'<rect x="6" y="2" width="12" height="20" rx="2.5"/><path d="M11 18h2"/>' }[n]}</svg>`;

  /* ---------- état du réseau et des envois ---------- */
  const hors = () => FB.ok && (_netState!=="ok" || navigator.onLine===false);
  let connu = { blob:undefined, s:null };
  function recus(){          // uid des ventes et clients, id des visites, connus du serveur
    if(connu.blob===_base.blob && connu.s) return connu.s;
    const s = new Set(); let b = {}; try{ b = JSON.parse(_base.blob||"{}"); }catch(e){}
    (b.orders||[]).forEach(o => o.uid && s.add(o.uid)); (b.clients||[]).forEach(c => { if(c.uid) s.add(c.uid); (c.visites||[]).forEach(v => s.add(v.id)); });
    connu = { blob:_base.blob, s }; return s;
  }
  const envoyee = o => !FB.ok || !o.uid || recus().has(o.uid);
  function aEnvoyer(){
    if(!FB.ok) return { n:0, t:"" };
    const r = recus(), o = S.orders.filter(o => o.uid && !r.has(o.uid)).length, v = S.clients.reduce((a, c) => a+(c.visites||[]).filter(v => !r.has(v.id)).length, 0), c = S.clients.filter(c => c.uid && !r.has(c.uid)).length;
    return { n:o+v+c, t:[o&&pl(o,"commande"), c&&(c>1?c+" nouveaux clients":"1 nouveau client"), v&&pl(v,"visite")].filter(Boolean).join(", ") };
  }
  const heure = t => { const d = new Date(t), z = n => String(n).padStart(2,"0"); return (d.toISOString().slice(0,10)===today()?"":"le "+frDate(d.toISOString().slice(0,10))+" ")+"à "+z(d.getHours())+":"+z(d.getMinutes()); };
  function bandeHTML(){
    const h = hors(), a = aEnvoyer(), refus = FB.ok && !["ok","offline"].includes(_netState);
    const titre = refus ? "Envoi impossible pour l'instant" : h ? "Sans réseau : vous pouvez vendre" : a.n ? "Envoi en cours" : "En ligne, tout est envoyé";
    const det = [ a.n ? a.t+(h||refus ? " sur ce téléphone, envoi automatique au retour du réseau" : "") : "", h && _baseAt ? "Prix et stock reçus "+heure(_baseAt) : "" ].filter(Boolean).join(". ");
    return `<i class="tr-pt"></i><div><b>${titre}</b>${det?`<small>${esc(det)}</small>`:""}</div>${a.n && h && navigator.onLine!==false?`<button class="btn sm ghost" data-tr="envoyer">Envoyer</button>`:""}`;
  }
  const bandeCl = () => "tr-net "+(FB.ok && !["ok","offline"].includes(_netState) ? "ko" : hors() ? "hors" : "ok");
  /* appelé à chaque changement du réseau ou après un envoi : seul le bandeau et les états d'envoi bougent, jamais la saisie */
  function reseau(){
    const b = document.getElementById("tr-net"); if(!b || !E) return;
    b.className = bandeCl(); b.innerHTML = bandeHTML();
    const n = aEnvoyer().n; if(attente && !n && !hors()) toast("Tout est envoyé au bureau"); const change = attente!==n; attente = n;
    if(change && (E.ecran==="fini" || E.ecran==="liste") && !(document.activeElement && document.activeElement.closest && document.activeElement.closest("#tr-zone input"))) maj();
  }
  /* ce téléphone peut-il rouvrir l'application sans réseau ? */
  async function verifierPret(){
    if(!FB.ok || window.DISTRIVIA_PREPROD || !("serviceWorker" in navigator) || !window.caches) return;
    try{
      if(navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(()=>{});   // demande au navigateur de ne pas effacer les ventes gardées
      const page = await caches.match("index.html"), code = await caches.match("terrain/terrain.js"), libs = [];
      for(const k of await caches.keys()) if(/bibliotheques/.test(k)) (await (await caches.open(k)).keys()).forEach(r => libs.push(r.url));
      const ok = !!(page && code && navigator.serviceWorker.controller && ["app","auth","firestore"].every(n => libs.some(u => u.includes("firebase-"+n+"-compat"))) && accesLire(staffAuth.user.uid));
      const t = ok ? "ok" : "non"; if(t!==pretTxt){ pretTxt = t; const z = document.getElementById("tr-pret"); if(z) z.innerHTML = pretHTML(); }
    }catch(e){ console.warn("terrain :", e); }
  }
  const pretHTML = () => pretTxt==="ok" ? `${ico("ok")} Ce téléphone peut s'ouvrir et vendre sans réseau.` : pretTxt==="non" && !hors() ? `Avant de partir : rechargez la page une fois avec du réseau, pour préparer ce téléphone.` : "";

  /* ---------- brouillon, par personne ---------- */
  const cle = () => "distrivia-terrain-"+(window.DISTRIVIA_TENANT||"")+(window.DISTRIVIA_PREPROD?"pre":"")+"-"+((me()&&me().id)||"");
  function garder(){
    if(!E.d || !E.d.lines.length) return oublier();
    try{ localStorage.setItem(cle(), JSON.stringify({ at:now(), cid:E.cid, cuid:E.cuid, d:E.d, units:E.d.lines.map(l => unitOf(lineProd(l))) })); }catch(e){}
  }
  function oublier(){ try{ localStorage.removeItem(cle()); }catch(e){} }
  function garde(){
    let x = null; try{ x = JSON.parse(localStorage.getItem(cle())||"null"); }catch(e){}
    if(!x || !x.d || !Array.isArray(x.d.lines)) return null;
    const c = leClient(x); if(!c) return null; const n = x.d.lines.length;
    x.d.lines = x.d.lines.filter((l, i) => { const p = lineProd(l); return p && p.active!==false && unitOf(p)===x.units[i] && (!l.pack || (packOf(p,l.pack.id)||{}).size===l.pack.size) && +l.qty>0; });
    if(!x.d.lines.length) return null; x.perdu = n-x.d.lines.length; x.c = c; return x;
  }

  /* ---------- clients ---------- */
  const leClient = x => (x.cuid && S.clients.find(c => c.uid===x.cuid)) || (x.cuid ? null : S.clients.find(c => c.id===x.cid)) || null;
  function client(){ const c = leClient(E); if(c){ E.cid = c.id; if(E.d) E.d.clientId = c.id; } return c; }
  const choisir = c => { E.cid = c.id; E.cuid = c.uid||null; };
  const derniereVisite = c => (c.visites||[]).slice(-1)[0]||null;
  /* rythme d'un client : écart médian entre ses commandes, à partir de trois dates */
  function suivi(){
    const D = new Map(); S.orders.forEach(o => { if(o.status!=="cancelled"){ const d = String(o.date).slice(0,10); if(!D.has(o.clientId)) D.set(o.clientId, new Set()); D.get(o.clientId).add(d); } });
    return c => {
      const L = [...(D.get(c.id)||[])].sort(), der = L[L.length-1]||"", v = derniereVisite(c), vu = v ? v.ts.slice(0,10) : "";
      const r = { der, vu, contact:der>vu?der:vu, pourquoi:"", rang:0 };
      if(v && v.repasser && v.repasser<=today() && !(der>vu)){ r.rang = 2; r.pourquoi = v.repasser===today() ? "À revoir aujourd'hui" : "À revoir depuis le "+frDate(v.repasser); }
      else if(L.length>=3 && r.contact!==today() && !(v && v.repasser>today() && vu>=der)){
        const g = L.slice(1).map((d, i) => (new Date(d)-new Date(L[i]))/864e5).sort((a, b) => a-b), m = g[Math.floor(g.length/2)], n = jours(der);
        if(n>=m && n<=m*4+7 && !(vu>der && jours(vu)<m/2)){ r.rang = 1; r.pourquoi = "Commande d'habitude tous les "+pl(Math.round(m),"jour"); }
      }
      return r;
    };
  }
  const zones = () => { const m = {}; S.clients.forEach(c => { const z = String(c.zone||"").trim(); if(z && !c.walkin) m[z] = (m[z]||0)+1; }); return Object.keys(m).sort((a, b) => m[b]-m[a]||a.localeCompare(b,"fr")); };
  function liste(){
    const q = normName(E.q), dg = E.q.replace(/\D/g,""), s = suivi();
    return S.clients.filter(c => !c.walkin && (!E.zone || String(c.zone||"").trim()===E.zone) && (!q || q.split(" ").every(w => normName([c.name,c.matricule,c.zone].join(" ")).includes(w)) || (dg.length>=3 && (String(c.dial||"")+(c.local||c.phone||"")).replace(/\D/g,"").includes(dg))))
      .map(c => ({ c, s:s(c) })).sort((a, b) => b.s.rang-a.s.rang || b.s.contact.localeCompare(a.s.contact) || String(a.c.name).localeCompare(String(b.c.name),"fr"));
  }
  const mesVentes = () => S.orders.filter(o => o.terrain && o.createdBy===me().name && (o.date===today() || !envoyee(o))).sort((a, b) => String(b.terrain.at).localeCompare(String(a.terrain.at)));
  /* une autre vente a pris la marchandise entre-temps : dit au vendeur, qui prévient le client ou corrige */
  function manque(o){
    if(o.status==="cancelled" || o.delivered) return "";
    const q = {}; o.lines.forEach(l => { q[l.productId] = (q[l.productId]||0)+(+l.qty||0); });
    return Object.keys(q).map(id => { const p = S.products.find(p => p.id===+id), m = p ? Math.min(q[id], -availableQty(p)) : 0; return m>0 ? p.name+" (il manque "+vtStockTxt(p,m)+")" : ""; }).filter(Boolean).join(", ");
  }

  /* ---------- écran 1 : clients à voir ---------- */
  function vListe(){
    const L = liste(), Z = zones(), V = mesVentes(), g = garde(), aVoir = L.filter(x => x.s.rang).length;
    const ligne = ({ c, s }) => { const due = clientOpenDue(c);
      return `<button class="tr-cl" data-tr="client" data-id="${c.id}"><span class="vt-ava" aria-hidden="true">${esc((c.name||"?").trim().charAt(0).toUpperCase())}</span><span><b>${esc(c.name)}</b><small>${esc([c.zone, s.der?"dernière commande "+(relDays(s.der)||"le "+frDate(s.der)):"jamais commandé"].filter(Boolean).join(" · "))}</small>${s.pourquoi?`<small class="tr-pq">${esc(s.pourquoi)}</small>`:""}</span>${due>0?`<em>doit ${fmt(due)}</em>`:""}</button>`; };
    const A = L.slice(0, E.lim), i = A.findIndex(x => !x.s.rang), t = E.q ? "" : aVoir ? `<h3>À voir en priorité <span>${aVoir}</span></h3>` : "";
    return `${g?`<div class="panel tr-rep"><div><b>Commande en cours : ${esc(g.c.name)}</b><small>${pl(g.d.lines.length,"article")} · ${fmt(quoteTotal(g.d))}</small></div><button class="btn" data-tr="reprendre">Reprendre</button><button class="btn ghost" data-tr="effacer">Effacer</button></div>`:""}
    <div class="panel tr-l"><div class="tr-ch"><div class="c2-search">${mIco("search")}<input id="tr-q" type="search" enterkeyhint="search" autocomplete="off" aria-label="Chercher un client" placeholder="Nom ou quartier" value="${esc(E.q)}"></div>${vtCanClient()?`<button class="btn ghost" data-tr="neuf">+ Client</button>`:""}</div>
      ${Z.length>1?`<div class="tr-ps" id="tr-zones" role="group" aria-label="Quartier">${["",...Z].map(z => `<button class="vt-chip ${E.zone===z?"on":""}" aria-pressed="${E.zone===z}" data-tr="zone" data-v="${esc(z)}">${esc(z||"Tous les quartiers")}</button>`).join("")}</div>`:""}
      <div id="tr-liste">${A.length ? t+A.map((x, k) => (k===i && k>0 && !E.q ? `<h3>Autres clients</h3>` : "")+ligne(x)).join("") : `<p class="tr-vide">Aucun client ne correspond.${vtCanClient()?` <button class="vt-link" data-tr="neuf">Ajouter ce client</button>`:""}</p>`}
      ${L.length>A.length?`<button class="btn ghost tr-large" data-tr="plus">Afficher plus (${L.length-A.length})</button>`:""}</div></div>
    <div class="panel tr-l"><h3>Mes ventes du jour ${V.length?`<span>${V.length} · ${fmt(V.reduce((a, o) => a+orderTotal(o), 0))}</span>`:""}</h3>${V.length?V.map(venteHTML).join(""):`<p class="tr-vide">Vos commandes prises sur le terrain s'affichent ici, avec leur envoi au bureau.</p>`}</div>
    <p class="tr-pret" id="tr-pret">${pretHTML()}</p>`;
  }
  function venteHTML(o){
    const e = envoyee(o), m = e ? manque(o) : "";
    return `<a class="tr-v" href="${recordHref("order",o.id)}"><span><b>${esc(clientName(o.clientId))}</b><small>${pl(o.lines.length,"article")} · ${fmt(orderTotal(o))}</small>${m?`<small class="vt-ko">À vérifier : ${esc(m)}</small>`:""}</span><em class="${e?"ok":"att"}">${e?esc(o.num):"Sur ce téléphone"}</em></a>`;
  }

  /* ---------- écran 2 : chez le client ---------- */
  function vClient(){
    const c = client(), V = vtOrdersOf(c.id), due = clientOpenDue(c), od = clientOverdue(c), wa = waDigits(c), v = derniereVisite(c), lim = +c.creditLimit||0, f = E.visite;
    return `<div class="panel"><div class="vt-card"><span class="vt-ava" aria-hidden="true">${esc((c.name||"?").trim().charAt(0).toUpperCase())}</span><div><h2>${esc(c.name)}</h2><span class="muted">${esc([fullPhone(c),c.zone].filter(Boolean).join(" · ")||"Aucune coordonnée")}</span></div></div>
      <div class="vt-tags"><span class="vt-tag">${esc(clientTariffLabel(c))}</span>${due>0?`<span class="vt-tag">Doit ${fmt(due)}</span>`:""}${od.length?`<span class="vt-tag ko">${pl(od.length,"impayé")} en retard</span>`:""}${lim?`<span class="vt-tag ${due>=lim?"ko":""}">Limite de crédit ${fmt(lim)}</span>`:""}</div>
      <button class="btn tr-large" data-tr="vendre">Prendre la commande</button>
      ${V[0]?`<button class="btn ghost tr-large" data-tr="refaire">Reprendre la dernière : ${frDate(V[0].date)}, ${fmt(orderTotal(V[0]))}</button>`:""}
      ${wa.length>=9?`<div class="tr-2"><a class="btn ghost" href="tel:+${esc(wa)}">Appeler</a><a class="btn ghost" href="https://wa.me/${esc(wa)}" target="_blank" rel="noopener">WhatsApp</a></div>`:""}</div>
    <div class="panel">${f?`<h3>Pas de commande aujourd'hui</h3><div class="vt-chips" role="group" aria-label="Raison">${MOTIFS.map(m => `<button class="vt-chip ${f.motif===m?"on":""}" aria-pressed="${f.motif===m}" data-tr="motif" data-v="${esc(m)}">${esc(m)}</button>`).join("")}</div>
      <label for="tr-vnote">Note, facultative</label><input id="tr-vnote" value="${esc(f.note)}" maxlength="200" autocomplete="off" placeholder="Ex. veut des gobelets 33 cl">
      <label>Repasser</label><div class="vt-chips" role="group" aria-label="Repasser">${[["","Sans date"],[1,"Demain"],[7,"Dans 7 jours"],[15,"Dans 15 jours"]].map(([n, t]) => `<button class="vt-chip ${f.dans===n?"on":""}" aria-pressed="${f.dans===n}" data-tr="dans" data-v="${n}">${t}</button>`).join("")}</div>
      <div class="tr-2"><button class="btn" data-tr="visite-ok" ${f.motif?"":"disabled"}>Enregistrer la visite</button><button class="btn ghost" data-tr="visite-non">Annuler</button></div>`
      :`<button class="btn ghost tr-large" data-tr="visite" style="margin:0">Pas de commande aujourd'hui</button>${v?`<p class="muted tr-der">${visites(c)}</p>`:""}`}</div>
    ${V.length?`<div class="panel tr-l"><h3>Ses dernières commandes</h3>${V.slice(0,4).map(o => `<div class="tr-v"><span><b>${frDate(o.date)}</b><small>${esc(o.lines.slice(0,3).map(lineTxt).join(", "))}${o.lines.length>3?"…":""}</small></span><em>${fmt(orderTotal(o))}</em></div>`).join("")}</div>`:""}`;
  }
  function vNeuf(){
    const n = E.neuf, l = normPhone(n.dial, n.local), x = l.length>=6 ? S.clients.find(c => c.dial===n.dial && normPhone(c.dial,c.local)===l) : null;
    return `<div class="panel tr-f"><h2>Nouveau client</h2>
      <label for="tn-name">Nom</label><input id="tn-name" value="${esc(n.name)}" autocomplete="off" placeholder="Ex. Restaurant Teranga">
      <label for="tn-local">Téléphone</label><div class="tr-tel"><select id="tn-dial" aria-label="Code pays">${COUNTRY_CODES.map(([v]) => `<option ${v===n.dial?"selected":""}>${esc(v)}</option>`).join("")}</select><input id="tn-local" type="tel" inputmode="tel" value="${esc(n.local)}" autocomplete="off" placeholder="77 123 45 67"></div>
      <div id="tn-dup">${x?`<p class="vt-warn">Ce numéro est celui de ${esc(x.name)}. <button class="vt-link" data-tr="client" data-id="${x.id}">Choisir ce client</button></p>`:""}</div>
      <label for="tn-zone">Quartier</label><input id="tn-zone" list="tn-zl" value="${esc(n.zone)}" autocomplete="off" placeholder="Ex. Pikine"><datalist id="tn-zl">${zones().map(z => `<option value="${esc(z)}">`).join("")}</datalist>
      <label for="tn-type">Type</label><select id="tn-type">${CLIENT_TYPES.map(t => `<option ${t===n.type?"selected":""}>${esc(t)}</option>`).join("")}</select>
      <button class="btn tr-large" data-tr="neuf-ok">Ajouter et continuer</button></div>`;
  }

  /* ---------- écran 3 : articles ---------- */
  const besoin = (pid) => E.d.lines.reduce((a, l) => a+(l.productId===pid ? +l.qty||0 : 0), 0);
  const ligneDe = (p, k) => E.d.lines.find(l => l.productId===p.id && samePack(l, k));
  const formats = p => { const d = defPackOf(p), A = [null, ...packsOf(p)]; return d ? [d, ...A.filter(k => k!==d)] : A; };
  function articles(){
    const w = normName(E.q).split(" ").filter(Boolean), h = new Map(), V = vtOrdersOf(E.cid).slice(0,20);
    V.forEach(o => new Set(o.lines.map(l => l.productId)).forEach(id => h.set(id, (h.get(id)||0)+1)));
    let L = sellable(); const nom = (a, b) => String(a.name).localeCompare(String(b.name),"fr");
    if(w.length) L = L.filter(p => { const t = normName([p.name,p.sku,p.brand,p.family,p.barcode].concat(packsOf(p).map(k => k.name)).join(" ")); return w.every(x => t.includes(x)); });
    else if(E.fam==="*") L = L.filter(p => h.has(p.id) || besoin(p.id)); else if(E.fam) L = L.filter(p => p.family===E.fam);
    const vide = p => availableQty(p)<=0 && !besoin(p.id) ? 1 : 0;
    return L.sort((a, b) => vide(a)-vide(b) || (h.get(b.id)||0)-(h.get(a.id)||0) || nom(a, b));
  }
  const pas = (p, k, l) => `<div class="vt-qty"><button data-tr="moins" data-k="${p.id}|${k?esc(k.id):""}" aria-label="Un de moins : ${esc(fmtName(p,k))}">−</button><input id="tq-${p.id}-${k?esc(k.id):""}" type="number" inputmode="numeric" min="0" value="${l?lineN(l):""}" placeholder="0" data-trq="${p.id}|${k?esc(k.id):""}" aria-label="Quantité : ${esc(fmtName(p,k))}"><button data-tr="plusun" data-k="${p.id}|${k?esc(k.id):""}" aria-label="Un de plus : ${esc(fmtName(p,k))}">+</button></div>`;
  function noteStock(p){ const av = Math.max(0, availableQty(p)), n = besoin(p.id);
    return n>av ? `<span class="vt-ko">${av>0?"Seulement "+esc(vtStockTxt(p,av))+" en stock":"Rupture de stock"}</span>` : av>0 ? esc(vtStockTxt(p,av))+" en stock" : `<span class="vt-ko">Rupture de stock</span>`; }
  function vVente(){
    const c = client(), hab = vtOrdersOf(c.id).length>0, fam = [...new Set(sellable().map(p => p.family).filter(Boolean))].sort((a, b) => a.localeCompare(b,"fr"));
    return `<div class="tr-tete"><h2>${esc(c.name)}</h2><span class="muted">${esc(clientTariffLabel(c))}</span></div>
    <div class="panel tr-l"><div class="tr-ch"><div class="c2-search">${mIco("search")}<input id="tr-q" type="search" enterkeyhint="search" autocomplete="off" aria-label="Chercher un produit" placeholder="Chercher un produit" value="${esc(E.q)}"></div></div>
      <div class="tr-ps" id="tr-fams" role="group" aria-label="Famille">${[...(hab?[["*","Ses habitudes"]]:[]),["","Tout"],...fam.map(f => [f,f])].map(([v, t]) => `<button class="vt-chip ${E.fam===v&&!E.q?"on":""}" aria-pressed="${E.fam===v&&!E.q}" data-tr="fam" data-v="${esc(v)}">${esc(t)}</button>`).join("")}</div>
      <div id="tr-liste">${artHTML()}</div></div>${barre("Vérifier", "verif")}`;
  }
  function artHTML(){
    const c = client(), L = articles(), A = L.slice(0, E.lim);
    return (A.length ? A.map(p => `<div class="tr-art" data-p="${p.id}"><div class="tr-an"><b>${esc(p.name)}</b><small class="tr-st">${noteStock(p)}</small></div>${formats(p).map(k => { const l = ligneDe(p, k);
      return `<div class="tr-fo ${l?"on":""}" data-f="${p.id}|${k?esc(k.id):""}"><span><b>${fmtU(l?lineUP(l):priceFor(p,c,k,1).price)}</b><small>${esc(k?k.name:unitOf(p))}</small></span>${pas(p, k, l)}</div>`; }).join("")}</div>`).join("") : `<p class="tr-vide">Aucun produit ne correspond.</p>`)
      + (L.length>A.length?`<button class="btn ghost tr-large" data-tr="plus">Afficher plus (${L.length-A.length})</button>`:"");
  }
  const barreIn = () => `<b>${fmt(quoteTotal(E.d))}</b><small>${pl(E.d.lines.length,"article")}</small>`;
  const barre = (t, a) => `<div class="tr-bar"><div id="tr-tot">${barreIn()}</div><button class="btn" id="tr-go" data-tr="${a}" ${E.d.lines.length?"":"disabled"}>${t}</button></div>`;
  /* après un + ou une frappe : seulement ce produit et le total ; le champ où l'on écrit n'est jamais remplacé */
  function touche(p){
    const r = document.querySelector(`#tr-liste [data-p="${p.id}"]`), a = document.activeElement;
    if(r){ r.querySelector(".tr-st").innerHTML = noteStock(p); formats(p).forEach(k => { const f = [...r.querySelectorAll("[data-f]")].find(x => x.dataset.f===p.id+"|"+(k?k.id:"")), l = ligneDe(p, k); if(!f) return;
      f.classList.toggle("on", !!l); f.querySelector("b").innerHTML = fmtU(l?lineUP(l):priceFor(p,client(),k,1).price); const i = f.querySelector("input"); if(i!==a) i.value = l?lineN(l):""; }); }
    total();
  }
  function total(){ const t = el("tr-tot"); if(t) t.innerHTML = barreIn(); const g = el("tr-go"); if(g) g.disabled = !E.d.lines.length; garder(); }
  function quantite(p, k, n){
    const c = client(), l = ligneDe(p, k); n = Math.max(0, Math.round(+n||0));
    if(!n){ if(l) E.d.lines.splice(E.d.lines.indexOf(l), 1); } else if(l) setLineN(l, n, c); else addToLines(E.d.lines, p, c, k, n);
  }

  /* ---------- écran 4 : vérifier avec le client ---------- */
  function vVerif(){
    const c = client(), d = E.d;
    return `<div class="tr-tete"><h2>Vérifier avec le client</h2><span class="muted">${esc(c.name)}</span></div>
    <div class="panel tr-l" id="tr-lignes">${d.lines.map(ligneHTML).join("")}<button class="vt-link" data-tr="ajouter">+ Ajouter un article</button></div>
    <div class="panel tr-f"><label>Paiement</label><div class="seg tr-seg" role="group" aria-label="Paiement"><button class="${d.payMode!=="credit"?"on":""}" aria-pressed="${d.payMode!=="credit"}" data-tr="pay" data-v="comptant">Comptant</button><button class="${d.payMode==="credit"?"on":""}" aria-pressed="${d.payMode==="credit"}" data-tr="pay" data-v="credit">Crédit</button></div>
      ${d.payMode==="credit"?`<label for="tr-due">Échéance, 3 mois au plus</label><input id="tr-due" type="date" value="${esc(d.dueDate||"")}" min="${today()}"><div class="vt-chips">${[15,30,60].map(n => `<button class="vt-chip ${d.dueDate===vtPlus(n)?"on":""}" data-tr="due" data-v="${n}">${n} jours</button>`).join("")}</div>`:""}
      <label for="tr-note">Consigne pour la livraison, facultative</label><input id="tr-note" value="${esc(d.note||"")}" maxlength="200" autocomplete="off" placeholder="Ex. livrer avant 10 h, demander Awa">
      <div id="tr-bloc">${blocHTML()}</div></div>
    ${barre("Enregistrer", "ok")}`;
  }
  function ligneHTML(l, i){
    const p = lineProd(l);
    return `<div class="tr-li" data-i="${i}"><div class="tr-an"><b>${esc(lineName(l))}</b><small>${esc(linePk(l)?l.pack.name:unitOf(p))}</small></div><button class="del" data-tr="retirer" data-v="${i}" aria-label="Retirer ${esc(lineName(l))}">✕</button>
      ${pas(p, l.pack||null, l)}<div class="tr-pu"><input type="number" inputmode="decimal" min="0" step="any" id="tp-${i}" value="${lineUP(l)}" data-trp="${i}" aria-label="Prix unitaire de ${esc(lineName(l))}"></div><b class="tr-mt">${fmt(lineAmt(l))}</b><small class="tr-no">${noteLigne(l)}</small></div>`;
  }
  function noteLigne(l){
    const p = lineProd(l), c = client(), av = Math.max(0, availableQty(p)), s = lineSize(l), fit = Math.floor((av-besoin(p.id)+l.qty)/s), out = [], r = priceFor(p, c, l.pack, l.qty/s, l.promo);
    if(besoin(p.id)>av) out.push(`<span class="vt-ko">Stock insuffisant : ${esc(vtStockTxt(p,av))}.</span>${fit>0?` <button class="vt-link" data-tr="ajuster" data-v="${E.d.lines.indexOf(l)}|${fit}">Mettre ${qn(fit)}</button>`:""}`);
    if(!vtAuto(l, c)) out.push(`Prix saisi à la main. <button class="vt-link" data-tr="tarif" data-v="${E.d.lines.indexOf(l)}">Remettre ${fmtU(r.price)}</button>`);
    if(voitChiffre("cout") && +p.cost>0 && +l.price<+p.cost) out.push(`<span class="vt-warn">Sous le coût d'achat (${fmtU(p.cost*s)}).</span>`);
    return out.join(" ");
  }
  function blocHTML(){ const m = E.d.payMode==="credit" ? creditCheck(client(), quoteTotal(E.d), null) : null; return m ? `<div class="vt-msg">${esc(m)}${isAdmin()?" Votre accord sera demandé.":" Seul un administrateur peut autoriser : proposez le comptant."}</div>` : ""; }
  function toucheLigne(i){
    const l = E.d.lines[i], r = document.querySelector(`.tr-li[data-i="${i}"]`), a = document.activeElement; if(!l || !r) return;
    r.querySelector(".tr-mt").innerHTML = fmt(lineAmt(l)); const q = r.querySelector("[data-trq]"), u = r.querySelector("[data-trp]"); if(q!==a) q.value = lineN(l); if(u!==a) u.value = lineUP(l);
    document.querySelectorAll(".tr-li").forEach(x => { const y = E.d.lines[+x.dataset.i]; if(y) x.querySelector(".tr-no").innerHTML = noteLigne(y); });
    el("tr-bloc").innerHTML = blocHTML(); total();
  }

  /* ---------- écran 5 : suite ---------- */
  function vFini(){
    const o = S.orders.find(o => o.uid===E.fini); if(!o) return vListe(); const e = envoyee(o), wa = waOrderURL(o, !e), m = e ? manque(o) : "";
    return `<div class="panel tr-fini ${e?"ok":"att"}" role="status"><span class="tr-rond">${ico(e?"ok":"tele")}</span><h2>${e?"Commande "+esc(o.num)+" envoyée":"Commande gardée sur ce téléphone"}</h2>
      <p>${e?"Le bureau la voit déjà dans « À livrer »." : hors() ? "Elle partira toute seule au retour du réseau, même si vous fermez l'application entre-temps : il suffira de la rouvrir. Son numéro sera donné à ce moment-là." : "Envoi en cours."}</p>
      ${m?`<p class="vt-ko">À vérifier : ${esc(m)}. Une autre vente est passée avant.</p>`:""}
      <div class="tr-rec"><div><span>${esc(clientName(o.clientId))}</span><b>${fmt(orderTotal(o))}</b></div>${o.lines.map(l => `<div><span>${esc(lineTxt(l))}</span><span>${fmt(lineAmt(l))}</span></div>`).join("")}<div><span>${o.payMode==="credit"?"Crédit, échéance "+frDate(o.dueDate):"Comptant"}</span></div></div>
      <button class="btn tr-large" data-tr="suivant">Client suivant</button>${wa?`<a class="btn ghost tr-large" href="${esc(wa)}" target="_blank" rel="noopener">Envoyer le récapitulatif par WhatsApp</a>`:""}</div>`;
  }

  /* ---------- dessin ---------- */
  const corps = () => {
    if(["client","vente","verif"].includes(E.ecran) && !client()){ E.ecran = "liste"; E.d = null; }
    if(E.ecran==="vente" && !E.d || E.ecran==="verif" && !(E.d && E.d.lines.length)) E.ecran = E.d ? "vente" : "client";
    return ({ liste:vListe, client:vClient, neuf:vNeuf, vente:vVente, verif:vVerif, fini:vFini })[E.ecran]();
  };
  const html = () => `<div class="${bandeCl()}" id="tr-net" role="status">${bandeHTML()}</div>${corps()}`;
  function vue(){
    if(!E || compte!==session.userId){ E = vierge(); compte = session.userId; foyer = null; attente = aEnvoyer().n; }
    return `<div id="tr-zone" class="tr">${html()}</div>`;
  }
  function maj(haut){
    const z = document.getElementById("tr-zone"); if(!z) return; const x = [...z.querySelectorAll(".tr-ps")].map(b => [b.id, b.scrollLeft]);
    if(haut) foyer = null; z.innerHTML = html(); x.forEach(([i, l]) => { const b = document.getElementById(i); if(b && !haut) b.scrollLeft = l; }); rendreFoyer(); if(haut) window.scrollTo(0,0);
  }
  /* une mise à jour venue du bureau redessine l'écran : le champ en cours de frappe retrouve son curseur */
  function rendreFoyer(){
    if(!foyer || (document.activeElement && document.activeElement!==document.body)) return; const f = document.getElementById(foyer.id); if(!f){ foyer = null; return; }
    const { v, a, b } = foyer; if(v!=null && f.value!==v && f.type==="number") f.value = v;       // focus() réécrit « foyer »
    f.focus({ preventScroll:true }); try{ if(f.type!=="number" && a!=null) f.setSelectionRange(a, b); }catch(e){} noterFoyer(f);
  }
  const noterFoyer = t => { if(!t.id) return; foyer = { id:t.id, v:t.value, a:null, b:null }; try{ foyer.a = t.selectionStart; foyer.b = t.selectionEnd; }catch(e){} };
  const aller = (e) => { E.ecran = e; E.q = ""; E.lim = PAGE; maj(true); };

  function brancher(){
    const z = document.getElementById("tr-zone"); if(!z) return;
    z.onclick = e => { const t = e.target.closest("[data-tr]"); if(t && !t.disabled) agir(t.dataset.tr, t); };
    z.oninput = e => saisir(e.target); z.onchange = e => saisir(e.target, true);
    z.addEventListener("focusin", e => { if(e.target.matches("input")){ noterFoyer(e.target); if(e.target.type==="number") e.target.select(); } });
    z.addEventListener("focusout", e => { const t = e.target; setTimeout(()=>{ if(t.isConnected && document.activeElement!==t && foyer && foyer.id===t.id) foyer = null; }, 0); });
    z.onkeydown = e => { if(e.key==="Enter" && e.target.matches("input")){ e.preventDefault(); if(E.ecran==="neuf") creerClient(); else e.target.blur(); } };
    rendreFoyer(); verifierPret();
  }
  function saisir(t, fin){
    if(!fin) noterFoyer(t); const s = t.dataset;
    if(t.id==="tr-q"){ if(E.q===t.value) return; E.q = t.value; E.lim = PAGE; const b = el("tr-liste"); if(E.ecran==="vente") b.innerHTML = artHTML(); else { const x = document.createElement("div"); x.innerHTML = vListe(); b.innerHTML = x.querySelector("#tr-liste").innerHTML; } return; }
    if(t.id==="tr-vnote"){ E.visite.note = t.value; return; }
    if(t.id==="tr-note"){ E.d.note = t.value; return garder(); }
    if(t.id==="tr-due"){ E.d.dueDate = t.value; return garder(); }
    if(t.id.startsWith("tn-")){ E.neuf[t.id.slice(3)] = t.value; if(t.id==="tn-local"||t.id==="tn-dial"){ const x = document.createElement("div"); x.innerHTML = vNeuf(); el("tn-dup").innerHTML = x.querySelector("#tn-dup").innerHTML; } return; }
    if(s.trq!=null){
      const [p, k] = produit(s.trq); if(!p) return;
      if(E.ecran==="verif"){ const l = ligneDe(p, k), i = E.d.lines.indexOf(l); if(!l) return; if(+t.value>=1) setLineN(l, Math.round(+t.value), client()); if(fin) t.value = lineN(l); return toucheLigne(i); }
      quantite(p, k, t.value); if(fin && !+t.value) t.value = ""; return touche(p);
    }
    if(s.trp!=null){ const l = E.d.lines[+s.trp], v = parseFloat(String(t.value).replace(",",".")); if(!l) return; if(v>=0) setLineUP(l, v); if(fin) t.value = lineUP(l); toucheLigne(+s.trp); }
  }
  const produit = v => { const [id, kid] = v.split("|"), p = S.products.find(p => p.id===+id); return [p, p && kid ? packOf(p, kid) || (E.d.lines.find(l => l.productId===p.id && l.pack && l.pack.id===kid)||{}).pack || null : null]; };
  const fraiche = () => ({ clientId:E.cid, date:today(), lines:[], tvaApplicable:true, payMode:"comptant", dueDate:"", note:"" });

  function agir(a, t){
    const v = t.dataset.v;
    if(a==="envoyer"){ _retryDelay = 5000; save().then(reseau); toast("Envoi demandé"); return; }
    if(a==="plus"){ E.lim += PAGE; return maj(); }
    if(a==="zone"){ E.zone = v; E.lim = PAGE; return maj(); }
    if(a==="client"){ const c = S.clients.find(c => c.id===+t.dataset.id); if(!c) return; choisir(c); E.d = null; E.visite = null; return aller("client"); }
    if(a==="neuf"){ const q = E.q.trim(), tel = /^[\d\s+().-]{6,}$/.test(q); E.neuf = { name:tel?"":q, dial:"+221", local:tel?q.replace(/^\+?221/,"").trim():"", zone:E.zone, type:CLIENT_TYPES[0] }; return aller("neuf"); }
    if(a==="neuf-ok") return creerClient();
    if(a==="reprendre"){ const g = garde(); if(!g) return maj(); choisir(g.c); E.d = Object.assign(g.d, { clientId:g.c.id, date:today() }); E.fam = ""; if(g.perdu) toast(pl(g.perdu,"article")+" ne se vend plus : retiré"); return aller("verif"); }
    if(a==="effacer") return confirmAction({ title:"Effacer cette commande en cours ?", message:"Elle n'a pas été enregistrée.", okLabel:"Effacer", danger:true }, ()=>{ oublier(); maj(); });
    if(a==="vendre"||a==="refaire") return demarrer(a==="refaire");
    if(a==="visite"){ E.visite = { motif:"", note:"", dans:"" }; return maj(); }
    if(a==="visite-non"){ E.visite = null; return maj(); }
    if(a==="motif"){ E.visite.motif = v; return maj(); }
    if(a==="dans"){ E.visite.dans = v===""?"":+v; return maj(); }
    if(a==="visite-ok") return noterVisite();
    if(a==="fam"){ E.fam = v; E.q = ""; E.lim = PAGE; return maj(); }
    if(a==="plusun"||a==="moins"){ const [p, k] = produit(t.dataset.k); if(!p) return; const l = ligneDe(p, k), n = (l?lineN(l):0)+(a==="moins"?-1:1);
      if(E.ecran==="verif"){ if(l && n>=1){ setLineN(l, n, client()); toucheLigne(E.d.lines.indexOf(l)); } return; }
      quantite(p, k, n); return touche(p); }
    if(a==="verif") return aller("verif");
    if(a==="ajouter"){ E.fam = ""; garder(); return aller("vente"); }
    if(a==="retirer"){ E.d.lines.splice(+v,1); garder(); return E.d.lines.length ? maj() : aller("vente"); }
    if(a==="ajuster"){ const [i, n] = v.split("|").map(Number); setLineN(E.d.lines[i], n, client()); garder(); return maj(); }
    if(a==="tarif"){ const l = E.d.lines[+v]; setLineUP(l, priceFor(lineProd(l), client(), l.pack, l.qty/lineSize(l), l.promo).price); garder(); return maj(); }
    if(a==="pay"){ E.d.payMode = v; if(v==="credit" && !E.d.dueDate){ const c = client(); E.d.dueDate = vtPlus(Math.min(90, +c.payTerms>0?+c.payTerms:30)); } garder(); return maj(); }
    if(a==="due"){ E.d.dueDate = vtPlus(+v); garder(); return maj(); }
    if(a==="ok") return enregistrer();
    if(a==="suivant"){ E.cid = E.cuid = E.d = E.fini = null; return aller("liste"); }
  }
  function demarrer(refaire){
    const c = client(), g = garde(), go = ()=>{
      E.d = fraiche(); E.fam = vtOrdersOf(c.id).length ? "*" : "";
      if(refaire){ const r = vtCopyLines(vtOrdersOf(c.id)[0].lines, c); if(!r.lines.length) return toast("Ces articles ne sont plus en vente."); E.d.lines = r.lines; garder(); if(r.lost) toast(pl(r.lost,"article")+" ne se vend plus : retiré"); return aller("verif"); }
      aller("vente"); };
    if(!g) return go();
    if(g.c===c && !refaire){ E.d = Object.assign(g.d, { clientId:c.id, date:today() }); E.fam = ""; return aller("vente"); }
    confirmAction({ title:"Remplacer la commande en cours ?", okLabel:"Remplacer", message:`<b>${esc(g.c.name)}</b>, ${pl(g.d.lines.length,"article")}, ${fmt(quoteTotal(g.d))} : elle n'est pas enregistrée et sera effacée.` }, ()=>{ oublier(); go(); });
  }

  /* ---------- enregistrer : sur l'appareil d'abord, envoi ensuite ---------- */
  async function deposer(){
    const ok = await keepPendingNow(); if(!ok && FB.ok) toast("Attention : ce téléphone n'a pas pu garder la saisie. Ne fermez pas l'application avant l'envoi.");
    attente = aEnvoyer().n; save().then(reseau);
  }
  async function enregistrer(){
    if(occupe || !E.d || !E.d.lines.length) return; occupe = true;
    try{
      const c = client(), d = E.d, ctl = venteControle(d, null); if(ctl.ko) return toast(ctl.ko);
      if(ctl.credit){ if(!isAdmin()) return toast(ctl.credit+" Seul un administrateur peut autoriser."); if(!confirm(ctl.credit+"\n\nAutoriser quand même cette vente à crédit ? (tracé dans le journal)")) return; log("Dépassement de crédit autorisé par "+me().name+" — "+ctl.credit); }
      const o = venteCreer(Object.assign({}, d, { clientId:c.id, lines:d.lines.map(l => ({ ...l })) }), ctl.dueDate, Object.assign({ terrain:{ at:new Date().toISOString(), hors:hors() } }, String(d.note||"").trim() ? { note:String(d.note).trim() } : {}));
      oublier(); E.d = null; E.fini = o.uid; await deposer(); aller("fini");
    } finally { occupe = false; }
  }
  async function noterVisite(){
    const c = client(), f = E.visite; if(!c || !f || !f.motif || occupe) return; occupe = true;
    try{
      const v = { id:uidNeuf(), ts:now(), by:me().name, motif:f.motif, note:f.note.trim(), repasser:f.dans===""?"":vtPlus(f.dans) };
      c.visites = (c.visites||[]).concat([v]).slice(-40); log("Visite sans commande : "+c.name+" — "+v.motif+(v.repasser?" (repasser le "+frDate(v.repasser)+")":""));
      E.visite = null; await deposer(); aller("liste"); toast("Visite enregistrée");
    } finally { occupe = false; }
  }
  async function creerClient(){
    const n = E.neuf, name = n.name.trim(), local = normPhone(n.dial, n.local); if(occupe) return;
    if(!name) return toast("Nom du client requis"); if(!local) return toast("Le numéro de téléphone est obligatoire"); if(phoneExists(n.dial, local, null)) return toast("Ce numéro est déjà celui d'un client");
    occupe = true;
    try{
      const c = { id:nid(), uid:uidNeuf(), matricule:nextMatricule(), name, type:n.type, zone:n.zone.trim(), dial:n.dial, local, phone:n.dial+" "+local, points:0, created:today(), tier:"detail", remise:0, customPrices:{} };
      S.clients.push(c); log("Client créé : "+name+" (sur le terrain)"); choisir(c); E.neuf = null; E.visite = null; await deposer(); aller("client");
    } finally { occupe = false; }
  }
  /* dernière visite sans commande, pour la fiche client du bureau */
  function visites(c){ const v = derniereVisite(c); return v ? esc(frDate(v.ts)+", "+v.by+" : "+v.motif+(v.note?" — "+v.note:"")+(v.repasser?". Repasser le "+frDate(v.repasser):"")) : "—"; }

  const ouvert = () => tab==="terrain" && !route && !!E && E.ecran!=="liste" && !!document.getElementById("tr-zone");
  function reculer(){
    if(E.ecran==="verif") return aller("vente");
    if(E.ecran==="vente"){ garder(); E.d = null; return aller("client"); }
    if(E.ecran==="client" && E.visite){ E.visite = null; return maj(); }
    E.d = null; E.cid = E.cuid = E.fini = null; aller("liste");
  }
  window.addEventListener("online", reseau); window.addEventListener("offline", reseau);
  return { vue, brancher, ouvert, reculer, reseau, visites, aEnvoyer, manque, envoyee };
})();
window.TR = TR;
