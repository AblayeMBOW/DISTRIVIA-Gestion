/* DISTRIVIA Gestion — billetage en direct : écrans. Les règles sont dans billetage.js.
   Les actions passent par data-bil="action:valeur" et un seul écouteur sur la page (même principe que les lots). */
const BILV = (() => {
  const n0 = x => +x||0, tient = () => can("orders_pay"), etq = k => `<span class="bil-n b${k}">${BIL.nom(k)}</span>`;
  const session = () => cashSession();
  const ecartTxt = g => g===0 ? `<span class="bil-ok">Caisse juste</span>` : g>0 ? `<span class="bil-att">Excédent ${fmt(g)}</span>` : `<span class="bil-ko">Manquant ${fmt(-g)}</span>`;
  let occupe = false;

  /* ================== GRILLE DE SAISIE (nombre par coupure) ================== */
  /* G[id] = { d:{ coupure:nombre saisi }, live:{…}|null affiché et comparé, max:{…}|null, maj() } ; une case vide n'est pas un zéro compté */
  const G = {};
  function grille(id, o){ G[id] = { d:{}, live:null, maj:() => {}, ...o };
    const col = (t, L) => `<div class="bil-col"><div class="bil-ct">${t}</div>${L.map(k => `<div class="bil-r">${etq(k)}<div class="bil-q"><button type="button" data-bil="pas:${id}|${k}|-1" aria-label="Retirer ${BIL.nom(k)}">−</button><input type="number" min="0" step="1" inputmode="numeric" placeholder="0" data-bil-q="${id}|${k}" aria-label="Nombre de ${k==="500p"||n0(k)<500?"pièces":"billets"} de ${BIL.nom(k)}" value="${G[id].d[k]??""}"><button type="button" data-bil="pas:${id}|${k}|1" aria-label="Ajouter ${BIL.nom(k)}">+</button></div><span class="bil-t" data-bil-t="${id}|${k}">${ligneTxt(id, k)}</span></div>`).join("")}</div>`;
    return `<div class="bil-g" data-bil-g="${id}">${col("Billets", BIL.BILLETS)}${col("Pièces", BIL.PIECES)}</div>`; }
  function ligneTxt(id, k){ const g = G[id], n = g.d[k], m = n0(n)*BIL.val(k);
    if(g.live){ const a = n0(g.live[k]), saisi = n!=null && n!=="", e = n0(n)-a; return (saisi && e ? `<b class="${e<0?"bil-ko":"bil-att"}">${e>0?"+":"−"}${qn(Math.abs(e))}</b>` : saisi && a ? `<b class="bil-ok">=</b>` : "")+`<small>prévu ${qn(a)}</small>`; }
    return m ? fmt(m) : ""; }
  function lireGrille(id){ const g = G[id], r = {}; if(g) Object.keys(g.d).forEach(k => { const n = Math.max(0, Math.round(n0(g.d[k]))); if(n) r[k] = n; }); return r; }
  const touchee = id => !!G[id] && Object.values(G[id].d).some(v => v!=null && v!=="");
  function poser(id, d, zeros){ G[id].d = { ...(zeros ? Object.fromEntries(Object.keys(G[id].live||{}).map(k => [k, 0])) : {}), ...d }; BIL.TOUTES.forEach(k => { const i = document.querySelector(`[data-bil-q="${id}|${k}"]`); if(i) i.value = G[id].d[k]??""; ecrireLigne(id, k); }); G[id].maj(); }
  function ecrireLigne(id, k){ const t = document.querySelector(`[data-bil-t="${id}|${k}"]`); if(t) t.innerHTML = ligneTxt(id, k); }
  document.addEventListener("input", e => { const i = e.target.closest && e.target.closest("[data-bil-q]"); if(!i) return; const [id, k] = i.dataset.bilQ.split("|"); G[id].d[k] = i.value==="" ? "" : Math.max(0, Math.round(n0(i.value))); ecrireLigne(id, k); G[id].maj(); });
  // Entrée : coupure suivante, pour compter sans quitter le clavier
  document.addEventListener("keydown", e => { if(e.key!=="Enter" || !e.target.matches || !e.target.matches("[data-bil-q]")) return; e.preventDefault(); const L = [...e.target.closest("[data-bil-g]").querySelectorAll("[data-bil-q]")], s = L[L.indexOf(e.target)+1]; if(s){ s.focus(); s.select(); } });
  document.addEventListener("click", e => { const b = e.target.closest && e.target.closest("[data-bil]"); if(!b || b.disabled) return; const x = b.dataset.bil, i = x.indexOf(":"), a = i<0 ? x : x.slice(0, i), v = i<0 ? "" : x.slice(i+1); if(ACT[a]) ACT[a](v); });

  /* ================== ENCAISSEMENT EN ESPÈCES : billets remis, monnaie à rendre ================== */
  /* Z.e : billets touchés ; Z.s : rendu choisi par le caissier (null = proposé d'après le tiroir) */
  let Z = { e:{}, s:null, du:0, pieces:false, ouvert:false };
  const zoneNeuve = () => { Z = { e:{}, s:null, du:0, pieces:false, ouvert:false }; };
  const zoneHTML = () => `<div class="bil-z" id="bil-z"></div>`;
  function tiroir(){ const s = session(); return s ? BIL.etat(s).live : {}; }
  /* appelé à chaque changement du montant remis ou du montant dû */
  function zoneMaj(du){ const z = el("bil-z"), r = el("chg-recv"); if(!z || !r) return; const recu = Math.round(n0(r.value));
    if(recu!==BIL.total(Z.e)){ Z.e = {}; Z.s = null; Z.ouvert = false; } if(du!==Z.du) Z.s = null; Z.du = du;
    z.innerHTML = zoneTxt(); }
  function rendu(){ const m = BIL.total(Z.e)-Z.du; if(!(m>0)) return { m:0, d:{} }; const a = m-m%5; return { m, a, d:Z.s || BIL.composer(BIL.plus(tiroir(), Z.e), a) }; }
  function zoneTxt(){ const L = Z.pieces ? BIL.TOUTES : BIL.BILLETS, a = !BIL.vide(Z.e), R = rendu();
    return `<div class="bil-zt">Touchez les billets reçus</div><div class="bil-zb">${L.map(k => `<button type="button" class="bil-b b${k}" data-bil="recu:${k}" aria-label="Ajouter ${BIL.nom(k)} reçu">${BIL.nom(k)}${Z.e[k] ? `<i>${Z.e[k]}</i>` : ""}</button>`).join("")}<button type="button" class="vt-link" data-bil="pieces">${Z.pieces?"Billets seuls":"Pièces"}</button>${a?`<button type="button" class="vt-link" data-bil="effacer">Effacer</button>`:""}</div>`
      +(a && R.m>0 ? `<div class="bil-rd">${R.d ? `<div><span>Rendez</span> <b>${BIL.cles(R.d).length ? BIL.txt(R.d) : "—"}</b> <button type="button" class="vt-link" data-bil="autre">${Z.ouvert?"Fermer":"Autres coupures"}</button></div>${Z.s && BIL.total(Z.s)!==R.a ? `<p class="bil-ko">Vous rendez ${fmt(BIL.total(Z.s))} au lieu de ${fmt(R.a)}.</p>` : ""}`
        : `<p class="bil-att">Le tiroir n'a pas la monnaie connue pour rendre ${fmt(R.m)}. <button type="button" class="vt-link" data-bil="autre">${Z.ouvert?"Fermer":"Indiquer les billets rendus"}</button></p>`}
        ${Z.ouvert ? `<div class="bil-zb">${BIL.TOUTES.filter(k => BIL.val(k)<=R.m).map(k => `<button type="button" class="bil-b b${k}" data-bil="rendre:${k}" aria-label="Rendre ${BIL.nom(k)}">${BIL.nom(k)}${(Z.s||{})[k] ? `<i>${Z.s[k]}</i>` : ""}</button>`).join("")}<button type="button" class="vt-link" data-bil="rendre0">Remettre à zéro</button></div>` : ""}</div>` : ""); }
  function repeindre(){ const z = el("bil-z"); if(z) z.innerHTML = zoneTxt(); }
  function poserRecu(){ const r = el("chg-recv"); r.value = BIL.total(Z.e)||""; Z.s = null; r.dispatchEvent(new Event("input", { bubbles:true })); repeindre(); }
  /* billets de l'opération à enregistrer, ou rien si le caissier ne les a pas indiqués */
  function zoneLire(montant){ if(BIL.vide(Z.e)) return {}; const b = { e:{ ...Z.e }, s:{} }, m = BIL.total(Z.e)-montant; if(m<0) return {};
    if(m>0){ const R = Z.du===montant ? rendu().d : BIL.composer(BIL.plus(tiroir(), Z.e), m-m%5); if(!R) return {}; b.s = { ...R }; } return BIL.accord(b, montant) ? { bil:b } : {}; }
  const renduTxt = p => p && p.bil && !BIL.vide(p.bil.s) ? `<div class="bil-rx">${BIL.txt(p.bil.s)}</div>` : "";

  /* ================== SORTIE D'ESPÈCES : billets pris dans le tiroir (facultatif) ================== */
  function sortieHTML(titre){ G.out = null; return `<details class="bil-d" id="bil-out"><summary>${titre} <span id="bil-out-t"></span></summary><div class="row bil-px"><button type="button" class="btn sm ghost" data-bil="proposer">Proposer selon le tiroir</button></div>${grille("out", { maj:sortieMaj })}</details>`; }
  function sortieMaj(){ const t = el("bil-out-t"), m = BIL.total(lireGrille("out")); if(t) t.textContent = m ? ": "+fmt(m) : ""; }
  /* { bil } à joindre à l'opération, ou { ko } si le détail ne fait pas le montant */
  function sortieLire(montant, entre){ const d = lireGrille("out"); if(!el("bil-out") || BIL.vide(d)) return {}; if(BIL.total(d)!==montant) return { ko:"Les billets indiqués font "+fmt(BIL.total(d))+", pas "+fmt(montant) };
    return { bil:entre ? { e:d, s:{} } : { e:{}, s:d } }; }

  /* ================== PANNEAU DE LA CAISSE ================== */
  function panneau(s){ const E = BIL.etat(s), T = tient(), L = BIL.cles(E.live);
    const etat = E.faux ? `<span class="badge alert">À recompter</span>` : E.aDetailler ? `<span class="badge pending">${fmt(Math.abs(E.aDetailler))} à préciser</span>` : `<span class="badge ok">À jour</span>`;
    return `<div class="panel bil-p"><div class="bil-h"><div><h3>Billetage en direct ${etat}</h3><p class="muted">${E.dernier ? `Dernier comptage ${frDateTime(E.dernier.ts)} par ${esc(E.dernier.by||"")} : ${ecartTxt(E.ecart)}` : "Tiroir pas encore compté depuis l'ouverture"}</p></div><div class="bil-tot"><b>${fmt(E.total)}</b></div></div>
      ${L.length ? `<div class="bil-k">${BIL.TOUTES.filter(k => BIL.BILLETS.includes(k) || E.live[k]).map(k => `<div class="bil-c b${k} ${E.live[k]?"":"z"} ${E.live[k]<0?"ko":""}"><span>${BIL.nom(k)}${k==="500p"?" pièce":""}</span><b>${qn(E.live[k]||0)}</b></div>`).join("")}</div>` : `<p class="empty">Comptez le tiroir pour démarrer le billetage.</p>`}
      ${E.aDetailler && !E.faux ? `<p class="bil-info">${E.aDetailler>0?"Entrées":"Sorties"} d'espèces enregistrées sans le détail des billets : <b>${fmt(Math.abs(E.aDetailler))}</b>.${T?` <button class="vt-link" data-bil="detailler">Préciser les billets</button>`:""}</p>` : ""}${E.faux ? `<p class="bil-info bil-ko">Il est sorti plus de billets d'une coupure qu'il n'y en avait. Comptez le tiroir pour repartir juste.</p>` : ""}
      <div class="row bil-a">${T?`<button class="btn sm b" data-bil="compter">Compter le tiroir</button><button class="btn sm ghost" data-bil="echanger">Faire de la monnaie</button>`:""}<button class="btn sm ghost" data-bil="suivi:${s.id}">Évolution</button></div></div>`; }

  const tete = t => `<div class="row" style="justify-content:space-between"><h3>${t}</h3><button class="x" onclick="closeModal()" aria-label="Fermer">×</button></div>`;
  const large = () => { const m = el("modal").querySelector(".modal"); if(m) m.classList.add("bil-m"); };
  const pied = (id, t) => `<div class="bil-f"><button class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn b" id="${id}">${t}</button></div>`;
  async function ajouter(v, trace, msg){ if(occupe) return; const s = session(); if(!s) return toast("La caisse n'est plus ouverte"); occupe = true;
    try{ s.bil = (s.bil||[]).concat([{ id:nid(), ts:now(), by:me().name, ...v }]); log(trace); closeModal(); const ok = await save(); render(); toast(ok===false ? msg+" Envoi au serveur dès le retour du réseau." : msg); } finally { occupe = false; } }

  /* ---------- compter le tiroir : à tout moment, sans fermer la caisse ---------- */
  function compter(){ const s = session(); if(!s || !tient()) return; const E = BIL.etat(s);
    openModal(`${tete("Compter le tiroir")}<p class="muted">Espèces attendues : <b>${fmt(E.theo)}</b>. Entrée passe à la coupure suivante.</p>${grille("cpt", { live:E.live, maj })}
      <div class="bil-s"><span>Compté</span><b id="bil-cs">—</b><span id="bil-cg"></span></div><label for="bil-note">Observation</label><input id="bil-note" maxlength="140" placeholder="Écart expliqué, relève de caissier…">${pied("bil-ok","Enregistrer le comptage")}`); large();
    function maj(){ const t = touchee("cpt"), m = BIL.total(lireGrille("cpt")); el("bil-cs").textContent = t ? fmt(m) : "—"; el("bil-cg").innerHTML = t ? ecartTxt(m-E.theo) : ""; }
    el("bil-ok").onclick = () => { if(!touchee("cpt") && E.theo) return toast("Indiquez le nombre de billets et de pièces"); const c = lireGrille("cpt"), s1 = session(); if(!s1) return toast("La caisse n'est plus ouverte"); const E1 = BIL.etat(s1), g = BIL.total(c)-E1.theo;
      return ajouter({ k:"compte", ...BIL.separer(BIL.moins(c, E1.live)), c, g, note:el("bil-note").value.trim() }, "Tiroir compté — "+fmt(BIL.total(c))+" / attendu "+fmt(E1.theo)+" (écart "+fmt(g)+")", g ? "Comptage enregistré : "+(g>0?"excédent ":"manquant ")+fmt(Math.abs(g))+"." : "Comptage enregistré : caisse juste."); }; }

  /* ---------- faire de la monnaie : même valeur, autres coupures ---------- */
  function echanger(){ const s = session(); if(!s || !tient()) return;
    openModal(`${tete("Faire de la monnaie")}<p class="muted">La valeur du tiroir ne change pas, seulement les coupures.</p><h4 class="ds-subh">Billets donnés</h4>${grille("don", { maj })}<h4 class="ds-subh">Billets et pièces reçus</h4>${grille("rec", { maj })}<div class="bil-s"><span id="bil-es"></span></div>${pied("bil-ok","Enregistrer l'échange")}`); large();
    function maj(){ const a = BIL.total(lireGrille("don")), b = BIL.total(lireGrille("rec")); el("bil-es").innerHTML = `Donné <b>${fmt(a)}</b>, reçu <b>${fmt(b)}</b>${a!==b ? ` <span class="bil-ko">différence ${fmt(Math.abs(a-b))}</span>` : a ? ` <span class="bil-ok">échange juste</span>` : ""}`; } maj();
    el("bil-ok").onclick = () => { const d = lireGrille("don"), r = lireGrille("rec"), s1 = session(); if(BIL.vide(d)) return toast("Indiquez les billets donnés"); if(BIL.total(d)!==BIL.total(r)) return toast("Donné et reçu doivent avoir la même valeur"); if(!s1) return toast("La caisse n'est plus ouverte");
      return ajouter({ k:"echange", e:r, s:d }, "Monnaie échangée — "+BIL.txt(d)+" contre "+BIL.txt(r), "Échange enregistré."); }; }

  /* ---------- préciser les billets des opérations enregistrées sans détail ---------- */
  function detailler(){ const s = session(); if(!s || !tient()) return; const E = BIL.etat(s), A = E.aDetailler; if(!A) return toast("Tout est déjà détaillé");
    const der = E.dernier, L = BIL.evolution(s).filter(r => r.op && !r.b && r.montant && !(der && String(r.ts).replace("T"," ")<der.ts));
    openModal(`${tete("Préciser les billets")}<p class="muted">${A>0?"Reçu":"Sorti"} sans détail : <b>${fmt(Math.abs(A))}</b>.</p>${L.length ? `<div class="bil-l">${L.slice(-8).map(r => `<div><span>${esc(String(r.ts||"").slice(11,16))} ${esc(r.label)}</span><b>${r.montant<0?"− ":""}${fmt(Math.abs(r.montant))}</b></div>`).join("")}${L.length>8?`<div class="muted">et ${L.length-8} autre(s)</div>`:""}</div>` : ""}
      <h4 class="ds-subh">Entrés dans le tiroir</h4>${grille("ent", { maj })}<details class="bil-d" ${A<0?"open":""}><summary>Sortis du tiroir (monnaie rendue, dépense)</summary>${grille("sor", { maj })}</details><div class="bil-s"><span id="bil-es"></span></div>${pied("bil-ok","Enregistrer")}`); large();
    const reste = a => a-(BIL.total(lireGrille("ent"))-BIL.total(lireGrille("sor")));
    function maj(){ const r = reste(A); el("bil-es").innerHTML = r ? `Reste à préciser <b>${r<0?"− ":""}${fmt(Math.abs(r))}</b>` : `<span class="bil-ok">Tout est précisé</span>`; } maj();
    el("bil-ok").onclick = () => { const e = lireGrille("ent"), x = lireGrille("sor"), s1 = session(); if(BIL.vide(e) && BIL.vide(x)) return toast("Indiquez les billets"); if(!s1) return toast("La caisse n'est plus ouverte"); const a = BIL.etat(s1).aDetailler, r = reste(a);
      if(a>0 ? r<0||r>a : r>0||r<a) return toast("Les billets indiqués ne correspondent pas aux "+fmt(Math.abs(a))+" à préciser");
      return ajouter({ k:"detail", e, s:x }, "Billets précisés — "+fmt(a-r), "Billets enregistrés."); }; }

  /* ================== ÉVOLUTION ================== */
  function tableauHTML(E, compte){ const K = BIL.cles(E.ouverture, E.entres, E.sortis, E.live, compte||{}); if(!K.length) return ""; const c = v => v ? qn(v) : "", aj = !BIL.vide(E.ajuste);
    return `<div class="tablewrap"><table data-nosort class="bil-tb"><tr><th>Coupure</th><th class="num">Ouverture</th><th class="num">Entrés</th><th class="num">Sortis</th>${aj?`<th class="num">Corrigés au comptage</th>`:""}<th class="num">${compte?"Prévu":"En caisse"}</th>${compte?`<th class="num">Compté</th>`:""}<th class="num">Valeur</th></tr>
      ${K.map(k => `<tr><td>${etq(k)}${k==="500p"?` <small class="muted">pièce</small>`:""}</td><td class="num">${c(E.ouverture[k])}</td><td class="num">${c(E.entres[k])}</td><td class="num">${c(E.sortis[k])}</td>${aj?`<td class="num">${E.ajuste[k]>0?"+":""}${c(E.ajuste[k])}</td>`:""}<td class="num"><b>${qn(E.live[k]||0)}</b></td>${compte?`<td class="num"><b>${qn(compte[k]||0)}</b></td>`:""}<td class="num">${fmt(((compte||E.live)[k]||0)*BIL.val(k))}</td></tr>`).join("")}
      <tr class="bil-tt"><td colspan="${3+1+(aj?1:0)+(compte?1:0)}">Total</td><td class="num"></td><td class="num"><b>${fmt(BIL.total(compte||E.live))}</b></td></tr></table></div>`; }
  function suivi(id){ const s = (S.cashSessions||[]).find(x => String(x.id)===String(id)); if(!s) return; const E = bilan(s), L = BIL.evolution(s);
    const mvt = r => { if(!r.b) return r.montant ? `<span class="bil-att">billets non précisés</span>` : ""; const a = BIL.txt(r.b.e), b = BIL.txt(r.b.s); return r.k==="compte" ? `${esc(BIL.txt(r.c)||"tiroir vide")} <br>${ecartTxt(n0(r.g))}` : (a?`<span class="bil-ok">+ ${a}</span>`:"")+(a&&b?"<br>":"")+(b?`<span class="bil-ko">− ${b}</span>`:""); };
    openModal(`${tete("Évolution du billetage")}<p class="muted">Caisse ouverte le ${frDateTime(s.openedAt)} par ${esc(s.openedBy||"")}${s.closedAt?`, clôturée le ${frDateTime(s.closedAt)}`:""}.</p>${tableauHTML(E, s.closedAt ? s.billet : null)}
      <h4 class="ds-subh">Heure par heure</h4><div class="bil-ev">${L.slice().reverse().slice(0,300).map(r => `<div class="bil-e ${r.k||""}"><time>${esc(String(r.ts||"").slice(11,16))}<small>${esc(frDate(String(r.ts||"").slice(0,10)))}</small></time><div><b>${esc(r.label)}</b><div class="bil-em">${mvt(r)}</div><small>${esc(r.by||"")}</small></div><div class="bil-es">${r.montant?`<b>${r.montant<0?"−":"+"} ${fmt(Math.abs(r.montant))}</b>`:""}<small>tiroir ${fmt(BIL.total(r.apres))}</small></div></div>`).join("")}</div>`); large(); }
  /* session clôturée : chiffres figés à la clôture ; sinon calculés */
  const bilan = s => s.bilan ? { ouverture:s.openingBillet||{}, entres:s.bilan.e||{}, sortis:s.bilan.s||{}, ajuste:s.bilan.a||{}, live:s.bilan.p||{}, aDetailler:n0(s.bilan.r) } : BIL.etat(s);

  /* ================== CLÔTURE ================== */
  function clotureHTML(s){ const E = BIL.etat(s); return `<label>Espèces comptées, coupure par coupure</label>${grille("ccb", { live:E.live, maj:() => el("cc-counted").dispatchEvent(new Event("bil")) })}<button type="button" class="vt-link" data-bil="global">Saisir seulement le total</button>`; }
  /* ce qui reste dans le tiroir et ce qui part à la banque, coupure par coupure */
  function gardeHTML(c, keep){ if(keep==null || BIL.vide(c)) return ""; const t = BIL.total(c); if(keep>t) return `<p class="bil-ko">Vous gardez plus que les ${fmt(t)} comptés.</p>`; const r = BIL.garder(c, keep);
    return r ? `<p class="bil-gd"><span>Gardez</span> <b>${BIL.txt(r.garde)||"rien"}</b><br><span>Versez ${fmt(t-keep)}</span> <b>${BIL.txt(r.verse)||"rien"}</b></p>` : `<p class="bil-att">Les billets comptés ne permettent pas de garder exactement ${fmt(keep)}.</p>`; }
  const figer = E => ({ e:E.entres, s:E.sortis, a:E.ajuste, p:E.live, r:E.aDetailler });

  const ACT = {
    pas:v => { const [id, k, d] = v.split("|"), g = G[id], n = Math.max(0, n0(g.d[k])+(+d)); g.d[k] = n; const i = document.querySelector(`[data-bil-q="${id}|${k}"]`); if(i){ i.value = n; i.dispatchEvent(new Event("input", { bubbles:true })); } },
    recu:k => { Z.e[k] = n0(Z.e[k])+1; poserRecu(); }, effacer:() => { Z.e = {}; Z.ouvert = false; poserRecu(); }, pieces:() => { Z.pieces = !Z.pieces; repeindre(); },
    autre:() => { Z.ouvert = !Z.ouvert; if(Z.ouvert && !Z.s) Z.s = { ...(rendu().d||{}) }; else if(!Z.ouvert && Z.s && BIL.total(Z.s)!==rendu().a) Z.s = null; repeindre(); }, rendre:k => { Z.s = BIL.plus(Z.s||{}, { [k]:1 }); repeindre(); }, rendre0:() => { Z.s = {}; repeindre(); },
    proposer:() => { const i = el("ox-amt")||el("tk-amt"), m = Math.round(n0(i && i.value)); if(!(m>0)) return toast("Indiquez d'abord le montant"); const d = BIL.composer(tiroir(), m); if(!d) return toast("Le tiroir ne permet pas de faire exactement "+fmt(m)); poser("out", d); },
    global:() => { poser("ccb", {}); el("cc-tot").hidden = false; const c = el("cc-counted"); c.readOnly = false; c.value = ""; c.focus(); c.dispatchEvent(new Event("input", { bubbles:true })); },
    compter, echanger, detailler, suivi };
  return { grille, lireGrille, touchee, zoneNeuve, zoneHTML, zoneMaj, zoneLire, renduTxt, sortieHTML, sortieLire, panneau, suivi, bilan, clotureHTML, gardeHTML, figer, ecartTxt, etq };
})();
