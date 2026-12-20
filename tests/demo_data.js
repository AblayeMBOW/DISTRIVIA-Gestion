// Données de DÉMONSTRATION pour les revues visuelles (simulateur de tests uniquement).
// Chargées EN MÉMOIRE dans S, enregistrement bloqué : rien n'est écrit, même dans la base simulée.
// Déterministes (générateur pseudo-aléatoire à graine fixe), 12 mois d'activité jusqu'au 20/12/2026.
window.__demoSeed = function(){
  let seed = 20261220; const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
  const pick = a => a[Math.floor(rnd() * a.length)];
  const iso = d => d.toISOString().slice(0, 10);
  const fam = FAMILIES;
  const prods = [
    ["Gobelet carton 20 cl", 0, 2500, 1600], ["Boîte kraft 1000 ml", 0, 9000, 6100], ["Couverts bois (x100)", 4, 3500, 2200],
    ["Gants nitrile (x100)", 2, 6000, 4100], ["Masques chirurgicaux (x50)", 2, 4500, 2900], ["Seringues 5 ml (x100)", 2, 12000, 8600],
    ["Papier hygiénique (x48)", 1, 15000, 10800], ["Essuie-mains (x6)", 1, 7500, 5100], ["Sac poubelle 100 L (x50)", 1, 6500, 4300],
    ["Assiette carton 22 cm (x1000)", 3, 42000, 30500], ["Nappe jetable 1,2 m", 3, 8500, 5200], ["Paille papier (x500)", 4, 5500, 3600],
    ["Ramette A4 80 g", 6, 3800, 2900], ["Toner laser noir", 5, 32000, 24500]
  ].map(([n, f, pr, c], i) => ({ id: i + 1, name: n, family: fam[f], price: pr, cost: c, stock: [1200, 30, 400, 900, 15, 260, 80, 140, 0, 45, 120, 300, 500, 12][i], alert: 20, unit: "u" }));
  const zones = ["Dakar Plateau", "Pikine", "Guédiawaye", "Rufisque", "Thiès", "Mbour", "Parcelles Assainies"];
  const types = ["Restaurant", "Dibiterie", "Clinique", "Pharmacie", "Hôtel", "Traiteur", "Entreprise"];
  const cliNames = ["Teranga Food", "Clinique Mame Diarra", "Dibiterie Chez Modou", "Hôtel Savana", "Pharmacie Guigon", "Traiteur Ndella", "Restaurant Ya Khady",
    "Cabinet Dentaire Fann", "Le Lagon", "Boulangerie Jaune", "SENELEC Agence Nord", "Restaurant La Calebasse", "Clinique du Cap", "Fast Food Le Dakarois",
    "Hôtel Ngor Diarama", "Pharmacie Mermoz", "Traiteur Saveurs d'Afrique", "Dibiterie Sanghé", "Cantine Lycée Kennedy", "Orange Sonatel Campus"];
  const clients = cliNames.map((n, i) => ({ id: 100 + i, name: n, zone: zones[i % zones.length], type: types[i % types.length], phone: "77 " + (100 + i) + " 00 00" }));
  const staff = ["Ablaye MBOW", "Ndeye Fatou DIOUF", "Moussa Ndiaye", "Awa Diop"];
  const methods = ["Wave", "Espèces", "Orange Money", "Virement", "Wave"];
  const orders = []; let oid = 1000, pid = 1;
  const end = new Date(Date.UTC(2026, 11, 20)), start = new Date(Date.UTC(2025, 11, 21));
  for (let d = new Date(start); d <= end; d = new Date(d.getTime() + 864e5)) {
    const m = d.getUTCMonth(), season = (m === 5 || m === 11) ? 1.6 : (m === 3 ? 1.3 : 1);   // Tabaski, fin d'année, Korité
    const growth = 0.7 + (d - start) / (end - start) * 0.6;
    const n = Math.floor(rnd() * 3 * season * growth + (rnd() < 0.5 ? 1 : 0));
    for (let k = 0; k < n; k++) {
      const c = pick(clients), date = iso(d), lines = [];
      const nl = 1 + Math.floor(rnd() * 3);
      for (let j = 0; j < nl; j++) { const p = pick(prods); lines.push({ productId: p.id, qty: (5 + Math.floor(rnd() * 60)) * (p.price < 10000 ? 4 : 1), price: p.price }); }
      const tot = lines.reduce((a, l) => a + l.qty * l.price, 0);
      const age = (end - d) / 864e5, cancelled = rnd() < 0.04;
      const delivered = !cancelled && (age > 4 || rnd() < 0.4);
      const by = pick(staff), payments = [];
      if (!cancelled) {
        const r = rnd();
        if (delivered && (age > 35 || r < 0.75)) payments.push({ id: pid++, amount: tot, date: iso(new Date(d.getTime() + Math.floor(rnd() * 6) * 864e5)), method: pick(methods), by: pick(staff) });
        else if (r < 0.9) payments.push({ id: pid++, amount: Math.round(tot * 0.4 / 100) * 100, date, method: pick(methods), by });
      }
      orders.push({ id: oid, num: "CMD-" + String(oid).slice(-4), clientId: c.id, date, lines, status: cancelled ? "cancelled" : (delivered ? "delivered" : "pending"),
        delivered, deliveredDate: delivered ? iso(new Date(d.getTime() + 864e5)) : null, createdBy: by, deliveredBy: delivered ? pick(staff) : null,
        channel: rnd() < 0.15 ? "web" : (rnd() < 0.2 ? "comptoir" : "staff"), payments, returns: [] });
      oid++;
    }
  }
  const expenses = [], cats = [["Loyer", 650000], ["Salaires", 1450000], ["Transport", 180000], ["Carburant", 95000], ["Électricité", 85000], ["Marketing", 120000]];
  for (let m = 0; m < 12; m++) {
    const y = 2026, mm = m;
    cats.forEach(([c, base], i) => expenses.push({ id: 5000 + m * 10 + i, date: iso(new Date(Date.UTC(y, mm, 3 + i * 4))), amount: Math.round(base * (0.85 + rnd() * 0.3) / 1000) * 1000, label: c, category: c, method: "Espèces" }));
  }
  const purchases = []; for (let m = 0; m < 12; m++) { const y = 2026, mm = m;
    purchases.push({ id: 7000 + m, date: iso(new Date(Date.UTC(y, mm, 8))), amount: Math.round((6 + rnd() * 6) * 1e6 / 1000) * 1000, status: "received" }); }
  const campaigns = [
    { id: 1, name: "Promo Tabaski 2026", channel: "WhatsApp", target: "Restaurants et dibiteries", budget: 250000, start: "2026-05-15", end: "2026-06-10", reached: 1800, conversions: 34, status: "Terminée" },
    { id: 2, name: "Rentrée cliniques", channel: "Terrain / visite", target: "Cliniques de Dakar", budget: 180000, start: "2026-09-01", end: "2026-09-30", reached: 140, conversions: 9, status: "Terminée" },
    { id: 3, name: "Fin d'année traiteurs", channel: "Instagram", target: "Traiteurs et hôtels", budget: 320000, start: "2026-12-01", end: "2026-12-31", reached: 5200, conversions: 21, status: "En cours" },
    { id: 4, name: "Parrainage clients", channel: "Bouche à oreille", target: "Tous les clients", budget: 75000, start: "2026-11-10", end: "2027-01-31", reached: 260, conversions: 12, status: "En cours" },
    { id: 5, name: "Korité 2027", channel: "SMS", target: "Commerces de quartier", budget: 120000, start: "2027-03-10", end: "2027-03-31", reached: 0, conversions: 0, status: "Planifiée" }
  ];
  const announcements = [
    { id: 1, type: "promo", color: "terra", title: "−15 % sur les emballages kraft jusqu'au 31 décembre", body: "Profitez de nos prix de fin d'année.", created: "2026-12-01", expire: "2026-12-31", active: true },
    { id: 2, type: "info", color: "bleu", title: "Livraisons assurées pendant les fêtes", body: "Commandez avant 14 h.", created: "2026-12-10", active: true },
    { id: 3, type: "event", color: "vert", title: "Salon de la restauration de Dakar", body: "Retrouvez-nous stand B12.", created: "2026-10-02", expire: "2026-10-20", active: false }
  ];
  const promos = [{ id: 1, target: "fam:" + fam[0], pct: 15, label: "Fin d'année", expire: "2026-12-31", active: true }, { id: 2, target: "prod:4", pct: 10, label: "Médical", active: true }];
  const objectives = { "2026-12": { ca: 42000000, orders: 120, encaissement: 36000000, newClients: 6 }, "2026-11": { ca: 30000000, orders: 95, encaissement: 26000000, newClients: 5 },
    team: { "Ablaye MBOW": { collected: 15000000 }, "Ndeye Fatou DIOUF": { collected: 12000000 }, "Moussa Ndiaye": { collected: 9000000 }, "Awa Diop": { collected: 8000000 } } };
  S.products = prods; S.clients = clients; S.orders = orders; S.expenses = expenses; S.purchases = purchases;
  S.campaigns = campaigns; S.announcements = announcements; S.promos = promos; S.objectives = objectives; S.stockMoves = [];
  S.users = S.users.concat(staff.slice(1).map((n, i) => ({ id: 50 + i, name: n, login: "demo" + i, role: "employee", perms: {}, active: true })));
  window.__demoSaves = 0; if (!window.__saveOrig) { window.__saveOrig = save; window.save = async () => { window.__demoSaves++; return true; }; }
  // aucune publication vers le portail client pendant la démonstration
  try { clearTimeout(_invPubTimer); } catch (e) {} window.publishPortalInvoices = () => {}; window._publishPortalInvoicesNow = () => {};
  return { commandes: orders.length, clients: clients.length };
};
