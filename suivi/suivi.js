/* ============================================================
   DISTRIVIA Gestion — camion suivi en direct (02/01/2027)
   Le livreur partage sa position pendant SA tournée, page ouverte. L'équipe suit toutes les livraisons sur une carte (onglet « En direct »),
   chaque client voit son heure d'arrivée, puis le camion quand il vient vers lui (Portail, camion/camion.js).
   Documents (règles Firestore v2.7) :
   - livreurs_direct/{uid du livreur} : équipe seulement. { uid, n, tour, la, lo, acc, at, depuis, tr:trace, et:{ commande:heure }, cles:[documents clients ouverts] }
   - portal_camion/{empreinte du jeton de suivi} : un par commande en route, lisible avec ce jeton. { st:"route"|"ici"|"fini"|"arret", av:arrêts avant,
     eta, mg:marge en minutes, at, dest:{ la, lo, sur }, cam:{ la, lo }|null }. « cam » reste vide tant que le camion va chez d'autres clients :
     et jusqu'à 400 m après l'arrêt précédent : personne ne voit où sont livrés les autres. Jamais de nom de livreur ni d'adresse.
   Rien n'est gardé : à la fin de la tournée, les positions sont effacées des deux côtés.
   Position d'un client : c.geo = { adresse simplifiée : { la, lo, s:"client"|"equipe"|"livraison", at } } ; à défaut, le centre de son quartier (approximatif).
   Réglages : S.settings.direct = { on, arret:minutes par arrêt, vis:arrêts avant vous à partir desquels la carte s'ouvre }.
   ============================================================ */
