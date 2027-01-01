/* ============================================================
   DISTRIVIA Gestion — besoins que les clients ont choisi de partager depuis « Mon stock » du Portail (01/01/2027)
   Lecture seule : portal_clients/{uid}.besoins = { at, l:[{ id produit, n nom, q quantité à prévoir en unité de stock, fin "AAAA-MM-JJ" }] }, partage:true.
   Les comptages et les paniers du client (champ « stock ») ne sont jamais lus ni affichés ici.
   Chargé avant le script principal : ses fonctions ne sont lues qu'à l'usage.
   ============================================================ */
const BESOINS = (function(){
  "use strict";
  const JOUR = 864e5, VIEUX = 45, TOTAL = 5; let tout = false;
  const dans = d => Math.round((Date.parse(d+"T00:00:00Z")-Date.parse(today()+"T00:00:00Z"))/JOUR);
  const quand = j => j<=0 ? "maintenant" : j===1 ? "demain" : "dans "+j+" jours";
  const qte = (p, q) => packsOf(p).length ? packSplit(p, q)||qn(q)+" "+plur(q, unitOf(p)) : qn(q)+" "+plur(q, unitOf(p));
  const client = w => { const m = String(w.email||"").toLowerCase(), n = normName(w.name||""); return (m && S.clients.find(c => String(c.email||"").toLowerCase()===m)) || (n && S.clients.find(c => !c.walkin && !c.email && normName(c.name)===n)) || null; };
  /* Clients qui partagent, du plus pressé au moins pressé. Données écrites par le client : tout est vérifié. */
  function liste(){
    return (webSignups||[]).filter(w => w && w.partage===true && w.besoins && Array.isArray(w.besoins.l) && Date.now()-w.besoins.at < VIEUX*JOUR).map(w => {
      const L = w.besoins.l.slice(0, 200).map(x => ({ p:S.products.find(p => p.id===x.id), q:Math.round(+x.q), fin:String(x.fin) })).filter(x => x.p && x.p.active!==false && x.q>0 && x.q<1e7 && /^\d{4}-\d\d-\d\d$/.test(x.fin)).map(x => Object.assign(x, { j:dans(x.fin) })).sort((a, b) => a.j-b.j);
      return { id:String(w._id||w.id||""), nom:w.name||w.email||"Client", c:client(w), tel:w.phone||"", at:w.besoins.at, L };
    }).filter(x => x.L.length).sort((a, b) => a.L[0].j-b.L[0].j || a.nom.localeCompare(b.nom));
  }
  /* Produits dont le stock libre ne couvre pas tous ces besoins */
  function manques(A){
    const M = new Map(); A.forEach(a => a.L.forEach(x => { const m = M.get(x.p.id)||{ p:x.p, q:0, n:0, j:x.j }; m.q += x.q; m.n++; m.j = Math.min(m.j, x.j); M.set(x.p.id, m); }));
    return [...M.values()].map(m => Object.assign(m, { libre:Math.max(0, availableQty(m.p)) })).filter(m => m.q>m.libre).sort((a, b) => a.j-b.j);
  }
  function vue(){
    const A = liste(); if(!A.length) return ""; const M = manques(A), V = tout ? A : A.slice(0, TOTAL);
    return `<div class="panel bes"><h3>Clients bientôt à court (${A.length})</h3><p class="muted">Ils ont choisi de partager leurs prochains besoins depuis le Portail. Quantités estimées, rien n'est commandé.</p>
      ${V.map(a => { const age = Math.floor((Date.now()-a.at)/JOUR), tel = a.c ? waDigits(a.c) : waDigits({ phone:a.tel });
        return `<div class="bes-r"><div class="bes-n"><b>${a.c ? `<a href="#" data-bes="fiche:${a.c.id}">${esc(a.c.name)}</a>` : esc(a.nom)}</b><small class="${a.L[0].j<=3?"ko":""}">À court ${quand(a.L[0].j)}</small>${age>=3?`<small>Partagé il y a ${age} jours</small>`:""}${a.c?"":`<small>Pas encore dans votre base</small>`}</div>
          <ul>${a.L.map(x => `<li><span>${esc(x.p.name)}</span><span>${esc(qte(x.p, x.q))}</span><small>${x.j<=0?"maintenant":esc(frDate(x.fin))}</small></li>`).join("")}</ul>
          <div class="bes-a">${can("orders_create")?`<button class="btn sm" data-bes="devis:${esc(a.id)}">Préparer un devis</button>`:""}${tel?`<a class="btn sm ghost" target="_blank" rel="noopener" href="https://wa.me/${esc(tel)}?text=${encodeURIComponent(message(a))}">WhatsApp</a>`:""}</div></div>`; }).join("")}
      ${A.length>V.length?`<button class="vt-link" data-bes="tout">Voir les ${A.length} clients</button>`:""}
      ${M.length?`<div class="bes-m"><b>Votre stock libre ne suffira pas</b><ul>${M.map(m => `<li><a href="#" data-bes="produit:${m.p.id}">${esc(m.p.name)}</a><span>Besoin : ${esc(qte(m.p, m.q))}. Libre : ${m.libre>0?esc(qte(m.p, m.libre)):"rien"}.</span></li>`).join("")}</ul></div>`:""}</div>`;
  }
  const message = a => "Bonjour "+(a.c?a.c.name:a.nom)+",\n\nD'après ce que vous partagez sur le Portail DISTRIVIA, voici ce qui pourrait bientôt vous manquer :\n"+a.L.map(x => "- "+x.p.name+" : "+qte(x.p, x.q)).join("\n")+"\n\nSouhaitez-vous que nous préparions votre livraison ?";
  /* Le plus grand format dont l'arrondi ne dépasse pas 20 % de plus que le besoin, sinon le plus petit */
  function format(p, q){ const K = packsOf(p).slice().sort((a, b) => b.size-a.size); if(!K.length) return [null, q]; const k = K.find(k => Math.ceil(q/k.size)*k.size<=q*1.2) || K[K.length-1]; return [k, Math.ceil(q/k.size)]; }
  function devis(id){
    if(!can("orders_create")) return toast("Droit insuffisant"); const a = liste().find(x => x.id===id); if(!a) return toast("Ce client ne partage plus ses besoins");
    const L = []; a.L.forEach(x => { const [k, n] = format(x.p, x.q); addToLines(L, x.p, a.c, k, n); });
    vtStart("quote", Object.assign(vtFresh("quote", a.c&&a.c.id), { lines:L }), () => { VT.note = "Besoins partagés par "+(a.c?a.c.name:a.nom)+", aux prix du jour. Vérifiez les quantités."+(a.c?"":" Choisissez ou créez le client."); vtRefresh(); });
  }
  /* Une seule alerte, pour ceux qui n'auront plus rien dans 7 jours */
  function alerte(){
    const A = liste().filter(a => a.L[0].j<=7); if(!A.length) return null;
    return ["info", "Clients", A.length===1 ? "Client bientôt à court : "+(A[0].c?A[0].c.name:A[0].nom) : A.length+" clients bientôt à court", A.slice(0, 4).map(a => (a.c?a.c.name:a.nom)+" : "+a.L[0].p.name+" "+quand(a.L[0].j)).join(" · "), { tab:"clients" }];
  }
  document.addEventListener("click", e => { const b = e.target.closest && e.target.closest("[data-bes]"); if(!b) return; e.preventDefault(); const [a, v] = [b.dataset.bes.split(":")[0], b.dataset.bes.slice(b.dataset.bes.indexOf(":")+1)];
    if(a==="devis") devis(v); if(a==="tout"){ tout = true; render(); } if(a==="fiche") goRecord("client", +v); if(a==="produit") goRecord("product", +v); });
  return { liste, manques, vue, alerte, format };
})();
