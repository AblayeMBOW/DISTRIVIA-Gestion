/* ============================================================
   DISTRIVIA Gestion — Simulateur : ouvrir la vraie Gestion à la date simulée
   Gestion est chargée dans un cadre ISOLÉ (sandbox sans « allow-same-origin ») : elle n'a ni les comptes, ni la mémoire, ni la base de
   l'appareil. Trois barrières, chacune suffisante : 1) Firebase n'est pas chargé, une base en mémoire le remplace ; 2) les clés des
   deux bases sont retirées du texte de la page ; 3) la page du cadre interdit toute connexion (Content-Security-Policy).
   Les écritures de la partie sont posées avec les fonctions de Gestion (stock, règlements), à leur date. Fermer le cadre efface tout.
   ============================================================ */
const PONT = (function(){
  "use strict";
  const MAIL = "simulation@exemple.sn", js = t => "<script>"+t.replace(/<\/(script)/gi, "<\\/$1")+"<\/script>";

  /* partie → écritures simples, lisibles par seme() dans le cadre */
  function dossier(st){
    const d = j => SIM.date(st, j), C = st.C.filter(c => c.n_>0 || c.actif);
    return { depart:d(0), jour:d(st.j), cfg:{ capital:st.cfg.capital, loyer:st.cfg.loyer, salaires:st.cfg.salaires+(st.lev.livreur?SIM.LIVREUR:0), divers:st.cfg.divers }, fetes:st.R.fetes,
      P:st.P.map(p => ({ i:p.i, n:p.n, f:p.f, p:p.p, c:st.cout[p.i], z:p.z, stock:st.stock[p.i] })), C:C.map(c => ({ i:c.i, n:c.n, t:c.t.k, z:c.z, terme:c.credit ? c.terme||st.lev.credit : 0 })),
      O:st.cmd.map(o => ({ k:o.k, c:o.c, d:d(o.j), L:o.L.map(l => [l[0], l[1], l[2]]), livre:o.livre==null ? "" : d(o.livre), ech:o.credit ? d(o.ech==null ? o.j+o.terme : o.ech) : "", pays:o.pays.map(p => [d(p[0]), p[1], p[2]]) })),
      A:st.ach.map(a => ({ n:a.n, voie:a.voie, z:a.z, d:d(a.j), arr:d(a.arr), recu:a.recu, L:a.L, m:a.m, pays:a.pays.map(p => [d(p[0]), p[1]]) })),
      D:st.dep.map(x => ({ d:d(x.j), m:x.m, cat:x.cat, n:x.n })), X:st.app.map(x => ({ d:d(x.j), m:x.m })), M:st.mvt.map(x => ({ d:d(x.j), i:x.i, q:x.q, n:x.n })) };
  }
  /* exécutée DANS le cadre, une fois Gestion ouverte et vide */
  async function seme(G){
    const S0 = S, ts = (d, h) => d+" "+h, par = "Simulation"; S0.settings.tvaEnabled = false; S0.settings.prev = { ...(S0.settings.prev||{}), depuis:G.depart, fetes:G.fetes };
    const P = new Map(), C = new Map(), F = new Map();
    const fourn = (z, n, delay) => { if(!F.has(z)){ const s = { id:nid(), name:n, zone:z, contact:"", cat:"Consommables", delay, terms:"" }; S0.suppliers.push(s); F.set(z, s); } return F.get(z); };
    fourn("Local Sénégal", "Grossistes de Dakar", 3); fourn("Chine", "Fournisseur Chine", 38); fourn("Turquie", "Fournisseur Turquie", 22);
    G.P.forEach(p => { const x = { id:nid(), name:p.n, family:p.f, price:p.p, cost:Math.round(p.c), stock:0, alert:5, unit:"carton", active:true }; S0.products.push(x); P.set(p.i, x); });
    G.C.forEach(c => { const x = { id:nid(), matricule:nextMatricule(), name:c.n, type:c.t, zone:c.z, payTerms:c.terme, phone:"", dial:"+221", local:"", customPrices:{}, created:G.depart }; S0.clients.push(x); C.set(c.i, x); });
    S0.cashMoves = S0.cashMoves||[]; const cap = (d, m, n) => { const e = CPT.ajouter({ date:d, label:n, lines:[{ a:"521", l:"Banque", d:m, c:0 },{ a:"101", l:"Capital", d:0, c:m }] }); if(e && e.ko) throw new Error("capital : "+e.ko); }; cap(G.depart, G.cfg.capital, "Argent de départ"); G.X.forEach(x => cap(x.d, x.m, "Apport des associés"));
    // mouvements de stock dans l'ordre des dates : entrées d'abord, puis sorties
    const E = []; const bouge = (d, o, i, q, type, ref, note, envoi) => E.push({ d, o, i, q, type, ref, note, envoi });
    G.A.forEach(a => { const s = a.voie==="local" ? F.get("Local Sénégal") : F.get(a.z) || F.get("Chine"), num = "ACH-"+String(S0.poSeq++).padStart(4, "0"), L = a.L.map((l, k) => ({ k:String(k+1), productId:P.get(l[0]).id, qty:l[1], cost:l[2] }));
      S0.purchases.push({ id:nid(), num, supplierId:s.id, amount:a.m, date:a.d, eta:a.arr, status:a.recu ? "Reçu" : "Commandé", stockApplied:a.recu, received:a.recu, receivedAt:a.recu ? a.arr : "", lines:L, fees:[], pays:a.pays.map(p => ({ id:nid(), date:p[0], ts:ts(p[0], "10:00"), amount:p[1], method:"Virement bancaire", by:par, ref:"" })) });
      if(a.recu) a.L.forEach(l => bouge(a.arr, 0, l[0], l[1], "achat", num, "Réception "+num)); });
    G.M.forEach(m => bouge(m.d, 1, m.i, m.q, "perte", "", m.n));
    G.O.forEach(o => { const num = "CMD-"+String(S0.orderSeq++).padStart(4, "0"), x = { id:nid(), num, date:o.d, clientId:C.get(o.c).id, lines:o.L.map(l => ({ productId:P.get(l[0]).id, qty:l[1], price:l[2] })), status:"pending", delivered:false, payMode:o.ech ? "credit" : "comptant", dueDate:o.ech||null, payments:[], createdBy:par, deliveryMode:"delivery" };
      if(o.livre){ const q = {}; o.L.forEach(l => { q[l[0]] = (q[l[0]]||0)+l[1]; }); x.delivered = true; x.deliveredDate = o.livre; x.deliveredBy = par; x.shipments = [{ id:nid(), date:o.livre, ts:ts(o.livre, "15:00"), by:par, driver:"Livreur", noProof:"Simulation", lines:Object.keys(q).map(i => ({ productId:P.get(+i).id, qty:q[i] })) }]; Object.keys(q).forEach(i => bouge(o.livre, 2, +i, -q[i], "vente", num, "Livraison "+num, x.shipments[0].id)); }
      o.pays.forEach(p => x.payments.push({ id:nid(), amount:p[1], date:p[0], ts:ts(p[0], "16:00"), method:p[2], by:par })); S0.orders.push(x); refreshStatus(x); });
    E.sort((a, b) => a.d<b.d ? -1 : a.d>b.d ? 1 : a.o-b.o).forEach(e => { const n = (S0.stockMoves||[]).length; stockMove(P.get(e.i), e.q, e.type, e.ref, e.note); S0.stockMoves.slice(n).forEach(m => { m.date = e.d; m.ts = ts(e.d, ["08:00","09:00","15:00"][e.o]); if(e.envoi) m.shipId = e.envoi; }); });
    G.D.forEach(x => S0.expenses.push({ id:nid(), label:x.n, category:x.cat, amount:x.m, method:"Virement bancaire", date:x.d, ts:ts(x.d, "17:00"), by:par }));
    S0.settings.pilotage = { ...(S0.settings.pilotage||{}), charges:[["Loyer du dépôt","Loyer",5,G.cfg.loyer],["Salaires","Salaires / avances",28,G.cfg.salaires],["Électricité, eau, téléphone","Électricité / eau / tél.",20,G.cfg.divers]].map((c, i) => ({ id:"s"+i, n:c[0], cat:c[1], j:c[2], m:c[3] })) };
    await save(); await new Promise(r => setTimeout(r, 400)); if(S.orders.length!==G.O.length || S.products.length!==G.P.length) throw new Error("les écritures de la partie ont été refusées"); tab = "dash"; render();
  }
  async function demarrer(G){
    const dit = (e, x) => parent.postMessage({ simu:e, x }, "*"), attend = async (f, n) => { for(let i = 0; i<(n||200); i++){ try{ const v = f(); if(v) return v; }catch(e){} await new Promise(r => setTimeout(r, 50)); } throw new Error("Gestion ne répond pas"); }, q = s => document.querySelector(s);
    try{ await attend(() => q("#su-go") || (typeof session!=="undefined" && session && me())); if(q("#su-go")){ [["#su-name","Simulation"],["#su-login","simulation"],["#su-pass","simulation1"],["#su-pass2","simulation1"]].forEach(([s, v]) => { q(s).value = v; }); q("#su-go").click(); await attend(() => session && me()); }
      await seme(G); dit("pret"); }catch(e){ dit("rate", String(e && e.message || e)); }
  }
  /* page du cadre, à partir du texte d'index.html. racine : adresse du dossier de Gestion ; F : textes des fichiers serveur simulés */
  function page(html, racine, F, G, theme){
    let h = html; const un = (re, par, quoi) => { const n = h.replace(re, par); if(n===h) throw new Error("Gestion a changé : "+quoi); h = n; };
    const owner = (/const OWNER_EMAILS = \[\s*"([^"]+)"/.exec(h)||[])[1]; if(!owner) throw new Error("Gestion a changé : compte"); h = h.split(owner).join(MAIL);
    un(/reelle: \{[^}]*\}/, "reelle: null", "base réelle"); un(/essais: \{[^}]*\}/, 'essais: { apiKey:"simulation", authDomain:"simulation", projectId:"simulation", appId:"simulation" }', "base d'essais"); if(/apiKey:\s*"AIza/.test(h)) throw new Error("clé d'une base encore présente");
    const V = "if(srvLoaded !== null) return srvLoaded;"; if(!F.faux.includes(V)) throw new Error("base en mémoire changée"); const faux = F.faux.replace(V, "return !!window.DistriviaCommit;");
    let pose = false; h = h.replace(/<script src="https:\/\/www\.gstatic\.com\/firebasejs\/[^"]*"><\/script>/g, () => pose ? "" : (pose = true, js(faux))); if(!pose || /gstatic\.com\/firebasejs\/[^"]*"><\/script>/.test(h)) throw new Error("Gestion a changé : Firebase");
    un(/<script src="functions\/habilitations\.js"><\/script>/, () => js(F.hab)+js(F.politique)+js(F.commit), "droits");
    h = h.replace(/<script[^>]*src="partage\/distrivia-pannes\.js"[^>]*><\/script>/, "").replace(/<link[^>]*rel="(?:manifest|icon|apple-touch-icon|shortcut icon)"[^>]*>/g, "").replace('if("serviceWorker" in navigator){', "if(false){").replace('s.src="partage/distrivia-assistant.js"', "s.src="+JSON.stringify(racine+"partage/distrivia-assistant.js"));
    h = h.replace(/(<(?:script|link)[^>]*(?:src|href)=")(?!https?:|data:|#)([^"]+")/g, "$1"+racine+"$2");
    const auj = G.jour+"T17:30:00Z", mem = { __fakeauth__:JSON.stringify({ [MAIL]:{ uid:"simulation", pass:"simulation1", verified:true } }), "__fakeauth_cur__:[DEFAULT]":MAIL, "distrivia-assistant-auto":"non", "distrivia-theme":theme||"light" };
    const tete = `<meta http-equiv="Content-Security-Policy" content="connect-src data: blob:; form-action 'none'">`+js(`window.SIMULATION=1; (()=>{ const mk=o=>{ const m=new Map(Object.entries(o)); return { getItem:k=>m.has(String(k))?m.get(String(k)):null, setItem:(k,v)=>{ m.set(String(k),String(v)); }, removeItem:k=>{ m.delete(String(k)); }, clear:()=>m.clear(), key:i=>[...m.keys()][i]??null, get length(){ return m.size; } }; };
      Object.defineProperty(window,"localStorage",{ configurable:true, value:mk(${JSON.stringify(mem)}) }); Object.defineProperty(window,"sessionStorage",{ configurable:true, value:mk({}) }); Object.defineProperty(window,"indexedDB",{ configurable:true, value:undefined }); try{ Object.defineProperty(navigator,"locks",{ configurable:true, value:undefined }); }catch(e){}
      const V=Date, ecart=V.parse("${auj}")-V.now(); window.Date=class extends V{ constructor(...a){ a.length ? super(...a) : super(V.now()+ecart); } static now(){ return V.now()+ecart; } };
      ["pushState","replaceState"].forEach(f=>{ const o=history[f]; history[f]=function(s,t,u){ try{ return typeof u==="string" && u[0]==="#" ? o.call(history,s,t,u) : o.call(history,s,t); }catch(e){} }; }); })();`);
    un(/(<head[^>]*>\s*<meta charset="[^"]+">)/i, x => x+tete, "en-tête");
    const i = h.lastIndexOf("</body>"); return h.slice(0, i)+js(seme.toString()+"\n("+demarrer.toString()+")("+JSON.stringify(G).replace(/</g, "\\u003c")+");")+h.slice(i);
  }
  const lire = async u => { const r = await fetch(u); if(!r.ok) throw new Error("fichier non reçu"); return r.text(); };
  let F = null;
  async function ouvrir(cadre, st, theme){
    const racine = new URL("../", location.href).href;
    if(window.SIMU_FICHIERS) F = window.SIMU_FICHIERS;      // démonstration en un seul fichier
    if(!F){ const [html, faux, hab, politique, commit] = await Promise.all(["index.html","tests/fakefb.js","functions/habilitations.js","functions/politique.js","functions/commit.js"].map(f => lire(racine+f))); F = { html, faux, hab, politique, commit }; }
    const h = page(F.html, racine, F, dossier(st), theme);
    return new Promise((ok, ko) => { const fin = (f, x) => { clearTimeout(t); removeEventListener("message", e); f(x); }, e = m => { if(m.source!==cadre.contentWindow || !m.data) return; if(m.data.simu==="pret") fin(ok); if(m.data.simu==="rate") fin(ko, new Error(m.data.x)); }, t = setTimeout(() => fin(ko, new Error("Gestion met trop de temps à s'ouvrir")), 45000);
      addEventListener("message", e); cadre.setAttribute("sandbox", "allow-scripts allow-modals allow-downloads allow-forms"); cadre.srcdoc = h; });
  }
  return { ouvrir, dossier, page };
})();
