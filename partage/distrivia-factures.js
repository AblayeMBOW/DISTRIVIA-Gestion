/* ============================================================
   DISTRIVIA — Facture et facture d'avoir en PDF. MÊME FICHIER dans Gestion et le Portail : le client télécharge exactement le document de l'entreprise.
   Données (aucun calcul ici, tout vient de la facture figée) :
     facture { num, date, cmd, cmdDate, liv, credit, due, rate, ht, tva, ttc, fid, lines:[{ nom, qte, pu, amt }], client:{ nom, adresse, ninea, tel, mat }, soc:{ name, address, ninea, rccm } }
     avoir   { num, date, cmd, sur:[{ num, date }], motif, rate, ht, tva, ttc, lines, client, soc }
   ============================================================ */
const FACTPDF = (function(){
  "use strict";
  const J = d => { const x = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(d||"")); return x ? x[3]+"/"+x[2]+"/"+x[1] : ""; }, q = n => (+n||0).toLocaleString("fr-FR", { maximumFractionDigits:2 }).replace(/\s/g," ");
  /* prix unitaire au centime quand il n'est pas rond : quantité × prix doit retomber sur le montant affiché */
  const pu = v => Math.abs(v-Math.round(v))<.005 ? DOC.montant(v) : v.toLocaleString("fr-FR", { minimumFractionDigits:2, maximumFractionDigits:2 }).replace(/\s/g," ")+" F";
  const societe = (soc, f) => { const old = DOC.config; if(soc) DOC.config = () => { const c = old(); return { ...c, societe:{ ...c.societe, name:soc.name, address:soc.address }, ninea:soc.ninea, rccm:soc.rccm }; }; try{ return f(); } finally{ DOC.config = old; } };
  const partie = (lib, c) => ({ libelle:lib, nom:(c&&c.nom)||"Client", lignes:[c&&c.adresse, c&&c.ninea?"NINEA "+c.ninea:"", c&&c.mat?"N° client "+c.mat:"", c&&c.tel] });
  function lignes(D, x, avoir){ const k = 1+(+x.rate||0)/100, h = x.rate ? " HT" : "", m = DOC.montant;
    D.tableau({ cols:[{ t:"Désignation" },{ t:"Qté", d:1 },{ t:"Prix unitaire"+h, d:1 },{ t:"Montant"+h, d:1 }], lignes:x.lines.map(l => [l.nom, q(l.qte), pu(l.pu/k), m(l.amt/k)]) });
    D.totaux(x.rate ? [["Total HT", m(x.ht)], ["TVA "+q(x.rate)+" %", m(x.tva)], [avoir?"Total TTC de l'avoir":"Total TTC", m(x.ttc), { fort:true }]] : [[avoir?"Total de l'avoir":"Total à payer", m(x.ttc), { fort:true }]]); }
  function facture(x, suite){ return societe(x.soc, () => { const D = DOC.pdf({ titre:"Facture", ref:x.num, public:true, suite });
    D.parties(partie("Facturé à", x.client), [["Date", J(x.date)], ["Commande", x.cmd+(x.cmdDate?" du "+J(x.cmdDate):"")], ["Livraison", J(x.liv)], ["Paiement", x.credit ? "À crédit"+(x.due?", échéance le "+J(x.due):"") : "Comptant"]]);
    lignes(D, x); D.note("Arrêtée la présente facture à la somme de "+DOC.somme(x.ttc)+(x.rate?", toutes taxes comprises":"")+".", { gras:true });
    if(x.fid) D.note("Remise fidélité de "+DOC.montant(x.fid)+" déjà déduite des prix.");
    D.note("Règlement par espèces, Wave, Orange Money, virement ou chèque à l'ordre de "+((x.soc||{}).name||"")+".", { apres:6 });
    D.signatures(["Pour "+((x.soc||{}).name||"")]); return D.fin(); }); }
  function avoir(x, suite){ return societe(x.soc, () => { const D = DOC.pdf({ titre:"Facture d'avoir", ref:x.num, public:true, suite }), s = x.sur||[];
    D.parties(partie("Avoir accordé à", x.client), [["Date", J(x.date)], [s.length>1?"Corrige les factures":"Corrige la facture", s.map(y => y.num).join(", ")], [s.length>1?"Datées du":"Datée du", s.map(y => J(y.date)).join(", ")], ["Commande", x.cmd]]);
    lignes(D, x, true); D.note("Arrêtée la présente facture d'avoir à la somme de "+DOC.somme(x.ttc)+".", { gras:true }); if(x.motif) D.note("Motif : "+x.motif+".", { apres:6 });
    D.signatures(["Pour "+((x.soc||{}).name||"")]); return D.fin(); }); }
  /* un mois pour le comptable : la liste et ses totaux, puis chaque document. X : [{ x, a:avoir ? }] */
  function mois(nom, client, X){ const t = [0,0,0], m = DOC.montant, L = X.map(({ x, a }) => { const s = a?-1:1; t[0] += s*x.ht; t[1] += s*x.tva; t[2] += s*x.ttc; return [J(x.date), x.num, a?"Facture d'avoir":"Facture", x.cmd, m(s*x.ht), m(s*x.tva), m(s*x.ttc)]; });
    const der = X[X.length-1].x; let doc = societe(der.soc, () => { const D = DOC.pdf({ titre:"Factures du mois", ref:nom, public:true }); D.parties(partie("Client", client), [["Documents", String(X.length)]]);
      D.tableau({ cols:[{ t:"Date", fixe:1 },{ t:"Numéro", fixe:1 },{ t:"Document" },{ t:"Commande", fixe:1 },{ t:"HT", d:1 },{ t:"TVA", d:1 },{ t:"TTC", d:1 }], lignes:L, total:["Total", "", "", "", m(t[0]), m(t[1]), m(t[2])] }); D.note("Chaque document suit, dans l'ordre de la liste."); return D.fin(); });
    X.forEach(({ x, a }) => { doc = (a?avoir:facture)(x, doc); }); doc.setProperties({ title:"Factures "+nom }); return doc; }
  return { facture, avoir, mois };
})();
