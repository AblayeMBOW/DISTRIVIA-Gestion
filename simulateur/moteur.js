/* ============================================================
   DISTRIVIA Gestion — Simulateur de lancement : les calculs (écrans dans ecrans.js, pont vers Gestion dans pont.js)
   90 jours d'activité INVENTÉE, jour par jour : clients, commandes, stock, livraisons, paiements, achats, fêtes et imprévus.
   Aucun accès à une base, à l'application ni à la page : une partie = des réglages (cfg) + une liste de décisions (D).
   Les mêmes réglages et les mêmes décisions donnent toujours la même partie. Le hasard est tiré par sujet (client, jour, produit),
   jamais à la suite : changer UNE décision ne change pas le reste du hasard, donc deux parties se comparent honnêtement.

   cfg : { depart, capital, stock (% du capital mis dans le stock de départ), loyer, salaires, divers (par mois), demande (1 = normale),
           retards (1 = normaux), fetes (1 = hausses ci-dessous), graine, produits (facultatif) }
   D   : { choix : { événement : option }, act : [{ j, t:"lev", k, v } | { j, t:"ach", voie, L:[[produit, quantité]] } | { j, t:"rel" }] }
   Dates et fêtes : PREV (previsions/previsions.js), les mêmes que l'écran « Prévoir les achats ». Montants en francs entiers, sans TVA.
   ============================================================ */
