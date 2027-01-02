/* ============================================================
   DISTRIVIA Gestion — Programme de fidélité : gagner, voir et utiliser ses points.
   Le solde n'est jamais un compteur que l'on corrige : il se déduit des commandes, il suit donc seul un retour ou une annulation.
     gagné   = o.pointsAwarded (figé à la livraison), ramené à ce que le client a gardé après ses retours ; 0 si annulée
     utilisé = o.fid:{ pts, amt, ts, by, web } sur la commande ; rendu en proportion d'un retour, en entier si annulée
     gestes  = c.fidAj:[{ id, pts, motif, d, by }] (administrateur) ; repris = points d'avant, sans commande d'origine
   Utiliser des points est une REMISE sur les prix de la commande, pas un paiement : chiffre d'affaires, TVA, facture et reste dû
   sont justes sans rien ajouter. Le prix d'avant est gardé sur la ligne (l.fidP). Seulement avant la livraison et la facture.
   ============================================================ */
const FID = (function(){
  "use strict";
  const n0 = v => +v||0, L = o => (o&&o.lines)||[], C = id => (S.clients||[]).find(c => c.id===id);
  function regl(){ const s = S.settings||{}; return { on:!!s.loyaltyEnabled, per:n0(s.loyaltyPer)||1000, rate:n0(s.loyaltyRate)||1, val:n0(s.loyaltyVal)||10, min:n0(s.loyaltyMin)||100, part:Math.min(90, n0(s.loyaltyPart)||50) }; }
  const garde = o => { const g = orderGross(o); return o.status==="cancelled" ? 0 : g>0 ? Math.max(0, Math.min(1, orderTotal(o)/g)) : 1; };
  const gagne = o => Math.floor(n0(o.pointsAwarded)*garde(o)+1e-9), depense = o => o.fid ? Math.round(n0(o.fid.pts)*garde(o)) : 0;
  const deClient = id => (S.orders||[]).filter(o => o.clientId===id);
  function compte(c, commandes){
    const O = commandes || deClient(c.id), reprise = Math.max(0, n0(c.points)-O.reduce((a, o) => a+n0(o.pointsAwarded), 0)), A = Array.isArray(c.fidAj) ? c.fidAj : [], g = O.reduce((a, o) => a+gagne(o), 0), u = O.reduce((a, o) => a+depense(o), 0);
    const brut = reprise+g-u+A.reduce((a, x) => a+n0(x.pts), 0); return { solde:Math.max(0, brut), manque:Math.max(0, -brut), gagnes:g, utilises:u, reprise };
  }
  const solde = id => { const c = C(id); return c && !c.walkin ? compte(c).solde : 0; };
  function histoire(c, commandes){
    const H = []; (commandes||deClient(c.id)).forEach(o => { if(gagne(o)) H.push({ d:o.deliveredDate||o.date, k:"g", num:o.num, pts:gagne(o) }); if(depense(o)) H.push({ d:String(o.fid.ts||o.date).slice(0,10), k:"u", num:o.num, pts:-depense(o) }); });
    (c.fidAj||[]).forEach(a => H.push({ d:a.d, k:"a", num:"", pts:n0(a.pts), motif:a.motif||"", by:a.by||"" })); const r = compte(c, commandes).reprise; if(r) H.push({ d:c.created||"", k:"r", num:"", pts:r });
    return H.sort((a, b) => String(b.d).localeCompare(String(a.d)) || String(b.num).localeCompare(String(a.num)));
  }
  /* points de la livraison ; rappelé après une correction de commande livrée */
  function crediter(o, refaire){
    const r = regl(), c = C(o.clientId); if(!r.on || !c || c.walkin || (o.pointsAwarded && !refaire) || (refaire && !o.pointsAwarded)) return 0;
    const p = Math.floor(orderTotal(o)/r.per)*r.rate, de = n0(o.pointsAwarded); if(p===de) return 0;
    c.points = Math.max(0, n0(c.points)+p-de); o.pointsAwarded = p; log("Fidélité : "+(p>de?"+":"−")+Math.abs(p-de)+" pts à "+c.name+" ("+o.num+")"); return p-de;
  }

  /* ---------- utiliser ---------- */
  const libre = o => !!o && o.status!=="cancelled" && !o.delivered && !(o.shipments||[]).length && !(o.invoices||[]).length && !(o.returns||[]).length;
  const plafond = (total, dispo, du) => { const r = regl(); if(!r.on || dispo<r.min) return 0; const p = Math.floor(Math.min(dispo, total*r.part/100/r.val, (du==null?total:du)/r.val)+1e-9); return p>=r.min ? p : 0; };
  const maxi = o => libre(o) && !o.fid ? plafond(orderTotal(o), solde(o.clientId), orderDue(o)) : 0;
  /* répartit la remise sur les lignes, au franc près : chaque ligne garde un montant entier */
  function remiser(lignes, amt){
    const X = lignes.filter(l => lineAmt(l)>0), T = X.reduce((a, l) => a+lineAmt(l), 0); let fait = 0, cumul = 0;
    X.forEach(l => { const m = lineAmt(l); cumul += m; const part = Math.round(amt*cumul/T)-fait; fait += part; l.fidP = n0(l.price); l.price = (m-part)/n0(l.qty); });
  }
  const sansRemise = lignes => lignes.forEach(l => { if(l.fidP!=null){ l.price = l.fidP; delete l.fidP; } });
  const montant = o => o && o.fid ? L(o).reduce((a, l) => a+(l.fidP!=null ? Math.round(n0(l.qty)*n0(l.fidP))-lineAmt(l) : 0), 0) : 0;
  function appliquer(o, pts, plus){ const r = regl(), p = Math.min(Math.floor(n0(pts)), maxi(o)); if(p<r.min) return 0; const amt = Math.round(p*r.val); remiser(o.lines, amt); o.fid = { pts:p, amt, ts:now(), by:(me()||{}).name||"", ...(plus||{}) }; refreshStatus(o); log("Fidélité : "+p+" points utilisés sur "+o.num+", remise de "+fmt(amt)); return p; }
  function retirer(o){ if(!o.fid || !libre(o)) return false; log("Fidélité : remise retirée de "+o.num+", "+o.fid.pts+" points rendus"); sansRemise(o.lines); delete o.fid; refreshStatus(o); return true; }
  /* modifier une commande : on travaille sur les vrais prix, puis la remise est reposée sur la nouvelle version */
  function brouillon(o, lignes){ if(o.fid && libre(o)) sansRemise(lignes); return lignes; }
  function apresModif(o, client){
    if(o.fid && libre(o)){ const pts = n0(o.fid.pts), web = o.fid.web; sansRemise(o.lines); delete o.fid; const p = client===o.clientId ? appliquer(o, pts, web?{ web:1 }:{}) : 0; if(p<pts) return " · "+(p ? p+" points utilisés au lieu de "+pts : pts+" points rendus au client"); }
    if(o.delivered) crediter(o, true); return ""; }
  /* au comptoir : tout ce que le client peut utiliser sur cette vente */
  const comptoir = () => { const c = posClient(); return c && posState.lines.length ? plafond(posState.lines.reduce((s, l) => s+posAmt(l), 0), solde(c.id)) : 0; };
  const comptoirPts = () => posState && posState.fid ? comptoir() : 0, comptoirAmt = () => Math.round(comptoirPts()*regl().val);
  function comptoirPoser(o, pts){ if(!pts) return; const amt = Math.round(pts*regl().val); o.fid = { pts, amt, ts:now(), by:(me()||{}).name||"" }; log("Fidélité : "+pts+" points utilisés au comptoir sur "+o.num+", remise de "+fmt(amt)); }

  /* ---------- écrans ---------- */
  const P = n => qn(n)+" point"+(Math.abs(n)>1?"s":""), val = p => fmt(Math.round(p*regl().val));
  const note = o => montant(o) ? "Remise fidélité de "+fmt(montant(o))+" déjà déduite des prix ("+P(o.fid.pts)+")." : "";
  const comptoirHTML = () => { const m = comptoir(); return m ? `<label class="fd-pos"><input type="checkbox" id="pos-fid" ${posState.fid?"checked":""}><span>Utiliser ${P(m)}<small>Solde ${P(solde(posState.clientId))}</small></span><b>− ${val(m)}</b></label>` : ""; };
  function bouton(o){ if(!can("orders_edit") || !regl().on) return ""; return o.fid ? (libre(o) ? `<button class="btn ghost" data-fd="retirer:${o.id}">Retirer la remise fidélité</button>` : "") : maxi(o) ? `<button class="btn ghost" data-fd="ouvrir:${o.id}">Utiliser ses points</button>` : ""; }
  const resume = c => regl().on && c && !c.walkin && solde(c.id) ? `<span class="vt-tag">${P(solde(c.id))}</span>` : "";
  const QUOI = { g:"Gagnés", u:"Utilisés", a:"Geste commercial", r:"Points d'avant" };
  function fiche(c){
    const r = regl(), K = compte(c), H = histoire(c); if(c.walkin) return "";
    return `<div class="fd"><dl class="fd-k"><div><dt>Solde</dt><dd>${P(K.solde)}</dd></div><div><dt>Valeur</dt><dd>${val(K.solde)}</dd></div><div><dt>Gagnés</dt><dd>${qn(K.gagnes+K.reprise)}</dd></div><div><dt>Utilisés</dt><dd>${qn(K.utilises)}</dd></div></dl>
      <p class="muted">${!r.on ? "Le programme est arrêté : les points sont gardés, le client ne peut pas les utiliser." : K.manque ? "Un retour a repris "+P(K.manque)+" déjà utilisés. Les prochains achats les compensent." : K.solde>=r.min ? "Il peut les utiliser sur une commande pas encore livrée, au comptoir ou depuis le Portail." : "Il peut les utiliser à partir de "+P(r.min)+"."}</p>
      ${H.length ? `<ul class="fd-h">${H.slice(0,12).map(h => `<li><span>${QUOI[h.k]}${h.num?" · "+esc(h.num):""}${h.motif?" · "+esc(h.motif):""}<small>${frDate(h.d)}${h.by?" · "+esc(h.by):""}</small></span><b class="${h.pts<0?"m":""}">${h.pts<0?"− ":"+ "}${qn(Math.abs(h.pts))}</b></li>`).join("")}</ul>${H.length>12?`<p class="muted">Et ${H.length-12} lignes plus anciennes.</p>`:""}` : ""}
      ${isAdmin() ? `<button class="btn ghost" data-fd="geste:${c.id}">Ajouter ou retirer des points</button>` : ""}</div>`;
  }
  function reglages(){ const r = regl(), par = new Map(); (S.orders||[]).forEach(o => { const l = par.get(o.clientId); if(l) l.push(o); else par.set(o.clientId, [o]); });
    const tot = (S.clients||[]).reduce((a, c) => c.walkin ? a : a+compte(c, par.get(c.id)||[]).solde, 0), pc = r.rate*r.val/r.per*100;
    return `<div class="grid2">
      <div><label for="set-loyval">Valeur d'un point (F)</label><input type="number" id="set-loyval" value="${r.val}" min="1"></div>
      <div><label for="set-loymin">Utilisables à partir de (points)</label><input type="number" id="set-loymin" value="${r.min}" min="1"></div>
      <div><label for="set-loypart">Part maximum d'une commande (%)</label><input type="number" id="set-loypart" value="${r.part}" min="5" max="90"></div></div>
      <p class="muted" style="margin-top:8px">Un client gagne ${P(r.rate)} par ${fmt(r.per)} livrés, et ${P(r.min)} lui font ${val(r.min)} de remise. Le programme vous coûte au plus ${qn(pc)} % des ventes. Points en circulation : <b>${qn(tot)}</b>, soit <b>${val(tot)}</b>.</p>`; }
  function lireReglages(){ const g = (id, d, a, b) => { const e = el(id); return e ? Math.min(b, Math.max(a, Math.round(n0(e.value)||d))) : d; }, r = regl(); S.settings.loyaltyVal = g("set-loyval", r.val, 1, 100000); S.settings.loyaltyMin = g("set-loymin", r.min, 1, 1000000); S.settings.loyaltyPart = g("set-loypart", r.part, 5, 90); }

  /* ---------- Portail ---------- */
  function publier(c, commandes){ const r = regl(); if(!r.on || c.walkin) return undefined; const K = compte(c, commandes);
    return { solde:K.solde, val:r.val, min:r.min, part:r.part, per:r.per, rate:r.rate, h:histoire(c, commandes).slice(0,20).map(h => ({ d:h.d||"", k:h.k, num:h.num, pts:h.pts })) }; }
  const surCommande = o => montant(o) ? { fid:{ pts:n0(o.fid.pts), amt:montant(o) } } : {};
  /* demande faite avec la commande web : bornée par le solde du moment */
  function webTxt(wo, c, total){ const p = Math.floor(n0(wo.fidPts)); if(p<=0) return ""; const m = c ? Math.min(p, plafond(total, solde(c.id))) : 0;
    return `<div class="infobox" id="web-fid" style="margin-top:8px">${m ? `<b>Le client utilise ${P(m)}</b> : remise de ${val(m)}, à payer ${fmt(total-Math.round(m*regl().val))}.${m<p ? ` Il en demandait ${qn(p)}.` : ""}` : `<b>Le client demande à utiliser ${P(p)}</b>, mais son solde ne le permet plus. La commande part sans remise.`}</div>`; }

  /* ---------- actions ---------- */
  let K = null;
  const A = {
    ouvrir(id){ const o = S.orders.find(x => x.id===+id), m = o&&maxi(o); if(!m) return toast("Aucun point utilisable sur cette commande"); K = { id:o.id };
      openModal(`<div class="row" style="justify-content:space-between"><h3>Utiliser les points de ${esc(clientName(o.clientId))}</h3><button class="x" onclick="closeModal()" aria-label="Fermer">×</button></div>
        <p class="muted">Solde : ${P(solde(o.clientId))}. Sur cette commande de ${fmt(orderTotal(o))}, il peut en utiliser jusqu'à ${qn(m)}.</p>
        <label for="fd-n">Points à utiliser</label><input id="fd-n" type="number" inputmode="numeric" min="${regl().min}" max="${m}" value="${m}"><p id="fd-r" class="fd-r" aria-live="polite"></p>
        <div class="fd-p"><button class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn" data-fd="ok">Appliquer la remise</button></div>`);
      const maj = () => { const p = Math.floor(n0(el("fd-n").value)); el("fd-r").textContent = p>m || p<regl().min ? "Entre "+qn(regl().min)+" et "+P(m)+"." : "Remise de "+val(p)+", nouveau total "+fmt(orderTotal(o)-Math.round(p*regl().val))+"."; }; el("fd-n").oninput = maj; maj(); },
    async ok(){ if(!can("orders_edit")) return toast("Droit insuffisant"); const o = S.orders.find(x => x.id===(K||{}).id), p = Math.floor(n0(el("fd-n").value)); if(!o || p<regl().min || p>maxi(o)) return toast("Nombre de points à corriger"); appliquer(o, p); closeModal(); await save(); render(); toast("Remise fidélité de "+fmt(o.fid.amt)+" appliquée ✓"); },
    retirer(id){ const o = S.orders.find(x => x.id===+id); if(!o || !o.fid || !can("orders_edit")) return; confirmAction({ title:"Retirer la remise fidélité", message:`Les prix de <b>${esc(o.num)}</b> reviennent comme avant, et ${P(o.fid.pts)} retournent au client.`, okLabel:"Retirer la remise" }, async () => { if(!retirer(o)) return toast("Cette commande est déjà partie : sa remise ne change plus"); await save(); render(); toast("Remise retirée, points rendus ✓"); }); },
    geste(id){ const c = C(+id); if(!c || !isAdmin()) return; K = { c:c.id };
      openModal(`<div class="row" style="justify-content:space-between"><h3>Points de ${esc(c.name)}</h3><button class="x" onclick="closeModal()" aria-label="Fermer">×</button></div><p class="muted">Solde actuel : ${P(solde(c.id))}.</p>
        <label for="fd-g">Points à ajouter (ou à retirer avec un moins)</label><input id="fd-g" type="number" step="1" placeholder="ex. 50"><label for="fd-m">Motif</label><input id="fd-m" maxlength="120" placeholder="ex. retard de livraison">
        <div class="fd-p"><button class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn" data-fd="gesteok">Enregistrer</button></div>`); },
    async gesteok(){ const c = C((K||{}).c), p = Math.trunc(n0(el("fd-g").value)), m = el("fd-m").value.trim(); if(!c || !isAdmin()) return; if(!p || Math.abs(p)>1000000) return toast("Indiquez un nombre de points"); if(m.length<5) return toast("Motif obligatoire (5 caractères minimum)"); if(solde(c.id)+p<0) return toast("Il n'a que "+P(solde(c.id)));
      c.fidAj = (c.fidAj||[]).concat([{ id:uidNeuf(), pts:p, motif:m, d:today(), by:(me()||{}).name||"" }]); log("Fidélité : geste de "+(p>0?"+":"−")+Math.abs(p)+" pts pour "+c.name+" ("+m+")"); closeModal(); await save(); render(); toast("Solde : "+P(solde(c.id))+" ✓"); }
  };
  document.addEventListener("click", e => { const b = e.target.closest && e.target.closest("[data-fd]"); if(!b || b.disabled) return; const [a, x] = b.dataset.fd.split(":"); if(A[a]){ e.preventDefault(); A[a](x); } });
  document.addEventListener("change", e => { if(e.target.id==="pos-fid"){ posState.fid = e.target.checked; posState.paid = null; posRender(); } });
  return { regl, solde, compte, histoire, crediter, maxi, libre, remiser, appliquer, retirer, brouillon, apresModif, montant, note, comptoirHTML, comptoirPts, comptoirAmt, comptoirPoser, bouton, resume, fiche, reglages, lireReglages, publier, surCommande, webTxt };
})();
