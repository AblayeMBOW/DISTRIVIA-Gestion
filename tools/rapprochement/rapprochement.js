#!/usr/bin/env node
/* =====================================================================
   DISTRIVIA — Rapprochement des données historiques (Mission P0, chantier « réconciliation »)
   ---------------------------------------------------------------------
   LECTURE SEULE : travaille sur un FICHIER de sauvegarde (tools/sauvegarde), jamais sur la base.
   Aucune correction automatique : le rapport liste et chiffre les écarts, la Direction décide.

     node tools/rapprochement/rapprochement.js sauvegarde.json  [dossier-de-sortie]
   → rapprochement.json, rapprochement.csv, rapprochement.html

   Les montants suivent les définitions de Gestion (index.html) au 19/12/2026 :
     ligne = arrondi(qté × prix) ; total = lignes − retours ; payé = somme des versements ;
     reste dû = max(0, total − (payé − remboursé)) ; crédit = max(0, (payé − remboursé) − total).
   ===================================================================== */
"use strict";
const fs = require("fs"), path = require("path");
const Sv = require("../sauvegarde/distrivia-sauvegarde.js");

const n = v => +v || 0;
const lineAmt = l => Math.round(n(l.qty) * n(l.price));
const gross = o => (o.lines || []).reduce((a, l) => a + lineAmt(l), 0);
const returned = o => (o.returns || []).reduce((a, r) => a + n(r.amount), 0);
const refunded = o => (o.returns || []).reduce((a, r) => a + n(r.refund), 0);
const total = o => gross(o) - returned(o);
const paid = o => (o.payments || []).reduce((a, p) => a + n(p.amount), 0);
const due = o => Math.max(0, total(o) - (paid(o) - refunded(o)));
const credit = o => Math.max(0, (paid(o) - refunded(o)) - total(o));
const returnedQty = (o, pid) => (o.returns || []).reduce((a, r) => a + (r.lines || []).filter(l => l.productId === pid).reduce((x, l) => x + n(l.qty), 0), 0);
const tsKey = (ts, d) => String(ts || (d ? d + " 12:00" : "")).replace("T", " ");
const parseAmount = txt => { const m = String(txt).match(/([\d\s\u202f\u00a0.]+)\s*F/); return m ? +m[1].replace(/[^\d]/g, "") : null; };