const SIM = (function(){
  "use strict";
  const J = 90, n0 = v => +v||0, r0 = Math.round, somme = (L, f) => L.reduce((a, x) => a+f(x), 0), rond = (v, p) => r0(v/p)*p;
  /* hasard sans mémoire : mêmes nombres en entrée, même tirage entre 0 et 1 */
  function u(g, a, b, c){ let h = Math.imul(g^0x9E3779B9, 0x85EBCA6B); [a|0, b|0, c|0].forEach(x => { h ^= Math.imul(x+0x7F4A7C15, 0xC2B2AE35); h = Math.imul(h^(h>>>15), 0x2C1B3C6D); h ^= h>>>13; }); h = Math.imul(h^(h>>>16), 0x297A2D39); return ((h^(h>>>15))>>>0)/4294967296; }

  /* n : nom, f : famille, c : coût importé rendu Dakar, l : coût acheté à Dakar, p : prix de vente, d : poids dans la demande, z : d'où il vient. Par carton. */
  const PRODUITS = [
    ["Gobelet carton 25 cl","Restauration",17400,20600,27500,10,"Chine"], ["Boîte kraft 1 000 ml","Restauration",20100,23800,31500,9,"Chine"], ["Barquette alu 750 ml","Restauration",15800,18400,24000,7,"Turquie"],
    ["Serviettes 33 × 33","Restauration",9100,10600,14500,7,"Turquie"], ["Sac kraft à poignées","Restauration",13200,15700,21000,6,"Chine"], ["Assiette carton 22 cm","Événementiel",16200,19100,26000,6,"Chine"],
    ["Nappe en rouleau","Événementiel",7800,9200,13000,4,"Turquie"], ["Assiette bagasse 23 cm","Écologique",19000,22600,30000,3,"Chine"], ["Savon liquide 5 L","Hygiène",8100,9300,13200,5,"Turquie"],
    ["Papier essuie-mains","Hygiène",10400,12000,16500,5,"Turquie"], ["Gants nitrile","Médical",26400,30500,38000,3,"Chine"], ["Papier A4, 5 rames","Bureau",13600,14900,17900,5,"Turquie"]
  ].map((x, i) => ({ i, n:x[0], f:x[1], c:x[2], l:x[3], p:x[4], d:x[5], z:x[6] }));
  /* q : cartons par commande, e : jours entre deux commandes, cr : part qui demande du crédit, rt : retard moyen, im : part qui ne paie jamais */
  const TYPES = [
    { k:"Fast-food", q:5, e:8, cr:.1, rt:4, im:.02, w:22, f:{ Restauration:8, "Hygiène":1 } }, { k:"Restaurant", q:6, e:10, cr:.4, rt:8, im:.03, w:20, f:{ Restauration:7, "Hygiène":2, "Écologique":1 } },
    { k:"Traiteur", q:10, e:14, cr:.5, rt:12, im:.05, w:12, f:{ Restauration:5, "Événementiel":5 } }, { k:"Boutique", q:7, e:12, cr:.3, rt:10, im:.06, w:18, f:{ Restauration:4, "Événementiel":2, "Hygiène":3 } },
    { k:"Boulangerie", q:5, e:9, cr:.15, rt:3, im:.01, w:10, f:{ Restauration:8, "Hygiène":1 } }, { k:"Clinique", q:8, e:20, cr:.8, rt:18, im:.02, w:6, f:{ "Médical":6, "Hygiène":4 } },
    { k:"Bureau", q:7, e:22, cr:.7, rt:14, im:.02, w:8, f:{ Bureau:8, "Hygiène":2 } }, { k:"École", q:9, e:24, cr:.8, rt:22, im:.03, w:4, f:{ Bureau:6, "Hygiène":4 } }
  ];
  const ZONES = ["Médina","Plateau","Grand Yoff","Ouakam","Almadies","Parcelles Assainies","Pikine","Guédiawaye","Rufisque","Mermoz"];
  const NOMS = ["Ndar","Baobab","Teranga","Kër Gui","Lat Dior","Corniche","Sandaga","Soumbédioune","Jokko","Waxtaan","Filao","Jappoo","Ngor","Taïba","Saloum","Casamance","Fleuve","Yaakaar","Liberté","Colobane"];
  /* hausse des ventes pendant les fêtes, en % : SUPPOSÉE, réglable d'un curseur */
  const HAUSSES = { ramadan:{ "*":5, Restauration:25, "Événementiel":15 }, korite:{ "*":5, Restauration:45, "Événementiel":80 }, tabaski:{ "*":5, Restauration:50, "Événementiel":90 }, tamkharit:{ "*":0, Restauration:20 }, magal:{ "*":10, Restauration:60, "Événementiel":40 }, gamou:{ "*":5, Restauration:45, "Événementiel":40 }, fin:{ "*":5, Restauration:30, "Événementiel":80 } };
  const DEFAUT = { capital:12000000, stock:45, loyer:450000, salaires:1100000, divers:200000, demande:1, retards:1, fetes:1, graine:1 };
  const LEVIERS = { credit:15, prix:0, prospection:1, livreur:0, reassort:"local" };
  const COUT_PROSPECTION = [0, 25000, 65000], LIVREUR = 150000, COURSE = 2500, PAR_JOUR = 7, N_PROSPECTS = 110, RESERVE = .5;
  const MODES = ["Espèces","Wave","Orange Money"];

  /* ================== DÉPART ================== */
  function neuf(c){
    const cfg = { ...DEFAUT, ...c }, j0 = PREV.jour(cfg.depart), P = (cfg.produits && cfg.produits.length ? cfg.produits : PRODUITS).map((p, i) => ({ ...p, i })), fetes = {};
    Object.keys(HAUSSES).forEach(id => { const h = {}; Object.keys(HAUSSES[id]).forEach(f => { h[f] = HAUSSES[id][f]*cfg.fetes; }); fetes[id] = { h }; });
    const R = { fetes, perso:[], chine:{ avant:10, apres:15 } }, tp = somme(P, p => p.d)||1;
    const st = { cfg, j:0, j0, R, E:PREV.evenements(R, j0-30, j0+J+60), P, cash:cfg.capital, lev:{ ...LEVIERS }, stock:P.map(() => 0), pris:P.map(() => 0), cout:P.map(p => p.c), vus:{}, suite:{}, mem:{}, attente:null, journal:[],
      C:[], cmd:[], ach:[], dep:[], app:[], mvt:[], dem:P.map(() => new Float64Array(J+2)), rep:1, hausse:1, panne:0, perdu:0, perduM:0, courbe:[], seq:{ c:0, a:0 }, file:[], fini:false };
    // stock de départ, acheté au prix importé avant l'ouverture
    const b = cfg.capital*cfg.stock/100, L = P.map(p => [p.i, Math.floor(b*p.d/tp/p.c)]).filter(x => x[1]>0), m = somme(L, ([i, q]) => q*P[i].c);
    if(m>0){ st.ach.push({ n:++st.seq.a, voie:"depart", z:"", j:0, arr:0, L:L.map(([i, q]) => [i, q, P[i].c]), m, pays:[[0, m]], recu:true }); L.forEach(([i, q]) => { st.stock[i] += q; }); st.cash -= m; }
    for(let i = 0; i<N_PROSPECTS; i++) st.C.push(prospect(st, i));
    st.courbe.push(photo(st)); return st;
  }
  function prospect(st, i){
    const g = st.cfg.graine, w = somme(TYPES, t => t.w); let x = u(g, 1, i)*w, t = TYPES[0]; for(const y of TYPES){ if(x<y.w){ t = y; break; } x -= y.w; }
    const k = .6+1.1*u(g, 2, i)**1.4;
    return { i, t, n:t.k+" "+NOMS[Math.floor(u(g, 3, i)*NOMS.length)]+(i>=40 ? " "+(1+i%3) : ""), z:ZONES[Math.floor(u(g, 4, i)*ZONES.length)], q:t.q*k, e:t.e*(.75+.5*u(g, 5, i)), credit:u(g, 6, i)<t.cr, seuil:-Math.log(1-u(g, 7, i)*.985), h:0, actif:false, parti:false, rt:t.rt*(.4+1.2*u(g, 8, i)), im:t.im, decu:0, n_:0, prochain:0, bloque:false };
  }

  /* ================== LECTURES ================== */
  const libre = (st, i) => st.stock[i]-st.pris[i], enRoute = (st, i) => somme(st.ach, a => a.recu ? 0 : somme(a.L, l => l[0]===i ? l[1] : 0));
  const du = o => o.livre==null ? 0 : Math.max(0, o.m-somme(o.pays, p => p[1])), creances = st => somme(st.cmd, du);
  const retards = (st, n) => st.cmd.filter(o => o.livre!=null && o.ech<st.j-(n||0) && du(o)>0);
  const valeur = st => r0(somme(st.P, p => st.stock[p.i]*st.cout[p.i])), actifs = st => st.C.filter(c => c.actif && !c.parti);
  const dettes = st => somme(st.ach, a => a.recu ? 0 : a.m-somme(a.pays, p => p[1]));
  const nom = (st, c) => st.C[c].n, prixDe = (st, p) => rond(p.p*(1+(st.lev.prix+n0(st.suite.prix))/100), 50), dimanche = (st, j) => new Date((st.j0+j)*864e5).getUTCDay()===0, effet = (st, j, f) => PREV.effet(st.E, st.j0+j, f);
  const date = (st, j) => PREV.date(st.j0+j);
  function photo(st){ return { j:st.j, cash:st.cash, du:creances(st), stock:valeur(st), act:actifs(st).length }; }
  const note = (st, t, g) => st.journal.push({ j:st.j, t, g:g||"" });
  const depense = (st, m, cat, n) => { m = r0(m); if(m>0){ st.cash -= m; st.dep.push({ j:st.j, m, cat, n }); } };
  /* ventes demandées par jour (servies ou non) sur trois semaines ; avant d'avoir vendu, une part du marché supposé */
  function rythme(st, i){ const n = Math.min(21, st.j), v = n ? somme(Array.from({ length:n }, (_, k) => st.dem[i][st.j-k]), x => x) : 0, tp = somme(st.P, p => p.d)||1, base = st.P[i].d/tp*6*st.cfg.demande; return (v+base*7)/(n+7); }
  const hausseMoy = (st, f, de, a) => { let s = 0; for(let j = de; j<=a; j++) s += effet(st, j, f); return s/Math.max(1, a-de+1); };
  const delai = (st, p, voie) => voie==="local" ? 3 : p.z==="Chine" ? 38 : 22;
  const arrivee = (st, z, voie, j) => voie==="local" ? j+3 : PREV.arrivee({ zone:z }, { j:z==="Chine" ? 38 : 22 }, st.j0+j, st.R)-st.j0;
  /* quantités conseillées pour tenir « jours » après l'arrivée, fêtes comprises */
  function conseil(st, voie, jours, filtre){
    return st.P.filter(p => !filtre || filtre(p)).map(p => { const a = arrivee(st, p.z, voie, st.j), r = rythme(st, p.i), b = r*(a-st.j+jours)*(1+hausseMoy(st, p.f, st.j+1, a+jours)); return [p.i, Math.max(0, Math.ceil(b-libre(st, p.i)-enRoute(st, p.i)))]; }).filter(x => x[1]>0);
  }
  const coutA = (st, p, voie) => voie==="local" ? r0(p.l*st.hausse) : p.c;
  const montant = (st, voie, L) => somme(L, ([i, q]) => q*coutA(st, st.P[i], voie));
  const acompte = (st, voie, L) => voie==="local" ? 0 : r0(montant(st, voie, L)*.3);
  const charges = st => st.cfg.loyer+st.cfg.salaires+st.cfg.divers+(st.lev.livreur ? LIVREUR : 0);

  /* ================== ACTIONS ================== */
  function acheter(st, voie, L){
    const Z = new Map(); L.forEach(([i, q]) => { q = Math.floor(n0(q)); if(!(q>0) || !st.P[i]) return; const z = voie==="local" ? "Dakar" : st.P[i].z; (Z.get(z) || Z.set(z, []).get(z)).push([i, q, coutA(st, st.P[i], voie)]); });
    if(voie!=="local" && acompte(st, voie, L)>Math.max(0, st.cash)) return null; let t = 0;
    Z.forEach((X, z) => { const m = somme(X, l => l[1]*l[2]), ac = voie==="local" ? 0 : r0(m*.3), a = { n:++st.seq.a, voie, z, j:st.j, arr:arrivee(st, z, voie, st.j), L:X, m, pays:ac ? [[st.j, ac]] : [], recu:false }; st.cash -= ac; st.ach.push(a); t += m;
      note(st, `Achat ${voie==="local" ? "à Dakar" : "importé de "+z} : ${somme(X, l => l[1])} cartons, ${F(m)}, arrivée prévue jour ${a.arr}`, "achat"); });
    return t;
  }
  const F = v => Math.round(v).toString().replace(/\B(?=(\d{3})+(?!\d))/g, "\u202f")+"\u00a0F";
  function relancer(st){
    const R = retards(st); st.mem.rel = st.j; let n = 0; R.forEach(o => { const x = u(st.cfg.graine, 40, o.k, st.j); if(o.jamais ? x<.3 : x<.65){ o.prevu = st.j+1+Math.floor(x*5); if(o.jamais){ o.jamais = false; } n++; } });
    note(st, R.length ? `Relance de ${R.length} commande${R.length>1?"s":""} en retard : ${n} promesse${n>1?"s":""} de paiement` : "Relance : aucun client en retard", "argent"); return n;
  }
  function agir(st, a){ if(a.t==="lev") st.lev[a.k] = a.v; else if(a.t==="ach") return acheter(st, a.voie, a.L); else if(a.t==="rel") return relancer(st); }

  /* ================== IMPRÉVUS ET DÉCISIONS ==================
     Chacun : si(st) dit quand il arrive (une seule fois), lire(st) donne les textes, ch : options { id, t, d, f }. « sage » : option suivie par l'équipe seule. */
  const moment = (st, k, a, z) => a+Math.floor(u(st.cfg.graine, 50, k)*(z-a+1));
  const gros = (st, q) => somme(q, x => x[1]);
  function prochaineFete(st){ return st.E.find(e => HAUSSES[e.id] && e.id!=="tamkharit" && st.cfg.fetes>0 && !st.vus["fete-"+e.id] && e.debut-st.j0-st.j<=12 && e.debut-st.j0-st.j>=3 && e.j-st.j0<=J+10); }
  const EV = [
    { id:"caisse", k:0, plusieurs:5, si:st => st.cash<0 && st.j-n0(st.mem.caisse||-99)>=7, lire:st => ({ titre:"La caisse est vide", texte:`Il manque ${F(-st.cash)}. Les fournisseurs et l'équipe attendent leur argent. Les clients vous doivent ${F(creances(st))}.`, sage:"apport", ch:[
        { id:"apport", t:"Les associés ajoutent "+F(besoinApport(st)), d:"L'activité continue. C'est de l'argent à trouver pour de vrai.", f:s => { const m = besoinApport(s); s.cash += m; s.app.push({ j:s.j, m }); note(s, "Apport des associés : "+F(m), "argent"); } },
        { id:"solder", t:"Solder le stock, 15 % moins cher", d:"Pendant 10 jours : plus de ventes, moins de marge. L'argent rentre petit à petit.", f:s => { s.suite.solde = s.j+10; } },
        { id:"attendre", t:"Faire attendre tout le monde", d:"Rien à sortir aujourd'hui, mais l'équipe livre deux fois moins pendant une semaine et la réputation baisse.", f:s => { s.suite.lent = s.j+7; s.rep = Math.max(.4, s.rep-.15); } }] }) },
    { id:"gros", k:1, si:st => st.j>=moment(st, 1, 5, 10), lire:st => ({ titre:"Un hôtel veut 45 jours de crédit", texte:"L'hôtel Palmier Bleu commande environ 16 cartons par semaine. Il ne paie pas à la livraison : il demande 45 jours.", sage:"acompte", ch:[
        { id:"oui", t:"Accepter les 45 jours", d:"Votre plus gros client, tout de suite. Mais vous avancez la marchandise.", f:s => hotel(s, 45, 0, 1) },
        { id:"acompte", t:"Demander la moitié à la livraison", d:"Le reste à 30 jours. Il peut refuser.", f:s => hotel(s, 30, .5, .7) },
        { id:"non", t:"Refuser le crédit", d:"Il paie comptant ou il va ailleurs.", f:s => hotel(s, 0, 0, .25) }] }) },
    { id:"chine", k:2, si:st => { const a = PREV.arrets(st.R).find(x => x.de-st.j0>=st.j); return st.j>=3 && a && a.de-st.j0-st.j<=12 && a.a-st.j0<J && st.P.some(p => p.z==="Chine"); }, lire:st => { const a = PREV.arrets(st.R).find(x => x.de-st.j0>=st.j), L = conseil(st, "import", 25, p => p.z==="Chine"), m = montant(st, "import", L); return { titre:"Les usines chinoises vont fermer", texte:`Le Nouvel An chinois arrête les usines du ${jourMois(a.de)} au ${jourMois(a.a)}. Une commande passée après arrivera bien plus tard.`, sage:"rien", ch:[
        { id:"oui", t:"Commander maintenant : "+F(m), d:`${gros(st, L)} cartons au meilleur prix, arrivée dans ${arrivee(st, "Chine", "import", st.j)-st.j} jours. ${F(m*.3)} à payer aujourd'hui.`, non:m*.3>st.cash ? "Pas assez d'argent pour l'acompte." : "", f:s => { acheter(s, "import", conseil(s, "import", 25, p => p.z==="Chine")); } },
        { id:"demi", t:"Commander la moitié : "+F(m/2), d:"Moins d'argent bloqué, moins de stock pour la suite.", non:m*.15>st.cash ? "Pas assez d'argent pour l'acompte." : "", f:s => { acheter(s, "import", conseil(s, "import", 25, p => p.z==="Chine").map(([i, q]) => [i, Math.ceil(q/2)])); } },
        { id:"rien", t:"Continuer à acheter à Dakar", d:"Rien à avancer, mais chaque carton coûte plus cher.", f:() => {} }] }; } },
    { id:"fete", k:3, cle:st => "fete-"+prochaineFete(st).id, si:st => !!prochaineFete(st), lire:st => { const e = prochaineFete(st), n = e.fin-e.debut+1, h = hausseMoy(st, "Restauration", e.debut-st.j0, e.fin-st.j0), L = fete(st, e, 1), m = montant(st, "local", L); return { titre:e.nom+" approche", texte:`Les ventes devraient monter dès le ${jourMois(e.debut)}, pendant ${n} jours : environ +${r0(h*100)} % pour la restauration (hypothèse).`, sage:"demi", ch:[
        { id:"oui", t:"Faire le plein"+(m ? " : "+F(m) : ""), d:L.length ? `${gros(st, L)} cartons achetés à Dakar, livrés et payés dans 3 jours.` : "Le stock suffit déjà, rien à acheter.", f:s => { acheter(s, "local", fete(s, e, 1)); } },
        { id:"demi", t:"Renforcer de moitié"+(m ? " : "+F(montant(st, "local", fete(st, e, .5))) : ""), d:"Un risque de rupture, moins d'argent bloqué.", f:s => { acheter(s, "local", fete(s, e, .5)); } },
        { id:"rien", t:"Ne rien changer", d:"Le stock habituel, et on verra.", f:() => {} }] }; } },
    { id:"camion", k:4, si:st => st.j>=moment(st, 4, 18, 42) && !dimanche(st, st.j+1), lire:() => ({ titre:"Le camion est en panne", texte:"Le garage demande 5 jours. Les commandes déjà promises attendent au dépôt.", sage:"louer", ch:[
        { id:"louer", t:"Louer un véhicule", d:"40 000 F par jour pendant 5 jours. Aucun client ne voit la différence.", f:s => depense(s, 200000, "Transport / carburant", "Location d'un véhicule, 5 jours") },
        { id:"vite", t:"Payer une réparation rapide", d:"120 000 F, et le camion repart après-demain.", f:s => { depense(s, 120000, "Entretien", "Réparation rapide du camion"); s.panne = s.j+2; } },
        { id:"attendre", t:"Attendre le garage", d:"45 000 F seulement, mais aucune livraison pendant 5 jours.", f:s => { depense(s, 45000, "Entretien", "Réparation du camion"); s.panne = s.j+5; } }] }) },
    { id:"port", k:5, si:st => st.ach.some(a => !a.recu && a.voie==="import" && a.arr-st.j<=2) && u(st.cfg.graine, 50, 5)<.7, lire:st => { const a = st.ach.find(x => !x.recu && x.voie==="import" && x.arr-st.j<=2); return { titre:"Marchandise bloquée au port", texte:`L'achat n° ${a.n}, ${somme(a.L, l => l[1])} cartons de ${a.z}, attend un contrôle au port de Dakar.`, sage:"payer", ch:[
        { id:"payer", t:"Prendre un transitaire", d:"220 000 F, et la marchandise sort à la date prévue.", f:s => depense(s, 220000, "Douane / transit", "Transitaire, sortie rapide du port") },
        { id:"attendre", t:"Attendre son tour", d:"9 jours de retard et 60 000 F de frais de garde.", f:s => { depense(s, 60000, "Douane / transit", "Frais de garde au port"); s.ach.find(x => x.n===a.n).arr += 9; } }] }; } },
    { id:"mariage", k:6, si:st => st.j>=moment(st, 6, 14, 55) && !dimanche(st, st.j+1) && st.P.some(p => p.f==="Événementiel" || p.f==="Restauration"), lire:st => { const L = noce(st), m = somme(L, ([i, q]) => q*rond(prixDe(st, st.P[i])*.92, 50)), mq = somme(L, ([i, q]) => Math.max(0, q-Math.max(0, libre(st, i)))); return { titre:"Un grand mariage, pour demain", texte:`${gros(st, L)} cartons pour 800 invités, avec 8 % de remise : ${F(m)}, payés à la livraison.`, sage:"oui", ch:[
        { id:"oui", t:"Accepter", d:mq ? `Il manque ${mq} cartons : ils seront achetés en urgence, 25 % plus cher.` : "Tout est en stock.", f:s => marier(s) }, { id:"non", t:"Refuser poliment", d:"Le stock reste pour les clients réguliers.", f:() => {} }] }; } },
    { id:"concurrent", k:7, si:st => st.j>=moment(st, 7, 28, 50), lire:() => ({ titre:"Un concurrent casse les prix", texte:"Un grossiste de Sandaga vend 10 % moins cher que vous depuis ce matin. Cela devrait durer un mois.", sage:"service", ch:[
        { id:"suivre", t:"Baisser mes prix de 10 %", d:"Les clients restent. La marge fond pendant 30 jours.", f:s => { s.suite.prix = -10; s.suite.prixFin = s.j+30; } },
        { id:"service", t:"Miser sur le service", d:"60 000 F par semaine pour livrer plus vite et rappeler chaque client. Quelques-uns partiront.", f:s => { s.suite.conc = s.j+30; s.suite.concM = .93; s.suite.serv = s.j+28; } },
        { id:"rien", t:"Ne pas réagir", d:"La marge ne bouge pas. Les commandes, si.", f:s => { s.suite.conc = s.j+30; s.suite.concM = .78; } }] }) },
    { id:"mauvais", k:8, si:st => !!mauvais(st), lire:st => { const c = mauvais(st), m = somme(retards(st, 10).filter(o => o.c===c.i), du); return { titre:c.n+" ne paie plus", texte:`${F(m)} en retard de plus de 10 jours. Et ce client veut passer une nouvelle commande.`, sage:"bloquer", ch:[
        { id:"bloquer", t:"Plus rien avant le paiement", d:"Ferme et clair. Il paie, ou vous limitez la perte.", f:s => pression(s, c.i, .6, 1) },
        { id:"moitie", t:"Livrer s'il règle la moitié", d:"Une partie rentre vite. Le reste continue d'attendre.", f:s => pression(s, c.i, .75, .5) },
        { id:"continuer", t:"Lui faire confiance", d:"La relation est gardée, la dette peut grossir.", f:() => {} }] }; } },
    { id:"hausse", k:9, si:st => st.j>=moment(st, 9, 34, 62), lire:st => { const L = conseil(st, "local", 25), m = montant(st, "local", L); return { titre:"Les grossistes de Dakar augmentent de 7 %", texte:"La hausse s'applique dès demain sur tout ce que vous achetez sur place.", sage:"prix", ch:[
        { id:"stock", t:"Stocker avant la hausse : "+F(m), d:`${gros(st, L)} cartons à l'ancien prix, payés dans 3 jours.`, f:s => { acheter(s, "local", conseil(s, "local", 25)); s.hausse = 1.07; } },
        { id:"prix", t:"Monter mes prix de 4 %", d:"La marge est presque gardée, quelques ventes en moins.", f:s => { s.hausse = 1.07; s.lev.prix += 4; } },
        { id:"rien", t:"Absorber la hausse", d:"Les clients ne voient rien, chaque carton rapporte moins.", f:s => { s.hausse = 1.07; } }] }; } },
    { id:"fuite", k:10, si:st => st.j>=moment(st, 10, 22, 60), lire:st => ({ titre:"Une fuite d'eau au dépôt", texte:"6 % des cartons sont mouillés, donc perdus. Ils étaient posés par terre.", sage:"palettes", debut:s => mouiller(s, .06), ch:[
        { id:"palettes", t:"Acheter des palettes", d:"90 000 F : plus rien ne touche le sol.", f:s => depense(s, 90000, "Fournitures", "Palettes et bâches") }, { id:"rien", t:"Nettoyer et continuer", d:"Gratuit. Si l'eau revient, elle fera plus de dégâts.", f:s => { s.suite.fuite = s.j+16; } }] }) },
    { id:"livraisons", k:11, si:st => !st.lev.livreur && !(st.panne>=st.j) && st.file.filter(o => st.j-o.j>=1).length>=8, lire:st => ({ titre:"Les livraisons s'accumulent", texte:`${st.file.length} commandes attendent, pour ${PAR_JOUR} livraisons possibles par jour.`, sage:"embaucher", ch:[
        { id:"embaucher", t:"Prendre un deuxième livreur", d:`${F(LIVREUR)} de plus par mois, deux fois plus de livraisons.`, f:s => { s.lev.livreur = 1; } }, { id:"rien", t:"Garder une seule équipe", d:"Certains clients attendront plus de deux jours.", f:() => {} }] }) }
  ];
  const besoinApport = st => Math.max(2000000, Math.ceil((-st.cash+1000000)/1e6)*1e6);
  const jourMois = j => { const d = new Date(j*864e5), n = d.getUTCDate(); return (n===1 ? "1er" : n)+"\u00a0"+["janvier","février","mars","avril","mai","juin","juillet","août","septembre","octobre","novembre","décembre"][d.getUTCMonth()]; };
  function hotel(s, terme, ac, chance){ if(u(s.cfg.graine, 51, 1)>=chance){ note(s, "L'hôtel Palmier Bleu a choisi un autre fournisseur", "perte"); return; }
    s.C.push({ i:s.C.length, t:{ k:"Hôtel", im:0, f:{ Restauration:6, "Hygiène":3, "Écologique":1 } }, n:"Hôtel Palmier Bleu", z:"Almadies", q:16, e:7, credit:terme>0, terme, ac, h:0, actif:true, parti:false, rt:16*(.5+u(s.cfg.graine, 51, 2)), im:.04, decu:0, n_:0, prochain:s.j+1, bloque:false, fixe:true }); note(s, "Nouveau client : Hôtel Palmier Bleu, Almadies", "client"); }
  function fete(st, e, k){ const a = st.j+3, fin = e.fin-st.j0, de = e.debut-st.j0, n = Math.min(fin, de+20); return st.P.map(p => { const r = rythme(st, p.i); return [p.i, Math.max(0, Math.ceil((r*(n-st.j)*(1+hausseMoy(st, p.f, de, n))*1.1-libre(st, p.i)-enRoute(st, p.i))*k))]; }).filter(x => x[1]>0 && a); }
  function noce(st){ const X = st.P.filter(p => p.f==="Événementiel"), Y = st.P.filter(p => p.f==="Restauration"), L = (X.length ? X : Y).slice(0, 2).concat(Y.slice(0, 3)); return [...new Set(L)].map((p, k) => [p.i, k<2 ? 12 : 7]); }
  function marier(s){ const L = noce(s); let sur = 0; const X = []; L.forEach(([i, q]) => { const m = Math.max(0, q-Math.max(0, libre(s, i))); if(m>0){ X.push([i, m, r0(s.P[i].l*s.hausse*1.25)]); sur += m; } });
    if(X.length){ const m = somme(X, l => l[1]*l[2]); s.ach.push({ n:++s.seq.a, voie:"local", z:"Dakar", j:s.j, arr:s.j, L:X, m, pays:[[s.j, m]], recu:true }); s.cash -= m; entrer(s, X); note(s, `${sur} cartons achetés en urgence pour le mariage`, "achat"); }
    const c = { i:s.C.length, t:{ k:"Particulier", im:0, f:{} }, n:"Mariage à Sacré-Cœur", z:"Mermoz", q:0, e:999, credit:false, h:0, actif:false, parti:true, rt:0, im:0, decu:0, n_:1, prochain:999, fixe:true }; s.C.push(c); poser(s, c, L.map(([i, q]) => [i, q, rond(prixDe(s, s.P[i])*.92, 50)])); }
  function mauvais(st){ const M = new Map(); retards(st, 10).forEach(o => M.set(o.c, (M.get(o.c)||0)+du(o))); let b = null, m = 250000; M.forEach((v, c) => { if(v>m && !st.C[c].parti){ m = v; b = st.C[c]; } }); return b; }
  function pression(s, c, chance, part){ const ok = u(s.cfg.graine, 52, c)<chance; s.C[c].bloque = true; retards(s, 10).filter(o => o.c===c).forEach((o, k) => { if(ok){ o.jamais = false; if(part<1){ o.moitie = s.j+2; o.prevu = s.j+32; } else o.prevu = s.j+3+k; } }); note(s, s.C[c].n+(ok ? " promet de payer" : " ne répond plus"), "argent"); }
  function mouiller(s, part){ let v = 0; s.P.forEach(p => { const q = Math.min(Math.max(0, libre(s, p.i)), r0(s.stock[p.i]*part)); if(q>0){ s.stock[p.i] -= q; v += q*s.cout[p.i]; s.mvt.push({ j:s.j, i:p.i, q:-q, n:"Cartons mouillés" }); } }); s.mem.casse = n0(s.mem.casse)+r0(v); note(s, "Cartons mouillés au dépôt : "+F(v)+" de marchandise perdue", "perte"); }
  /* dessine l'imprévu du matin, s'il y en a un */
  function matin(st){
    if(st.attente || st.fini || st.mem.matin===st.j) return st.attente; st.mem.matin = st.j;
    if(st.suite.fuite===st.j){ mouiller(st, .12); st.suite.fuite = 0; }
    for(const e of EV){ if(e.plusieurs ? n0(st.mem["n-"+e.id])>=e.plusieurs : !e.cle && st.vus[e.id]) continue; if(e.id!=="caisse" && st.j-n0(st.mem.dernier||-9)<2) continue; if(!e.si(st)) continue;
      const id = e.plusieurs ? e.id+"-"+(n0(st.mem["n-"+e.id])+1) : e.cle ? e.cle(st) : e.id; const x = e.lire(st); if(x.debut) x.debut(st); st.attente = { id, genre:e.id, j:st.j, ...x }; if(e.id==="caisse"){ st.mem.caisse = st.j; } else st.mem.dernier = st.j; if(e.plusieurs) st.mem["n-"+e.id] = n0(st.mem["n-"+e.id])+1; return st.attente; }
    return null;
  }
  function choisir(st, c){ const a = st.attente; if(!a) return; let o = a.ch.find(x => x.id===c); if(!o || o.non) o = a.ch.find(x => x.id===a.sage && !x.non) || a.ch[a.ch.length-1]; st.vus[a.id] = { j:st.j, c:o.id, titre:a.titre, ops:Object.fromEntries(a.ch.map(x => [x.id, x.t])) }; st.attente = null; note(st, a.titre+" : "+o.t[0].toLowerCase()+o.t.slice(1), "choix"); o.f(st); return o.id; }

  /* ================== UNE JOURNÉE ================== */
  function entrer(st, L){ L.forEach(([i, q, c]) => { const a = Math.max(0, st.stock[i]); st.cout[i] = (a*st.cout[i]+q*c)/(a+q); st.stock[i] += q; }); }
  function poser(st, c, L){ const o = { k:++st.seq.c, c:c.i, j:st.j, L, m:somme(L, l => l[1]*l[2]), livre:null, ech:null, credit:!!c.credit && (c.terme || st.lev.credit)>0, terme:c.terme||Math.min(45, st.lev.credit), ac:n0(c.ac), pays:[], cout:0 }; L.forEach(l => { st.pris[l[0]] += l[1]; }); st.cmd.push(o); st.file.push(o); return o; }
  function jouer(st){
    if(st.fini || st.attente) return st; const g = st.cfg.graine, j = ++st.j, d = new Date((st.j0+j)*864e5), jm = d.getUTCDate(), dim = d.getUTCDay()===0, ferie = st.E.some(e => e.j===st.j0+j && e.id!=="ramadan" && e.id!=="fin"), ouvert = !dim && !ferie, solde = st.suite.solde>=j;
    const jour = { cmd:0, ca:0, liv:0, recu:0, perdu:0, neufs:0 };
    if(st.suite.prixFin && j>st.suite.prixFin){ st.suite.prix = 0; st.suite.prixFin = 0; }
    // 1. marchandise qui arrive, payée à l'arrivée
    st.ach.forEach(a => { if(a.recu || a.arr>j) return; a.recu = true; a.arr = j; const r = a.m-somme(a.pays, p => p[1]); if(r>0){ st.cash -= r; a.pays.push([j, r]); } entrer(st, a.L); note(st, `Reçu : ${somme(a.L, l => l[1])} cartons${a.voie==="import" ? " de "+a.z : ""}, ${F(r)} payés`, "achat"); });
    // 2. charges du mois
    const der = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth()+1, 0)).getUTCDate();
    if(jm===5) depense(st, st.cfg.loyer, "Loyer", "Loyer du dépôt"); if(jm===Math.min(28, der)){ depense(st, st.cfg.salaires, "Salaires / avances", "Salaires de l'équipe"); if(st.lev.livreur) depense(st, LIVREUR, "Salaires / avances", "Deuxième livreur"); note(st, "Salaires payés", "argent"); } if(jm===20) depense(st, st.cfg.divers, "Électricité / eau / tél.", "Électricité, eau, téléphone");
    if(d.getUTCDay()===1){ depense(st, COUT_PROSPECTION[st.lev.prospection], "Marketing", "Prospection de la semaine"); if(st.suite.serv>=j) depense(st, 60000, "Marketing", "Service renforcé"); if(st.lev.reassort!=="main") reassort(st); }
    // 3. nouveaux clients et commandes
    const px = st.lev.prix+n0(st.suite.prix)-(solde ? 15 : 0), attrait = Math.max(.25, 1-px*.022), conc = st.suite.conc>=j ? st.suite.concM : 1;
    if(ouvert) for(const c of st.C){
      if(c.parti) continue;
      if(!c.actif){ c.h += .0042*(.55+.55*st.lev.prospection)*st.cfg.demande*st.rep*attrait*conc*(1+j/120); if(c.h<c.seuil) continue;
        if(c.credit && !st.lev.credit && u(g, 9, c.i)<.55){ c.parti = true; st.mem.refus = n0(st.mem.refus)+1; note(st, c.n+" voulait du crédit : il va ailleurs", "perte"); continue; } c.actif = true; c.prochain = j; jour.neufs++; note(st, `Nouveau client : ${c.n}, ${c.z}`, "client"); }
      if(j<c.prochain) continue; c.prochain = j+Math.max(2, r0(c.e*(.7+.6*u(g, 10, c.i, j)))); if(c.bloque){ if(somme(st.cmd, o => o.c===c.i ? du(o) : 0)>0) continue; c.bloque = false; }
      if(u(g, 11, c.i, j)>attrait*conc) continue;
      const nl = 1+Math.floor(u(g, 12, c.i, j)*2.6), W = st.P.map(p => (c.t.f[p.f]||(Object.keys(c.t.f).some(f => st.P.some(y => y.f===f)) ? 0 : 1))*p.d), tw = somme(W, x => x), L = new Map();
      for(let k = 0; k<nl; k++){ let x = u(g, 13+k, c.i, j)*tw, i = 0; while(i<W.length-1 && x>=W[i]) x -= W[i++]; L.set(i, (L.get(i)||0)+Math.max(1, r0(c.q/nl*(.65+.7*u(g, 20+k, c.i, j))*(1+effet(st, j, st.P[i].f))*(solde ? 1.15 : 1)))); }
      const X = []; let veut = 0, a = 0; L.forEach((q, i) => { st.dem[i][j] += q; veut += q; const s = Math.min(q, Math.max(0, libre(st, i))), pu = solde ? rond(prixDe(st, st.P[i])*.85, 50) : prixDe(st, st.P[i]); a += s; if(s>0) X.push([i, s, pu]); if(q>s){ st.perdu += (q-s)*pu; st.perduM += (q-s)*(pu-st.cout[i]); jour.perdu += (q-s)*pu; const m = st.mem.manque || (st.mem.manque = {}); m[i] = (m[i]||0)+(q-s)*(pu-st.cout[i]); } });
      if(a/veut<.6){ c.decu += 1; st.rep = Math.max(.4, st.rep-.012); } else c.decu = Math.max(0, c.decu-.5); if(X.length){ const o = poser(st, c, X); c.n_++; jour.cmd++; jour.ca += o.m; } if(c.decu>=2.5){ c.parti = true; st.mem.partis = n0(st.mem.partis)+1; note(st, c.n+" est parti : trop souvent en rupture ou en retard", "perte"); }
    }
    // 4. livraisons, dans l'ordre des commandes, à partir du lendemain
    if(ouvert && st.panne<j){ let cap = PAR_JOUR*(st.lev.livreur ? 2 : 1); if(st.suite.lent>=j) cap = Math.ceil(cap/2);
      st.file = st.file.filter(o => { if(cap<=0 || o.j>=j) return true; cap--; const c = st.C[o.c], att = j-o.j; o.livre = j; o.L.forEach(l => { st.stock[l[0]] -= l[1]; st.pris[l[0]] -= l[1]; o.cout += l[1]*st.cout[l[0]]; l[3] = st.cout[l[0]]; }); jour.liv++;
        o.ech = o.credit ? j+o.terme : j; const mt = MODES[Math.floor(u(g, 30, o.k)*3)]; o.mode = o.credit ? "Virement bancaire" : mt; if(!o.credit){ o.pays.push([j, o.m, mt]); jour.recu += o.m; } else { if(o.ac){ const a = r0(o.m*o.ac); o.pays.push([j, a, mt]); jour.recu += a; } o.jamais = u(g, 31, o.c, Math.floor(o.k/40))<c.im*1.6*st.cfg.retards; o.prevu = o.ech+r0(c.rt*st.cfg.retards*(.3+1.4*u(g, 32, o.k))); }
        if(att>(dimanche(st, j-1) ? 3 : 2)){ c.decu += .7; st.rep = Math.max(.4, st.rep-.01); } else st.rep = Math.min(1.15, st.rep+.002); return false; });
      if(jour.liv) depense(st, jour.liv*COURSE, "Transport / carburant", `Carburant, ${jour.liv} livraison${jour.liv>1?"s":""}`); }
    // 5. argent des ventes à crédit
    st.cmd.forEach(o => { if(o.livre==null || !o.credit) return; const r = du(o); if(!(r>0)) return; if(o.moitie && o.moitie<=j){ const a = r0(r/2); o.pays.push([j, a, o.mode]); jour.recu += a; o.moitie = 0; return; } if(!o.jamais && o.prevu<=j){ o.pays.push([j, r, o.mode]); jour.recu += r; } });
    st.cash += jour.recu; if(!Number.isSafeInteger(st.cash)) st.cash = r0(st.cash);
    st.jour = jour; st.courbe.push(photo(st)); if(j>=J) st.fini = true; return st;
  }
  /* l'équipe complète le stock chaque lundi, sans passer sous la moitié d'un mois de charges */
  function reassort(st){
    const garde = charges(st)*RESERVE, engage = somme(st.ach, a => a.recu || a.arr>st.j+7 ? 0 : a.m-somme(a.pays, p => p[1])); let dispo = st.cash-garde-engage; if(dispo<=0) return;
    if(st.lev.reassort==="mixte" && st.j-n0(st.mem.imp||-99)>=28){ const L = conseil(st, "import", 20), m = montant(st, "import", L); if(L.length && m*.3<dispo*.35){ st.mem.imp = st.j; acheter(st, "import", L); dispo -= m*.3; } }
    const L = st.P.map(p => { const r = rythme(st, p.i), h = 1+hausseMoy(st, p.f, st.j+1, st.j+14), proche = somme(st.ach, a => a.recu || a.arr>st.j+10 ? 0 : somme(a.L, l => l[0]===p.i ? l[1] : 0)), a = libre(st, p.i)+proche; return a<r*h*11 ? [p.i, Math.ceil(r*h*20-a), a/(r||1)] : null; }).filter(Boolean).sort((a, b) => a[2]-b[2]), X = [];
    L.forEach(([i, q]) => { const c = coutA(st, st.P[i], "local"), k = Math.min(q, Math.floor(dispo/c)); if(k>0){ X.push([i, k]); dispo -= k*c; } }); if(X.length) acheter(st, "local", X);
  }

  /* ================== PARTIE ENTIÈRE ET BILAN ================== */
  /* rejoue une partie ; une décision absente est prise comme le ferait l'équipe. change : { événement : option } essayée à la place */
  function derouler(cfg, D, fin, change){
    const st = neuf(cfg), A = (D && D.act)||[], C = { ...((D && D.choix)||{}), ...change }; let k = 0;
    while(!st.fini && st.j<(fin==null ? J : fin)){ matin(st); if(st.attente) choisir(st, C[st.attente.id]); while(k<A.length && A[k].j<=st.j) agir(st, A[k++]); jouer(st); }
    return st;
  }
  /* partie enregistrée, remise exactement où elle en était au jour j */
  function reprendre(cfg, D, j){ const st = derouler(cfg, D, j); if(!st.fini){ matin(st); if(st.attente && D.choix[st.attente.id]) choisir(st, D.choix[st.attente.id]); if(!st.attente) D.act.filter(a => a.j===st.j).forEach(a => agir(st, a)); } return st; }
  function bilan(st){
    const ca = somme(st.cmd, o => o.livre!=null ? o.m : 0), cout = somme(st.cmd, o => o.livre!=null ? o.cout : 0), dep = somme(st.dep, x => x.m), casse = n0(st.mem.casse), jamais = somme(st.cmd, o => o.jamais ? du(o) : 0); let min = 0; st.courbe.forEach((x, i) => { if(x.cash<st.courbe[min].cash) min = i; });
    const serv = ca+st.perdu>0 ? 1-st.perdu/(somme(st.cmd, o => o.m)+st.perdu) : 1, mois = [0, 1, 2].map(m => somme(st.cmd, o => o.livre!=null && o.livre>m*30 && o.livre<=m*30+30 ? o.m : 0));
    return { ca, marge:r0(ca-cout), dep, casse, jamais, resultat:r0(ca-cout-dep-casse-jamais), min:st.courbe[min].cash, jmin:st.courbe[min].j, cash:st.cash, du:creances(st), stock:valeur(st), perdu:r0(st.perdu), perduM:r0(st.perduM), serv, act:actifs(st).length, partis:n0(st.mem.partis), refus:n0(st.mem.refus), apports:somme(st.app, a => a.m), mois, cmd:st.cmd.length, patrimoine:r0(st.cash+creances(st)-jamais+valeur(st)-somme(st.app, a => a.m)+somme(st.ach, a => a.recu ? 0 : somme(a.pays, p => p[1]))) };
  }
  /* et si : chaque décision prise, remplacée par chacune des autres options, tout le reste identique */
  function autrement(cfg, D, st){
    const b = bilan(st), L = []; Object.keys(st.vus).forEach(id => { const g = EV.find(e => e.id===id || id.startsWith(e.id+"-")); if(!g || g.id==="caisse") return; const prise = st.vus[id].c;
      (OPTIONS[g.id]||[]).forEach(o => { if(o===prise) return; const s = derouler(cfg, D, J, { [id]:o }); if(!s.vus[id] || s.vus[id].c!==o) return; const x = bilan(s); L.push({ id, genre:g.id, titre:st.vus[id].titre, pris:st.vus[id].ops[prise], autre:st.vus[id].ops[o], prise, o, res:x.resultat-b.resultat, min:x.min-b.min }); }); });
    return L.sort((x, y) => Math.abs(y.res)-Math.abs(x.res));
  }
  const OPTIONS = { gros:["oui","acompte","non"], chine:["oui","demi","rien"], fete:["oui","demi","rien"], camion:["louer","vite","attendre"], port:["payer","attendre"], mariage:["oui","non"], concurrent:["suivre","service","rien"], mauvais:["bloquer","moitie","continuer"], hausse:["stock","prix","rien"], fuite:["palettes","rien"], livraisons:["embaucher","rien"] };
  /* combien d'argent au départ ? n lancements différents par montant, mêmes réglages, l'équipe décide.
     tenu : part des lancements où la caisse ne descend jamais sous zéro. Renvoie une fonction à appeler par petits lots. */
  function epreuve(cfg, montants, n, lev){
    const R = montants.map(m => ({ m, n:0, ok:0, res:[], min:[] })), act = Object.keys(lev||{}).map(k => ({ j:0, t:"lev", k, v:lev[k] })); let i = 0; const tot = montants.length*n;
    return lot => { for(let k = 0; k<lot && i<tot; k++, i++){ const r = R[i%montants.length], s = derouler({ ...cfg, capital:r.m, graine:1000+Math.floor(i/montants.length) }, { act }), b = bilan(s); r.n++; if(b.min>=0) r.ok++; r.res.push(b.resultat); r.min.push(b.min); } return { R, fait:i, tot }; };
  }
  const ecart = (L, q) => { const X = L.slice().sort((a, b) => a-b); return X[Math.min(X.length-1, Math.max(0, Math.floor(q*(X.length-1)+.5)))]; };

  return { J, DEFAUT, LEVIERS, PRODUITS, HAUSSES, COUT_PROSPECTION, LIVREUR, OPTIONS, neuf, matin, choisir, agir, jouer, derouler, reprendre, bilan, autrement, epreuve, ecart, conseil, montant, acompte, arrivee, rythme, libre, enRoute, du, creances, retards, valeur, actifs, dettes, charges, prixDe, coutA, date, nom, effet, dimanche, F };
})();
if(typeof window!=="undefined") window.SIM = SIM;
