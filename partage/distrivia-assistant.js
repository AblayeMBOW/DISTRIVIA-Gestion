/* DISTRIVIA — assistant intégré, SANS intelligence artificielle, pour l'administrateur (Gestion et Workspace).
   SOURCE UNIQUE : partage/distrivia-assistant.js du dépôt DISTRIVIA-Gestion ; copie identique dans DISTRIVIA-WORKSPACE (test t51).
   - Tout est calculé dans le navigateur, à partir des données déjà chargées : aucune requête, aucun envoi, aucun coût.
   - LECTURE SEULE : rien n'est écrit dans la base. Seul le réglage d'ouverture du jour est gardé sur l'appareil.
   - Les relances sont des modèles : l'administrateur les relit, les copie ou les ouvre dans WhatsApp. Rien ne part tout seul. */
(function (root) {
  "use strict";
  const num = v => +v || 0;
  const jourDe = d => String(d || "").slice(0, 10);
  const plus = (jour, n) => new Date(Date.parse(jour) + n * 864e5).toISOString().slice(0, 10);
  const age = (jour, d) => Math.floor((Date.parse(jour) - Date.parse(jourDe(d))) / 864e5);
  const F = n => (Math.round(num(n)) || 0).toLocaleString("fr-FR").replace(/[\s\u202f\u00a0]/g, "\u00a0") + "\u00a0F";
  const dateFr = d => jourDe(d).split("-").reverse().join("/");
  const pl = (n, un, des) => n + " " + (n > 1 ? des : un);
  const pct = (a, b) => b > 0 ? (a >= b ? "+" : "−") + Math.abs(Math.round((a - b) / b * 100)) + "\u00a0%" : "";
  const vivantes = st => (st.orders || []).filter(o => o && o.status !== "cancelled");
  const index = l => new Map((l || []).map(x => [String(x.id), x]));
  const LIVRAISON = { a_preparer: "à préparer", preparee: "préparée", expediee: "en livraison", partielle: "livrée en partie", echouee: "livraison échouée", reportee: "reportée" };

  /* ================= CALCULS (fonctions pures) =================
     ctx : { etat, calcul (DistriviaCalcul), alertes(), jour "AAAA-MM-JJ", equipe {taches,validations,conges,notes,nom(id)} } */

  /* Dettes sur la marchandise livrée : même définition que « Crédit client en cours ». */
  function debiteurs(ctx) {
    const C = ctx.calcul, cl = index(ctx.etat.clients), par = new Map();
    vivantes(ctx.etat).forEach(o => {
      const du = C.orderReceivable(o); if (du <= 0) return;
      const k = String(o.clientId), x = par.get(k) || { client: cl.get(k) || { id: o.clientId, name: "Client supprimé" }, du: 0, echu: 0, depuis: "", commandes: [] };
      // échue : échéance passée ; sans échéance : livrée depuis plus de 30 jours (règle des alertes)
      const ref = o.dueDate ? jourDe(o.dueDate) : jourDe(o.deliveredDate), echue = o.dueDate ? ref < ctx.jour : !!(o.delivered && ref && age(ctx.jour, ref) > 30);
      x.du += du; if (echue) { x.echu += du; if (!x.depuis || ref < x.depuis) x.depuis = ref; }
      x.commandes.push({ num: o.num, date: jourDe(o.date), du, echue, echeance: jourDe(o.dueDate) }); par.set(k, x);
    });
    return [...par.values()].sort((a, b) => b.echu - a.echu || b.du - a.du);
  }
  /* Mêmes règles que le « Réapprovisionnement intelligent » du tableau de bord, moins ce qui est déjà commandé au fournisseur. */
  function aRecommander(ctx) {
    const st = ctx.etat, C = ctx.calcul, depuis = plus(ctx.jour, -30), vendu = {}, enRoute = {};
    vivantes(st).forEach(o => { if (jourDe(o.date) >= depuis && o.date) (o.lines || []).forEach((l, i) => { vendu[l.productId] = (vendu[l.productId] || 0) + Math.max(0, num(l.qty) - C.lineReturned(o, i)); }); });
    (st.purchases || []).forEach(p => { if (p.received || p.status === "Reçu" || /^Annul/.test(p.status || "")) return; (p.lines || []).forEach(l => { enRoute[l.productId] = (enRoute[l.productId] || 0) + num(l.qty); }); });
    return (st.products || []).map(p => {
      const v = (vendu[p.id] || 0) / 30, jours = v > 0 ? Math.floor(num(p.stock) / v) : null, besoin = v > 0 ? Math.max(0, Math.ceil(v * 30 - num(p.stock))) : 0, route = enRoute[p.id] || 0;
      return { p, v, jours, besoin, route, reste: Math.max(0, besoin - route) };
    }).filter(r => r.p.stock <= r.p.alert || (r.jours !== null && r.jours <= 14))
      .sort((a, b) => (a.jours == null ? 999 : a.jours) - (b.jours == null ? 999 : b.jours));
  }
  /* Dépense inhabituelle : au moins le double de la dépense médiane de sa catégorie sur les 90 jours d'avant
     (3 dépenses au minimum pour comparer) et au moins 10 000 F ; ou deux dépenses identiques le même jour. */
  function depensesInhabituelles(ctx, jours) {
    const L = ctx.etat.expenses || [], corr = new Set(L.filter(e => e.correctionOf != null).map(e => String(e.correctionOf)));
    const ok = L.filter(e => num(e.amount) > 0 && e.correctionOf == null && !corr.has(String(e.id))), depuis = plus(ctx.jour, -jours), vus = new Map(), out = [];
    ok.forEach(e => {
      const d = jourDe(e.date), k = [d, e.category, String(e.label || "").trim().toLowerCase(), num(e.amount)].join("|"), double = vus.has(k); vus.set(k, 1);
      if (d < depuis || d > ctx.jour) return;
      const av = ok.filter(x => x !== e && x.category === e.category && jourDe(x.date) < d && jourDe(x.date) >= plus(d, -90)).map(x => num(x.amount)).sort((a, b) => a - b);
      const m = av.length % 2 ? av[(av.length - 1) / 2] : (av[av.length / 2 - 1] + av[av.length / 2]) / 2;
      if (double) out.push({ e, raison: "possible doublon : même libellé, même montant, même jour" });
      else if (av.length >= 3 && num(e.amount) >= 10000 && num(e.amount) >= 2 * m) out.push({ e, raison: "d'habitude environ " + F(m) + " dans cette catégorie" });
    });
    return out.sort((a, b) => num(b.e.amount) - num(a.e.amount));
  }
  const depenses = (ctx, du, au) => (ctx.etat.expenses || []).filter(e => ctx.calcul.inRange(e.date, du, au)).reduce((s, e) => s + num(e.amount), 0);
  function chiffres(ctx, du, au) {
    const C = ctx.calcul, P = index(ctx.etat.products), r = C.revenue(ctx.etat.orders, du, au, id => num((P.get(String(id)) || {}).cost), C.tauxTVA(ctx.etat.settings));
    return { ca: r.ca, marge: r.marge, commandes: C.ordersTaken(ctx.etat.orders, du, au), encaisse: C.collected(ctx.etat.orders, du, au).received, rendu: C.collected(ctx.etat.orders, du, au).refunds, depenses: depenses(ctx, du, au) };
  }
  const aLivrer = ctx => vivantes(ctx.etat).filter(o => !o.delivered).sort((a, b) => String(a.date).localeCompare(String(b.date)));
  function inactifs(ctx) {
    const cl = index(ctx.etat.clients), par = new Map();
    vivantes(ctx.etat).forEach(o => { if (!o.date) return; const k = String(o.clientId), x = par.get(k) || { n: 0, d: "" }; x.n++; if (jourDe(o.date) > x.d) x.d = jourDe(o.date); par.set(k, x); });
    return [...par].filter(([k, x]) => cl.has(k) && x.n >= 3 && age(ctx.jour, x.d) > 60).map(([k, x]) => ({ client: cl.get(k), n: x.n, derniere: x.d })).sort((a, b) => a.derniere.localeCompare(b.derniere));
  }
  const tachesEnRetard = ctx => ctx.equipe.taches.filter(t => t.due && t.status !== "done" && jourDe(t.due) < ctx.jour).sort((a, b) => String(a.due).localeCompare(String(b.due)));
  const attente = l => l.filter(x => x.status === "pending");

  /* ================= QUESTIONS =================
     réponse : { phrase, lignes:[{ t, s, v, go, relance }], note } */
  const Q = {
    dettes: { q: "Qui me doit de l'argent ?", r(ctx) {
      const D = debiteurs(ctx), du = D.reduce((s, x) => s + x.du, 0), echu = D.reduce((s, x) => s + x.echu, 0);
      return { phrase: D.length ? pl(D.length, "client vous doit ", "clients vous doivent ") + F(du) + (echu ? ", dont " + F(echu) + " en retard." : ". Rien n'est en retard.") : "Personne ne vous doit d'argent sur la marchandise livrée.",
        lignes: D.map(x => ({ t: x.client.name, s: (x.echu ? "En retard : " + F(x.echu) + ", depuis le " + dateFr(x.depuis) : "Pas encore en retard") + " · " + x.commandes.map(c => c.num).slice(0, 3).join(", ") + (x.commandes.length > 3 ? "…" : ""), v: F(x.du), go: { type: "client", id: x.client.id }, relance: { id: x.client.id, genre: x.echu ? "retard" : "rappel" } })),
        note: "Marchandise livrée et non payée. En retard : échéance passée, ou livrée depuis plus de 30 jours si aucune échéance n'est notée." };
    } },
    stock: { q: "Que faut-il recommander ?", r(ctx) {
      const R = aRecommander(ctx), A = R.filter(r => r.reste > 0), budget = A.reduce((s, r) => s + r.reste * num(r.p.cost), 0), sans = A.filter(r => !num(r.p.cost)).length;
      return { phrase: A.length ? pl(A.length, "produit à recommander", "produits à recommander") + ", pour environ " + F(budget) + " au coût d'achat" + (sans ? " (" + pl(sans, "produit sans coût connu, non compté", "produits sans coût connu, non comptés") + ")" : "") + "." : R.length ? "Aucune quantité à recommander, mais le stock de ces produits est bas." : "Rien à recommander pour le moment.",
        lignes: R.map(r => ({ t: r.p.name, s: "Stock " + num(r.p.stock) + (r.jours === null ? ", aucune vente sur 30 jours" : ", environ " + pl(r.jours, "jour", "jours") + " de vente") + (r.route ? " · " + r.route + " déjà en commande" : ""), v: r.reste ? "+ " + r.reste : r.route && r.besoin ? "Couvert" : "À vérifier", go: { type: "product", id: r.p.id } })),
        note: "Quantité pour tenir 30 jours au rythme des 30 derniers jours, moins les achats fournisseur pas encore reçus." };
    } },
    mois: { q: "Où en est ce mois-ci ?", r(ctx) {
      const J = ctx.jour, jj = +J.slice(8), deb = J.slice(0, 8) + "01", finP = plus(deb, -1), debP = finP.slice(0, 8) + "01", auP = jj >= +finP.slice(8) ? finP : finP.slice(0, 8) + J.slice(8);
      const a = chiffres(ctx, deb, J), b = chiffres(ctx, debP, auP), l = (t, x, y) => ({ t, s: "Mois dernier, mêmes jours : " + F(y), v: F(x), d: pct(x, y) });
      return { phrase: "Du " + dateFr(deb) + " au " + dateFr(J) + " : " + F(a.ca) + " de ventes livrées" + (b.ca > 0 ? ", " + pct(a.ca, b.ca) + " par rapport aux mêmes jours du mois dernier." : "."),
        lignes: [l("Ventes livrées", a.ca, b.ca), l("Marge brute" + (ctx.calcul.tauxTVA(ctx.etat.settings) ? " hors TVA" : ""), a.marge, b.marge), l("Commandes prises (" + a.commandes.orders + ")", a.commandes.amount, b.commandes.amount), l("Encaissé", a.encaisse, b.encaisse), ...(a.rendu || b.rendu ? [l("Remboursé aux clients", a.rendu, b.rendu)] : []), l("Dépenses", a.depenses, b.depenses)],
        note: "Comparé à la période du " + dateFr(debP) + " au " + dateFr(auP) + ", à nombre de jours égal. Le tableau de bord compare au mois dernier entier : ses pourcentages sont donc différents." };
    } },
    livrer: { q: "Que reste-t-il à livrer ?", r(ctx) {
      const cl = index(ctx.etat.clients), L = aLivrer(ctx), t = L.filter(o => age(ctx.jour, o.date) > 3).length;
      return { phrase: L.length ? pl(L.length, "commande à livrer", "commandes à livrer") + (t ? ", dont " + t + " depuis plus de 3 jours." : ".") : "Toutes les commandes sont livrées.",
        lignes: L.map(o => ({ t: o.num + " · " + ((cl.get(String(o.clientId)) || {}).name || "Client"), s: "Du " + dateFr(o.date) + " (" + pl(Math.max(0, age(ctx.jour, o.date)), "jour", "jours") + "), " + (LIVRAISON[ctx.calcul.deliveryState(o)] || "à préparer"), v: F(ctx.calcul.orderTotal(o)), go: { type: "order", id: o.id } })) };
    } },
    clients: { q: "Qui sont mes meilleurs clients ?", r(ctx) {
      const du = plus(ctx.jour, -89), cl = index(ctx.etat.clients), par = new Map(); let tot = 0;
      (ctx.etat.orders || []).forEach(o => ctx.calcul.revenueEvents(o).forEach(e => { if (!ctx.calcul.inRange(e.date, du, ctx.jour)) return; const k = String(o.clientId); par.set(k, (par.get(k) || 0) + e.amount); tot += e.amount; }));
      const L = [...par].filter(x => x[1] > 0).sort((a, b) => b[1] - a[1]);
      return { phrase: L.length ? "Sur 90 jours, " + ((cl.get(L[0][0]) || {}).name || "Client") + " arrive en tête avec " + F(L[0][1]) + ", soit " + Math.round(L[0][1] / tot * 100) + " % des ventes livrées." : "Aucune vente livrée sur les 90 derniers jours.",
        lignes: L.map(([k, v]) => ({ t: (cl.get(k) || {}).name || "Client", s: Math.round(v / tot * 100) + " % des ventes", v: F(v), go: { type: "client", id: (cl.get(k) || {}).id } })), note: "Ventes livrées du " + dateFr(du) + " au " + dateFr(ctx.jour) + ", retours déduits." };
    } },
    produits: { q: "Quels produits se vendent le mieux ?", r(ctx) {
      const du = plus(ctx.jour, -30), P = index(ctx.etat.products), par = new Map();
      vivantes(ctx.etat).forEach(o => { if (!ctx.calcul.inRange(o.date, du, ctx.jour)) return; (o.lines || []).forEach((l, i) => { const q = num(l.qty) - ctx.calcul.lineReturned(o, i); if (q <= 0) return; const k = String(l.productId), x = par.get(k) || { n: (P.get(k) || {}).name || l.name || "Produit supprimé", q: 0, m: 0 }; x.q += q; x.m += Math.round(q * num(l.price)); par.set(k, x); }); });
      const L = [...par].sort((a, b) => b[1].m - a[1].m);
      return { phrase: L.length ? "Sur 30 jours, « " + L[0][1].n + " » arrive en tête avec " + F(L[0][1].m) + " commandés." : "Aucune commande sur les 30 derniers jours.",
        lignes: L.map(([k, x]) => ({ t: x.n, s: pl(x.q, "unité commandée", "unités commandées"), v: F(x.m), go: P.has(k) ? { type: "product", id: P.get(k).id } : null })), note: "Commandes prises depuis le " + dateFr(du) + ", livrées ou non, retours déduits." };
    } },
    dormants: { q: "Quel stock ne se vend pas ?", r(ctx) {
      const du = plus(ctx.jour, -60), v = new Set(); vivantes(ctx.etat).forEach(o => { if (jourDe(o.date) >= du) (o.lines || []).forEach(l => v.add(String(l.productId))); });
      const L = (ctx.etat.products || []).filter(p => num(p.stock) > 0 && !v.has(String(p.id))).sort((a, b) => num(b.stock) * num(b.cost) - num(a.stock) * num(a.cost)), tot = L.reduce((s, p) => s + num(p.stock) * num(p.cost), 0);
      return { phrase: L.length ? pl(L.length, "produit en stock n'a", "produits en stock n'ont") + " eu aucune commande depuis 60 jours : " + F(tot) + " immobilisés au coût d'achat." : "Tous les produits en stock ont été commandés au moins une fois en 60 jours.",
        lignes: L.map(p => ({ t: p.name, s: "Stock " + num(p.stock) + (num(p.cost) ? "" : " · coût d'achat non renseigné"), v: F(num(p.stock) * num(p.cost)), go: { type: "product", id: p.id } })), note: "Un produit ajouté récemment peut aussi apparaître ici." };
    } },
    inactifs: { q: "Quels clients ne commandent plus ?", r(ctx) {
      const L = inactifs(ctx);
      return { phrase: L.length ? pl(L.length, "client régulier n'a", "clients réguliers n'ont") + " rien commandé depuis plus de 60 jours." : "Aucun client régulier n'a cessé de commander.",
        lignes: L.map(x => ({ t: x.client.name, s: "Dernière commande le " + dateFr(x.derniere) + ", " + x.n + " au total", v: age(ctx.jour, x.derniere) + " j", go: { type: "client", id: x.client.id }, relance: { id: x.client.id, genre: "reprise" } })), note: "Client régulier : au moins 3 commandes." };
    } },
    depenses: { q: "Où part l'argent ce mois-ci ?", r(ctx) {
      const deb = ctx.jour.slice(0, 8) + "01", par = new Map(); let tot = 0;
      (ctx.etat.expenses || []).forEach(e => { if (!ctx.calcul.inRange(e.date, deb, ctx.jour)) return; const k = e.category || "Autre", x = par.get(k) || { m: 0, n: 0 }; x.m += num(e.amount); x.n++; par.set(k, x); tot += num(e.amount); });
      const ach = (ctx.etat.purchases || []).filter(p => ctx.calcul.inRange(p.date, deb, ctx.jour) && !/^Annul/.test(p.status || "")), ma = ach.reduce((s, p) => s + num(p.amount), 0), L = [...par].filter(x => x[1].m).sort((a, b) => b[1].m - a[1].m);
      return { phrase: "Depuis le " + dateFr(deb) + " : " + F(tot) + " de dépenses" + (ach.length ? ", et " + F(ma) + " d'achats fournisseur enregistrés (" + ach.length + ")." : "."),
        lignes: L.map(([k, x]) => ({ t: k, s: pl(x.n, "écriture", "écritures") + (tot > 0 ? ", " + Math.round(x.m / tot * 100) + " %" : ""), v: F(x.m) })) };
    } },
    inhabituelles: { q: "Y a-t-il des dépenses inhabituelles ?", r(ctx) {
      const L = depensesInhabituelles(ctx, 30);
      return { phrase: L.length ? pl(L.length, "dépense à vérifier", "dépenses à vérifier") + " sur les 30 derniers jours." : "Aucune dépense inhabituelle sur les 30 derniers jours.",
        lignes: L.map(x => ({ t: x.e.label || x.e.category || "Dépense", s: dateFr(x.e.date) + " · " + (x.e.category || "Autre") + " · " + x.raison, v: F(x.e.amount) })), note: "Signalée si elle vaut au moins le double de l'habitude de sa catégorie (et 10 000 F ou plus), ou si elle est enregistrée deux fois le même jour." };
    } },
    taches: { equipe: true, q: "Quelles tâches sont en retard ?", r(ctx) {
      const L = tachesEnRetard(ctx);
      return { phrase: L.length ? pl(L.length, "tâche en retard.", "tâches en retard.") : "Aucune tâche en retard.", lignes: L.map(t => ({ t: t.title, s: (t.assignee != null && t.assignee !== "" ? ctx.equipe.nom(t.assignee) : "Personne") + " · prévue le " + dateFr(t.due), v: age(ctx.jour, t.due) + " j", go: { vue: "tasks" } })) };
    } },
    decisions: { equipe: true, q: "Qu'est-ce qui attend ma décision ?", r(ctx) {
      const E = ctx.equipe, L = [].concat(
        attente(E.validations).map(x => ({ t: x.title, s: "Demande de " + E.nom(x.requester), v: num(x.amount) ? F(x.amount) : "", go: { vue: "approvals" } })),
        attente(E.conges).map(x => ({ t: "Congé de " + E.nom(x.user), s: "Du " + dateFr(x.from) + " au " + dateFr(x.to), v: "", go: { vue: "leave" } })),
        attente(E.notes).map(x => ({ t: "Note de frais de " + (x.name || E.nom(x.userId)), s: (x.category || "Frais") + " du " + dateFr(x.date), v: F(x.amount), go: { vue: "expenses" } })));
      return { phrase: L.length ? pl(L.length, "demande attend une décision.", "demandes attendent une décision.") : "Aucune demande en attente.", lignes: L };
    } }
  };
  const ORDRE = { gestion: ["dettes", "stock", "mois", "livrer", "clients", "produits", "dormants", "inactifs", "depenses", "inhabituelles"], workspace: ["taches", "decisions", "dettes", "stock", "mois", "livrer", "clients", "produits", "dormants", "inactifs", "depenses", "inhabituelles"] };

  /* ================= POINT DU JOUR ================= */
  function point(ctx) {
    const h = plus(ctx.jour, -1), a = chiffres(ctx, h, h), b = chiffres(ctx, ctx.jour, ctx.jour), D = debiteurs(ctx).filter(x => x.echu > 0), R = aRecommander(ctx).filter(r => r.reste > 0), T = aLivrer(ctx).filter(o => age(ctx.jour, o.date) > 3), I = depensesInhabituelles(ctx, 7), cl = index(ctx.etat.clients), faire = [];
    if (D.length) faire.push({ t: F(D.reduce((s, x) => s + x.echu, 0)) + " à encaisser en retard", s: D.slice(0, 2).map(x => x.client.name).join(", ") + (D.length > 2 ? " et " + pl(D.length - 2, "autre", "autres") : ""), q: "dettes" });
    if (T.length) faire.push({ t: pl(T.length, "commande à livrer", "commandes à livrer") + " depuis plus de 3 jours", s: T.slice(0, 2).map(o => o.num + " (" + ((cl.get(String(o.clientId)) || {}).name || "Client") + ")").join(", ") + (T.length > 2 ? "…" : ""), q: "livrer" });
    if (R.length) faire.push({ t: pl(R.length, "produit à recommander", "produits à recommander"), s: "Le plus urgent : " + R[0].p.name, q: "stock" });
    if (I.length) faire.push({ t: pl(I.length, "dépense inhabituelle", "dépenses inhabituelles") + " cette semaine", s: (I[0].e.label || I[0].e.category || "Dépense") + ", " + F(I[0].e.amount), q: "inhabituelles" });
    if (ctx.equipe) {
      const n = attente(ctx.equipe.validations).length + attente(ctx.equipe.conges).length + attente(ctx.equipe.notes).length, t = tachesEnRetard(ctx);
      if (n) faire.unshift({ t: pl(n, "demande attend votre décision", "demandes attendent votre décision"), s: "Validations, congés, notes de frais", q: "decisions" });
      if (t.length) faire.push({ t: pl(t.length, "tâche en retard", "tâches en retard"), s: t[0].title, q: "taches" });
    }
    return { hier: h, chiffres: [["Ventes livrées", a.ca, b.ca], ["Encaissé", a.encaisse, b.encaisse], ...(a.rendu || b.rendu ? [["Remboursé", a.rendu, b.rendu]] : []), ["Dépenses", a.depenses, b.depenses]], faire, alertes: (ctx.alertes() || []).length };
  }

  /* ================= RELANCES (modèles) ================= */
  const MODELES = { rappel: "Rappel simple", retard: "Paiement en retard", ferme: "Dernier rappel", reprise: "Reprendre contact" };
  function message(ctx, id, genre) {
    const c = (ctx.etat.clients || []).find(x => String(x.id) === String(id)); if (!c) return "";
    const d = debiteurs(ctx).find(x => String(x.client.id) === String(id)), L = d ? (genre === "rappel" ? d.commandes : d.commandes.filter(x => x.echue)) : [], cmd = L.length ? L : d ? d.commandes : [], tot = F(cmd.reduce((s, x) => s + x.du, 0));
    const detail = cmd.map(x => "• " + x.num + " du " + dateFr(x.date) + " : " + F(x.du) + (x.echeance ? " (échéance le " + dateFr(x.echeance) + ")" : "")).join("\n"), fin = "\n\nDISTRIVIA Distribution Group, Dakar", b = "Bonjour " + (c.name || "") + ",\n\n";
    const T = {
      rappel: "Nous vous remercions pour votre confiance. Il reste " + tot + " à régler :\n" + detail + "\n\nVous pouvez nous confirmer la date de votre règlement en réponse à ce message.",
      retard: "Sauf erreur de notre part, ce règlement de " + tot + " est en retard :\n" + detail + "\n\nMerci de nous indiquer quand vous pourrez le régler. Si le paiement est déjà parti, envoyez-nous simplement la référence.",
      ferme: "Malgré nos rappels, " + tot + " restent impayés :\n" + detail + "\n\nMerci de régler cette somme ou de nous appeler sous 48 heures pour convenir d'un échéancier.",
      reprise: "Cela fait quelque temps que nous n'avons pas eu le plaisir de vous livrer. Avez-vous besoin d'emballages ou de consommables en ce moment ?\n\nNous pouvons vous préparer un devis rapidement : répondez avec les produits et les quantités souhaités."
    };
    return (b + (T[genre] || T.rappel) + fin).replace(/\u00a0/g, " ");
  }
  const genresPour = (ctx, id) => { const d = debiteurs(ctx).find(x => String(x.client.id) === String(id)); return d ? (d.echu ? ["rappel", "retard", "ferme"] : ["rappel"]) : ["reprise"]; };
  function whatsapp(c, texte) {
    const n = (c.local ? String(c.dial || "") + String(c.local) : String(c.phone || "")).replace(/\D/g, "");
    return n.length >= 9 ? "https://wa.me/" + n + "?text=" + encodeURIComponent(texte) : null;
  }

  /* ================= PANNEAU ================= */
  // tailles et polices : uniquement les variables du Design System, pour suivre les réglages de l'application
  const CSS = `
  .da-pan{position:fixed;top:0;right:0;bottom:0;width:min(460px,100vw);z-index:95;display:flex;flex-direction:column;background:var(--ds-surface);color:var(--ds-text);border-left:1px solid var(--ds-border);box-shadow:var(--ds-sh-3);font-family:var(--ds-font-ui);font-size:var(--ds-fs-body);line-height:1.5}
  .da-pan[hidden]{display:none}.da-pan *{box-sizing:border-box}
  .da-head{display:flex;align-items:center;gap:8px;padding:calc(10px + env(safe-area-inset-top)) 10px 10px 18px;border-bottom:1px solid var(--ds-border)}
  .da-head b{flex:1;font-size:var(--ds-fs-subtitle);font-weight:650}
  .da-pan button,.da-pan a.da-b{font-family:var(--ds-font-ui);font-size:var(--ds-fs-secondary);font-weight:600;line-height:1.25;cursor:pointer;border-radius:7px;border:1px solid var(--ds-border-strong);background:var(--ds-surface);color:var(--ds-text);padding:0 12px;min-height:38px;width:auto;margin:0;box-shadow:none;text-decoration:none;display:inline-flex;align-items:center;justify-content:center}
  .da-pan button:hover,.da-pan a.da-b:hover{background:var(--ds-sunken)}
  .da-pan button:focus-visible,.da-pan a:focus-visible,.da-pan textarea:focus-visible,.da-pan input:focus-visible,.da-corps:focus-visible{outline:none;box-shadow:var(--ds-focus)}
  .da-pan .da-x{border:none;font-size:22px;padding:0;width:42px;min-height:42px}
  .da-corps{flex:1;overflow-y:auto;padding:18px 18px calc(24px + env(safe-area-inset-bottom));overscroll-behavior:contain}
  .da-pan h4{margin:26px 0 8px;font-family:var(--ds-font-ui);font-size:var(--ds-fs-subtitle);font-weight:650;letter-spacing:0;text-transform:none;color:var(--ds-text)}
  .da-pan h4:first-child{margin-top:0}
  .da-pan p{margin:0 0 12px}.da-note{color:var(--ds-text-2);font-size:var(--ds-fs-secondary)}
  .da-jour{display:grid;grid-template-columns:1fr auto auto;gap:6px 18px;margin:0;font-variant-numeric:tabular-nums}
  .da-jour span:nth-child(3n+2),.da-jour span:nth-child(3n){text-align:right}.da-jour .da-th{color:var(--ds-text-2);font-size:var(--ds-fs-secondary)}
  .da-liste{list-style:none;margin:0;padding:0}
  .da-liste li{border-bottom:1px solid var(--ds-border)}.da-liste li:last-child{border-bottom:none}
  .da-l{display:flex;gap:12px;align-items:center;padding:10px 0}
  .da-l>div:first-child{flex:1;min-width:0;overflow-wrap:anywhere}
  .da-t{font-weight:600}.da-s{color:var(--ds-text-2);font-size:var(--ds-fs-secondary)}
  .da-v{text-align:right;font-weight:600;white-space:nowrap;font-variant-numeric:tabular-nums}.da-v small{display:block;font-size:var(--ds-fs-secondary);font-weight:500;color:var(--ds-text-2)}
  .da-pan .da-lien{border:none;background:none;padding:0;min-height:0;text-align:left;font-size:var(--ds-fs-body);display:inline;text-decoration:underline;text-underline-offset:3px;text-decoration-color:var(--ds-border-strong)}
  .da-pan .da-lien:hover{background:none;text-decoration-color:currentColor}
  .da-pan .da-q{display:block;width:100%;text-align:left;border:none;border-radius:0;border-bottom:1px solid var(--ds-border);padding:11px 0;min-height:44px;font-weight:500;font-size:var(--ds-fs-body);background:none}
  .da-pan .da-q:hover{background:none;text-decoration:underline;text-underline-offset:3px}.da-pan .da-q .da-s{display:block;font-weight:400}
  .da-pan .da-q:last-child{border-bottom:none}
  .da-pan .da-alertes{margin-top:14px}
  .da-act{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 0}
  .da-pan .da-choix[aria-pressed=true]{background:var(--ds-primary-soft);border-color:var(--ds-primary);color:var(--ds-text)}
  .da-pan .da-p{background:var(--ds-primary);border-color:var(--ds-primary);color:var(--ds-on-primary)}.da-pan .da-p:hover{background:var(--ds-primary);box-shadow:var(--ds-sh-2)}
  .da-pan textarea{display:block;width:100%;min-height:270px;resize:vertical;margin:12px 0 0;padding:12px;border:1px solid var(--ds-border-strong);border-radius:8px;background:var(--ds-surface);color:var(--ds-text);font-family:var(--ds-font-ui);font-size:16px;line-height:1.45}
  .da-pan label.da-auto{display:flex;gap:10px;align-items:center;margin:24px 0 0;min-height:44px;color:var(--ds-text-2);font-size:var(--ds-fs-secondary);font-weight:400;cursor:pointer;text-transform:none;letter-spacing:0}
  .da-pan label.da-auto input{width:18px;height:18px;min-height:0;margin:0;flex:none;accent-color:var(--ds-primary)}
  @media (max-width:640px){.da-pan{width:100vw;border-left:none;z-index:120}.da-pan button,.da-pan a.da-b{min-height:44px}.da-pan .da-lien{min-height:0}}`;

  /* adaptateur : { app, admin(), compte(), pret(), accueil(), contexte(), aller(go) } */
  let A = null, pan = null, corps = null, titre = null, back = null, vue = { n: "accueil" }, compte = null, retour = null, rendu = "", minuteur = 0;
  const $ = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
  const bouton = (c, x, f) => { const b = $("button", c, x); b.type = "button"; b.onclick = f; return b; };
  const lire = k => { try { return localStorage.getItem(k); } catch (e) { return null; } }, ecrire = (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} };
  const AUTO = "distrivia-assistant-auto", cleJour = () => "distrivia-assistant-jour-" + A.app + "-" + A.compte();
  const autorise = () => !!(A && A.admin()), mobile = () => matchMedia("(max-width:640px)").matches, visible = () => !!(pan && !pan.hidden);
  const joignable = go => !!go && (A.app === "gestion" ? !!(go.type && go.id != null) || !!go.alertes : !!go.vue);

  function construire() {
    if (!document.getElementById("da-css")) { const s = $("style"); s.id = "da-css"; s.textContent = CSS; document.head.appendChild(s); }
    pan = $("section", "da-pan"); pan.id = "da-pan"; pan.hidden = true; pan.setAttribute("role", "dialog"); pan.setAttribute("aria-labelledby", "da-titre");
    const h = $("div", "da-head"), x = bouton("da-x", "×", fermer); x.setAttribute("aria-label", "Fermer l'assistant");
    back = bouton("da-back", "Retour", () => montrer(vue.n === "relance" ? { n: vue.de } : { n: "accueil" })); titre = $("b", "", "Assistant"); titre.id = "da-titre"; h.append(back, titre, x);
    corps = $("div", "da-corps"); corps.tabIndex = -1; pan.append(h, corps);
    pan.onkeydown = e => { if (e.key === "Escape") { e.stopPropagation(); fermer(); } };
    document.body.appendChild(pan); compte = A.compte();
  }
  async function copier(b, texte) {
    const l = b.dataset.l || (b.dataset.l = b.textContent);
    try { await navigator.clipboard.writeText(texte); b.textContent = "Copié"; } catch (e) { b.textContent = "Copie impossible"; }
    setTimeout(() => { b.textContent = l; }, 1800);
  }
  function aller(go) { if (go.alertes || mobile()) fermer(); A.aller(go); }

  function vueAccueil(ctx) {
    const p = point(ctx), g = $("div", "da-jour");
    ["", "Hier", "Aujourd'hui"].forEach(t => g.appendChild($("span", "da-th", t)));
    p.chiffres.forEach(([t, a, b]) => g.append($("span", "", t), $("span", "", F(a)), $("span", "da-t", F(b))));
    corps.append($("h4", "", "Le point du " + new Date(ctx.jour + "T12:00:00Z").toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" })), g, $("h4", "", "À traiter"));
    if (!p.faire.length) corps.appendChild($("p", "da-note", "Rien d'urgent aujourd'hui."));
    p.faire.forEach(f => { const b = bouton("da-q", null, () => montrer({ n: f.q })); b.append($("span", "da-t", f.t), $("span", "da-s", f.s)); corps.appendChild(b); });
    if (p.alertes && A.app === "gestion") corps.appendChild(bouton("da-lien da-alertes", p.alertes > 1 ? "Voir les " + p.alertes + " alertes de l'application" : "Voir l'alerte de l'application", () => aller({ alertes: true })));
    corps.appendChild($("h4", "", "Vos questions"));
    ORDRE[A.app].forEach(k => { const b = bouton("da-q", Q[k].q, () => montrer({ n: k })); b.dataset.q = k; corps.appendChild(b); });
    const l = $("label", "da-auto"), c = $("input"); c.type = "checkbox"; c.id = "da-auto"; c.checked = lire(AUTO) !== "non"; c.onchange = () => ecrire(AUTO, c.checked ? "oui" : "non");
    l.append(c, document.createTextNode("Ouvrir le point du jour à ma première visite de la journée")); corps.appendChild(l);
  }
  function vueQuestion(ctx) {
    const r = Q[vue.n].r(ctx), ul = $("ul", "da-liste"), n = vue.tout ? r.lignes.length : 10;
    corps.appendChild($("p", "da-phrase", r.phrase));
    r.lignes.slice(0, n).forEach(x => {
      const li = $("li"), l = $("div", "da-l"), g = $("div"), t = $("div");
      t.appendChild(joignable(x.go) ? bouton("da-lien da-t", x.t, () => aller(x.go)) : $("span", "da-t", x.t));
      g.append(t, $("div", "da-s", x.s)); l.appendChild(g);
      if (x.v) { const v = $("div", "da-v", x.v); if (x.d) v.appendChild($("small", "", x.d)); l.appendChild(v); }
      if (x.relance) { const b = bouton("da-rel", "Relancer", () => montrer({ n: "relance", de: vue.n, id: x.relance.id, genre: x.relance.genre })); b.setAttribute("aria-label", "Préparer une relance pour " + x.t); l.appendChild(b); }
      li.appendChild(l); ul.appendChild(li);
    });
    if (r.lignes.length) corps.appendChild(ul);
    const a = $("div", "da-act");
    if (r.lignes.length > n) a.appendChild(bouton("da-tout", "Afficher les " + r.lignes.length, () => montrer({ n: vue.n, tout: true })));
    if (r.lignes.length) { const c = bouton("da-copie", "Copier la liste", () => copier(c, [Q[vue.n].q, r.phrase, ""].concat(r.lignes.map(x => x.t + " : " + [x.v, x.d, x.s].filter(Boolean).join(" ; "))).join("\n").replace(/\u00a0/g, " "))); a.appendChild(c); }
    corps.appendChild(a);
    if (r.note) { const p = $("p", "da-note", r.note); p.style.marginTop = "18px"; corps.appendChild(p); }
  }
  function vueRelance(ctx) {
    const c = (ctx.etat.clients || []).find(x => String(x.id) === String(vue.id)); if (!c) { vue = { n: vue.de }; return vueQuestion(ctx); }
    const G = genresPour(ctx, vue.id); if (!G.includes(vue.genre)) vue.genre = G[0];
    corps.appendChild($("p", "da-phrase", "Relisez, modifiez si besoin, puis copiez ou ouvrez WhatsApp. Rien n'est envoyé tout seul."));
    const z = $("textarea"); z.id = "da-msg"; z.setAttribute("aria-label", "Message pour " + c.name); z.value = message(ctx, vue.id, vue.genre);
    if (G.length > 1) {
      const m = $("div", "da-act"); m.setAttribute("role", "group"); m.setAttribute("aria-label", "Modèle de message");
      G.forEach(k => { const b = bouton("da-choix", MODELES[k], () => { vue.genre = k; z.value = message(A.contexte(), vue.id, k); maj(); m.querySelectorAll("button").forEach(y => y.setAttribute("aria-pressed", y === b)); }); b.setAttribute("aria-pressed", k === vue.genre); m.appendChild(b); });
      corps.appendChild(m);
    }
    const a = $("div", "da-act"), cp = bouton("da-p da-copie", "Copier le message", () => copier(cp, z.value)); a.appendChild(cp);
    const w = whatsapp(c, "") && $("a", "da-b da-wa", "Ouvrir dans WhatsApp"), maj = () => { if (w) w.href = whatsapp(c, z.value); };
    if (w) { w.target = "_blank"; w.rel = "noopener"; a.appendChild(w); } z.oninput = maj; maj();
    corps.append(z, a); if (!w) corps.appendChild($("p", "da-note da-sanstel", "Aucun numéro complet sur la fiche de ce client : WhatsApp n'est pas proposé."));
  }
  function peindre() {
    const ctx = A.contexte(), haut = corps.scrollTop; corps.textContent = "";
    back.hidden = vue.n === "accueil"; back.style.display = back.hidden ? "none" : "";
    titre.textContent = vue.n === "accueil" ? "Assistant" : vue.n === "relance" ? "Relance : " + (((ctx.etat.clients || []).find(x => String(x.id) === String(vue.id)) || {}).name || "client") : Q[vue.n].q;
    if (vue.n === "accueil") vueAccueil(ctx); else if (vue.n === "relance") vueRelance(ctx); else vueQuestion(ctx);
    corps.scrollTop = haut; rendu = empreinte(ctx);
  }
  const empreinte = ctx => vue.n === "relance" ? "" : JSON.stringify(vue.n === "accueil" ? point(ctx) : Q[vue.n].r(ctx)) + ctx.jour;
  function montrer(v) { if (!autorise()) return detruire(); const haut = v.tout ? corps.scrollTop : 0; vue = v; peindre(); corps.scrollTop = haut; corps.focus({ preventScroll: true }); }

  function ouvrir(o) {
    if (!autorise()) return; if (!pan) construire();
    const auto = !!(o && o.auto); if (!auto) retour = document.activeElement;
    if (root.DistriviaClaude) root.DistriviaClaude.fermer();
    vue = { n: "accueil" }; pan.hidden = false; peindre(); corps.scrollTop = 0; ecrire(cleJour(), A.contexte().jour);
    if (!auto) corps.focus({ preventScroll: true });       // ouverture automatique : la saisie en cours garde le curseur
  }
  function fermer() { if (!visible()) return; const dedans = pan.contains(document.activeElement); pan.hidden = true; if (!dedans) return; const b = (retour && document.contains(retour)) ? retour : [...document.querySelectorAll("[data-assistant]")].find(e => e.offsetParent); if (b) b.focus(); }
  function basculer() { if (visible()) fermer(); else ouvrir(); }
  function detruire() { if (pan) pan.remove(); pan = null; compte = null; vue = { n: "accueil" }; }
  /* appelée à chaque affichage : retire tout dès que la personne n'est plus administrateur ou a changé,
     rafraîchit les chiffres, et ouvre le point du jour à la première visite */
  function synchroniser() {
    if (pan && (!autorise() || A.compte() !== compte)) detruire();
    if (!autorise() || minuteur) return;
    minuteur = setTimeout(() => {
      minuteur = 0; if (!autorise() || !A.pret()) return;
      if (visible()) { if (vue.n !== "relance" && empreinte(A.contexte()) !== rendu) peindre(); return; }
      const m = document.getElementById("modal");
      if (lire(AUTO) !== "non" && A.accueil() && !(m && m.firstElementChild) && lire(cleJour()) !== A.contexte().jour) ouvrir({ auto: true });
    }, 60);
  }
  root.DistriviaAssistant = { installer(a) { A = a; }, ouvrir, fermer, basculer, synchroniser, _test: { point, message, whatsapp, repondre: (ctx, k) => Q[k].r(ctx), questions: ORDRE } };
})(typeof window !== "undefined" ? window : globalThis);