const DIR = (function(){
  "use strict";
  const COL = "livreurs_direct", PUB = "portal_camion", CLE = "distrivia-direct", MIN = 6e4, A = s => esc(String(s==null?"":s)), pl = (n, s) => n+" "+s+(n>1?"s":"");
  const ENVOI = 15e3, REPOS = 6e4, VIEUX = 5*MIN, PERDU = 20*MIN, DUREE = 12*60*MIN;      // un envoi toutes les 15 s au plus en route, 60 s à l'arrêt
  const R = () => Object.assign({ on:false, arret:10, vis:0 }, (S.settings||{}).direct), base = n => firebase.firestore().collection(colPath(n)), uid = () => { const u = firebase.auth && firebase.auth().currentUser; return u ? u.uid : ""; };
  const heure = ms => new Date(ms).toLocaleTimeString("fr-FR", { hour:"2-digit", minute:"2-digit" }).replace(":", " h "), rond = ms => Math.round(ms/(5*MIN))*5*MIN, ilya = ms => { const m = Math.floor(Math.max(0, Date.now()-ms)/MIN); return m<1 ? "à l'instant" : "il y a "+(m<60 ? m+" min" : Math.floor(m/60)+" h"); };
  let P = null, L = [], ecoute = null, sel = "", place = null, occupe = false, msg = "";
  const coupe = (p, n) => +p.toFixed(n||5);

  /* ---------- où est le client ---------- */
  const cleGeo = o => CARTE.sobre(TOUR.adresse(o)).trim().slice(0, 120)||"-";
  function lieu(o){
    const c = clientById(o.clientId)||{}, g = (c.geo||{})[cleGeo(o)]; if(CARTE.ok(g)) return { la:g.la, lo:g.lo, sur:true, s:g.s };
    const q = CARTE.quartier(o.deliveryAddr)||CARTE.quartier(c.address)||CARTE.quartier(c.zone)||CARTE.quartier(TOUR.zone(o).n); return q ? { la:q.la, lo:q.lo, sur:false, q:q.n } : null;
  }
  function poserGeo(o, p, s){
    const c = clientById(o.clientId); if(!c || !CARTE.dedans(p)) return false; const k = cleGeo(o), g = Object.assign({}, c.geo), a = g[k]; if(a && s==="livraison" && a.s!=="livraison") return false;      // un point posé à la main l'emporte
    g[k] = { la:coupe(p.la), lo:coupe(p.lo), s, at:now() }; const K = Object.keys(g); if(K.length>8) delete g[K.filter(x => x!==k).sort((x, y) => String(g[x].at).localeCompare(String(g[y].at)))[0]]; c.geo = g; return true;
  }

  /* ---------- arrêts et heures ---------- */
  /* Un arrêt = les commandes qui se suivent pour un même lieu : même client et même adresse, ou groupe de quartier */
  function arrets(T){
    const out = []; T.flatMap(t => t.reste).forEach(x => { const o = x.o, k = o.grp ? "g"+o.grp.c : o.clientId+"|"+cleGeo(o), d = out[out.length-1]; if(d && d.k===k) d.L.push(o); else out.push({ k, L:[o] }); });
    out.forEach(a => { a.p = a.L.map(lieu).sort((x, y) => (y&&y.sur?1:0)-(x&&x.sur?1:0))[0]||null; }); return out;
  }
  const memo = new Map();
  function jambe(a, b, t){ const k = [a.la, a.lo, b.la, b.lo].map(v => v.toFixed(3)).join()+new Date(t).getUTCHours(); if(!memo.has(k)){ if(memo.size>300) memo.clear(); memo.set(k, CARTE.trajet(a, b, t)); } return memo.get(k); }
  function plan(L, pos, arrivee, t0){
    const arret = R().arret*MIN; let t = t0||Date.now(), de = pos, flou = 0;
    L.forEach((a, i) => { const j = a.p && de ? jambe(de, a.p, t) : null; a.ici = i===0 && !!a.p && a.p.sur && CARTE.metres(pos, a.p)<150; if(a.p && !a.p.sur) flou += 5;
      if(a.ici){ a.eta = t; a.mg = 0; t += Math.max(2*MIN, arret-(t-(arrivee||t))); } else { t += j ? j.s*1e3 : 15*MIN; if(!a.p) flou += 10; a.eta = t; a.mg = Math.min(60, Math.max(5, Math.round((t-(t0||Date.now()))/MIN*.25/5)*5)+flou); t += arret; } if(a.p) de = a.p; });
    return L;
  }

  /* ---------- téléphone du livreur ---------- */
  const miennes = () => TOUR.enCours(true), actif = () => !!P;
  const garde = () => { try{ localStorage.setItem(CLE, JSON.stringify({ u:uid(), depuis:P.depuis, quitte:P.quitte, pub:[...P.pub].map(([id, x]) => [id, x.k]) })); }catch(e){} };
  const ERR = { 1:"La position est refusée. Autorisez-la pour ce site dans les réglages du navigateur, puis réessayez.", 2:"Position introuvable. Activez la localisation du téléphone.", 3:"Le téléphone cherche encore sa position…" };
  async function veille(){ try{ if(P && navigator.wakeLock && document.visibilityState==="visible" && !P.wl){ const w = await navigator.wakeLock.request("screen"); if(!P) return w.release(); P.wl = w; w.addEventListener("release", () => { if(P) P.wl = null; }); } }catch(e){} }
  async function demarrer(reprise){
    if(P || !R().on) return; if(!can("orders_deliver")) return toast("Droit insuffisant"); if(!miennes().length) return reprise ? effacer(reprise) : toast("Aucune livraison en cours à votre nom."); if(!navigator.geolocation) return toast("Cet appareil ne donne pas sa position.");
    P = { depuis:(reprise&&reprise.depuis)||Date.now(), pos:null, dernier:0, envoye:null, pub:new Map(((reprise&&reprise.pub)||[]).map(([id, k]) => [id, { k }])), tr:[], err:"", arr:null, quitte:(reprise&&reprise.quitte)||null, wl:null, attente:false }; msg = ""; peindre();
    try{ await CARTE.charger(); }catch(e){ console.warn("carte:", e); if(P) P.err = "La carte n'a pas pu être chargée. Vérifiez la connexion."; } if(!P) return;
    P.w = navigator.geolocation.watchPosition(g => { if(!P) return; P.err = ""; if(g.coords.accuracy>1500) return; P.pos = { la:g.coords.latitude, lo:g.coords.longitude, acc:Math.round(g.coords.accuracy), at:Date.now() }; envoyer(); }, e => { if(!P) return; P.err = ERR[e.code]||ERR[2]; if(e.code===1) arreter(P.err); else peindre(); }, { enableHighAccuracy:true, maximumAge:10e3, timeout:30e3 });
    P.h = setInterval(() => envoyer(), ENVOI); veille(); garde(); pointsClients();
  }
  /* Points de livraison placés par les clients sur le Portail (portal_clients.geo), lus au départ puis toutes les 5 minutes */
  async function pointsClients(){
    if(!P || !FB.ok) return; P.lu = Date.now(); const O = miennes().flatMap(t => t.reste.map(x => x.o)), M = [...new Set(O.map(o => String((clientById(o.clientId)||{}).email||"").trim().toLowerCase()).filter(Boolean))]; let n = 0;
    try{ for(let i = 0; i<M.length; i += 10){ const s = await base("portal_clients").where("email", "in", M.slice(i, i+10)).get(); s.docs.forEach(d => { const x = d.data(), g = x.geo; if(!CARTE.ok(g)) return;
      const o = (S.orders||[]).find(o => (o.num===g.ref || o.webRef===g.ref) && String((clientById(o.clientId)||{}).email||"").trim().toLowerCase()===String(x.email||"").toLowerCase()); if(!o) return;
      const a = ((clientById(o.clientId)||{}).geo||{})[cleGeo(o)]; if(a && String(a.at).replace(" ", "T")>=String(g.at).slice(0, 19)) return; if(poserGeo(o, g, "client")) n++; }); } if(n){ await save(); envoyer(true); } }catch(e){ console.warn("points clients:", e); }
  }
  async function envoyer(force){
    if(!P) return; if(Date.now()-P.depuis>DUREE) return arreter("Partage arrêté après 12 heures."); if(P.lu && Date.now()-P.lu>5*MIN) pointsClients(); const T = miennes(); if(!T.length) return arreter("Tournée terminée. Votre position n'est plus partagée.");
    if(!P.pos || !CARTE.prete()) return peindre(); if(P.attente){ P.encore = P.encore||force; return; } if(Date.now()-P.pos.at>2*MIN) return peindre();
    const t = Date.now(), B = arrets(T), ids = B.flatMap(a => a.L.map(o => o.id)).join(), bouge = P.envoye ? CARTE.metres(P.envoye, P.pos) : 1e9, change = ids!==P.ids; if(!force && !change && (t-P.dernier<ENVOI-500 || (bouge<40 && t-P.dernier<REPOS))) return peindre();
    P.attente = true; if(change && P.ids) P.quitte = { la:P.pos.la, lo:P.pos.lo };      // arrêt terminé : le client suivant ne doit pas voir d'où part le camion
    try{
      const q = B[0]; if(q.p && q.p.sur && CARTE.metres(P.pos, q.p)<150){ if(!P.arr || P.arr.k!==q.k) P.arr = { k:q.k, t }; } else P.arr = null; plan(B, P.pos, P.arr&&P.arr.t, t); P.B = B; const cam = { la:coupe(P.pos.la), lo:coupe(P.pos.lo) };
      const d = P.tr[P.tr.length-1]; if(!d || CARTE.metres(d, cam)>60){ P.tr.push(cam); if(P.tr.length>240) P.tr = P.tr.filter((x, i) => i%2===0 || i>P.tr.length-20); }
      const b = firebase.firestore().batch(), vis = R().vis, pub = new Map(P.pub), et = {}, loin = !P.quitte || CARTE.metres(P.quitte, P.pos)>400; let n = 1;
      for(let i = 0; i<B.length; i++) for(const o of B[i].L){ const a = B[i]; et[o.id] = Math.round(a.eta); const k = o.trackToken && await invoiceKeyMemo("t", o.trackToken); if(!k) continue; const v = i<=vis && !!a.p && (vis>0 || loin || CARTE.metres(P.pos, a.p)<250), x = P.pub.get(o.id)||{}, st = a.ici ? "ici" : "route";
        if(!force && !v && x.st===st && x.av===i && x.v===v && Math.abs(x.eta-a.eta)<3*MIN && t-x.t<4*MIN) continue;
        b.set(base(PUB).doc(k), { st, av:i, eta:Math.round(a.eta), mg:a.mg, at:t, dest:a.p ? { la:coupe(a.p.la, 4), lo:coupe(a.p.lo, 4), sur:!!a.p.sur } : null, cam:v ? cam : null }); pub.set(o.id, { k, st, av:i, v, eta:a.eta, t }); n++; }
      for(const [id, x] of P.pub) if(et[id]===undefined){ const o = (S.orders||[]).find(o => o.id===id), fini = o && ["livree", "partielle"].includes(deliveryState(o)); b.set(base(PUB).doc(x.k), vide(fini ? "fini" : "arret")); pub.delete(id); n++; }
      b.set(base(COL).doc(uid()), { uid:uid(), n:me().name, tour:T[0].id, ...cam, acc:P.pos.acc, at:t, depuis:P.depuis, tr:P.tr.map(p => p.la+","+p.lo).join(";"), et, cles:[...pub.values()].map(x => x.k).slice(0, 200) });
      if(P.test) P.test(n); await Promise.race([b.commit(), new Promise((_, ko) => setTimeout(() => ko(new Error("réseau")), 12e3))]); if(!P) return; P.pub = pub; P.ids = ids; P.envoye = P.pos; P.dernier = t; P.net = ""; garde();
    }catch(e){ console.warn("direct:", e && e.code || e); if(P) P.net = e && e.code==="permission-denied" ? "Envoi refusé : les règles de la base doivent être publiées (v2.7)." : "Pas de réseau. L'envoi reprendra tout seul."; }
    finally{ if(P){ P.attente = false; if(P.encore){ P.encore = false; setTimeout(() => envoyer(true), 300); } } peindre(); }
  }
  const vide = st => ({ st, av:0, eta:0, mg:0, at:Date.now(), dest:null, cam:null });
  async function effacer(x){                 // positions retirées chez les clients, puis côté équipe
    try{ const b = firebase.firestore().batch(); (x.pub||[]).forEach(([id, k]) => { const o = (S.orders||[]).find(o => o.id===id); b.set(base(PUB).doc(k), vide(o && ["livree", "partielle"].includes(deliveryState(o)) ? "fini" : "arret")); }); b.delete(base(COL).doc(x.u||uid())); await b.commit(); localStorage.removeItem(CLE); return true; }
    catch(e){ console.warn("direct, effacer:", e); return false; }
  }
  async function arreter(m){
    if(!P) return; const p = P; P = null; try{ navigator.geolocation.clearWatch(p.w); }catch(e){} clearInterval(p.h); if(p.wl) p.wl.release().catch(() => {}); msg = m||"Partage arrêté. Votre position est effacée."; peindre(); if(m) toast(m);
    if(!(await effacer({ pub:[...p.pub].map(([id, x]) => [id, x.k]) }))){ msg = "Partage arrêté. L'effacement se fera au retour du réseau."; peindre(); window.addEventListener("online", () => { if(!P) reste(); }, { once:true }); }
  }
  const lit = () => { try{ return JSON.parse(localStorage.getItem(CLE)||"null"); }catch(e){ return null; } };
  function reste(){ const x = lit(); if(x && x.u===uid()) effacer(x); }
  /* Appelé à l'ouverture : la page fermée en pleine tournée reprend le partage ; un vieux partage oublié est effacé. */
  function ouvrir(){
    if(!FB.ok || !me()) return; const x = lit(); if(!x || x.u!==uid()) return; if(!R().on || Date.now()-x.depuis>DUREE || !miennes().length) return void effacer(x);
    const go = () => demarrer(x); if(navigator.permissions && navigator.permissions.query) navigator.permissions.query({ name:"geolocation" }).then(p => p.state==="granted" ? go() : effacer(x)).catch(go); else go();
  }
  /* La livraison vient d'être enregistrée : on retient où se trouve ce client, pour que la prochaine heure soit juste */
  function livree(o){ if(!P) return; if(P.pos && P.pos.acc<=50 && Date.now()-P.pos.at<90e3 && o.deliveryMode!=="pickup") poserGeo(o, P.pos, "livraison"); setTimeout(() => envoyer(true), 600); }
  document.addEventListener("visibilitychange", () => { if(P && document.visibilityState==="visible"){ veille(); envoyer(); } });

  function panneau(){ return R().on && can("orders_deliver") && (P || miennes().length || msg) ? `<div class="panel dr" id="dr-p" aria-live="polite">${interieur()}</div>` : ""; }
  function interieur(){
    if(!P) return `<div class="dr-h"><div><h3>Partager ma position</h3><p>${msg ? A(msg) : "Vos clients voient leur heure d'arrivée, et l'équipe suit la tournée. Votre position est partagée pendant cette tournée seulement, puis effacée."}</p></div>${miennes().length?`<button class="btn" data-dr="partager">Partager ma position</button>`:""}</div>`;
    const q = P.B && P.B[0], ko = P.err||P.net; return `<div class="dr-h"><div><h3><i class="dr-v ${ko?"ko":""}"></i>${ko ? "Position en attente" : P.dernier ? "Position partagée" : "Recherche de votre position…"}</h3><p>${ko ? A(ko) : q ? "Prochain arrêt : <b>"+A(clientName(q.L[0].clientId))+"</b>, "+(q.ici ? "vous y êtes" : "vers "+heure(rond(q.eta))) : "Gardez cette page ouverte et la localisation activée."}</p><small>${P.dernier?"Dernier envoi à "+heure(P.dernier)+". ":""}Gardez cette page ouverte${P.wl?" : l'écran reste allumé.":"."}</small></div><button class="btn ghost" data-dr="stop">Arrêter</button></div>`;
  }

  /* ---------- écran de l'équipe ---------- */
  const fiche = t => L.find(x => x.n===t.driver && Date.now()-x.at<DUREE) || null;
  function suivre(oui){
    if(oui && !ecoute && FB.ok){ ecoute = base(COL).onSnapshot(s => { L = s.docs.map(d => d.data()).filter(x => x && CARTE.ok(x)); menage(); peindre(); }, e => { console.warn("direct:", e); ecoute = null; }); }
    if(!oui && ecoute){ try{ ecoute(); }catch(e){} ecoute = null; }
  }
  /* Téléphone éteint en pleine tournée : ses positions sont effacées par le premier poste qui ouvre le suivi après 12 heures */
  function menage(){ L.filter(x => Date.now()-x.at>DUREE && x.uid!==uid()).forEach(x => effacer({ u:x.uid, pub:(x.cles||[]).map(k => [0, k]) })); }
  function donnees(){
    return TOUR.enCours().map(t => { const f = fiche(t), B = arrets([t]), vu = f && Date.now()-f.at<PERDU; B.forEach(a => { const e = f && f.et && Math.min(...a.L.map(o => f.et[o.id]||Infinity)); a.eta = vu && isFinite(e) ? e : 0; }); if(f && vu && B[0] && B[0].p && B[0].p.sur && CARTE.metres(f, B[0].p)<150) B[0].ici = true; return { t, f, vu, vieux:f && Date.now()-f.at>VIEUX, B }; });
  }
  const CAM = '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 6h12v10H2zM14 9h4l4 4v3h-8"/><circle cx="7" cy="17.5" r="2"/><circle cx="17.5" cy="17.5" r="2"/></svg>';
  function lien(o){
    const c = clientById(o.clientId)||{}, n = waDigits(c), u = portalTrackURL(o), f = L.find(x => x.et && x.et[o.id]), e = f && f.et[o.id]; if(!n) return ""; return "https://wa.me/"+n+"?text="+encodeURIComponent("Bonjour "+(c.name||"")+",\n\nVotre commande "+o.num+" est en route"+(e && e>Date.now() ? ", arrivée estimée vers "+heure(rond(e)) : "")+"."+(u ? "\nSuivez la livraison : "+u : "")+"\n\nDISTRIVIA");
  }
  function liste(D){
    const ok = can("orders_deliver"); if(!D.length) return `<p class="oempty">Aucune tournée en cours. Elle apparaît ici dès le départ du livreur.</p>`;
    return D.map(({ t, f, vu, vieux, B }) => { const ou = sel===t.id || D.length===1, q = B[0]; return `<section class="dr-t ${ou?"on":""}"><button class="dr-b" data-dr="voir:${A(t.id)}" aria-expanded="${ou}"><span><b>${A(t.driver||"Sans livreur")}</b><small>${pl(B.length, "arrêt")} à faire · ${t.L.length-t.reste.length} sur ${pl(t.L.length, "commande")} terminée${t.L.length>1?"s":""}</small></span><span class="${!vu||vieux?"dr-ko":"dr-ok"}">${!f ? "Position non partagée" : vieux ? "Position reçue "+ilya(f.at) : "En direct"}</span></button>
      ${ou ? `<ol>${B.map((a, i) => { const o = a.L[0], w = lien(o); return `<li class="${place&&place.k===a.k?"sel":""}"><span class="dr-n">${i+1}</span><div><b>${A(clientName(o.clientId))}</b><small>${A(a.L.map(o => o.num).join(", "))} · ${A(TOUR.adresse(o)||"Adresse non renseignée")}</small><small>${a.p ? a.p.sur ? "Point de livraison connu" : "Point approximatif : centre de "+A(a.p.q) : "Lieu inconnu sur la carte"}</small></div><span class="dr-e">${a.ici ? "Sur place" : a.eta ? heure(rond(a.eta)) : ""}</span>
        ${ok?`<div class="dr-a"><button class="btn sm ghost" data-dr="placer:${o.id}">${place&&place.k===a.k?"Annuler":a.p&&a.p.sur?"Corriger le point":"Placer sur la carte"}</button>${w?`<a class="btn sm ghost" target="_blank" rel="noopener" href="${A(w)}">Prévenir sur WhatsApp</a>`:""}</div>`:""}</li>`; }).join("")}</ol>` : q && q.eta ? `<p>Prochain arrêt : ${A(clientName(q.L[0].clientId))}, ${q.ici ? "sur place" : "vers "+heure(rond(q.eta))}</p>` : ""}</section>`; }).join("");
  }
  /* L'élément garde sa carte quand Gestion redessine l'écran : aucun clignotement, le zoom est conservé */
  let racine = null, carte = null, cadre = "", tic = 0;
  function peindre(){
    const p = document.getElementById("dr-p"); if(p){ const h = interieur(); if(p._h!==h){ p.innerHTML = h; p._h = h; } } if(!racine || !racine.isConnected) return;
    const D = CARTE.prete() ? donnees() : [], l = racine.querySelector(".dr-l"), a = document.activeElement, k = a && l.contains(a) && a.dataset.dr, h = CARTE.prete() ? liste(D) : racine._ko ? `<p class="oempty">La carte n'a pas pu être chargée. Vérifiez la connexion, puis rouvrez cet écran.</p>` : `<p class="oempty">Chargement de la carte…</p>`; if(l._h!==h){ l.innerHTML = h; l._h = h; if(k){ const b = l.querySelector(`[data-dr="${k}"]`); if(b) b.focus({ preventScroll:true }); } }
    const info = racine.querySelector(".dr-i"); info.hidden = !place; if(place) info.textContent = "Touchez la carte à l'endroit exact de la livraison chez "+place.nom+"."; if(!carte || !CARTE.prete()) return; racine.querySelector(".carte").classList.toggle("libre", !!place);
    const garder = new Set(), pts = [], traits = [], seul = D.length===1 ? D[0].t.id : sel; D.forEach(({ t, f, vieux, B }) => { const ou = !seul || seul===t.id; B.forEach((s, i) => { if(!s.p || (seul && !ou)) return; const id = "a"+t.id+s.k; garder.add(id); pts.push(s.p); carte.marque(id, { p:s.p, html:`<span class="carte-n ${s.p.sur?"":"env"} ${place&&place.k===s.k?"sel":""}">${i+1}</span>`, titre:(i+1)+". "+clientName(s.L[0].clientId), clic:() => { sel = t.id; peindre(); } }); });
      if(f){ const id = "c"+t.id; garder.add(id); if(ou) pts.push(f); carte.marque(id, { p:{ la:f.la, lo:f.lo }, glisse:12e3, classe:"", html:`<span class="carte-cam ${vieux?"vieux":""}">${CAM}</span>`, titre:"Camion "+(t.driver||""), clic:() => { sel = t.id; cadre = ""; peindre(); } });
        if(ou){ const tr = String(f.tr||"").split(";").map(x => x.split(",").map(Number)).filter(x => x.length===2).map(([la, lo]) => ({ la, lo })); if(tr.length>1) traits.push({ pts:tr, pale:true, l:4 }); if(seul && B[0] && B[0].p){ const j = jambe(f, B[0].p, Date.now()); if(j) traits.push({ pts:j.pts, pointille:!!j.direct }); } } } });
    carte.ids().forEach(i => { if(!garder.has(i)) carte.marque(i, null); }); carte.trait(traits); const c = seul+"|"+garder.size; if(pts.length && !place && (c!==cadre || carte.suivi())){ cadre = c; carte.cadrer(pts); }
  }
  if(!customElements.get("suivi-direct")) customElements.define("suivi-direct", class extends HTMLElement{
    connectedCallback(){ suivre(true); clearInterval(tic); tic = setInterval(peindre, 15e3);
      if(!racine){ racine = document.createElement("div"); racine.className = "dr-g"; racine.innerHTML = `<div><p class="dr-i" role="status" hidden></p><div class="dr-c"></div></div><div class="dr-l"></div>`; this.appendChild(racine); carte = CARTE.creer(racine.querySelector(".dr-c"), { clic:toucher, pret:peindre, absente:() => { racine._ko = true; peindre(); } }); } else this.appendChild(racine); peindre(); }
    disconnectedCallback(){ setTimeout(() => { if(racine && racine.isConnected) return; clearInterval(tic); suivre(false); if(carte) carte.fin(); carte = racine = null; cadre = ""; place = null; }, 400); }
  });
  async function toucher(p){ if(!place || occupe) return; const o = (S.orders||[]).find(o => o.id===place.id); if(!o) return; if(!CARTE.dedans(p)) return toast("Choisissez un point dans la région de Dakar."); occupe = true;
    try{ place.L.forEach(id => { const x = S.orders.find(o => o.id===id); if(x) poserGeo(x, p, "equipe"); }); log("Point de livraison placé : "+place.nom); place = null; await save(); peindre(); toast("Point de livraison enregistré ✓"); if(P) envoyer(true); } finally{ occupe = false; } }
  function placer(id){ if(!can("orders_deliver")) return toast("Droit insuffisant"); const s = donnees().flatMap(d => d.B).find(a => a.L[0].id===+id); if(!s) return; if(place && place.k===s.k){ place = null; return peindre(); } place = { id:+id, k:s.k, L:s.L.map(o => o.id), nom:clientName(s.L[0].clientId) }; peindre(); if(carte){ if(s.p) carte.aller(s.p, .35); racine.scrollIntoView({ block:"start" }); } }

  /* ---------- réglages ---------- */
  function reglages(){
    if(!isAdmin()) return ""; const r = R(); return `<details class="panel dr" id="dr-reg" ${r.on?"":"open"}><summary><b>Réglages du suivi en direct</b><span class="muted">${r.on?"En route":"Arrêté"}</span></summary>
      <p>Le livreur partage sa position depuis son téléphone, page ouverte. Le client voit son heure d'arrivée, puis le camion sur la carte. Avec « Quand il vient vers lui », il ne peut pas deviner où sont livrés vos autres clients.</p>
      <div class="dr-f"><div><label for="dr-on">Suivi en direct</label><select id="dr-on"><option value="0" ${r.on?"":"selected"}>Arrêté</option><option value="1" ${r.on?"selected":""}>En route</option></select></div><div><label for="dr-ar">Minutes par arrêt</label><input id="dr-ar" type="number" inputmode="numeric" min="1" max="90" value="${r.arret}"></div>
        <div><label for="dr-vi">Le client voit le camion</label><select id="dr-vi">${[[0, "Quand il vient vers lui"], [1, "Un arrêt avant"], [2, "Deux arrêts avant"]].map(([v, l]) => `<option value="${v}" ${r.vis===v?"selected":""}>${l}</option>`).join("")}</select></div><button class="btn" data-dr="regler">Enregistrer</button></div>
      <p class="muted">Au Sénégal, suivre la position d'un employé doit être déclaré à la Commission de protection des données personnelles (CDP). Prévenez aussi vos livreurs.</p></details>`;
  }
  async function regler(){
    if(!isAdmin() || occupe) return; const on = el("dr-on").value==="1", arret = +el("dr-ar").value, vis = +el("dr-vi").value; if(!(Number.isInteger(arret) && arret>=1 && arret<=90)) return toast("Un arrêt dure de 1 à 90 minutes."); occupe = true;
    try{ if(on && FB.ok){ try{ await base(COL).limit(1).get(); }catch(e){ return toast(e && e.code==="permission-denied" ? "Publiez d'abord les règles Firestore v2.7, puis réessayez." : "Vérification impossible, réessayez avec internet."); } }
      S.settings.direct = { on, arret, vis }; log("Suivi en direct : "+(on?"en route":"arrêté")); if(!on) arreter(); await save(); await publishPublicCatalog(); render(); toast("Réglages enregistrés ✓"); } finally{ occupe = false; }
  }
  const montrer = () => R().on || isAdmin(), vue = () => panneau()+(R().on ? `<div class="panel dr"><h3>Livraisons en direct</h3><suivi-direct></suivi-direct></div>` : "")+reglages();
  const publier = () => R().on ? 1 : undefined, jeton = o => R().on && o.trackToken && deliveryState(o)==="expediee" && o.deliveryMode!=="pickup" ? { jeton:o.trackToken } : {};
  document.addEventListener("click", e => { const b = e.target.closest && e.target.closest("[data-dr]"); if(!b || b.disabled) return; const k = b.dataset.dr, i = k.indexOf(":"), a = i<0 ? k : k.slice(0, i), v = i<0 ? "" : k.slice(i+1), F = { partager:() => demarrer(), stop:() => arreter(), voir:() => { sel = sel===v ? "" : v; cadre = ""; place = null; peindre(); }, placer:() => placer(v), regler }; if(F[a]){ e.preventDefault(); F[a](); } });
  return { vue, panneau, montrer, publier, jeton, livree, ouvrir, arreter, actif, arrets, plan, lieu, poserGeo, envoyer, reglages:R, etat:() => P };
})();
