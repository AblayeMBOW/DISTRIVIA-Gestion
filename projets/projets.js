/* ============================================================
   DISTRIVIA Gestion — Projets
   Les MÊMES projets que dans le Workspace : aucun second système, aucune copie. Un projet créé, modifié ou terminé ici l'est
   aussitôt là-bas, et inversement. Gestion y ajoute ce qu'elle seule connaît : les commandes et les clients concernés.

   Stockage (celui du Workspace, dossier suivi/ de DISTRIVIA-WORKSPACE) :
   - projet  = document ws_announcements, type « projet » ; Gestion y ajoute « commandes » et « clients » (identifiants) ;
   - tâche   = document ws_tasks, champ « projet » ;
   - « hist » = qui a fait quoi, écrit dans la même opération que la modification ; en plus, le journal audit_log.
   Aucune collection nouvelle, aucun changement des règles Firestore v2.4, rien d'écrit dans la base commune de Gestion.
   Un projet ne se supprime pas : il se termine ou s'abandonne. Seuls l'administrateur, son responsable et son auteur le gèrent.
   Chargé AVANT le script principal : rien n'est lu dans l'application au chargement, seulement à l'appel.
   ============================================================ */
const PJ = (function(){
  "use strict";
  const ETATS = { actif:"En cours", pause:"En pause", termine:"Terminé", abandonne:"Abandonné" }, COULEUR = { actif:"info", pause:"warn", termine:"ok", abandonne:"" };
  const ETAT_PROJET = { actif:"repris", pause:"mis en pause", termine:"terminé", abandonne:"abandonné" }, ETAT_TACHE = { todo:"remise à faire", doing:"commencée", done:"terminée" };
  const STATUTS = [["todo","À faire"],["doing","En cours"],["done","Terminée"]], PRIORITES = [["low","Normal"],["med","Moyen"],["high","Urgent"]];
  /* Modèles : identiques à ceux du Workspace (t58 compare). [tâche, jours avant la fin] */
  const MODELES = {
    conteneur:{ nom:"Recevoir un conteneur", T:[["Suivre le bateau et la date d'arrivée",14],["Réunir les papiers de douane",10],["Réserver le transitaire et le camion",7],["Faire de la place au dépôt",3],["Compter la marchandise à l'arrivée",1],["Entrer les quantités et les coûts dans Gestion",0]] },
    client:{ nom:"Gagner un gros client", T:[["Prendre rendez-vous",21],["Noter ses besoins et ses quantités",17],["Préparer les échantillons",14],["Envoyer le devis",10],["Relancer pour la réponse",5],["Préparer la première livraison",0]] },
    fete:{ nom:"Préparer une fête (Tabaski, Magal…)", T:[["Lister les produits qui partiront le plus",45],["Commander aux fournisseurs",40],["Prévenir les clients et prendre les précommandes",21],["Vérifier les stocks reçus",10],["Prévoir les livreurs et les tournées",5],["Livrer les précommandes",1]] },
    inventaire:{ nom:"Faire l'inventaire", T:[["Ranger le dépôt par famille",5],["Choisir le jour et prévenir l'équipe",5],["Compter les produits",1],["Recompter les écarts",0],["Corriger les stocks dans Gestion",0]] }
  };
  const LIENS = { commandes:{ un:"commande", ds:"rattachée", hors:"détachée" }, clients:{ un:"client", ds:"rattaché", hors:"détaché" } };
  const MAX_HIST = 200;
  let P = [], T = [], compte = null, arrets = [], lu = { p:false, t:false }, erreur = false, filtre = "actif", brouillon = {}, envoi = false;

  /* ---------- petits outils ---------- */
  const nowISO = () => new Date().toISOString(), uid = () => "w"+Date.now().toString(36)+Math.random().toString(36).slice(2,7);
  const pl = (n, s, p) => n+" "+(n>1 ? (p||s+"s") : s);
  const court = (s, n) => { s = String(s||"").replace(/\s+/g, " ").trim(); return s.length>(n||80) ? s.slice(0, (n||80)-1)+"…" : s; };
  const majus = s => s ? s[0].toUpperCase()+s.slice(1) : s;
  const nomDe = id => { const u = S.users.find(u => u.id===id); return u ? u.name : "Personne"; };
  const jour = d => d ? frDate(String(d).slice(0,10)) : "aucune";
  const libelle = (L, k) => (L.find(x => x[0]===(k||L[0][0]))||L[0])[1];
  const coll = n => firebase.firestore().collection(colPath(n));
  const pareil = (a, b) => JSON.stringify(a??"")===JSON.stringify(b??"");
  const actifs = qui => S.users.filter(u => u.active!==false || u.id===qui);
  const optUsers = qui => actifs(qui).map(u => `<option value="${u.id}" ${u.id===qui?"selected":""}>${esc(u.name)}</option>`).join("");

  /* ---------- lecture en direct, seulement quand un écran en a besoin ---------- */
  const possible = () => !!(FB.ok && session && me() && staffAuth && staffAuth.user);
  function oublier(){ arrets.forEach(f => { try{ f(); }catch(e){} }); arrets = []; P = []; T = []; lu = { p:false, t:false }; erreur = false; brouillon = {}; filtre = "actif"; compte = null; }
  function ecouter(){
    if(compte!==null && (!session || compte!==session.userId)) oublier();
    if(!possible() || arrets.length) return;
    compte = session.userId; erreur = false;
    const rate = e => { console.warn("projets :", e && e.code); arrets.forEach(f => { try{ f(); }catch(x){} }); arrets = []; erreur = true; maj(); };
    const suivre = (q, k, f) => q.onSnapshot(s => { f(s.docs.map(d => Object.assign({}, d.data(), { _id:d.id }))); lu[k] = true; maj(); }, rate);
    try{
      arrets = [ suivre(coll("ws_announcements").where("type","==","projet"), "p", L => { P = L; }),
                 suivre(coll("ws_tasks").where("projet",">",""), "t", L => { T = L.filter(t => t.projet && t._id!=="auto-reglages"); }) ];
    }catch(e){ rate(e); }
  }
  const pret = () => lu.p && lu.t;

  /* ---------- ce que l'on sait d'un projet ---------- */
  const parId = id => P.find(p => p._id===String(id))||null;
  const enCours = p => p.status==="actif" || p.status==="pause";
  const peutGerer = p => isAdmin() || p.lead===session.userId || p.author===session.userId;
  /* même règle que le Workspace : une tâche automatique ignorée disparaît ; une tâche de paiement est réservée à qui voit les créances */
  const visible = t => !(t.auto && t.auto.ignore) && !(t.auto && t.auto.regle==="paiement" && !voitChiffre("creances") && t.assignee!==session.userId);
  const taches = id => T.filter(t => t.projet===id && visible(t));
  const enRetard = t => t.status!=="done" && !!t.due && t.due<today();
  const parDate = (a, b) => (a.due||"9")<(b.due||"9") ? -1 : 1;
  function bilan(p){
    const L = taches(p._id), fait = L.filter(t => t.status==="done").length;
    return { n:L.length, fait, tard:L.filter(enRetard).length, suite:L.filter(t => t.status!=="done").sort(parDate)[0], pct:L.length ? Math.round(fait/L.length*100) : 0, retard:p.status==="actif" && !!p.due && p.due<today() };
  }
  const commandesDe = p => (p.commandes||[]).map(id => S.orders.find(o => o.id===id)).filter(Boolean).sort((a, b) => b.id-a.id);
  const clientsDe = p => (p.clients||[]).map(clientById).filter(Boolean);
  const pourCommande = id => P.filter(p => (p.commandes||[]).includes(id));
  const pourClient = id => P.filter(p => (p.clients||[]).includes(id) || commandesDe(p).some(o => o.clientId===id));
  const fin = p => !enCours(p) ? ETATS[p.status]+(p.closedAt ? " le "+jour(p.closedAt) : "") : !p.due ? "Sans date de fin" : (p.due<today() ? "Fin dépassée, prévue le " : "Fin prévue le ")+jour(p.due);

  /* ---------- écriture : la modification et sa ligne d'historique partent ensemble ---------- */
  function changements(x, p){
    const L = [], si = (k, f) => { if(k in p && !pareil(x[k], p[k])) L.push(f(p[k], x[k])); };
    if(x.type==="projet"){
      si("status", n => ETAT_PROJET[n]||n); si("title", n => "renommé « "+court(n)+" »"); si("desc", () => "description modifiée");
      si("lead", (n, v) => "confié à "+nomDe(n)+" (avant : "+nomDe(v)+")"); si("due", (n, v) => "fin prévue : "+jour(v)+" → "+jour(n)); return L;
    }
    si("status", (n, v) => n==="todo" && v==="done" ? "rouverte" : ETAT_TACHE[n]||n); si("title", n => "renommée « "+court(n)+" »");
    si("assignee", (n, v) => "confiée à "+nomDe(n)+(v!=null ? " (avant : "+nomDe(v)+")" : "")); si("priority", (n, v) => "priorité : "+libelle(PRIORITES, v)+" → "+libelle(PRIORITES, n));
    si("due", (n, v) => "échéance : "+jour(v)+" → "+jour(n)); si("linkOrder", n => n ? "commande liée : "+court(n, 30) : "commande détachée");
    si("projet", (n, v) => { const q = parId(n||v), nom = q ? "« "+court(q.title)+" »" : "supprimé"; return n ? "rangée dans le projet "+nom : "sortie du projet "+nom; }); return L;
  }
  const sujet = x => (x.type==="projet" ? "Projet" : "Tâche")+" « "+court(x.title)+" » : ";
  /* Sans réseau, Firestore garderait l'écriture en mémoire seulement : elle serait perdue en fermant la page. On refuse plutôt. */
  function enLigne(){ if(navigator.onLine!==false && _netState==="ok") return true; toast("Hors connexion : les projets se modifient dès le retour du réseau"); return false; }
  async function ecrire(x, patch, textes){
    if(!enLigne()) return false;
    const L = textes || changements(x, patch); if(!L.length) return true;
    const l = { at:nowISO(), by:session.userId, txt:court(majus(L.join(" · ")), 400) }, H = x.hist||[];
    try{
      await coll(x.type==="projet" ? "ws_announcements" : "ws_tasks").doc(x._id).update(Object.assign({}, patch, { hist:H.length>=MAX_HIST ? H.slice(1-MAX_HIST).concat(l) : firebase.firestore.FieldValue.arrayUnion(l) }));
      auditWrite(sujet(x)+L.join(" · ")); return true;
    }catch(e){ console.warn("projets :", e && e.code); toast(e && e.code==="not-found" ? "Cet élément a été supprimé dans le Workspace" : "Modification non enregistrée"); return false; }
  }
  const nouvelleTache = (projet, title, assignee, due) => ({ id:uid(), title, desc:"", assignee, priority:"low", due, linkOrder:"", projet, status:"todo", subtasks:[], comments:[], creator:session.userId, created:nowISO() });
  const statutTache = (t, st) => ecrire(t, st==="done" ? { status:st, doneAt:nowISO(), doneBy:session.userId } : { status:st, doneAt:null, doneBy:null });
  /* Rattacher et détacher sont atomiques : deux personnes qui rattachent en même temps ne s'effacent pas */
  function relier(p, champ, id, oui){
    const F = firebase.firestore.FieldValue, x = champ==="commandes" ? S.orders.find(o => o.id===id) : clientById(id), M = LIENS[champ];
    return ecrire(p, { [champ]:oui ? F.arrayUnion(id) : F.arrayRemove(id) }, [M.un+" "+(x ? court(x.num||x.name, 60) : "archivé"+(champ==="commandes"?"e":""))+" "+(oui ? M.ds : M.hors)]);
  }
  function changerEtat(p, st){
    const n = taches(p._id).filter(t => t.status!=="done").length;
    const f = async () => { if(await ecrire(p, { status:st, closedAt:enCours({ status:st }) ? null : nowISO() })) toast(st==="termine" ? "Projet terminé ✓" : "Projet : "+ETATS[st].toLowerCase()+" ✓"); };
    if(st==="termine" && n) confirmAction({ title:"Terminer ce projet ?", message:`Il reste ${pl(n, "tâche")} à finir. Elles resteront dans l'écran Tâches du Workspace.`, okLabel:"Terminer" }, f);
    else if(st==="abandonne") confirmAction({ title:"Abandonner ce projet ?", message:"Le projet sera rangé avec les projets terminés. Son historique reste, et vous pourrez le rouvrir.", okLabel:"Abandonner", danger:true }, () => { closeModal(); f(); });
    else f();
  }

  /* ---------- liste ---------- */
  const barre = b => `<div class="pj-barre ${b.tard || b.retard ? "tard" : ""}" role="img" aria-label="${b.pct} % fait"><i style="width:${b.pct}%"></i></div>`;
  const avancee = b => (b.n ? `${b.fait} sur ${pl(b.n, "tâche")}` : "Aucune tâche")+(b.tard ? `, <em>${b.tard} en retard</em>` : "");
  const pastille = u => `<span class="ds-avatar" title="${esc(nomDe(u))}" aria-hidden="true">${esc(initials(nomDe(u)))}</span>`;
  const attente = () => `<div class="panel"><p class="empty">${!FB.ok ? "Les projets demandent la base partagée DISTRIVIA." : erreur ? `Lecture des projets impossible pour le moment. <button class="btn sm ghost" data-pj="relire">Réessayer</button>` : "Chargement des projets…"}</p></div>`;
  function carte(p){
    const b = bilan(p), nc = commandesDe(p).length, C = clientsDe(p);
    return `<button class="panel pj-c" data-pj="ouvrir" data-id="${esc(p._id)}"><span class="pj-h"><b>${esc(p.title)}</b>${p.status!=="actif" ? `<span class="recstatus ${COULEUR[p.status]||""}">${ETATS[p.status]||""}</span>` : ""}</span>
      ${barre(b)}<span class="pj-m"><span>${avancee(b)}</span>${pastille(p.lead)}</span><span class="pj-f ${b.retard?"tard":""}">${esc(fin(p))}</span>
      ${nc || C.length ? `<span class="pj-f">${[nc ? pl(nc, "commande") : "", C.length===1 ? esc(C[0].name) : C.length ? pl(C.length, "client") : ""].filter(Boolean).join(" · ")}</span>` : ""}
      ${b.suite && enCours(p) ? `<span class="pj-f">Ensuite : ${esc(b.suite.title)}</span>` : ""}</button>`;
  }
  function liste(){
    const moi = session.userId, tete = n => `<div class="ord-head"><div><h2 style="margin:0">Projets</h2><div class="muted">${n}</div></div>${pret() ? `<button class="btn" data-pj="nouveau">+ Nouveau projet</button>` : ""}</div>`;
    if(!pret()) return tete("Les mêmes que dans le Workspace")+attente();
    const g = { actif:P.filter(enCours), moi:P.filter(p => enCours(p) && (p.lead===moi || taches(p._id).some(t => t.assignee===moi))), clos:P.filter(p => !enCours(p)) };
    const L = g[filtre].sort((a, b) => filtre==="clos" ? (String(a.closedAt)<String(b.closedAt) ? 1 : -1) : parDate(a, b));
    return tete("Les mêmes que dans le Workspace, avec leurs commandes et leurs clients")+
      `<div class="seg pj-seg">${[["actif","En cours"],["moi","Les miens"],["clos","Terminés"]].map(([k, n]) => `<button class="${filtre===k?"on":""}" aria-pressed="${filtre===k}" data-pj="filtre" data-id="${k}">${n} (${g[k].length})</button>`).join("")}</div>
      ${L.length ? `<div class="pj-g">${L.map(carte).join("")}</div>` : filtre!=="actif" ? `<div class="panel"><p class="empty">${filtre==="clos" ? "Aucun projet terminé pour l'instant." : "Aucun projet ne vous concerne pour l'instant."}</p></div>` :
      `<div class="panel"><h3>Commencer par un modèle</h3><p class="muted">Les tâches sont créées et datées pour vous. Vous pourrez tout changer.</p><div class="pj-mo">${Object.entries(MODELES).map(([k, m]) => `<button data-pj="nouveau" data-id="${k}"><b>${esc(m.nom)}</b><span>${pl(m.T.length, "tâche")}</span></button>`).join("")}</div></div>`}`;
  }

  /* ---------- fiche d'un projet ---------- */
  function ligneTache(t){
    const fait = t.status==="done", o = t.linkOrder && S.orders.find(o => o.num===String(t.linkOrder).trim()), st = (t.subtasks||[]).length, tard = enRetard(t);
    return `<li class="${fait?"fait":""}"><input type="checkbox" data-pj-fait="${esc(t._id)}" ${fait?"checked":""} aria-label="Terminée : ${esc(t.title)}"><button class="pj-tt" data-pj="tache" data-id="${esc(t._id)}">${esc(t.title)}</button>
      <span class="pj-ti">${t.status==="doing" ? `<span class="badge delivered">En cours</span>` : ""}${t.priority && t.priority!=="low" && !fait ? `<span class="badge ${t.priority==="high"?"alert":"credit"}">${libelle(PRIORITES, t.priority)}</span>` : ""}${st ? `<span>${t.subtasks.filter(x => x.done).length} sur ${pl(st, "étape")}</span>` : ""}${o ? `<button class="pj-a" data-pj="commande" data-id="${o.id}">${esc(o.num)}</button>` : t.linkOrder ? `<span>${esc(t.linkOrder)}</span>` : ""}<span>${esc(nomDe(t.assignee))}</span>${t.due ? `<span class="${tard?"tard":""}">${tard ? "En retard, " : ""}${jour(t.due)}</span>` : ""}</span></li>`;
  }
  function secTaches(p){
    const L = taches(p._id), A = L.filter(t => t.status!=="done").sort(parDate), F = L.filter(t => t.status==="done").sort((a, b) => String(a.doneAt)<String(b.doneAt) ? 1 : -1), d = brouillon[p._id]||{};
    return `${A.length ? `<ul class="pj-l">${A.map(ligneTache).join("")}</ul>` : `<p class="empty">${L.length ? "Toutes les tâches sont terminées." : "Aucune tâche pour l'instant."}</p>`}
      ${enCours(p) ? `<div class="pj-aj"><input id="pj-at" data-pj-br="${esc(p._id)}" value="${esc(d["pj-at"]||"")}" placeholder="Ajouter une tâche au projet…" aria-label="Nouvelle tâche" autocomplete="off"><select id="pj-aq" data-pj-br="${esc(p._id)}" aria-label="Pour qui">${optUsers(+d["pj-aq"]||session.userId)}</select><input type="date" id="pj-ad" data-pj-br="${esc(p._id)}" value="${esc(d["pj-ad"]||"")}" aria-label="Échéance"><button class="btn b" data-pj="ajouter" data-id="${esc(p._id)}">Ajouter</button></div>` : ""}
      ${F.length ? `<details class="pj-d"><summary>${F.length>1 ? F.length+" tâches terminées" : "1 tâche terminée"}</summary><ul class="pj-l">${F.map(ligneTache).join("")}</ul></details>` : ""}`;
  }
  const oter = (p, champ, id, nom) => `<button class="del" data-pj="detacher" data-id="${esc(p._id)}" data-c="${champ}" data-x="${id}" title="Détacher du projet" aria-label="Détacher ${esc(nom)} du projet">✕</button>`;
  function secCommandes(p, g){
    const L = commandesDe(p), abs = (p.commandes||[]).length-L.length;
    return `${L.length ? `<div class="tablewrap"><table><tr><th>N°</th><th>Date</th><th>Client</th><th class="num">Total</th><th class="num">Reste dû</th><th>Livraison</th>${g?"<th></th>":""}</tr>
      ${L.map(o => `<tr><td><button class="pj-a" data-pj="commande" data-id="${o.id}"><b>${esc(o.num)}</b></button></td><td>${frDate(o.date)}</td><td><button class="pj-a" data-pj="client" data-id="${o.clientId}">${esc(clientName(o.clientId))}</button></td><td class="num">${fmt(orderTotal(o))}</td><td class="num">${o.status!=="cancelled" && orderDue(o)>0 ? fmt(orderDue(o)) : "—"}</td><td>${deliveryLabel(o)}</td>${g?`<td>${oter(p, "commandes", o.id, o.num)}</td>`:""}</tr>`).join("")}</table></div>` : `<p class="empty">Aucune commande rattachée.</p>`}
      ${abs>0 ? `<p class="muted">${abs>1 ? abs+" commandes rattachées sont" : "1 commande rattachée est"} dans les archives.</p>` : ""}
      ${g ? `<button class="btn ghost sm pj-plus" data-pj="choisir" data-id="${esc(p._id)}" data-c="commandes">+ Rattacher une commande</button>` : ""}`;
  }
  function secClients(p, g){
    const D = clientsDe(p), ids = new Set(D.map(c => c.id)), I = [...new Set(commandesDe(p).map(o => o.clientId))].filter(id => !ids.has(id)).map(clientById).filter(Boolean);
    const l = (c, direct) => `<li><button class="pj-tt" data-pj="client" data-id="${c.id}">${esc(c.name)}</button><span class="pj-ti"><span>${esc([c.type, c.zone].filter(Boolean).join(" · "))}</span>${direct ? "" : `<span>par sa commande</span>`}${direct && g ? oter(p, "clients", c.id, c.name) : ""}</span></li>`;
    return `${D.length+I.length ? `<ul class="pj-l">${D.map(c => l(c, true)).join("")}${I.map(c => l(c, false)).join("")}</ul>` : `<p class="empty">Aucun client rattaché.</p>`}
      ${g ? `<button class="btn ghost sm pj-plus" data-pj="choisir" data-id="${esc(p._id)}" data-c="clients">+ Rattacher un client</button>` : ""}`;
  }
  function secHistoire(p){
    const L = [], pour = (x, sur) => { L.push({ at:x.created, by:x.auto ? null : x.creator||x.author, txt:x.auto ? "Créée automatiquement" : x.type==="projet" ? "Créé" : "Créée", sur }); (x.hist||[]).forEach(h => L.push(Object.assign({ sur }, h))); };
    pour(p, ""); taches(p._id).forEach(t => pour(t, t.title)); L.sort((a, b) => a.at<b.at ? 1 : -1);
    const li = l => `<li><b>${l.by ? esc(nomDe(l.by)) : "Workspace"}</b> ${l.sur ? `<span class="muted">« ${esc(l.sur)} »</span> ` : ""}${esc(l.txt)}<time>${esc(frDateTime(new Date(l.at).toLocaleString("sv-SE")))}</time></li>`, V = L.filter(l => l.at);
    return `<ol class="pj-hi">${V.slice(0, 10).map(li).join("")}</ol>${V.length>10 ? `<details class="pj-d"><summary>Voir ${V.length-10} de plus</summary><ol class="pj-hi">${V.slice(10).map(li).join("")}</ol></details>` : ""}`;
  }
  /* null : projet inconnu (la fiche affiche alors « introuvable ») */
  function fiche(id){
    if(!pret()) return `<div class="recpage"><div class="rectoolbar"><div class="rectoolbar-l"><div class="rectitle"><div class="rectitle-main">Projet</div></div></div></div>${attente()}</div>`;
    const p = parId(id); if(!p) return null;
    const b = bilan(p), g = peutGerer(p), e = enCours(p), O = commandesDe(p), vives = O.filter(o => o.status!=="cancelled"), A = [], a = (act, txt, cls, c) => A.push(`<button class="btn ${cls}" data-pj="${act}" data-id="${esc(p._id)}" ${c?`data-c="${c}"`:""}>${txt}</button>`);
    if(g){ if(e){ a("etat", "Terminer", "b", "termine"); a("etat", p.status==="pause" ? "Reprendre" : "Mettre en pause", "ghost", p.status==="pause" ? "actif" : "pause"); } else a("etat", "Rouvrir", "b", "actif"); a("modifier", "Modifier", "ghost"); }
    const sum = [{ k:"Avancement", v:b.pct+" %", cls:"total" }, { k:"Tâches faites", v:b.fait+" sur "+b.n }]; if(b.tard) sum.push({ k:"En retard", v:String(b.tard), cls:"due" });
    sum.push({ k:"Commandes", v:String(vives.length) }); if(vives.length){ sum.push({ k:"À livrer", v:String(vives.filter(o => !o.delivered).length) }); if(voitChiffre("creances")) sum.push({ k:"Montant commandé", v:fmt(vives.reduce((s, o) => s+orderTotal(o), 0)) }, { k:"Reste dû", v:fmt(vives.reduce((s, o) => s+orderDue(o), 0)), cls:"due" }); }
    return recShell({ type:"project", id:p._id, title:p.title, sub:`${esc(nomDe(p.lead))}, responsable · <span class="${b.retard?"tard":""}">${esc(fin(p))}</span>`, status:{ label:ETATS[p.status]||"", kind:COULEUR[p.status]||"" }, actions:A,
      sections:[{ title:"Avancement", html:`${p.desc ? `<p class="pj-but">${esc(p.desc)}</p>` : ""}<div class="pj-av"><b>${b.pct} %</b>${barre(b)}<span>${avancee(b)}</span></div>` }, { title:"Tâches", html:secTaches(p) }, { title:`Commandes (${O.length})`, html:secCommandes(p, g) }, { title:"Clients", html:secClients(p, g) }, { title:"Qui a fait quoi", html:secHistoire(p) }],
      summary:sum, summaryTitle:"Synthèse du projet" });
  }

  /* ---------- « Projets » sur la fiche d'une commande ou d'un client ---------- */
  function lienHTML(champ, id){
    if(!possible()) return "—"; if(!pret()) return erreur ? `<span class="muted">Lecture impossible</span>` : `<span class="muted">…</span>`;
    const L = (champ==="commandes" ? pourCommande(id) : pourClient(id)).sort((a, b) => enCours(b)-enCours(a));
    return `${L.map(p => `<button class="pj-a" data-pj="ouvrir" data-id="${esc(p._id)}">${esc(p.title)}</button>${p.status!=="actif" ? ` <span class="muted">(${(ETATS[p.status]||"").toLowerCase()})</span>` : ""}`).join("<br>")}${L.length ? "<br>" : ""}<button class="pj-a pj-disc" data-pj="rattacher" data-c="${champ}" data-x="${id}">${L.length ? "Gérer les projets" : "Rattacher à un projet"}</button>`;
  }
  const lien = (champ, id) => { ecouter(); return `<span data-pj-lien="${champ}:${id}">${lienHTML(champ, id)}</span>`; };

  /* ---------- fenêtres ---------- */
  const tete = t => `<div class="row" style="justify-content:space-between"><h3>${t}</h3><button class="x" onclick="closeModal()" aria-label="Fermer">×</button></div>`;
  function fenetreProjet(p, modele, lier){
    if(!enLigne()) return; envoi = false;
    const qui = p ? p.lead : session.userId;
    openModal(`${tete(p ? "Modifier le projet" : "Nouveau projet")}
      ${p ? "" : `<label for="pj-m">Partir de</label><select id="pj-m"><option value="">Un projet vide</option>${Object.entries(MODELES).map(([k, m]) => `<option value="${k}" ${k===modele?"selected":""}>${esc(m.nom)}, ${pl(m.T.length, "tâche")}</option>`).join("")}</select>`}
      <label for="pj-n">Nom du projet</label><input id="pj-n" maxlength="120" value="${esc(p ? p.title : "")}" placeholder="Ex. Conteneur de février">
      <label for="pj-de">But (facultatif)</label><textarea id="pj-de" rows="3" placeholder="Ce qui doit être obtenu à la fin">${esc(p ? p.desc||"" : "")}</textarea>
      <div class="grid2"><div><label for="pj-le">Responsable</label><select id="pj-le">${optUsers(qui)}</select></div><div><label for="pj-e">Fin prévue</label><input type="date" id="pj-e" value="${p ? esc(p.due||"") : ""}"></div></div><div id="pj-ap"></div>
      <div class="row" style="justify-content:space-between;margin-top:16px">${p && enCours(p) ? `<button class="btn ghost" id="pj-ab">Abandonner</button>` : "<span></span>"}<button class="btn b" id="pj-ok">${p ? "Enregistrer" : "Créer le projet"}</button></div>`);
    const m = el("pj-m"), date = (due, j) => { if(!due) return ""; const d = new Date(due+"T12:00:00Z"); d.setUTCDate(d.getUTCDate()-j); const k = d.toISOString().slice(0,10); return k<today() ? today() : k; };
    const montrer = () => { const M = m && MODELES[m.value], due = el("pj-e").value; el("pj-ap").innerHTML = M ? `<div class="pj-ap"><b>Tâches créées, à confier ensuite à qui vous voulez</b><ul>${M.T.map(([t, j]) => `<li>${esc(t)}${due ? `<time>${jour(date(due, j))}</time>` : ""}</li>`).join("")}</ul>${due ? "" : `<p class="muted">Donnez une fin prévue pour que chaque tâche reçoive sa date.</p>`}</div>` : ""; };
    if(m) m.onchange = montrer; el("pj-e").onchange = montrer; montrer();
    if(el("pj-ab")) el("pj-ab").onclick = () => changerEtat(p, "abandonne");
    el("pj-ok").onclick = async () => {
      const title = el("pj-n").value.trim(); if(!title) return toast("Donnez un nom au projet"); if(envoi || !enLigne()) return; envoi = true;
      const d = { title, desc:el("pj-de").value.trim(), lead:+el("pj-le").value, due:el("pj-e").value||"" }, M = m && MODELES[m.value];
      if(p){ const ok = await ecrire(p, d); envoi = false; if(ok){ closeModal(); toast("Projet mis à jour ✓"); } return; }
      /* le projet et ses tâches partent en une seule fois : jamais un projet à moitié créé */
      try{
        const id = uid(), lot = firebase.firestore().batch();
        lot.set(coll("ws_announcements").doc(id), Object.assign({ id, type:"projet" }, d, { status:"actif", author:session.userId, created:nowISO() }, lier ? { [lier.champ]:[lier.id] } : {}));
        if(M) M.T.forEach(([t, j]) => { const x = nouvelleTache(id, t, d.lead, date(d.due, j)); lot.set(coll("ws_tasks").doc(x.id), x); });
        await lot.commit(); auditWrite("Projet « "+court(title)+" » : créé"+(M ? ", "+pl(M.T.length, "tâche") : "")); closeModal(); toast("Projet créé ✓"); goRecord("project", id);
      }catch(e){ envoi = false; console.warn("projets :", e && e.code); toast("Projet non enregistré. Vérifiez la connexion."); }
    };
  }
  function fenetreTache(t){
    openModal(`${tete("Tâche")}<label for="pt-n">Titre</label><input id="pt-n" value="${esc(t.title)}">${t.desc ? `<p class="pj-but" style="margin-top:8px">${esc(t.desc)}</p>` : ""}
      <div class="grid2"><div><label for="pt-s">Statut</label><select id="pt-s">${STATUTS.map(([k, n]) => `<option value="${k}" ${k===(t.status||"todo")?"selected":""}>${n}</option>`).join("")}</select></div><div><label for="pt-q">Confiée à</label><select id="pt-q">${optUsers(t.assignee)}</select></div>
      <div><label for="pt-d">Échéance</label><input type="date" id="pt-d" value="${esc(t.due||"")}"></div><div><label for="pt-p">Priorité</label><select id="pt-p">${PRIORITES.map(([k, n]) => `<option value="${k}" ${k===(t.priority||"low")?"selected":""}>${n}</option>`).join("")}</select></div>
      <div><label for="pt-o">Commande liée</label><input id="pt-o" value="${esc(t.linkOrder||"")}" placeholder="Ex. CMD-0042"></div></div>
      ${(t.subtasks||[]).length || (t.comments||[]).length ? `<p class="muted" style="margin-top:10px">${[(t.subtasks||[]).length ? pl(t.subtasks.length, "étape") : "", (t.comments||[]).length ? pl(t.comments.length, "commentaire") : ""].filter(Boolean).join(" et ")} à voir dans le Workspace.</p>` : ""}
      <div class="row" style="justify-content:space-between;margin-top:16px"><button class="btn ghost" id="pt-x">Sortir du projet</button><button class="btn b" id="pt-ok">Enregistrer</button></div>`);
    el("pt-ok").onclick = async () => {
      const title = el("pt-n").value.trim(), st = el("pt-s").value, d = { title, assignee:+el("pt-q").value||t.assignee, due:el("pt-d").value||"", priority:el("pt-p").value, linkOrder:el("pt-o").value.trim() }; if(!title) return toast("Titre requis");
      Object.keys(d).forEach(k => { if(pareil(d[k], t[k])) delete d[k]; });            // seulement ce qui change : le reste peut bouger dans le Workspace
      if(st!==(t.status||"todo")) Object.assign(d, st==="done" ? { status:st, doneAt:nowISO(), doneBy:session.userId } : { status:st, doneAt:null, doneBy:null });
      if(await ecrire(t, d)){ closeModal(); toast("Tâche mise à jour ✓"); }
    };
    el("pt-x").onclick = async () => { if(await ecrire(t, { projet:"" })){ closeModal(); toast("Tâche sortie du projet ✓"); } };
  }
  /* Depuis un projet : choisir des commandes ou des clients */
  function fenetreChoix(id, champ){
    const cmd = champ==="commandes";
    openModal(`${tete(cmd ? "Rattacher une commande" : "Rattacher un client")}<input id="pj-q" type="search" placeholder="${cmd ? "N° de commande ou client…" : "Nom, téléphone ou zone…"}" aria-label="Chercher" autocomplete="off"><ul class="pj-l pj-ch" id="pj-r"></ul>`);
    const montrer = () => {
      const p = parId(id), z = el("pj-r"); if(!p || !z) return; const q = normName(el("pj-q").value), deja = new Set(p[champ]||[]);
      const L = (cmd ? S.orders.filter(o => o.status!=="cancelled" && normName(o.num+" "+clientName(o.clientId)).includes(q)).sort((a, b) => b.id-a.id) : S.clients.filter(c => !c.walkin && normName([c.name, c.zone, c.phone, c.matricule].join(" ")).includes(q)).sort((a, b) => String(a.name).localeCompare(b.name))).filter(x => !deja.has(x.id));
      z.innerHTML = L.slice(0, 30).map(x => `<li><button class="pj-tt" data-lier="${x.id}"><b>${esc(cmd ? x.num : x.name)}</b> <span class="muted">${esc(cmd ? clientName(x.clientId)+" · "+frDate(x.date)+" · "+fmt(orderTotal(x)) : [x.type, x.zone].filter(Boolean).join(" · "))}</span></button></li>`).join("") || `<li class="empty">Aucun résultat.</li>`;
      z.querySelectorAll("[data-lier]").forEach(b => b.onclick = async () => { if(b.disabled) return; b.disabled = true; if(await relier(p, champ, +b.dataset.lier, true)){ closeModal(); toast(cmd ? "Commande rattachée ✓" : "Client rattaché ✓"); } else b.disabled = false; });
    };
    el("pj-q").oninput = montrer; montrer(); setTimeout(() => { if(!isMobileG() && el("pj-q")) el("pj-q").focus(); }, 50);
  }
  /* Depuis une commande ou un client : choisir des projets */
  function fenetreRattacher(champ, id){
    const x = champ==="commandes" ? S.orders.find(o => o.id===id) : clientById(id); if(!x) return;
    const L = P.filter(p => (enCours(p) || (p[champ]||[]).includes(id)) && peutGerer(p)).sort(parDate);
    openModal(`${tete("Projets, "+esc(x.num||x.name))}${L.length ? `<ul class="pj-l pj-ch">${L.map(p => `<li><label><input type="checkbox" data-proj="${esc(p._id)}" ${(p[champ]||[]).includes(id)?"checked":""}> <span>${esc(p.title)}</span></label><span class="pj-ti"><span>${esc(fin(p))}</span></span></li>`).join("")}</ul>` : `<p class="muted">Vous ne gérez aucun projet en cours. Créez-en un, ou demandez au responsable d'un projet de faire le lien.</p>`}
      <div class="row" style="justify-content:space-between;margin-top:16px"><button class="btn ghost" id="pj-nv">+ Nouveau projet</button><button class="btn b" onclick="closeModal()">Fermer</button></div>`);
    el("modal").querySelectorAll("[data-proj]").forEach(c => c.onchange = async () => { c.disabled = true; const p = parId(c.dataset.proj); if(!p || !(await relier(p, champ, id, c.checked))) c.checked = !c.checked; c.disabled = false; });
    el("pj-nv").onclick = () => fenetreProjet(null, champ==="clients" ? "client" : "", { champ, id });
  }

  /* ---------- affichage et gestes ---------- */
  const zone = html => html==null ? null : `<div id="pj-zone">${html}</div>`;
  const vueListe = () => { ecouter(); return zone(liste()); }, vueFiche = id => { ecouter(); return zone(fiche(id)); };
  /* Nouvelle donnée : on ne redessine que l'espace Projets, sans perdre ce qui est en train d'être écrit */
  function maj(){
    if(!session || !me()) return;
    document.querySelectorAll("[data-pj-lien]").forEach(z => { const [c, id] = z.dataset.pjLien.split(":"); z.innerHTML = lienHTML(c, +id); });
    const z = el("pj-zone"); if(!z) return;
    const a = document.activeElement, id = a && z.contains(a) ? a.id : "", pos = id==="pj-at" ? [a.selectionStart, a.selectionEnd] : null, plies = [...z.querySelectorAll(".reccard")].map(c => c.classList.contains("collapsed")), ouverts = [...z.querySelectorAll("details")].map(d => d.open);
    if(route && route.type==="project"){ const h = fiche(route.id); if(h==null) return render(); z.innerHTML = h; bindRecordPage(route); z.querySelectorAll(".reccard").forEach((c, i) => c.classList.toggle("collapsed", !!plies[i])); z.querySelectorAll("details").forEach((d, i) => { d.open = !!ouverts[i]; }); }
    else if(!route && tab==="projects") z.innerHTML = liste(); else return;
    navNom.dernier = navNom();   // le nom du projet arrive parfois après la fiche : le bouton Retour de l'écran suivant le reprend
    if(id && el(id)){ el(id).focus(); if(pos) el(id).setSelectionRange(pos[0], pos[1]); }
    if(!isMobileG()) setTimeout(uiEnhance, 40);
  }
  async function ajouter(id){
    const t = el("pj-at"), title = t ? t.value.trim() : ""; if(!title) return toast("Écrivez la tâche"); if(envoi || !enLigne()) return; envoi = true;
    const x = nouvelleTache(id, title, +el("pj-aq").value, el("pj-ad").value||""), avant = brouillon[id]; brouillon[id] = Object.assign({}, avant, { "pj-at":"" }); t.value = "";
    try{ await coll("ws_tasks").doc(x.id).set(x); const p = parId(id); auditWrite("Tâche « "+court(title)+" » : créée"+(x.assignee!==session.userId ? " pour "+nomDe(x.assignee) : "")+(p ? ", projet « "+court(p.title)+" »" : "")); toast("Tâche ajoutée ✓"); }
    catch(e){ brouillon[id] = Object.assign({}, brouillon[id], { "pj-at":title }); const c = el("pj-at"); if(c && !c.value) c.value = title; toast("Tâche non enregistrée"); }
    envoi = false;
  }
  const aller = (type, id) => { closeModal(); goRecord(type, id); window.scrollTo(0, 0); };
  const GESTES = {
    ouvrir:d => aller("project", d.id), client:d => { closeModal(); openClientDetail(+d.id); }, commande:d => { closeModal(); openOrderDetail(+d.id); },
    filtre:d => { filtre = d.id; maj(); }, relire:() => { erreur = false; ecouter(); maj(); }, nouveau:d => fenetreProjet(null, d.id), modifier:d => { const p = parId(d.id); if(p) fenetreProjet(p); },
    etat:d => { const p = parId(d.id); if(p) changerEtat(p, d.c); }, tache:d => { const t = T.find(t => t._id===d.id); if(t) fenetreTache(t); }, ajouter:d => ajouter(d.id),
    choisir:d => fenetreChoix(d.id, d.c), rattacher:d => fenetreRattacher(d.c, +d.x), detacher:async d => { const p = parId(d.id); if(p && await relier(p, d.c, +d.x, false)) toast("Détaché du projet ✓"); }
  };
  document.addEventListener("click", e => { const b = e.target.closest && e.target.closest("[data-pj]"); if(b && GESTES[b.dataset.pj] && session && me()){ e.preventDefault(); GESTES[b.dataset.pj](b.dataset); } });
  document.addEventListener("change", async e => { const c = e.target, id = c.dataset && c.dataset.pjFait; if(!id) return; const t = T.find(t => t._id===id); if(!t) return; c.disabled = true; if(!(await statutTache(t, c.checked ? "done" : "todo"))) maj(); c.disabled = false; });
  document.addEventListener("input", e => { const c = e.target, k = c.dataset && c.dataset.pjBr; if(k) (brouillon[k] = brouillon[k]||{})[c.id] = c.value; });
  document.addEventListener("keydown", e => { if(e.key==="Enter" && e.target.id==="pj-at"){ e.preventDefault(); ajouter(e.target.dataset.pjBr); } });
  return { vueListe, vueFiche, nom:id => { const p = parId(id); return p ? p.title : ""; }, lien, ecouter, oublier, parId, taches, bilan, tous:() => P, MODELES };
})();
window.PJ = PJ;
