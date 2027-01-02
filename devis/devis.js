/* ============================================================
   DISTRIVIA Gestion — devis suivis jusqu'à la vente (02/01/2027)
   Relances à faire, demandes du client sur un devis déjà envoyé, devis perdus avec leur motif, bilan.
   Dans un devis (S.quotes) : suivi = [{ ts, by, t:"wa"|"appel"|"note", note, rappel:"AAAA-MM-JJ" }], les 30 derniers ;
   perte = { ts, by, motif, note }. Réglages : S.settings.devis = { garantie, relance, avant } en jours.
   Demande du client : document portal_devis, kind:"revision" (les règles Firestore lui interdisent de modifier le devis) :
   { of:id du devis, ofNum, act:"ajuster"|"prix"|"refus", items:[{ n:rang de la ligne, name, qty }], wish:total souhaité, motif, note, status }.
   Elle est écrite par le client : tout est vérifié, et rien ne change sans une action de l'équipe.
   Chargé avant le script principal : ses fonctions ne sont lues qu'à l'usage.
   ============================================================ */
const DEVI = (function(){
  "use strict";
  const JOUR = 864e5, TOTAL = 6, MOTIFS = ["Prix trop élevé","Délai trop long","Acheté ailleurs","Plus besoin","Produit non adapté","Sans réponse","Autre"];
  let tout = false, periode = 90, suite = null, form = null;
  const jours = d => Math.round((Date.parse(today()+"T00:00:00Z")-Date.parse(String(d).slice(0,10)+"T00:00:00Z"))/JOUR);
  const pl = (n, s) => n+" "+s+(n>1?"s":"");
  const borne = (v, d, min, max) => { const n = Math.round(+v); return v==="" || v==null || !isFinite(n) ? d : Math.min(max, Math.max(min, n)); };
  function reglages(){ const r = (S.settings||{}).devis||{}; return { garantie:borne(r.garantie, 30, 1, 365), relance:borne(r.relance, 3, 1, 60), avant:borne(r.avant, 3, 0, 30) }; }
  const trouve = id => (S.quotes||[]).find(q => q.id===+id);
  const droit = () => can("orders_create") || (toast("Droit insuffisant"), false);
  const suivi = q => Array.isArray(q.suivi) ? q.suivi : [];
  const dernier = q => suivi(q)[suivi(q).length-1] || null;

  /* ---------- état d'un devis ---------- */
  function etat(q){
    if(quoteAlreadyConverted(q)) return "gagne";
    if(q.status==="refusé") return "perdu";
    if(q.status==="accepté") return "accepte";
    return q.validity && q.validity<today() ? "expire" : "attente";
  }
  const expire = q => etat(q)!=="gagne" && etat(q)!=="perdu" && !!q.validity && q.validity<today();

  /* ---------- à relancer ----------
     Un devis n'apparaît qu'avec une raison. Contacté aujourd'hui, ou rappel prévu plus tard : il se tait. */
  function raison(q){
    const e = etat(q), R = reglages(), d = dernier(q); if(e==="gagne" || e==="perdu") return null;
    if(d && d.rappel) return d.rappel>today() ? null : { o:0, t:jours(d.rappel)>0 ? "Rappel prévu le "+frDate(d.rappel) : "Rappel prévu aujourd'hui" };
    const contact = d ? jours(d.ts) : null; if(contact!==null && contact<=0) return null;
    if(e==="accepte") return { o:1, t:"Accepté, pas encore en commande" };
    if(e==="expire"){ const n = jours(q.validity); return n>30 || (d && String(d.ts).slice(0,10)>q.validity && contact<R.relance) ? null : { o:3, t:"Expiré depuis "+pl(n,"jour"), ko:true }; }
    if(q.validity && -jours(q.validity)<=R.avant){ const n = -jours(q.validity); return { o:2, t:n===0 ? "Expire aujourd'hui" : n===1 ? "Expire demain" : "Expire dans "+n+" jours", ko:true }; }
    const n = contact!==null ? contact : jours(q.date); return n>=R.relance ? { o:4, t:(d ? "Dernier contact il y a " : "Sans nouvelles depuis ")+pl(n,"jour") } : null;
  }
  const aRelancer = () => (S.quotes||[]).map(q => ({ q, r:raison(q) })).filter(x => x.r).map(x => Object.assign(x, { m:quoteTotal(x.q) })).sort((a, b) => a.r.o-b.r.o || b.m-a.m);

  /* ---------- demandes du client ---------- */
  const origine = r => webDevis.find(d => d._id===r.of && d.client_id && d.client_id===r.client_id) || null;      // jamais le devis d'un autre compte
  function revisions(){
    return webDevis.filter(r => r.kind==="revision" && r.status==="new").map(r => { const w = origine(r), q = w && w.localQuoteNum ? S.quotes.find(q => q.num===w.localQuoteNum) : null; return { r, w, q }; }).sort((a, b) => a.r.created<b.r.created ? 1 : -1);
  }
  const enAttente = q => revisions().find(x => x.q && x.q.id===q.id) || null;
  /* Quantités demandées, ligne par ligne. Une ligne qui ne correspond plus au devis est signalée, jamais devinée. */
  function demande(x){
    const L = x.q.lines, out = L.map(l => ({ l, de:lineN(l), a:lineN(l) })); let perdu = 0;
    (Array.isArray(x.r.items) ? x.r.items.slice(0, 200) : []).forEach(i => {
      const n = +i.qty, k = L[+i.n] && publicLine(L[+i.n]).name===i.name ? +i.n : L.findIndex(l => publicLine(l).name===i.name);
      if(k<0 || !Number.isInteger(n) || n<0 || n>1e6) perdu++; else out[k].a = n;
    });
    return { L:out, perdu, change:out.some(y => y.a!==y.de) };
  }
  const souhait = r => { const n = Math.round(+r.wish); return n>0 && n<1e12 ? n : 0; };
  const nouveau = D => D.L.reduce((a, y) => a+Math.round(y.a*lineUP(y.l)), 0);
  function carteDemande(x){
    const { r, q } = x, nom = q ? clientName(q.clientId) : r.client_name||"Client", T = { ajuster:"veut ajuster le devis", prix:"demande la mise à jour du prix", refus:"ne retient pas le devis" }[r.act] || "a répondu au devis";
    if(!q) return `<div class="dv-r"><div class="dv-n"><b>${esc(nom)} ${T} ${esc(r.ofNum||"")}</b><small>Ce devis n'existe plus dans Gestion.</small></div><div class="dv-a">${can("orders_create")?`<button class="btn sm ghost" data-dv="garder:${esc(r._id)}">Répondre</button>`:""}</div></div>`;
    const e = etat(q), D = demande(x), w = souhait(r), t = D.change ? nouveau(D) : quoteTotal(q);
    return `<div class="dv-r"><div class="dv-n"><b><a href="${recordHref("quote", q.id)}">${esc(nom)} ${T} ${esc(q.num)}</a></b><small>${esc(frDate(r.created))} · devis de ${fmt(quoteTotal(q))}</small></div>
      <div class="dv-d">${D.change?`<ul>${D.L.filter(y => y.a!==y.de).map(y => `<li><span>${esc(lineName(y.l))}</span><span>${qn(y.de)} → <b>${y.a ? qn(y.a) : "retiré"}</b></span></li>`).join("")}</ul><p>Total aux mêmes prix : <b>${fmt(t)}</b></p>`:""}
        ${w?`<p>Total souhaité : <b>${fmt(w)}</b>${w<t?` (${String(Math.round((1-w/t)*1000)/10).replace(".", ",")} % de moins)`:""}</p>`:""}
        ${r.motif?`<p>Motif : <b>${esc(String(r.motif).slice(0, 80))}</b></p>`:""}${r.note?`<p class="dv-q">${esc(String(r.note).slice(0, 600))}</p>`:""}
        ${D.perdu?`<p class="dv-ko">${pl(D.perdu,"ligne")} ne correspond${D.perdu>1?"ent":""} plus au devis : vérifiez avec le client.</p>`:""}${e==="gagne"?`<p class="dv-ko">Ce devis est déjà devenu une commande.</p>`:""}</div>
      <div class="dv-a">${!can("orders_create")?"":r.act==="refus" ? `<button class="btn sm" data-dv="classer:${esc(r._id)}">Classer perdu</button>` : e==="gagne" ? "" : `<button class="btn sm" data-dv="reprendre:${esc(r._id)}">Reprendre le devis</button>`}${can("orders_create")&&r.act!=="refus"?`<button class="btn sm ghost" data-dv="garder:${esc(r._id)}">Garder le devis tel quel</button>`:""}</div></div>`;
  }
  const revision = id => revisions().find(x => x.r._id===id);
  function reprendre(id){
    const x = revision(id); if(!x || !x.q) return toast("Cette demande n'est plus en attente."); const D = demande(x), q = x.q, w = souhait(x.r);
    startEditQuote(q.id); if(editQuote!==q || !quoteDraft) return;
    quoteDraft.lines = D.L.filter(y => y.a>0).map(y => { const k = linePk(y.l); return Object.assign({}, y.l, { qty:y.a*(k ? k.size : 1) }); });
    if(!quoteDraft.validity || quoteDraft.validity<today() || x.r.act==="prix") quoteDraft.validity = vtPlus(reglages().garantie);
    suite = { id, q:q.id };
    VT.note = "Demande du client : "+[D.change?"quantités reprises ci-dessous, aux prix du devis":"", w?"total souhaité "+fmt(w):"", x.r.act==="prix"?"prix à confirmer, validité prolongée":""].filter(Boolean).join(", ")+". Enregistrez pour lui répondre.";
    render(); window.scrollTo(0, 0);
  }
  const repondre = (id, statut, plus) => FB.updateDoc ? FB.updateDoc("portal_devis", id, Object.assign({ status:statut, decidedAt:new Date().toISOString(), decidedBy:me().name }, plus||{})) : Promise.resolve(false);
  /* Après l'envoi du devis corrigé : la demande qui l'a provoqué est réglée. */
  async function envoye(q){
    const s = suite; suite = null; if(!s || s.q!==q.id) return;
    if(!(await repondre(s.id, "traitee"))) toast("Devis envoyé, mais la demande du client reste affichée : réessayez plus tard.");
  }
  const oublie = () => { suite = null; };
  function garder(id){
    const x = webDevis.find(d => d._id===id && d.kind==="revision"); if(!x || !droit()) return;
    form = { k:"garder", id }; openModal(`<h3>Garder le devis tel quel</h3><p class="muted">Le client verra votre réponse sur le Portail. Le devis reste inchangé.</p>
      <label for="dv-note">Votre réponse au client</label><textarea id="dv-note" rows="3" maxlength="600" placeholder="Ex. C'est notre meilleur prix pour cette quantité. À partir de 10 cartons, nous pouvons baisser."></textarea>${pied("Envoyer la réponse")}`);
  }

  /* ---------- fenêtres ---------- */
  const pied = ok => `<div class="dv-pied"><button class="btn ghost" data-dv="fermer">Annuler</button><button class="btn" data-dv="valider">${ok}</button></div>`;
  const puces = (L, v, nom) => `<div class="vt-chips" role="group" aria-label="${nom}">${L.map(([k, t]) => `<button class="vt-chip ${v===k?"on":""}" aria-pressed="${v===k}" data-dv="puce:${esc(k)}">${esc(t)}</button>`).join("")}</div>`;
  const RAPPELS = [["","Aucun rappel"],["1","Demain"],["3","Dans 3 jours"],["7","Dans 1 semaine"]];
  function dessiner(){
    const q = trouve(form.q), n = el("dv-note"), note = n ? n.value : form.note||"";
    openModal(form.k==="perte" ? `<h3>Devis ${esc(q.num)} perdu</h3><p class="muted">${esc(clientName(q.clientId))} · ${fmt(quoteTotal(q))}</p><label>Pourquoi ?</label>${puces(MOTIFS.map(m => [m, m]), form.v, "Motif")}
        <label for="dv-note">Précision (facultatif)</label><textarea id="dv-note" rows="2" maxlength="300" placeholder="Ex. 11 500 F le carton chez un concurrent">${esc(note)}</textarea>${pied("Classer perdu")}`
      : `<h3>Noter un contact, devis ${esc(q.num)}</h3><p class="muted">${esc(clientName(q.clientId))} · ${fmt(quoteTotal(q))}</p><label for="dv-note">Ce que le client a dit</label><textarea id="dv-note" rows="3" maxlength="300" placeholder="Ex. Il compare avec un autre fournisseur, décision vendredi">${esc(note)}</textarea>
        <label>Me le rappeler</label>${puces(RAPPELS, form.v, "Rappel")}${pied("Enregistrer")}`);
  }
  function ouvrir(k, id, v, rev){ if(!droit()) return; const q = trouve(id); if(!q) return toast("Devis introuvable."); if(etat(q)==="gagne") return toast("Ce devis est déjà devenu une commande."); form = { k, q:q.id, v:v||"", note:"", rev }; dessiner(); }
  function classer(id){ const x = revision(id); if(!x || !x.q) return toast("Cette demande n'est plus en attente."); if(etat(x.q)==="gagne") return toast("Ce devis est déjà devenu une commande."); form = { k:"perte", q:x.q.id, v:MOTIFS.includes(x.r.motif) ? x.r.motif : "Autre", note:String(x.r.note||"").slice(0, 300), rev:id }; if(droit()) dessiner(); }
  const ajouter = (q, e) => { q.suivi = suivi(q).concat([Object.assign({ ts:new Date().toISOString(), by:me().name }, e)]).slice(-30); };
  async function valider(){
    const f = form, note = ((el("dv-note")||{}).value||"").trim(); if(!f || !droit()) return;
    if(f.k==="garder"){ if(!note) return toast("Écrivez une réponse au client."); form = null; closeModal(); const ok = await repondre(f.id, "cancelled", { reply:note.slice(0, 600) }); render(); return toast(ok ? "Réponse envoyée au client ✓" : "Réponse non envoyée (connexion ou droits). Réessayez."); }
    const q = trouve(f.q); if(!q || etat(q)==="gagne") return toast("Ce devis ne peut plus être modifié.");
    if(f.k==="perte"){ if(!f.v) return toast("Choisissez un motif.");
      q.status = "refusé"; q.perte = { ts:new Date().toISOString(), by:me().name, motif:f.v, note }; log("Devis perdu : "+q.num+" ("+f.v+")"); form = null; closeModal(); await save(); render();
      if(f.rev) await repondre(f.rev, "traitee"); await fermerPortail(q, "cancelled"); return toast("Devis "+q.num+" classé perdu"); }
    if(!note && !f.v) return toast("Écrivez une note ou choisissez un rappel.");
    ajouter(q, { t:"appel", note, ...(f.v ? { rappel:vtPlus(+f.v) } : {}) }); log("Contact noté sur le devis "+q.num); form = null; closeModal(); await save(); render(); toast("Contact enregistré ✓");
  }
  /* Le client ne doit plus pouvoir commander un devis perdu, ni un devis déjà devenu une commande. */
  async function fermerPortail(q, statut){
    const w = vtQuoteWeb(q); if(!w || w.status===statut || w.status==="accepted" || !FB.updateDoc) return;
    if(!(await FB.updateDoc("portal_devis", w._id, { status:statut, decidedAt:new Date().toISOString() }))) toast("Le Portail n'a pas été mis à jour : le client voit encore ce devis ouvert.");
  }
  async function rouvrir(id){
    const q = trouve(id); if(!q || !droit() || q.status!=="refusé") return; q.status = "en attente"; delete q.perte; log("Devis rouvert : "+q.num); await save(); render();
    toast(vtQuoteWeb(q) ? "Devis rouvert. Modifiez-le puis enregistrez pour le renvoyer sur le Portail." : "Devis rouvert ✓");
  }
  const whatsapp = q => { const c = clientById(q.clientId); if(!c || waDigits(c).length<9) return ""; const e = etat(q);
    return "https://wa.me/"+waDigits(c)+"?text="+encodeURIComponent("Bonjour "+(c.name||"")+",\n\n"+(e==="accepte" ? "Merci d'avoir accepté notre devis "+q.num+" ("+fmt(quoteTotal(q))+"). Quel jour souhaitez-vous être livré ?"
      : e==="expire" ? "Notre devis "+q.num+" du "+frDate(q.date)+" ("+fmt(quoteTotal(q))+") est arrivé à expiration. Souhaitez-vous que nous le mettions à jour ?"
      : "Avez-vous pu regarder notre devis "+q.num+" du "+frDate(q.date)+" ?\nTotal : "+fmt(quoteTotal(q))+(q.validity ? "\nPrix garantis jusqu'au "+frDate(q.validity) : "")+"\n\nNous pouvons ajuster les quantités si besoin.")+"\n\nDISTRIVIA, Dakar"); };
  async function relancer(id){ const q = trouve(id), u = q && whatsapp(q); if(!u || !droit()) return; window.open(u, "_blank", "noopener"); ajouter(q, { t:"wa", note:"" }); log("Relance WhatsApp ouverte : devis "+q.num); await save(); render(); }

  /* ---------- devis expiré transformé en commande ---------- */
  function garde(q){
    if(!expire(q)) return false;
    openModal(`<h3>Le devis ${esc(q.num)} a expiré</h3><p>Ses prix étaient garantis jusqu'au ${frDate(q.validity)}. Vos prix ont pu changer depuis.</p>
      <div class="dv-choix"><button class="btn" data-dv="quand-meme:${q.id}">Commander à ces prix</button>${can("orders_create")?`<button class="btn ghost" data-dv="refaire:${q.id}">Refaire aux prix du jour</button>`:""}<button class="btn ghost" data-dv="fermer">Annuler</button></div>`);
    return true;
  }

  /* ---------- bilan ---------- */
  function bilan(du, au){
    const A = (S.quotes||[]).filter(q => q.date>=du && q.date<=au).map(q => ({ q, e:etat(q), m:quoteTotal(q) })), s = L => ({ n:L.length, m:L.reduce((a, x) => a+x.m, 0) });
    const g = A.filter(x => x.e==="gagne"), p = A.filter(x => x.e==="perdu" || x.e==="expire"), M = {}, V = {}, P = {};
    p.forEach(x => { const k = x.e==="expire" ? "Expiré sans réponse" : (x.q.perte||{}).motif || "Motif non noté"; (M[k] = M[k]||{ k, n:0, m:0 }).n++; M[k].m += x.m; if(k===MOTIFS[0]) x.q.lines.forEach(l => { const y = P[l.productId] = P[l.productId]||{ k:lineName(l), n:0, m:0 }; y.n++; y.m += lineAmt(l); }); });
    g.concat(p).forEach(x => { const k = x.q.createdBy||"Non précisé", v = V[k] = V[k]||{ k, n:0, g:0, m:0 }; v.n++; if(x.e==="gagne"){ v.g++; v.m += x.m; } });
    const t = o => Object.values(o).sort((a, b) => b.m-a.m || b.n-a.n);
    return { tous:s(A), gagnes:s(g), perdus:s(p), cours:s(A.filter(x => x.e==="attente" || x.e==="accepte")), taux:g.length+p.length ? Math.round(g.length/(g.length+p.length)*100) : null, motifs:t(M), vendeurs:t(V), prix:t(P).slice(0, 5) };
  }
  function vueBilan(){
    const B = bilan(vtPlus(-periode), today()); if(!(S.quotes||[]).length) return "";
    return `<details class="panel dv-b" ${DEVI.ouvert?"open":""}><summary><b>Bilan des devis</b><span class="muted">${B.taux===null ? "pas encore de devis conclu" : B.taux+" % gagnés sur "+periode+" jours"}</span></summary>
      <div class="vt-chips" role="group" aria-label="Période">${[[30,"30 jours"],[90,"90 jours"],[365,"12 mois"]].map(([n, t]) => `<button class="vt-chip ${periode===n?"on":""}" aria-pressed="${periode===n}" data-dv="periode:${n}">${t}</button>`).join("")}</div>
      <dl class="dv-k">${[["Gagnés", B.gagnes],["Perdus ou expirés", B.perdus],["Encore ouverts", B.cours]].map(([t, x]) => `<div><dt>${t}</dt><dd>${x.n}<small>${fmt(x.m)}</small></dd></div>`).join("")}</dl>
      ${B.motifs.length?`<h4>Pourquoi ils sont perdus</h4><table data-nosort><tr><th>Motif</th><th class="num">Devis</th><th class="num">Montant</th></tr>${B.motifs.map(x => `<tr><td>${esc(x.k)}</td><td class="num">${x.n}</td><td class="num">${fmt(x.m)}</td></tr>`).join("")}</table>`:""}
      ${B.prix.length?`<h4>Produits présents dans les devis jugés trop chers</h4><table data-nosort><tr><th>Produit</th><th class="num">Devis</th><th class="num">Montant</th></tr>${B.prix.map(x => `<tr><td>${esc(x.k)}</td><td class="num">${x.n}</td><td class="num">${fmt(x.m)}</td></tr>`).join("")}</table>`:""}
      ${can("monitoring")&&B.vendeurs.length?`<h4>Par personne</h4><table data-nosort><tr><th>Créé par</th><th class="num">Conclus</th><th class="num">Gagnés</th><th class="num">Montant gagné</th></tr>${B.vendeurs.map(x => `<tr><td>${esc(x.k)}</td><td class="num">${x.n}</td><td class="num">${x.g}</td><td class="num">${fmt(x.m)}</td></tr>`).join("")}</table>`:""}
      ${isAdmin()?vueReglages():""}</details>`;
  }
  const vueReglages = () => { const R = reglages(); return `<h4>Réglages</h4><div class="dv-regl">${[["garantie","Prix garantis (jours)",R.garantie,1,365],["relance","Relancer après (jours sans nouvelles)",R.relance,1,60],["avant","Prévenir avant l'expiration (jours)",R.avant,0,30]].map(([k, t, v, a, b]) => `<div><label for="dv-${k}">${t}</label><input id="dv-${k}" type="number" inputmode="numeric" min="${a}" max="${b}" value="${v}"></div>`).join("")}<button class="btn sm" data-dv="regler">Enregistrer</button></div>`; };
  async function regler(){ if(!isAdmin()) return toast("Réservé à l'administrateur"); const R = reglages(), v = k => (el("dv-"+k)||{}).value; S.settings.devis = { garantie:borne(v("garantie"), R.garantie, 1, 365), relance:borne(v("relance"), R.relance, 1, 60), avant:borne(v("avant"), R.avant, 0, 30) }; log("Réglages des devis modifiés"); await save(); render(); toast("Réglages enregistrés ✓"); }

  /* ---------- écran Devis ---------- */
  function vue(){
    const D = revisions(), A = aRelancer(), V = tout ? A : A.slice(0, TOTAL), ok = can("orders_create");
    return (D.length?`<div class="panel dv"><h3>Réponses des clients (${D.length})</h3>${D.map(carteDemande).join("")}</div>`:"")
      +(A.length?`<div class="panel dv"><h3>À relancer (${A.length})</h3><p class="muted">${fmt(A.reduce((a, x) => a+x.m, 0))} de devis attendent une suite.</p>
      ${V.map(({ q, r, m }) => { const d = dernier(q); return `<div class="dv-r dv-3"><div class="dv-n"><b><a href="${recordHref("quote", q.id)}">${esc(clientName(q.clientId))}</a></b><small>${esc(q.num)} · ${fmt(m)}</small></div>
        <div class="dv-d"><p class="${r.ko?"dv-ko":""}">${esc(r.t)}</p>${d&&d.note?`<p class="dv-q">${esc(d.note)}</p>`:""}</div>
        <div class="dv-a">${!ok?"":`${r.o===1?`<button class="btn sm" data-dv="commander:${q.id}">Créer la commande</button>`:""}${whatsapp(q)?`<button class="btn sm ${r.o===1?"ghost":""}" data-dv="relancer:${q.id}">WhatsApp</button>`:""}<button class="btn sm ghost" data-dv="noter:${q.id}">Noter un contact</button><button class="btn sm ghost" data-dv="perdu:${q.id}">Perdu</button>`}</div></div>`; }).join("")}
      ${A.length>V.length?`<button class="vt-link" data-dv="tout">Voir les ${A.length} devis</button>`:""}</div>`:"")+vueBilan();
  }
  /* Fiche d'un devis : historique et boutons */
  function fiche(q){
    const N = { wa:"Relance WhatsApp ouverte", appel:"Contact", note:"Note" }, L = suivi(q).slice().reverse(), p = q.perte, x = enAttente(q);
    return `<div class="dv">${x?carteDemande(x):""}${p?`<p class="dv-ko">Perdu le ${frDate(p.ts)} : ${esc(p.motif)}${p.note?". "+esc(p.note):""}</p>`:""}
      ${L.length?`<ul class="dv-h">${L.map(s => `<li><b>${N[s.t]||"Contact"}</b><small>${frDateTime(s.ts)} · ${esc(s.by||"")}${s.rappel?" · rappel le "+frDate(s.rappel):""}</small>${s.note?`<p>${esc(s.note)}</p>`:""}</li>`).join("")}</ul>`:`<p class="muted">Aucun contact noté.</p>`}</div>`;
  }
  function actions(q){
    if(!can("orders_create") || etat(q)==="gagne") return []; if(etat(q)==="perdu") return [`<button class="btn ghost" data-dv="rouvrir:${q.id}">Rouvrir</button>`];
    return [whatsapp(q)?`<button class="btn ghost" data-dv="relancer:${q.id}">Relancer</button>`:"", `<button class="btn ghost" data-dv="noter:${q.id}">Noter un contact</button>`, `<button class="btn ghost" data-dv="perdu:${q.id}">Perdu</button>`];
  }
  function alerte(){
    const A = aRelancer().filter(x => x.r.o<=2), D = revisions(); if(!A.length && !D.length) return null;
    return ["info", "Devis", [D.length?pl(D.length,"réponse")+" de client à traiter":"", A.length?A.length+" devis à relancer":""].filter(Boolean).join(", "), D.slice(0, 2).map(x => (x.q?x.q.num:x.r.ofNum||"")+" : "+(x.q?clientName(x.q.clientId):x.r.client_name||"")).concat(A.slice(0, 3).map(x => x.q.num+" : "+x.r.t.toLowerCase())).join(" · "), { tab:"quotes" }];
  }
  document.addEventListener("toggle", e => { if(e.target.classList && e.target.classList.contains("dv-b")) DEVI.ouvert = e.target.open; }, true);
  document.addEventListener("click", e => {
    const b = e.target.closest && e.target.closest("[data-dv]"); if(!b) return; const k = b.dataset.dv, i = k.indexOf(":"), a = i<0 ? k : k.slice(0, i), v = i<0 ? "" : k.slice(i+1);
    const F = { fermer:() => { form = null; closeModal(); }, valider, puce:() => { form.v = v; form.note = (el("dv-note")||{}).value||""; dessiner(); }, noter:() => ouvrir("contact", v), perdu:() => ouvrir("perte", v), rouvrir:() => rouvrir(v), relancer:() => relancer(v), classer:() => classer(v), garder:() => garder(v),
      reprendre:() => reprendre(v), commander:() => convertQuoteToOrder(+v), "quand-meme":() => { closeModal(); convertQuoteToOrder(+v, true); }, refaire:() => { closeModal(); vtRedo("quote", trouve(v)); }, periode:() => { periode = +v; DEVI.ouvert = true; render(); }, tout:() => { tout = true; render(); }, regler };
    if(F[a]){ e.preventDefault(); F[a](); }
  });
  return { ouvert:false, vue, fiche, actions, alerte, etat, expire, aRelancer, revisions, bilan, garde, envoye, oublie, fermerPortail, reglages };
})();