function analyser(backup) {
  const G = Sv.etatGestion(backup);
  if (!G) throw new Error("La sauvegarde ne contient pas la base Gestion (erp/meta).");
  const S = G.etat, F = [];   // constats
  const add = (code, cat, grav, objet, montant, detail) => F.push({ code, categorie: cat, gravite: grav, objet, montant: montant == null ? null : Math.round(montant), detail });
  const orders = S.orders || [], products = S.products || [], moves = S.stockMoves || [];
  const clientName = id => ((S.clients || []).find(c => c.id === id) || {}).name || ("client #" + id);

  // ---------- Intégrité du stockage ----------
  if (G.blocsManquants.length) add("R00", "Stockage", "critique", "erp_shards", null, "Blocs listés dans l'en-tête mais absents : " + G.blocsManquants.join(", "));
  if (G.blocsOrphelins.length) add("R00", "Stockage", "moyenne", "erp_shards", null, "Blocs présents mais absents de l'index (ignorés par l'application) : " + G.blocsOrphelins.join(", "));

  // ---------- Commandes et numérotation ----------
  const byNum = {}; orders.forEach(o => { (byNum[o.num] = byNum[o.num] || []).push(o); });
  Object.entries(byNum).filter(([, a]) => a.length > 1).forEach(([num, a]) => add("R01", "Commandes", "élevée", num, null, a.length + " commandes portent ce numéro"));
  ["blNum", "invoiceNum"].forEach(f => {
    const m = {}; orders.forEach(o => { if (o[f]) (m[o[f]] = m[o[f]] || []).push(o.num); });
    Object.entries(m).filter(([, a]) => a.length > 1).forEach(([k, a]) => add("R01", f === "blNum" ? "Livraisons" : "Factures (anciennes)", "moyenne", k, null, "numéro utilisé par " + a.join(", ")));
  });
  orders.forEach(o => (o.lines || []).forEach(l => {
    if (!(n(l.qty) > 0) || n(l.price) < 0) add("R02", "Commandes", "moyenne", o.num, null, "ligne invalide : quantité " + l.qty + ", prix " + l.price);
  }));

  // ---------- Paiements ----------
  orders.forEach(o => {
    const P = o.payments || [];
    if (o.status === "cancelled" && paid(o) - refunded(o) > 0)
      add("R03", "Paiements", "critique", o.num, paid(o) - refunded(o), "commande annulée avec " + P.length + " versement(s) non remboursé(s) — argent du client (" + clientName(o.clientId) + ") à restituer ou à mettre en avoir");
    if (o.status !== "cancelled" && credit(o) > 0)
      add("R04", "Paiements", "élevée", o.num, credit(o), "trop-perçu : payé " + paid(o) + ", remboursé " + refunded(o) + ", total " + total(o));
    P.forEach(p => {
      if (!(n(p.amount) > 0) || !Number.isInteger(n(p.amount))) add("R06", "Paiements", "élevée", o.num, n(p.amount), "versement au montant invalide (" + p.amount + ")");
      if (!p.date) add("R06", "Paiements", "moyenne", o.num, n(p.amount), "versement sans date");
    });
    for (let i = 0; i < P.length; i++) for (let j = i + 1; j < P.length; j++) {
      const a = P[i], b = P[j];
      const dt = Math.abs(Date.parse(tsKey(a.ts, a.date).replace(" ", "T")) - Date.parse(tsKey(b.ts, b.date).replace(" ", "T")));
      if (n(a.amount) === n(b.amount) && a.method === b.method && dt <= 120000)
        add("R07", "Paiements", "élevée", o.num, n(b.amount), "deux versements identiques à moins de 2 minutes (" + a.method + ", " + a.amount + ") — double encaissement possible");
    }
    // statut
    if (o.status !== "cancelled") {
      const expect = !o.delivered ? "pending" : (due(o) <= 0 ? "paid" : "delivered");
      if (o.status !== expect) add("R05", "Commandes", "moyenne", o.num, null, "statut « " + o.status + " » alors que les montants donnent « " + expect + " »");
    }
  });
  // versements effacés ou rejetés (traces de journal : 300 dernières lignes dans la base + journal serveur)
  const logs = (S.logs || []).map(l => ({ d: l.d, u: l.u, a: l.a, src: "journal Gestion" }));
  Object.values(backup.donnees.audit_log || {}).forEach(l => logs.push({ d: l.at && l.at.ms ? new Date(l.at.ms).toISOString() : "", u: l.user || l.email, a: l.action, src: "journal serveur" }));
  // une même action figure dans le journal Gestion (heure locale) ET dans le journal serveur (UTC) : dédoublonnée
  // si le texte est identique à moins de 26 heures d'écart (marge de fuseau horaire)
  const ms = d => { const t = Date.parse(String(d || "").replace(" ", "T")); return isNaN(t) ? null : t; };
  const kept = [];
  logs.forEach(l => {
    // une ligne d'un journal n'efface qu'UNE ligne de l'autre journal : deux suppressions réelles identiques restent deux
    const twin = kept.find(k => !k.paired && k.src !== l.src && k.a === l.a && (ms(k.d) == null || ms(l.d) == null || Math.abs(ms(k.d) - ms(l.d)) < 26 * 3600e3));
    if (twin) { twin.paired = true; return; }
    kept.push(l);
    if (/Versement ANNULÉ/.test(l.a || "")) add("R08", "Paiements", "critique", (l.a.match(/CMD-\d+/) || ["?"])[0], parseAmount(l.a), "versement EFFACÉ le " + l.d + " par " + l.u + " (" + l.src + ") — aucune écriture corrective");
    if (/Versement REJETÉ/.test(l.a || "")) add("R09", "Paiements", "élevée", (l.a.match(/CMD-\d+/) || ["?"])[0], parseAmount(l.a), "encaissement simultané rejeté le " + l.d + " (" + l.u + ") — vérifier si l'argent a été reçu");
  });

  // ---------- Avoirs et remboursements ----------
  orders.forEach(o => (o.returns || []).forEach(r => {
    const la = (r.lines || []).reduce((a, l) => a + lineAmt(l), 0);
    if (r.lines && r.lines.length && Math.abs(la - n(r.amount)) > 1) add("R10", "Avoirs", "élevée", o.num + " / " + (r.num || "retour"), n(r.amount) - la, "montant de l'avoir " + r.amount + " ≠ lignes retournées " + la);
    if (n(r.refund) > n(r.amount)) add("R10", "Avoirs", "élevée", o.num + " / " + (r.num || "retour"), n(r.refund) - n(r.amount), "remboursement supérieur à l'avoir");
  }));
  const clients = S.clients || [];
  clients.forEach(c => {
    const mine = orders.filter(o => o.clientId === c.id);
    const avail = mine.filter(o => o.status !== "cancelled").reduce((a, o) => a + credit(o), 0);
    const used = mine.reduce((a, o) => a + (o.payments || []).filter(p => p.method === "Avoir client").reduce((x, p) => x + n(p.amount), 0), 0);
    if (used > avail + 0.5) add("R11", "Avoirs", "élevée", c.name, used - avail, "avoir utilisé (" + used + ") supérieur à l'avoir constitué (" + avail + ")");
    const lost = mine.filter(o => o.status === "cancelled").reduce((a, o) => a + Math.max(0, paid(o) - refunded(o)), 0);
    if (lost > 0) add("R11", "Soldes clients", "critique", c.name, lost, "argent versé sur des commandes annulées, absent du solde du client");
  });

  // ---------- Caisse : sessions clôturées recalculées aujourd'hui ----------
  const inWin = (ts, d, lo, hi) => { const v = tsKey(ts, d); return v && (!lo || v >= tsKey(lo)) && (!hi || v <= tsKey(hi)); };
  (S.cashSessions || []).filter(s => s.closedAt).forEach(s => {
    let cin = 0, cout = 0, enc = 0;
    orders.forEach(o => (o.payments || []).forEach(p => { if (p.method === "Avoir client" || !inWin(p.ts, p.date, s.openedAt, s.closedAt)) return; enc += n(p.amount); if ((p.method || "Espèces") === "Espèces") cin += n(p.amount); }));
    orders.forEach(o => (o.returns || []).forEach(r => { if (n(r.refund) > 0 && inWin(r.ts, r.date, s.openedAt, s.closedAt) && (r.refundMethod || "Espèces") === "Espèces") cout += n(r.refund); }));
    (S.expenses || []).forEach(e => { if (inWin(e.ts, e.date, s.openedAt, s.closedAt) && (e.method || "Espèces") === "Espèces") cout += n(e.amount); });
    (S.cashMoves || []).forEach(m => { if (!inWin(m.ts, m.date, s.openedAt, s.closedAt)) return; if (m.kind === "apport") cin += n(m.amount); else cout += n(m.amount); });
    if (s.totalIn != null && enc !== n(s.totalIn)) add("R12", "Caisse", "critique", "session " + s.openedAt, enc - n(s.totalIn), "encaissements à la clôture " + s.totalIn + ", recalculés aujourd'hui " + enc + " — données modifiées après clôture");
    if (s.cashIn != null && (cin !== n(s.cashIn) || cout !== n(s.cashOut))) add("R12", "Caisse", "critique", "session " + s.openedAt, (cin - cout) - (n(s.cashIn) - n(s.cashOut)), "espèces à la clôture +" + s.cashIn + "/−" + s.cashOut + ", recalculées +" + cin + "/−" + cout);
    if (n(s.gap) !== 0) add("R13", "Caisse", n(s.gap) < 0 ? "élevée" : "moyenne", "session " + s.openedAt, n(s.gap), (n(s.gap) < 0 ? "manquant" : "excédent") + " constaté au comptage par " + (s.closedBy || "?"));
  });

  // ---------- Rapports : encaissements vus par la caisse et par les rapports ----------
  const encCaisse = orders.reduce((a, o) => a + (o.payments || []).filter(p => p.method !== "Avoir client").reduce((x, p) => x + n(p.amount), 0), 0);
  const encRapports = orders.filter(o => o.status !== "cancelled").reduce((a, o) => a + (o.payments || []).reduce((x, p) => x + n(p.amount), 0), 0);
  const avoirPay = orders.filter(o => o.status !== "cancelled").reduce((a, o) => a + (o.payments || []).filter(p => p.method === "Avoir client").reduce((x, p) => x + n(p.amount), 0), 0);
  if (encCaisse !== encRapports - avoirPay) add("R14", "Rapports", "élevée", "encaissements cumulés", encCaisse - (encRapports - avoirPay), "caisse " + encCaisse + " ≠ rapports " + (encRapports - avoirPay) + " (versements des commandes annulées exclus des rapports)");

  // ---------- Stock ----------
  products.forEach(p => {
    const mv = moves.filter(m => m.productId === p.id), sum = mv.reduce((a, m) => a + n(m.qty), 0);
    if (mv.length && sum !== n(p.stock)) add("R15", "Stock", "élevée", p.name, sum - n(p.stock), "stock affiché " + p.stock + " ≠ somme des mouvements " + sum);
    if (n(p.stock) < 0) add("R15", "Stock", "élevée", p.name, n(p.stock), "stock négatif");
    const byWh = {}; mv.forEach(m => { const w = m.wh || m.warehouse || "principal"; byWh[w] = (byWh[w] || 0) + n(m.qty); });
    Object.entries(byWh).filter(([, q]) => q < 0).forEach(([w, q]) => add("R15", "Stock", "élevée", p.name + " / " + w, q, "entrepôt négatif"));
  });
  orders.forEach(o => {
    const out = {}; moves.filter(m => m.ref === o.num && m.type === "vente").forEach(m => { out[m.productId] = (out[m.productId] || 0) - n(m.qty); });
    const want = {}; (o.lines || []).forEach(l => { want[l.productId] = (want[l.productId] || 0) + n(l.qty); });
    if (o.delivered && o.status !== "cancelled") {
      Object.keys(want).forEach(pid => {
        const got = out[pid] || 0, w = want[pid];
        const name = (products.find(p => String(p.id) === pid) || {}).name || ("produit #" + pid);
        if (got > w) add("R16", "Stock", "critique", o.num + " / " + name, got - w, "sorti " + got + " pour " + w + " commandé(s) — sortie de stock en double");
        if (got < w && Object.keys(out).length) add("R16", "Stock", "élevée", o.num + " / " + name, got - w, "sorti " + got + " pour " + w + " livré(s) — sortie incomplète (stock insuffisant non signalé)");
      });
    }
    if (!o.delivered && Object.keys(out).length && o.status !== "cancelled") add("R16", "Stock", "élevée", o.num, null, "mouvements de vente sur une commande non livrée");
  });

  // ---------- Livraisons ----------
  orders.forEach(o => {
    if (o.delivered && !o.deliveredDate) add("R17", "Livraisons", "moyenne", o.num, null, "livrée sans date de livraison");
    if (o.status === "cancelled" && o.delivered) {
      const back = moves.filter(m => m.ref === o.num && n(m.qty) > 0).reduce((a, m) => a + n(m.qty), 0);
      const outq = -moves.filter(m => m.ref === o.num && m.type === "vente").reduce((a, m) => a + n(m.qty), 0);
      if (outq > 0 && back < outq) add("R17", "Livraisons", "élevée", o.num, null, "annulée après livraison : " + outq + " sorti(s), " + back + " remis en stock");
    }
  });

  // ---------- Portail : paiements déclarés ----------
  Object.entries(backup.donnees.portal_payproofs || {}).forEach(([id, x]) => {
    if (x.status !== "validated") return;
    const o = orders.find(z => z.num === (x.orderNum || ""));
    if (!o) { add("R18", "Portail", "élevée", x.orderNum || id, n(x.paidAmount || x.amount), "paiement déclaré validé, commande introuvable"); return; }
    const amt = n(x.paidAmount || x.amount), match = (o.payments || []).filter(p => n(p.amount) === amt);
    if (!match.length) add("R18", "Portail", "élevée", o.num, amt, "paiement déclaré validé sans versement correspondant dans la commande");
    if (match.length > 1) add("R18", "Portail", "moyenne", o.num, amt, match.length + " versements du même montant — vérifier une double validation");
  });
  const webRefs = new Set(orders.map(o => o.webRef).filter(Boolean));
  Object.entries(backup.donnees.portal_orders || {}).forEach(([id, w]) => {
    if (["accepted", "confirmed", "delivered"].includes(w.status) && !webRefs.has(w.ref)) add("R19", "Portail", "élevée", w.ref || id, null, "commande web acceptée sans commande correspondante dans Gestion");
  });

  // ---------- Synthèse ----------
  const totaux = {
    commandes: orders.length, commandes_annulees: orders.filter(o => o.status === "cancelled").length,
    chiffre_lignes: orders.filter(o => o.status !== "cancelled").reduce((a, o) => a + gross(o), 0),
    avoirs: orders.reduce((a, o) => a + returned(o), 0), rembourse: orders.reduce((a, o) => a + refunded(o), 0),
    encaisse_caisse: encCaisse, reste_du: orders.filter(o => o.status !== "cancelled").reduce((a, o) => a + due(o), 0),
    trop_percu: orders.filter(o => o.status !== "cancelled").reduce((a, o) => a + credit(o), 0),
    argent_sur_commandes_annulees: orders.filter(o => o.status === "cancelled").reduce((a, o) => a + Math.max(0, paid(o) - refunded(o)), 0),
    produits: products.length, stock_total: products.reduce((a, p) => a + n(p.stock), 0), mouvements_stock: moves.length,
    sessions_caisse_cloturees: (S.cashSessions || []).filter(s => s.closedAt).length
  };
  const parCode = {}; F.forEach(f => { const k = f.code; parCode[k] = parCode[k] || { nombre: 0, montant: 0 }; parCode[k].nombre++; parCode[k].montant += Math.abs(f.montant || 0); });
  return { genere: new Date().toISOString(), source: { projet: backup.projet, date: backup.date, empreinte: backup.empreinte_globale, rev: G.rev },
           lecture_seule: true, totaux, par_code: parCode, constats: F,
           limites: [
             "Le journal Gestion ne garde que les 300 dernières lignes : des versements effacés plus anciens ne laissent aucune trace (R08 incomplet).",
             "portal_clientdata et portal_track ne sont pas listables par les règles : les soldes publiés au Portail ne sont pas comparés dans cette version.",
             "Les factures ont été retirées du produit le 15/12/2026 : seuls les anciens numéros sont contrôlés (doublons)."
           ] };
}

