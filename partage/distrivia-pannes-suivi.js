/* ============================================================
   DISTRIVIA — Suivi des pannes, administrateurs seulement
   Fichier identique dans Gestion et le Workspace (vérifié par t67_pannes). Lit les rapports envoyés par distrivia-pannes.js,
   les regroupe par problème, prévient la direction et garde ce qui a été corrigé (collection « pannes_etat »).

   Tout ce qui est lu ici a pu être écrit par un visiteur du Portail : c'est du texte, toujours échappé, jamais du code.
   ============================================================ */
(function(w){
  "use strict";
  let C = null, rows = [], etats = {}, pret = false, refus = false, ouvert = null, filtre = "ouvertes", stops = [], qui = null;
  const MAX = 200, H24 = 86400000, VU = "distrivia-pannes-vu-";
  const APP = { gestion:"Gestion", portail:"Portail", workspace:"Workspace" };
  const RANG = ["ouverture","vide","ecran","envoi","action","erreur","fichier","lenteur","essai"];
  const esc = s => String(s??"").replace(/[&<>"']/g, c => ({ "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;" })[c]);
  const ms = t => t && t.toMillis ? t.toMillis() : Date.now();                 // horodatage du serveur ; en attente : maintenant
  const S = (n, un, des) => n+" "+(n>1 ? (des||un+"s") : un);
  const quand = t => { const d = new Date(t), j = new Date(), h = d.toLocaleTimeString("fr-FR", { hour:"2-digit", minute:"2-digit" }), hier = new Date(j); hier.setDate(j.getDate()-1);
    return d.toDateString()===j.toDateString() ? "aujourd'hui à "+h : d.toDateString()===hier.toDateString() ? "hier à "+h : "le "+d.toLocaleDateString("fr-FR", { day:"numeric", month:"long" })+" à "+h; };
  /* En mots simples : ce que la personne a vécu */
  const titre = g => { const e = g.lieu ? " « "+g.lieu+" »" : ""; return ({
    ouverture:"L'application ne s'est pas ouverte", vide:"L'écran"+e+" est resté vide", ecran:"L'écran"+e+" ne s'est pas affiché",
    envoi:(g.lieu||"Un envoi")+" : refusé par le serveur", action:"Une action n'a pas abouti"+(e ? " sur l'écran"+e : ""), erreur:"Erreur en arrière-plan"+(e ? " sur l'écran"+e : ""),
    fichier:"Un fichier de l'application n'est pas arrivé", lenteur:"Ouverture trop longue", essai:"Essai de l'alerte" })[g.genre] || "Problème"; };
  const faible = g => g.genre==="fichier" || g.genre==="lenteur";               // presque toujours le réseau de la personne

  function groupes(){
    const M = new Map();
    rows.forEach(r => {
      const t = ms(r.at); let g = M.get(r.sig);
      if(!g) M.set(r.sig, g = { sig:r.sig, app:r.app, genre:r.genre, lieu:r.lieu, msg:r.msg, pile:r.pile, dernier:0, premier:t, L:[] });
      g.L.push(r); if(t<g.premier) g.premier = t; if(t>g.dernier){ g.dernier = t; g.version = r.version; }
      if(RANG.indexOf(r.genre)<RANG.indexOf(g.genre)){ g.genre = r.genre; g.lieu = r.lieu; }
    });
    return [...M.values()].map(g => {
      const e = etats[g.sig]; g.postes = new Set(g.L.map(r => r.poste)).size;
      g.corrigee = !!e && ms(e.at)>=g.dernier; g.revenue = !!e && !g.corrigee; g.par = e && e.par; g.le = e && ms(e.at);
      const recents = new Set(g.L.filter(r => Date.now()-ms(r.at)<H24).map(r => r.poste)).size;
      g.alerte = !g.corrigee && (!faible(g) || recents>=3);                     // réseau : seulement si 3 appareils sont touchés en 24 h
      return g;
    }).sort((a, b) => a.corrigee-b.corrigee || b.alerte-a.alerte || b.dernier-a.dernier);
  }
  const alertes = () => C && C.admin() ? groupes().filter(g => g.alerte).map(g => ({ grave:g.genre!=="erreur" && g.genre!=="essai", titre:APP[g.app]+" : "+titre(g), detail:S(g.postes, "appareil")+", dernière fois "+quand(g.dernier)+"."+(g.revenue ? " Revenue après correction." : ""), sig:g.sig })) : [];

  /* ---------- qui a été touché : seul l'identifiant du compte est reçu, le nom vient de la base ---------- */
  const PROFIL = { visiteur:"un visiteur", client:"un client", fournisseur:"un fournisseur", employe:"un employé" };
  const nom = r => { let n = ""; try{ n = r.uid ? C.nom(r.uid, r.profil) : ""; }catch(e){} return n ? n+(r.profil==="client" ? " (client)" : r.profil==="fournisseur" ? " (fournisseur)" : "") : PROFIL[r.profil]||"une personne"; };
  function touches(g){
    const N = new Map(); g.L.forEach(r => { const n = nom(r); if(!N.has(n)) N.set(n, new Set()); N.get(n).add(r.poste); });
    return [...N].slice(0, 6).map(([n, p]) => n+(PROFIL_SEUL(n) && p.size>1 ? " × "+p.size : "")).join(", ")+(N.size>6 ? " et "+(N.size-6)+" autres" : "");
  }
  const PROFIL_SEUL = n => Object.values(PROFIL).includes(n);
  const compte = (g, k) => { const M = {}; g.L.forEach(r => { const v = r[k]||"inconnu"; M[v] = (M[v]||0)+1; }); return Object.entries(M).sort((a, b) => b[1]-a[1]).slice(0, 4).map(([v]) => v).join(" ; "); };
  const texte = g => ["Panne DISTRIVIA à corriger", "Application : "+APP[g.app]+(g.version ? " (version "+g.version+")" : ""), "Ce qui s'est passé : "+titre(g), "Erreur : "+g.msg, g.pile ? "Endroit dans le code :\n"+g.pile : "",
    "Appareils : "+compte(g, "appareil"), "Largeurs d'écran : "+compte(g, "largeur"), "Première fois : "+new Date(g.premier).toISOString(), "Dernière fois : "+new Date(g.dernier).toISOString(), "Signalements : "+g.L.length+" sur "+S(g.postes, "appareil"), "Repère : "+g.sig].filter(Boolean).join("\n");

  /* ---------- écran ---------- */
  const CSS = `.pn{max-width:880px} .pn-h{display:flex;justify-content:space-between;align-items:flex-start;gap:12px 20px;flex-wrap:wrap;margin-bottom:16px} .pn-h>div:first-child{flex:1 1 320px} .pn-h p{margin:0;font-size:14px;line-height:1.5;color:var(--ds-text-2)} .pn-h p b{display:block;font-size:18px;line-height:1.35;font-weight:600;color:var(--ds-text)}
.pn-f{display:flex;flex-wrap:wrap;gap:4px;margin-bottom:12px} .pn-f button{min-height:40px;padding:6px 12px;border:1px solid transparent;border-radius:8px;background:none;color:var(--ds-text-2);font:500 14px/1.3 var(--ds-font-ui,inherit);cursor:pointer} .pn-f button[aria-pressed=true]{background:var(--ds-surface);border-color:var(--ds-border-strong);color:var(--ds-text)}
.pn-l{margin:0;padding:0;list-style:none;border:1px solid var(--ds-border);border-radius:12px;background:var(--ds-surface);overflow:hidden} .pn-l>li+li{border-top:1px solid var(--ds-border)}
.pn-t{display:grid;grid-template-columns:10px minmax(0,1fr) auto;gap:4px 12px;align-items:baseline;width:100%;min-height:56px;padding:12px 16px;border:0;background:none;color:var(--ds-text);font:400 14px/1.45 var(--ds-font-ui,inherit);text-align:left;cursor:pointer} .pn-t:hover{background:var(--ds-sunken)} .pn-t:focus-visible{outline:2px solid var(--ds-focus,currentColor);outline-offset:-2px}
.pn-t i{width:10px;height:10px;border-radius:50%;background:var(--ds-text-3)} .pn-t i.grave{background:var(--ds-danger)} .pn-t i.ok{background:var(--ds-success)} .pn-t b{font-weight:600;overflow-wrap:anywhere} .pn-t span{color:var(--ds-text-2);font-size:13px} .pn-t span.s{grid-column:2/-1}
.pn-d{padding:12px 16px 16px 38px;font-size:14px;line-height:1.5} .pn-d dl{display:grid;grid-template-columns:auto minmax(0,1fr);gap:6px 16px;margin:0 0 12px} .pn-d dt{color:var(--ds-text-2)} .pn-d dd{margin:0;overflow-wrap:anywhere} .pn-d pre{margin:0 0 12px;padding:12px;border-radius:8px;background:var(--ds-sunken);color:var(--ds-text);font-size:12px;line-height:1.5;white-space:pre-wrap;overflow-wrap:anywhere;max-height:220px;overflow:auto} .pn-d summary{min-height:36px;line-height:36px;color:var(--ds-text-2);cursor:pointer} .pn-a{display:flex;gap:8px;flex-wrap:wrap} .pn-a .btn{min-height:40px}
@media(max-width:760px){ .pn-t{grid-template-columns:10px minmax(0,1fr)} .pn-t>span:not(.s){grid-column:2} .pn-d{padding-left:16px} .pn-d dl{grid-template-columns:minmax(0,1fr);gap:0} .pn-d dd{margin-bottom:8px} .pn-a .btn,.pn-h .btn{flex:1 1 140px;min-height:44px} }`;
  function vue(){
    if(!document.getElementById("pn-css")){ const s = document.createElement("style"); s.id = "pn-css"; s.textContent = CSS; document.head.appendChild(s); }
    return '<div class="pn" id="pn-zone">'+corps()+'</div>';
  }
  function corps(){
    if(refus) return '<div class="panel"><p class="empty">Le suivi des pannes attend son activation dans la base (règles Firestore 2.5). Aucune panne n\'est perdue : les appareils gardent leurs rapports 7 jours.</p></div>';
    if(!pret) return '<div class="panel"><p class="empty" role="status">Chargement des pannes…</p></div>';
    const G = groupes(), T = { ouvertes:G.filter(g => g.alerte), surveiller:G.filter(g => !g.corrigee && !g.alerte), corrigees:G.filter(g => g.corrigee) }, A = T.ouvertes, L = T[filtre];
    return `<div class="pn-h"><div><p><b>${A.length ? S(A.length, "panne")+" à traiter" : "Aucune panne à traiter"}</b>Quand un écran plante chez un client ou un employé, dans Gestion, le Portail ou le Workspace, il apparaît ici.</p></div>
      <button class="btn sm ghost sec" id="pn-essai">Tester l'alerte</button></div>
      <div class="pn-f" role="group" aria-label="Pannes affichées">${[["ouvertes","À traiter"],["surveiller","À surveiller"],["corrigees","Corrigées"]].map(([k, l]) => `<button data-pn-f="${k}" aria-pressed="${filtre===k}">${l} (${T[k].length})</button>`).join("")}</div>
      ${filtre==="surveiller" && L.length ? '<p class="muted" style="margin:0 0 12px">Souvent le réseau de la personne. L\'alerte part si 3 appareils sont touchés en 24 heures.</p>' : ""}
      ${L.length ? `<ul class="pn-l">${L.map(ligne).join("")}</ul>` : `<div class="panel"><p class="empty">${{ ouvertes:"Aucun écran n'a planté.", surveiller:"Rien à surveiller.", corrigees:"Aucune panne marquée comme corrigée." }[filtre]}</p></div>`}
      ${rows.length>=MAX ? `<p class="muted" style="margin-top:10px">Les ${MAX} derniers signalements sont affichés.</p>` : ""}`;
  }
  function ligne(g){
    const on = ouvert===g.sig;
    return `<li><button class="pn-t" data-pn="${esc(g.sig)}" aria-expanded="${on}"><i class="${g.corrigee ? "ok" : g.alerte && g.genre!=="erreur" && g.genre!=="essai" ? "grave" : ""}" aria-hidden="true"></i><b>${esc((APP[g.app]||g.app)+" : "+titre(g))}</b><span>${esc(quand(g.dernier))}</span>
      <span class="s">${esc(S(g.postes, "appareil"))}, ${esc(touches(g))}${g.revenue ? ". <b>Revenue après correction</b>" : ""}</span></button>
      ${on ? `<div class="pn-d"><dl><dt>Première fois</dt><dd>${esc(quand(g.premier))}</dd><dt>Appareils</dt><dd>${esc(compte(g, "appareil"))}</dd>${g.corrigee ? `<dt>Corrigée</dt><dd>${esc(quand(g.le))}${g.par ? " par "+esc(g.par) : ""}</dd>` : ""}</dl>
        <details><summary>Détail technique</summary><pre>${esc(texte(g))}</pre></details>
        <div class="pn-a"><button class="btn sm b" data-pn-copie="${esc(g.sig)}">Copier pour la réparation</button><button class="btn sm ghost sec" data-pn-${g.corrigee ? "rouvrir" : "corrige"}="${esc(g.sig)}">${g.corrigee ? "Remettre à traiter" : "Marquer comme corrigée"}</button></div></div>` : ""}</li>`;
  }
  function dessiner(){ const z = document.getElementById("pn-zone"); if(!z) return; const a = document.activeElement, k = a && z.contains(a) && a.dataset.pn; z.innerHTML = corps(); brancher(); if(k){ const b = z.querySelector('[data-pn="'+CSS_ESC(k)+'"]'); if(b) b.focus(); } }
  const CSS_ESC = s => w.CSS && w.CSS.escape ? w.CSS.escape(s) : s;
  function brancher(){
    const z = document.getElementById("pn-zone"); if(!z) return;
    const sur = (a, f) => z.querySelectorAll("["+a+"]").forEach(b => b.onclick = () => f(b.getAttribute(a), b));
    sur("data-pn", s => { ouvert = ouvert===s ? null : s; dessiner(); });
    sur("data-pn-f", f => { filtre = f; ouvert = null; dessiner(); });
    sur("data-pn-copie", s => { const g = groupes().find(x => x.sig===s); if(!g) return; const t = texte(g);
      Promise.resolve().then(() => navigator.clipboard.writeText(t)).then(() => C.dire("Copié. Collez ce texte à Claude pour la réparation."), () => { const d = z.querySelector(".pn-d details"); if(d) d.open = true; C.dire("Copie refusée par le navigateur : le texte est affiché, copiez-le à la main."); }); });
    sur("data-pn-corrige", s => ecrire(s, true)); sur("data-pn-rouvrir", s => ecrire(s, false));
    const e = document.getElementById("pn-essai"); if(e) e.onclick = () => { if(!w.PANNES) return; w.PANNES.noter(new Error("Essai lancé depuis "+APP[C.app]), "essai"); C.dire("Essai envoyé : l'alerte arrive dans quelques secondes."); };
  }
  async function ecrire(sig, corrigee){
    try{ const d = C.db.collection("pannes_etat").doc(sig); await (corrigee ? d.set({ at:C.heure(), par:String(C.moi()||"").slice(0, 60) }) : d.delete()); ouvert = null; }
    catch(e){ C.dire("Non enregistré. Vérifiez la connexion, puis réessayez."); }
  }

  /* ---------- écoute en direct ---------- */
  function nouveautes(){
    let vu = 0; try{ vu = +localStorage.getItem(VU+qui)||0; }catch(e){}
    const N = groupes().filter(g => g.alerte && g.dernier>vu); if(!N.length) return;
    try{ localStorage.setItem(VU+qui, String(Math.max(...N.map(g => g.dernier)))); }catch(e){}
    const g = N[0]; C.prevenir(N.length>1 ? N.length+" pannes signalées" : "Panne signalée : "+APP[g.app], N.length>1 ? "Ouvrez l'écran « Pannes » pour les voir." : titre(g));
  }
  function arreter(){ stops.forEach(f => { try{ f(); }catch(e){} }); stops = []; rows = []; etats = {}; pret = refus = false; qui = null; }
  function synchroniser(){                                                     // appelé à chaque affichage : suit la connexion et les droits
    if(!C) return; const u = C.admin() ? String(C.compte()||"") : "";
    if(!u){ if(qui) arreter(); return; }
    if(qui===u) return;
    arreter(); qui = u; let a = false, b = false;
    const recu = () => { if(!a || !b) return; pret = true; C.change(); dessiner(); nouveautes(); };
    const non = e => { if(e && e.code==="permission-denied"){ refus = true; dessiner(); } };
    stops = [
      C.db.collection("pannes").orderBy("at", "desc").limit(MAX).onSnapshot(s => { rows = s.docs.map(d => d.data()).filter(r => r && r.sig && APP[r.app]); a = true; recu(); }, non),
      C.db.collection("pannes_etat").onSnapshot(s => { etats = {}; s.docs.forEach(d => { etats[d.id] = d.data(); }); b = true; recu(); }, non)
    ];
  }
  w.DistriviaPannesSuivi = { installer:c => { C = c; }, synchroniser, alertes, vue, brancher, ouvrir:s => { ouvert = s||null; filtre = "ouvertes"; }, nombre:() => alertes().length };
})(window);
