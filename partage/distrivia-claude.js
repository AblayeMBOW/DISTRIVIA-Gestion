/* DISTRIVIA — assistant Claude pour l'administrateur (Gestion et Workspace).
   SOURCE UNIQUE : partage/distrivia-claude.js du dépôt DISTRIVIA-Gestion ; copie identique dans DISTRIVIA-WORKSPACE (test t50).
   Chargé seulement pour un administrateur, et seulement si l'adresse du relais est renseignée.
   - La clé Claude n'est pas ici : elle est dans le relais (dossier assistant/), qui revérifie le rôle à chaque question.
   - LECTURE SEULE : les outils lisent les données déjà chargées dans l'application. Aucun n'écrit.
   - Téléphones, adresses, e-mails, mots de passe et messages privés ne sont jamais transmis.
   - La conversation reste en mémoire : elle disparaît au rechargement, à la déconnexion ou au changement de compte. */
(function (root) {
  "use strict";
  const TOURS_MAX = 8;                 // allers-retours d'outils par question
  const num = v => +v || 0;
  const norm = s => String(s == null ? "" : s).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
  const jourDe = d => String(d || "").slice(0, 10);

  /* ================= OUTILS (fonctions pures, lecture seule) =================
     ctx : { etat, calcul (DistriviaCalcul), alertes(), jour "AAAA-MM-JJ", equipe {taches,validations,conges,notes,nom(id)} } */
  function lister(rows, limite) {
    const n = Math.min(60, Math.max(1, Math.floor(num(limite)) || 30));
    return { total: rows.length, tronque: rows.length > n, lignes: rows.slice(0, n) };
  }
  const joursAvant = (jour, n) => new Date(Date.parse(jour) - n * 864e5).toISOString().slice(0, 10);
  const estDate = d => /^\d{4}-\d{2}-\d{2}$/.test(String(d || ""));
  function bornes(a) {
    if (!estDate(a.du) || !estDate(a.au)) throw new Error("Dates attendues au format AAAA-MM-JJ.");
    if (a.du > a.au) throw new Error("La date de début est après la date de fin.");
    return [a.du, a.au];
  }
  const OUTILS = {
    resume_activite(ctx, a) {
      const [du, au] = bornes(a), C = ctx.calcul, st = ctx.etat, orders = st.orders || [];
      const P = new Map((st.products || []).map(p => [String(p.id), p])), N = new Map((st.clients || []).map(c => [String(c.id), c.name]));
      const cout = pid => num((P.get(String(pid)) || {}).cost);
      const r = C.revenue(orders, du, au, cout, C.tauxTVA(st.settings)), pris = C.ordersTaken(orders, du, au), enc = C.collected(orders, du, au), cr = C.receivables(orders);
      const parClient = new Map(), parProduit = new Map();
      orders.forEach(o => {
        C.revenueEvents(o).forEach(e => { if (C.inRange(e.date, du, au)) parClient.set(String(o.clientId), (parClient.get(String(o.clientId)) || 0) + e.amount); });
        if (o.status !== "cancelled" && C.inRange(o.date, du, au)) (o.lines || []).forEach((l, i) => {
          const q = num(l.qty) - C.lineReturned(o, i); if (q <= 0) return;
          const k = String(l.productId), x = parProduit.get(k) || { produit: (P.get(k) || {}).name || l.name || "Produit supprimé", quantite: 0, montant: 0 };
          x.quantite += q; x.montant += Math.round(q * num(l.price)); parProduit.set(k, x);
        });
      });
      const dep = (st.expenses || []).filter(e => C.inRange(e.date, du, au)).reduce((s, e) => s + num(e.amount), 0);
      return {
        periode: { du, au }, chiffre_affaires_livre: r.ca, chiffre_affaires_hors_tva: r.ht, marge_brute: r.marge,
        produits_sans_cout_dachat: (st.products || []).filter(p => !num(p.cost)).length,
        commandes_prises: { nombre: pris.orders, montant: pris.amount },
        encaisse: { recu: enc.received, rembourse: enc.refunds, net: enc.net }, depenses_caisse: dep,
        creances_a_ce_jour: { montant: cr.due, commandes: cr.orders },
        meilleurs_clients_ca_livre: [...parClient].sort((x, y) => y[1] - x[1]).slice(0, 8).map(([k, v]) => ({ client: N.get(k) || "Client", ca: v })),
        produits_les_plus_commandes: [...parProduit.values()].sort((x, y) => y.montant - x.montant).slice(0, 8)
      };
    },
    chercher_commandes(ctx, a) {
      const C = ctx.calcul, st = ctx.etat, N = new Map((st.clients || []).map(c => [String(c.id), c.name])), P = new Map((st.products || []).map(p => [String(p.id), p.name]));
      const qc = norm(a.client), qn = norm(a.numero);
      const rows = (st.orders || []).filter(o => {
        if (qc && !norm(N.get(String(o.clientId))).includes(qc)) return false;
        if (qn && !norm(o.num).includes(qn)) return false;
        if (!C.inRange(o.date, a.du, a.au)) return false;
        if (a.impayees && (o.status === "cancelled" || C.orderDue(o) <= 0)) return false;
        if (a.non_livrees && (o.status === "cancelled" || o.delivered)) return false;
        return true;
      }).sort((x, y) => String(y.date).localeCompare(String(x.date)) || num(y.id) - num(x.id));
      const actives = rows.filter(o => o.status !== "cancelled");
      const l = lister(rows, a.limite);
      l.montant_total_hors_annulees = actives.reduce((s, o) => s + C.orderTotal(o), 0);
      l.reste_du_total = actives.reduce((s, o) => s + C.orderDue(o), 0);
      l.lignes = l.lignes.map(o => {
        const an = o.status === "cancelled", du = an ? 0 : C.orderDue(o);
        return { numero: o.num, date: jourDe(o.date), client: N.get(String(o.clientId)) || "Client", total: C.orderTotal(o), paye: C.orderNetPaid(o), reste_du: du,
          echeance: jourDe(o.dueDate) || null, en_retard_de_paiement: !!(du && o.dueDate && jourDe(o.dueDate) < ctx.jour), livraison: C.deliveryState(o), annulee: an,
          articles: (o.lines || []).slice(0, 12).map(x => ({ produit: P.get(String(x.productId)) || x.name || "", quantite: num(x.qty), prix: num(x.price) })), nombre_articles: (o.lines || []).length };
      });
      return l;
    },
    chercher_clients(ctx, a) {
      const C = ctx.calcul, st = ctx.etat, q = norm(a.texte), par = new Map();
      (st.orders || []).forEach(o => {
        if (o.status === "cancelled") return;
        const k = String(o.clientId), x = par.get(k) || { ca: 0, creance: 0, echu: 0, n: 0, derniere: "" };
        x.ca += C.revenueEvents(o).reduce((s, e) => s + e.amount, 0); x.creance += C.orderReceivable(o); x.n++;
        if (o.dueDate && jourDe(o.dueDate) < ctx.jour) x.echu += C.orderDue(o);
        if (jourDe(o.date) > x.derniere) x.derniere = jourDe(o.date);
        par.set(k, x);
      });
      const rows = (st.clients || []).filter(c => !q || [c.name, c.zone, c.matricule].some(v => norm(v).includes(q))).map(c => {
        const x = par.get(String(c.id)) || { ca: 0, creance: 0, echu: 0, n: 0, derniere: "" };
        return { client: c.name, matricule: c.matricule || "", type: c.type || "", zone: c.zone || "", ca_livre_cumule: x.ca, reste_du_sur_livre: x.creance, dont_echu: x.echu, commandes: x.n, derniere_commande: x.derniere || null, client_depuis: jourDe(c.created) || null };
      });
      const tri = { dette: (x, y) => y.reste_du_sur_livre - x.reste_du_sur_livre || y.dont_echu - x.dont_echu, derniere_commande_ancienne: (x, y) => String(x.derniere_commande || "9999").localeCompare(String(y.derniere_commande || "9999")) };
      return lister(rows.sort(tri[a.tri] || ((x, y) => y.ca_livre_cumule - x.ca_livre_cumule)), a.limite);
    },
    chercher_produits(ctx, a) {
      const C = ctx.calcul, st = ctx.etat, q = norm(a.texte), depuis = joursAvant(ctx.jour, 30), reserve = {}, vendu = {};
      (st.orders || []).forEach(o => {
        if (o.status === "cancelled") return;
        if (!o.delivered) { const r = C.remainingQty(o); Object.keys(r).forEach(k => { reserve[k] = (reserve[k] || 0) + r[k]; }); }
        if (jourDe(o.date) >= depuis) (o.lines || []).forEach((l, i) => { vendu[l.productId] = (vendu[l.productId] || 0) + Math.max(0, num(l.qty) - C.lineReturned(o, i)); });
      });
      const rows = (st.products || []).map(p => ({ p, seuil: num(p.alert == null ? p.min : p.alert) }))
        .filter(({ p, seuil }) => (!q || [p.name, p.family, p.sku, p.brand].some(v => norm(v).includes(q))) && (!a.stock_bas || num(p.stock) <= seuil))
        .map(({ p, seuil }) => ({ produit: p.name, famille: p.family || "", stock: num(p.stock), reserve: reserve[p.id] || 0, seuil_alerte: seuil, prix_vente: num(p.price), cout_achat: num(p.cost) || null, commande_30_jours: vendu[p.id] || 0 }))
        .sort((x, y) => (x.stock - x.reserve - x.seuil_alerte) - (y.stock - y.reserve - y.seuil_alerte));
      const l = lister(rows, a.limite);
      l.valeur_stock_au_cout = rows.reduce((s, x) => s + x.stock * num(x.cout_achat), 0);
      return l;
    },
    depenses_et_achats(ctx, a) {
      const [du, au] = bornes(a), C = ctx.calcul, st = ctx.etat, F = new Map((st.suppliers || []).map(s => [String(s.id), s.name]));
      const dep = (st.expenses || []).filter(e => C.inRange(e.date, du, au)), ach = (st.purchases || []).filter(p => C.inRange(p.date, du, au));
      const somme = l => l.reduce((s, x) => s + num(x.amount), 0), cat = {};
      dep.forEach(e => { const k = e.category || "Autre"; cat[k] = (cat[k] || 0) + num(e.amount); });
      const gros = l => l.slice().sort((x, y) => num(y.amount) - num(x.amount)).slice(0, 20);
      return {
        periode: { du, au },
        depenses: { nombre: dep.length, total: somme(dep), par_categorie: cat, plus_grosses: gros(dep).map(e => ({ date: jourDe(e.date), libelle: String(e.label || "").slice(0, 120), categorie: e.category || "Autre", montant: num(e.amount) })) },
        achats: { nombre: ach.length, total: somme(ach), plus_gros: gros(ach).map(p => ({ numero: p.num || p.ref || "", date: jourDe(p.date), fournisseur: F.get(String(p.supplierId)) || "", montant: num(p.amount), statut: p.status || "" })) }
      };
    },
    alertes(ctx) {
      const niveau = { crit: "critique", warn: "a_surveiller", info: "information" };
      return lister((ctx.alertes() || []).map(x => ({ niveau: niveau[x.lvl] || x.lvl, categorie: x.cat, titre: x.title, detail: x.detail })), 40);
    },
    equipe(ctx, a) {
      const E = ctx.equipe; if (!E) throw new Error("Disponible dans le Workspace seulement.");
      const nom = id => id == null || id === "" ? null : E.nom(id), attente = x => x.status === "pending";
      const S = {
        taches: () => E.taches.filter(t => !a.en_cours || t.status !== "done").map(t => ({ titre: t.title, statut: t.status, priorite: { low: "normale", med: "moyenne", high: "urgente" }[t.priority] || null, responsable: nom(t.assignee), echeance: jourDe(t.due) || null, en_retard: !!(t.due && t.status !== "done" && jourDe(t.due) < ctx.jour) })),
        validations: () => E.validations.filter(x => !a.en_cours || attente(x)).map(x => ({ titre: x.title, type: x.kind, montant: num(x.amount) || null, demandeur: nom(x.requester), statut: x.status, demande_le: jourDe(x.created) })),
        // ni motif ni type d'absence : un arrêt maladie n'a pas à sortir de l'application
        conges: () => E.conges.filter(x => !a.en_cours || attente(x)).map(x => ({ employe: nom(x.user), du: x.from, au: x.to, statut: x.status })),
        notes_de_frais: () => E.notes.filter(x => !a.en_cours || attente(x)).map(x => ({ employe: x.name || nom(x.userId), date: jourDe(x.date), categorie: x.category, montant: num(x.amount), statut: x.status }))
      };
      if (!Object.prototype.hasOwnProperty.call(S, a.sujet)) throw new Error("Sujet inconnu.");
      return lister(S[a.sujet](), a.limite);
    }
  };
  function executer(ctx, nom, entree) {
    if (!Object.prototype.hasOwnProperty.call(OUTILS, nom)) throw new Error("Outil inconnu : " + nom);
    return OUTILS[nom](ctx, entree && typeof entree === "object" ? entree : {});
  }

  /* ================= LECTURE DU FLUX ================= */
  async function lireFlux(corps, surTexte) {
    const rd = corps.getReader(), dec = new TextDecoder(); let buf = "", fini = false;
    const msg = { content: [], stop: null }, json = [];
    const ligne = l => {
      if (!l.startsWith("data:")) return;
      const e = JSON.parse(l.slice(5));
      if (e.type === "error") throw new Error("Claude a interrompu sa réponse. Réessayez.");
      if (e.type === "content_block_start") { msg.content[e.index] = Object.assign({}, e.content_block); if (e.content_block.type === "text") surTexte(msg); }
      else if (e.type === "content_block_delta") {
        const b = msg.content[e.index], d = e.delta;
        if (d.type === "text_delta") { b.text += d.text; surTexte(msg); }
        else if (d.type === "thinking_delta") b.thinking = (b.thinking || "") + d.thinking;
        else if (d.type === "signature_delta") b.signature = d.signature;
        else if (d.type === "input_json_delta") json[e.index] = (json[e.index] || "") + d.partial_json;
      }
      else if (e.type === "content_block_stop") { const b = msg.content[e.index]; if (b && b.type === "tool_use" && json[e.index]) { try { b.input = JSON.parse(json[e.index]); } catch (x) { b.input = {}; b._illisible = true; } } }
      else if (e.type === "message_delta") { if (e.delta && e.delta.stop_reason) msg.stop = e.delta.stop_reason; }
      else if (e.type === "message_stop") fini = true;
    };
    for (;;) {
      const { value, done } = await rd.read();
      buf += done ? dec.decode() : dec.decode(value, { stream: true });
      let i; while ((i = buf.indexOf("\n")) >= 0) { ligne(buf.slice(0, i).trimEnd()); buf = buf.slice(i + 1); }
      if (done) break;
    }
    if (!fini) throw new Error("La connexion a été coupée pendant la réponse. Réessayez.");
    msg.content = msg.content.filter(Boolean);
    // reprise par un autre modèle : la réflexion et les appels d'avant la reprise ne se renvoient pas
    const rep = msg.content.map(b => b.type).lastIndexOf("fallback");
    if (rep >= 0) msg.content = msg.content.filter((b, i) => i >= rep || !["thinking", "redacted_thinking", "tool_use"].includes(b.type));
    return msg;
  }

  /* ================= TEXTE → HTML (tout est échappé ; ni lien, ni image, ni HTML venant de la réponse) ================= */
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const enLigne = s => esc(s).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>").replace(/(^|[\s(])\*([^*\s][^*]*)\*/g, "$1<i>$2</i>");
  function html(md) {
    const L = String(md).replace(/\r/g, "").split("\n"), out = []; let i = 0;
    const cells = l => l.trim().replace(/^\||\|$/g, "").split("|").map(c => c.trim());
    while (i < L.length) {
      const l = L[i];
      if (/^\s*```/.test(l)) { const b = []; i++; while (i < L.length && !/^\s*```/.test(L[i])) b.push(L[i++]); i++; out.push("<pre>" + esc(b.join("\n")) + "</pre>"); continue; }
      if (/^\s*\|/.test(l) && /^\s*\|?[\s:|-]+\|[\s:|-]*$/.test(L[i + 1] || "")) {
        const h = cells(l), r = []; i += 2; while (i < L.length && /^\s*\|/.test(L[i])) r.push(cells(L[i++]));
        out.push('<div class="dc-tab"><table data-nosort><tr>' + h.map(c => "<th>" + enLigne(c) + "</th>").join("") + "</tr>" + r.map(x => "<tr>" + h.map((_, k) => "<td>" + enLigne(x[k] || "") + "</td>").join("") + "</tr>").join("") + "</table></div>"); continue;
      }
      let m = /^\s*#{1,6}\s+(.*)/.exec(l); if (m) { out.push("<h4>" + enLigne(m[1]) + "</h4>"); i++; continue; }
      const puce = /^\s*(?:[-*•]|(\d+)[.)])\s+(.*)/;
      m = puce.exec(l);
      if (m) { const o = m[1] !== undefined, deb = m[1], it = []; let k; while (i < L.length && (k = puce.exec(L[i])) && (k[1] !== undefined) === o) { it.push("<li>" + enLigne(k[2]) + "</li>"); i++; } out.push(o ? '<ol start="' + deb + '">' + it.join("") + "</ol>" : "<ul>" + it.join("") + "</ul>"); continue; }
      if (/^\s*>/.test(l)) { const b = []; while (i < L.length && /^\s*>/.test(L[i])) b.push(enLigne(L[i++].replace(/^\s*>\s?/, ""))); out.push("<blockquote>" + b.join("<br>") + "</blockquote>"); continue; }
      if (/^\s*(---+|\*\*\*+)\s*$/.test(l) || !l.trim()) { i++; continue; }
      const p = []; while (i < L.length && L[i].trim() && !/^\s*(#{1,6}\s|[-*•]\s|\d+[.)]\s|>|```|\|)/.test(L[i])) p.push(enLigne(L[i++]));
      if (!p.length) p.push(enLigne(L[i++]));
      out.push("<p>" + p.join("<br>") + "</p>");
    }
    return out.join("");
  }

  /* ================= PANNEAU ================= */
  const CSS = `
  .dc-pan{position:fixed;top:0;right:0;bottom:0;width:min(440px,100vw);z-index:120;display:flex;flex-direction:column;background:var(--ds-surface);color:var(--ds-text);border-left:1px solid var(--ds-border);box-shadow:var(--ds-sh-3);font:14px/1.5 var(--ds-font-ui)}
  .dc-pan[hidden]{display:none}
  .dc-pan *{box-sizing:border-box}
  .dc-head{display:flex;align-items:center;gap:8px;padding:calc(10px + env(safe-area-inset-top)) 12px 10px 16px;border-bottom:1px solid var(--ds-border)}
  .dc-head b{flex:1;font-size:15px;font-weight:650}
  .dc-pan button{font:600 13px/1.2 var(--ds-font-ui);cursor:pointer;border-radius:7px;border:1px solid var(--ds-border-strong);background:var(--ds-surface);color:var(--ds-text);padding:0 12px;min-height:38px;width:auto;margin:0;box-shadow:none}
  .dc-pan button:hover{background:var(--ds-sunken)}
  .dc-pan button:focus-visible,.dc-pan textarea:focus-visible{outline:none;box-shadow:var(--ds-focus)}
  .dc-pan .dc-x{border:none;font-size:22px;padding:0;width:40px;min-height:40px}
  .dc-fil{flex:1;overflow-y:auto;padding:16px;display:flex;flex-direction:column;gap:14px;overscroll-behavior:contain}
  .dc-q{align-self:flex-end;max-width:88%;background:var(--ds-primary-soft);color:var(--ds-text);padding:9px 13px;border-radius:10px;white-space:pre-wrap;overflow-wrap:anywhere}
  .dc-r{overflow-wrap:anywhere}
  .dc-r>:first-child{margin-top:0}.dc-r p,.dc-r ul,.dc-r ol,.dc-r blockquote,.dc-r pre{margin:0 0 10px}
  .dc-r ul,.dc-r ol{padding-left:20px}.dc-r li{margin:2px 0}.dc-r h4{margin:14px 0 6px;font-size:14px;font-weight:650;color:var(--ds-text)}
  .dc-r blockquote{border:1px solid var(--ds-border);background:var(--ds-surface-2);border-radius:8px;padding:10px 12px}
  .dc-r pre{white-space:pre-wrap;background:var(--ds-surface-2);border:1px solid var(--ds-border);border-radius:8px;padding:10px 12px;font:inherit}
  .dc-tab{overflow-x:auto;margin:0 0 10px}.dc-tab table{border-collapse:collapse;width:100%;font-size:13px;margin:0}
  .dc-tab th,.dc-tab td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--ds-border);color:var(--ds-text);background:none}
  .dc-pan .dc-copie{min-height:32px;font-size:12px;color:var(--ds-text-2)}
  .dc-etat{color:var(--ds-text-2);font-size:13px}.dc-err{color:var(--ds-danger);background:var(--ds-danger-soft);border-radius:8px;padding:9px 12px}
  .dc-idees{display:flex;flex-direction:column;gap:8px}.dc-pan .dc-idees button{text-align:left;font-weight:500;padding:9px 12px;line-height:1.4}
  .dc-pied{border-top:1px solid var(--ds-border);padding:12px 12px calc(10px + env(safe-area-inset-bottom))}
  .dc-saisie{display:flex;gap:8px;align-items:flex-end}
  .dc-pan textarea{flex:1;min-width:0;resize:none;min-height:44px;max-height:140px;margin:0;padding:11px 12px;border:1px solid var(--ds-border-strong);border-radius:8px;background:var(--ds-surface);color:var(--ds-text);font:16px/1.35 var(--ds-font-ui)}
  .dc-pan .dc-go{min-height:44px;background:var(--ds-primary);border-color:var(--ds-primary);color:var(--ds-on-primary)}.dc-pan .dc-go:hover{background:var(--ds-primary);box-shadow:var(--ds-sh-2)}
  .dc-note{margin:8px 2px 0;font-size:12px;color:var(--ds-text-3)}
  @media (max-width:640px){.dc-pan{width:100vw;border-left:none}}`;
  const IDEES = {
    gestion: ["Que dois-je traiter en priorité aujourd'hui ?", "Compare ce mois-ci au mois dernier", "Quels produits faut-il réapprovisionner ?", "Rédige une relance WhatsApp pour le client qui me doit le plus"],
    workspace: ["Que dois-je traiter en priorité aujourd'hui ?", "Quelles tâches sont en retard, et chez qui ?", "Quelles demandes attendent ma décision ?", "Compare ce mois-ci au mois dernier"]
  };
  const ETATS = { resume_activite: "Je calcule les chiffres de la période…", chercher_commandes: "Je consulte les commandes…", chercher_clients: "Je consulte les clients…", chercher_produits: "Je consulte le stock…", depenses_et_achats: "Je consulte les dépenses et les achats…", alertes: "Je consulte les alertes…", equipe: "Je consulte le suivi de l'équipe…" };

  let A = null;        // adaptateur de l'application : { app, relais, admin(), compte(), jeton(), contexte(), ecran() }
  let pan = null, fil = null, zone = null, go = null, hist = [], encours = null, compte = null, retour = null;
  const $ = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
  const enBas = () => { fil.scrollTop = fil.scrollHeight; };

  function construire() {
    if (!document.getElementById("dc-css")) { const s = $("style"); s.id = "dc-css"; s.textContent = CSS; document.head.appendChild(s); }
    pan = $("section", "dc-pan"); pan.id = "dc-pan"; pan.hidden = true; pan.setAttribute("role", "dialog"); pan.setAttribute("aria-label", "Assistant Claude");
    const h = $("div", "dc-head"), neuf = $("button", "", "Nouvelle conversation"), x = $("button", "dc-x", "×"); x.setAttribute("aria-label", "Fermer l'assistant");
    neuf.type = x.type = "button"; neuf.onclick = () => { vider(); zone.focus(); }; x.onclick = fermer; h.append($("b", "", "Claude"), neuf, x);
    fil = $("div", "dc-fil"); fil.setAttribute("role", "log"); fil.setAttribute("aria-label", "Conversation");
    const p = $("form", "dc-pied"), s = $("div", "dc-saisie"); zone = $("textarea"); zone.rows = 1; zone.placeholder = "Votre question…"; zone.setAttribute("aria-label", "Votre question à Claude"); zone.maxLength = 8000;
    go = $("button", "dc-go", "Envoyer"); go.type = "submit"; s.append(zone, go);
    p.append(s, $("p", "dc-note", "Claude lit vos données sans rien modifier. Les données utiles à la question sont envoyées à Anthropic. Vérifiez les chiffres importants."));
    p.onsubmit = e => { e.preventDefault(); if (encours) encours.abort(); else envoyer(zone.value); };
    zone.oninput = () => { zone.style.height = "auto"; zone.style.height = Math.min(140, zone.scrollHeight + 2) + "px"; };
    zone.onkeydown = e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing && !matchMedia("(pointer:coarse)").matches) { e.preventDefault(); if (!encours) envoyer(zone.value); } };
    pan.onkeydown = e => { if (e.key === "Escape") { e.stopPropagation(); fermer(); } };
    pan.append(h, fil, p); document.body.appendChild(pan); vider();
  }
  function vider() {
    if (encours) encours.abort(); encours = null; hist = []; go.textContent = "Envoyer"; fil.textContent = "";
    const d = $("div", "dc-idees"); d.appendChild($("p", "dc-etat", "Posez une question sur l'activité, ou commencez par :"));
    IDEES[A.app].forEach(t => { const b = $("button", "", t); b.type = "button"; b.onclick = () => envoyer(t); d.appendChild(b); }); fil.appendChild(d);
  }
  function detruire() { if (encours) encours.abort(); encours = null; hist = []; compte = null; if (pan) pan.remove(); pan = null; }
  const autorise = () => !!(A && A.relais && A.admin());

  async function demander(signal, surTexte) {
    let r;
    try {
      r = await fetch(A.relais, { method: "POST", signal, headers: { "Content-Type": "application/json", Authorization: "Bearer " + await A.jeton() }, body: JSON.stringify({ app: A.app, messages: hist }) });
    } catch (e) { if (signal.aborted) throw e; throw new Error("Assistant injoignable. Vérifiez la connexion internet."); }
    if (!r.ok) { let m = ""; try { m = (await r.json()).erreur; } catch (e) {} throw new Error(m || "L'assistant ne répond pas. Réessayez."); }
    return lireFlux(r.body, surTexte);
  }
  async function envoyer(texte) {
    texte = String(texte || "").trim(); if (!texte || encours) return;
    if (!autorise()) { detruire(); return; }
    const depart = hist.length, ctl = encours = new AbortController(), actif = () => encours === ctl;
    const idees = fil.querySelector(".dc-idees"); if (idees) idees.remove();
    fil.appendChild($("div", "dc-q", texte)); zone.value = ""; zone.style.height = "auto"; go.textContent = "Arrêter";
    const bloc = $("div", "dc-r"), etat = $("div", "dc-etat", "Claude réfléchit…"); etat.setAttribute("role", "status"); fil.append(bloc, etat); enBas();
    const parts = []; let brut = "";
    const afficher = t => { const colle = fil.scrollHeight - fil.scrollTop - fil.clientHeight < 80; brut = parts.concat(t || []).filter(Boolean).join("\n\n"); bloc.innerHTML = html(brut); if (colle) enBas(); };
    const texteDe = m => m.content.filter(b => b && b.type === "text").map(b => b.text).join("");
    try {
      hist.push({ role: "user", content: [{ type: "text", text: "[Contexte : " + A.contexte().jour + ", application " + (A.app === "gestion" ? "Gestion" : "Workspace") + ", écran « " + A.ecran() + " »]" }, { type: "text", text: texte }] });
      for (let tour = 0; ; tour++) {
        const m = await demander(ctl.signal, x => { if (actif()) { afficher(texteDe(x)); etat.textContent = "Claude écrit…"; } });
        if (!actif()) return;
        if (m.stop === "refusal") throw new Error("Claude ne peut pas répondre à cette demande. Reformulez-la.");
        const t = texteDe(m); if (t) parts.push(t); afficher();
        const appels = m.content.filter(b => b.type === "tool_use");
        if (m.stop === "max_tokens" && appels.length) throw new Error("Réponse trop longue. Posez une question plus précise.");
        if (!m.content.length) throw new Error("Claude n'a rien répondu. Réessayez.");
        hist.push({ role: "assistant", content: m.content.map(b => { const c = Object.assign({}, b); delete c._illisible; return c; }) });
        if (m.stop !== "tool_use") { if (m.stop === "max_tokens") parts.push("*Réponse coupée : elle était trop longue.*"); afficher(); break; }
        if (tour >= TOURS_MAX) throw new Error("La question demande trop de recherches. Découpez-la.");
        if (!autorise()) { detruire(); return; }      // droits retirés pendant la question
        etat.textContent = ETATS[appels[0] && appels[0].name] || "Je consulte les données…";
        hist.push({ role: "user", content: appels.map(b => {
          try { if (b._illisible) throw new Error("Paramètres illisibles."); return { type: "tool_result", tool_use_id: b.id, content: JSON.stringify(executer(A.contexte(), b.name, b.input)) }; }
          catch (e) { return { type: "tool_result", tool_use_id: b.id, is_error: true, content: String((e && e.message) || "Erreur") }; }
        }) });
      }
      const c = $("button", "dc-copie", "Copier"); c.type = "button"; const final = brut;
      c.onclick = async () => { try { await navigator.clipboard.writeText(final.replace(/\*\*/g, "")); c.textContent = "Copié"; } catch (e) { c.textContent = "Copie impossible"; } setTimeout(() => { c.textContent = "Copier"; }, 1800); };
      const l = $("div"); l.appendChild(c); fil.insertBefore(l, etat);
    } catch (e) {
      if (!pan || (encours && !actif())) return;           // conversation vidée ou panneau fermé pour de bon
      hist.length = Math.min(hist.length, depart);         // la question interrompue est retirée en entier
      if (ctl.signal.aborted) { if (!actif()) return; fil.insertBefore($("div", "dc-etat", "Réponse arrêtée."), etat); }
      else { const d = $("div", "dc-err", (e && e.message) || "Erreur"); d.setAttribute("role", "alert"); fil.insertBefore(d, etat); if (!zone.value) zone.value = texte; }
    } finally {
      etat.remove();
      if (actif()) { encours = null; if (pan) { go.textContent = "Envoyer"; enBas(); } }
    }
  }
  function ouvrir() {
    if (!autorise()) return;
    synchroniser(); if (!pan) { construire(); compte = A.compte(); }
    retour = document.activeElement; pan.hidden = false; enBas(); zone.focus();
  }
  function fermer() { if (!pan) return; pan.hidden = true; const b = (retour && document.contains(retour)) ? retour : document.querySelector("[data-claude]"); if (b) b.focus(); }
  /* appelée à chaque affichage : retire tout dès que la personne n'est plus administrateur ou a changé */
  function synchroniser() { if (pan && (!autorise() || A.compte() !== compte)) detruire(); }

  root.DistriviaClaude = { installer(a) { A = a; }, ouvrir, fermer, synchroniser, _test: { executer, html, OUTILS, historique: () => hist } };
})(typeof window !== "undefined" ? window : globalThis);