const LIB = { R00: "Intégrité du stockage", R01: "Numéros en double", R02: "Lignes invalides", R03: "Versements sur commandes annulées", R04: "Trop-perçus", R05: "Statut incohérent",
  R06: "Versements invalides", R07: "Doubles encaissements possibles", R08: "Versements effacés", R09: "Encaissements simultanés rejetés", R10: "Avoirs incohérents",
  R11: "Soldes et avoirs clients", R12: "Caisse modifiée après clôture", R13: "Écarts de comptage", R14: "Caisse ≠ rapports", R15: "Stock ≠ mouvements",
  R16: "Sorties de stock anormales", R17: "Livraisons incohérentes", R18: "Paiements déclarés", R19: "Commandes web orphelines" };

function html(r) {
  const e = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const f = v => v == null ? "—" : Number(v).toLocaleString("fr-FR") + " F";
  const rows = Object.keys(LIB).filter(k => r.par_code[k]).map(k => `<tr><td>${k}</td><td>${LIB[k]}</td><td class=n>${r.par_code[k].nombre}</td><td class=n>${f(r.par_code[k].montant)}</td></tr>`).join("");
  const det = r.constats.map(c => `<tr><td>${c.code}</td><td>${e(c.gravite)}</td><td>${e(c.categorie)}</td><td>${e(c.objet)}</td><td class=n>${c.montant == null ? "" : f(c.montant)}</td><td>${e(c.detail)}</td></tr>`).join("");
  const tot = Object.entries(r.totaux).map(([k, v]) => `<tr><td>${e(k.replace(/_/g, " "))}</td><td class=n>${Number(v).toLocaleString("fr-FR")}</td></tr>`).join("");
  return `<!DOCTYPE html><html lang=fr><meta charset=utf-8><title>DISTRIVIA — Rapprochement historique</title>
<style>body{font:14px/1.45 Inter,system-ui,sans-serif;margin:32px;color:#17202B}h1{font-size:22px}h2{font-size:16px;margin-top:28px}table{border-collapse:collapse;width:100%;margin-top:8px}td,th{border-bottom:1px solid #E4DECF;padding:6px 8px;text-align:left;vertical-align:top}th{background:#F6F4EF}.n{text-align:right;white-space:nowrap}.m{color:#5b6573}</style>
<h1>DISTRIVIA — Rapprochement des données historiques</h1>
<p class=m>Lecture seule. Sauvegarde du ${e(r.source.date)} (projet ${e(r.source.projet)}, révision ${r.source.rev}, empreinte ${e(String(r.source.empreinte).slice(0, 16))}…). Rapport généré le ${e(r.genere)}. Aucune donnée n'a été modifiée.</p>
<h2>Synthèse : ${r.constats.length} constat(s)</h2><table><tr><th>Code</th><th>Contrôle</th><th class=n>Constats</th><th class=n>Montant en jeu</th></tr>${rows || "<tr><td colspan=4>Aucun écart</td></tr>"}</table>
<h2>Totaux recalculés</h2><table>${tot}</table>
<h2>Détail des constats</h2><table><tr><th>Code</th><th>Gravité</th><th>Domaine</th><th>Objet</th><th class=n>Montant</th><th>Constat</th></tr>${det}</table>
<h2>Limites de cette version</h2><ul>${r.limites.map(l => "<li>" + e(l) + "</li>").join("")}</ul></html>`;
}
function csv(r) {
  const q = v => '"' + String(v == null ? "" : v).replace(/"/g, '""') + '"';
  return "\uFEFF" + [["Code", "Contrôle", "Gravité", "Domaine", "Objet", "Montant (F)", "Constat"].map(q).join(";")]
    .concat(r.constats.map(c => [c.code, LIB[c.code], c.gravite, c.categorie, c.objet, c.montant == null ? "" : c.montant, c.detail].map(q).join(";"))).join("\n");
}

module.exports = { analyser, html, csv, LIB };
if (require.main === module) {
  const [, , file, out = "."] = process.argv;
  if (!file) { console.error("usage : node rapprochement.js sauvegarde.json [dossier]"); process.exit(2); }
  const backup = JSON.parse(fs.readFileSync(file, "utf8"));
  Sv.verifier(backup).then(v => {
    if (!v.ok) { console.error("Sauvegarde invalide : " + v.erreurs.slice(0, 5).join(" | ")); process.exit(1); }
    const r = analyser(backup);
    fs.mkdirSync(out, { recursive: true });
    fs.writeFileSync(path.join(out, "rapprochement.json"), JSON.stringify(r, null, 2));
    fs.writeFileSync(path.join(out, "rapprochement.csv"), csv(r));
    fs.writeFileSync(path.join(out, "rapprochement.html"), html(r));
    console.log(r.constats.length + " constat(s) ; totaux :", r.totaux);
  });
}
