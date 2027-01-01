/* =====================================================================
   DISTRIVIA — Politique serveur des opérations sensibles
   ---------------------------------------------------------------------
   Code PUR, sans accès réseau : compare l'état AVANT (lu sur le serveur) et l'état APRÈS (proposé par
   l'application) des seules parties modifiées, et liste les violations. Utilisé à l'identique par :
     - la Cloud Function erpCommit (functions/index.js), seul chemin d'écriture de la base Gestion ;
     - le simulateur Firebase des campagnes de tests (tests/fakefb.js).
   Les droits viennent de la fiche serveur du compte (staff/{uid} ou tenants/{t}/members/{uid}), jamais de la
   base Gestion, et sont exprimés dans le référentiel des habilitations (functions/habilitations.js).
   Règles de conservation valables pour TOUS les rôles, administrateur compris :
     - un versement, une dépense, un mouvement de caisse, un retour ou un mouvement de stock enregistré n'est
       jamais modifié ni supprimé : on le corrige par une opération inverse tracée (contrepassation) ;
     - le stock n'est jamais négatif, sauf exception motivée par une permission attribuée individuellement.
   ===================================================================== */
(function (root) {
  "use strict";
  const H = (typeof require === "function" && typeof module !== "undefined" && module.exports) ? require("./habilitations.js") : root.DistriviaHabilitations;
  const STOCK_PERMS = ["stocks.creer", "receptions.creer", "VALIDATE_DELIVERY", "ENCASH", "commandes.modifier", "CANCEL_ORDER", "livraisons.modifier", "commandes.creer", "produits.modifier", "VALIDATE_STOCK_ADJUSTMENT"];
  const AJUSTEMENTS = ["inventaire", "correction", "perte"];
  const USER_RIGHTS = ["role", "perms", "roleId", "permissions"];
  const USER_ACCESS = ["active", "login", "authUid", "authEmail", "salt", "hash"];
  const USER_SENSITIVE = USER_RIGHTS.concat(USER_ACCESS);
  const SETTINGS_SENSITIVE = ["tvaRate", "tvaEnabled", "ninea", "rccm", "stockMovesInit", "creditPolicy", "loyaltyEnabled", "loyaltyRate", "loyaltyPer"];
  const SETTINGS_PRICES = ["pricesTTC", "priceTiers"];
  const ORDER_EDIT = ["lines", "clientId", "payMode", "dueDate", "tvaApplicable"];
  const ORDER_DISCOUNT = ["discount", "remise"];
  const CLIENT_CREDIT = ["creditLimit", "payTerms"];
  const CLIENT_PRICES = ["remise", "tier", "customPrices"];
  const PRODUCT_PRICES = ["price", "cost", "packs", "tiers", "defPack"];
  // ce qu'une réception change dans un achat (chantier 16) : le magasinier n'a accès à rien d'autre
  const ACHAT_RECEPTION = ["receipts", "status", "stockApplied", "received", "receivedAt"];
  const PRODUCT_MANAGED = ["name", "family", "alert", "min", "unit", "img", "track", "lotAlert", "lotMin"];
  // sections secondaires : [création, modification, suppression]
  const SECONDAIRES = {
    suppliers: ["fournisseurs.creer", "fournisseurs.modifier", "fournisseurs.supprimer"],
    purchases: ["achats.creer", "achats.modifier", "achats.annuler"],
    quotes: ["devis.creer", "devis.modifier", "devis.supprimer"],
    campaigns: ["marketing.creer", "marketing.modifier", "marketing.supprimer"],
    announcements: ["marketing.creer", "marketing.modifier", "marketing.supprimer"],
    promos: ["marketing.creer", "marketing.modifier", "marketing.supprimer"],
    employees: ["rh.creer", "rh.modifier", "rh.modifier"]
  };

  const isObj = v => v !== null && typeof v === "object" && !Array.isArray(v);
  const same = (a, b) => stable(a) === stable(b);
  function stable(v) {
    if (v === undefined) return "undefined";
    if (v === null || typeof v !== "object") return JSON.stringify(v);
    if (Array.isArray(v)) return "[" + v.map(stable).join(",") + "]";
    return "{" + Object.keys(v).sort().filter(k => v[k] !== undefined).map(k => JSON.stringify(k) + ":" + stable(v[k])).join(",") + "}";
  }
  const keyOf = it => (isObj(it) && it.id != null) ? "id:" + String(it.id) : "x:" + stable(it);
  const mapOf = list => { const m = new Map(); (Array.isArray(list) ? list : []).forEach(it => m.set(keyOf(it), it)); return m; };
  const n = v => +v || 0;
  const motifOk = m => String(m || "").trim().length >= 5;
  /* Montant réellement encaissé d'une commande (lot 2) : un versement « en attente » ne compte qu'une fois confirmé ;
     un versement déclaré en échec ne compte jamais ; contrepassations et remboursements déduits. Même règle que Gestion. */
  const payResolved = (o, id, key) => (o.payments || []).some(x => x && x[key] != null && String(x[key]) === String(id));
  const payCounts = (o, x) => {
    if (!x || x.confirmOf != null || x.failOf != null) return 0;
    if (x.status === "pending" && !payResolved(o, x.id, "confirmOf")) return 0;
    return n(x.amount);
  };
  const netPaid = o => (o.payments || []).reduce((a, x) => a + payCounts(o, x), 0) - (o.returns || []).reduce((a, r) => a + n(r.refund), 0);

  /** actor : { admin, administrateur, permissions?:[…], perms?:{ancien}, userId, name }
      avant / apres : { core:{…} | null, sections:{ nom:[…] } } (sections touchées seulement)
      options : { initial:bool } — retourne { violations:[{code, message}], evenements:[…] } */
  function verifier(avant, apres, actor, options) {
    options = options || {};
    const V = [], EV = [];
    const ev = (type, o) => { if (EV.length < 200) EV.push(Object.assign({ type }, o)); };
    const P = k => H.peut(actor, k);
    const any = ks => ks.some(P);
    const isAdm = !!(actor.admin || actor.administrateur);
    const deny = (code, message) => V.push({ code, message });
    const lib = k => "« " + H.libelle(k) + " »";

    if (options.initial) {
      if (!isAdm) deny("initial", "Création ou migration de la base : réservée à un administrateur");
      return { violations: V, evenements: [{ type: "creation_base" }] };
    }
    const A = avant.sections || {}, B = apres.sections || {};
    // « bloc » dit seulement dans quel gros bloc une ancienne opération est rangée (StoreV2.ranger) : ce n'est pas une modification
    const sansBloc = l => (Array.isArray(l) ? l : []).map(it => { if (!isObj(it) || it.bloc === undefined) return it; const c = Object.assign({}, it); delete c.bloc; return c; });
    const sec = name => ({ old: mapOf(sansBloc(A[name])), neu: mapOf(sansBloc(B[name])), touched: (name in A) || (name in B) });

    /* ---------- Commandes et versements ---------- */
    const O = sec("orders");
    if (O.touched) {
      for (const [k, o] of O.neu) {
        const p = O.old.get(k);
        const num = (o && o.num) || k;
        if (!p) {
          if (!any(["commandes.creer", "ENCASH"])) deny("order_create", "Création de la commande " + num + " sans la permission " + lib("commandes.creer"));
          if (o.delivered && !(P("VALIDATE_DELIVERY") || (o.channel === "comptoir" && P("ENCASH")))) deny("deliver", "Commande " + num + " créée livrée sans la permission " + lib("VALIDATE_DELIVERY"));
          if (o.status === "cancelled" && (o.payments || []).length) deny("pay_cancelled", "Versement sur la commande annulée " + num);
          checkPayments(o, new Map(), num, o.status === "cancelled");
          (o.returns || []).forEach(r => checkReturn(r, num));
          continue;
        }
        // versements : jamais modifiés ni supprimés (tous rôles) ; corrections par contrepassation tracée
        const pOld = mapOf(p.payments), pNew = mapOf(o.payments);
        for (const [pk, pay] of pNew) {
          const was = pOld.get(pk);
          if (was && !same(was, pay)) { deny("pay_change", "Versement modifié sur " + num + " : interdit pour tous les rôles (contrepassation obligatoire)");
            ev("tentative_versement_modifie", { commande: num, avant: n(was.amount), apres: n(pay.amount), id: pay.id }); }
        }
        for (const [pk, pay] of pOld) if (!pNew.has(pk)) {
          deny("pay_remove", "Suppression d'un versement de " + n(pay.amount) + " F sur " + num + " : interdit pour tous les rôles (contrepassation obligatoire)");
          ev("tentative_versement_retire", { commande: num, montant: n(pay.amount), id: pay.id });
        }
        checkPayments(o, pOld, num, o.status === "cancelled" || p.status === "cancelled");
        // annulation / réouverture
        if (o.status === "cancelled" && p.status !== "cancelled") { if (!P("CANCEL_ORDER")) deny("cancel", "Annulation de " + num + " sans la permission " + lib("CANCEL_ORDER")); ev("commande_annulee", { commande: num, motif: o.cancelReason || "" }); }
        if (p.status === "cancelled" && o.status !== "cancelled" && !isAdm) deny("reopen", "Réouverture de la commande annulée " + num + " : administrateur");
        // argent d'une commande payée annulée : avoir ou remboursement, définitif, montant exact (lot 2)
        if (p.cancelSettle && !same(p.cancelSettle, o.cancelSettle)) deny("settle_change", "Règlement de l'annulation de " + num + " modifié ou retiré : interdit");
        else if (!p.cancelSettle && o.cancelSettle) {
          const cs = o.cancelSettle;
          if (o.status !== "cancelled") deny("settle_state", "Règlement d'annulation sur la commande non annulée " + num);
          if (cs.mode !== "credit" && cs.mode !== "refund") deny("settle_mode", "Règlement d'annulation de " + num + " : avoir ou remboursement attendu");
          if (!P("CANCEL_ORDER")) deny("settle", "Règlement de l'annulation de " + num + " sans la permission " + lib("CANCEL_ORDER"));
          if (cs.mode === "refund" && !P("AUTHORIZE_REFUND")) deny("refund", "Remboursement de " + n(cs.amount) + " F (annulation " + num + ") sans la permission " + lib("AUTHORIZE_REFUND"));
          if (n(cs.amount) !== netPaid(o) || !(n(cs.amount) > 0)) deny("settle_amount", "Règlement de l'annulation de " + num + " : " + n(cs.amount) + " F déclarés pour " + netPaid(o) + " F réellement encaissés");
          ev(cs.mode === "refund" ? "remboursement_annulation" : "avoir_annulation", { commande: num, montant: n(cs.amount), moyen: cs.method || "", motif: String(cs.motif || "").slice(0, 200) });
        }
        // commande déjà payée : client verrouillé ; toute modification porte un motif tracé avant/après (lot 2)
        if (netPaid(p) > 0 && ORDER_EDIT.some(f => !same(p[f], o[f]))) {
          if (!same(p.clientId, o.clientId)) deny("paid_client", "Commande payée " + num + " : le client ne peut plus être changé");
          const eOld = (p.edits || []).length, eNew = o.edits || [];
          if (!(eNew.length > eOld && motifOk((eNew[eNew.length - 1] || {}).motif))) deny("paid_edit_motif", "Commande payée " + num + " modifiée sans motif tracé");
        }
        // livraison
        if (!p.delivered && o.delivered) { if (!(P("VALIDATE_DELIVERY") || (o.channel === "comptoir" && P("ENCASH")))) deny("deliver", "Livraison de " + num + " sans la permission " + lib("VALIDATE_DELIVERY")); ev("commande_livree", { commande: num }); }
        if (p.delivered && !o.delivered && !(isAdm || (o.status === "cancelled" && P("CANCEL_ORDER")))) deny("undeliver", "Livraison de " + num + " annulée hors annulation de commande");
        // envois (livraisons partielles, P1-1) : ajout contrôlé, jamais modifiés ni supprimés, jamais plus que commandé
        const shOld = mapOf(p.shipments), shNew = mapOf(o.shipments);
        for (const [k, sh] of shOld) if (!shNew.has(k) || !same(sh, shNew.get(k))) deny("ship_change", "Envoi de " + num + " modifié ou supprimé : interdit (faire un retour)");
        let shAdded = false;
        for (const [k, sh] of shNew) if (!shOld.has(k)) {
          shAdded = true;
          if (!P("VALIDATE_DELIVERY")) deny("ship", "Livraison (envoi) de " + num + " sans la permission " + lib("VALIDATE_DELIVERY"));
          if (o.status === "cancelled") deny("ship_cancelled", "Envoi sur la commande annulée " + num);
          if (!Array.isArray(sh.lines) || !sh.lines.length || sh.lines.some(l => !(Number.isInteger(+l.qty) && +l.qty > 0))) deny("ship_lines", "Envoi de " + num + " : quantités entières et positives attendues");
          ev("envoi_livre", { commande: num, envoi: sh.id, articles: (sh.lines || []).reduce((a, l) => a + n(l.qty), 0), livreur: String(sh.driver || "") });
        }
        if (shAdded) {
          const ord = {}, got = {};
          (o.lines || []).forEach(l => { ord[l.productId] = (ord[l.productId] || 0) + n(l.qty); });
          (o.shipments || []).forEach(sh => (sh.lines || []).forEach(l => { got[l.productId] = (got[l.productId] || 0) + n(l.qty); }));
          for (const k of Object.keys(got)) if (got[k] > (ord[k] || 0)) deny("ship_over", "Commande " + num + " : " + got[k] + " livré(s) pour " + (ord[k] || 0) + " commandé(s)");
        }
        // étape logistique : livreur, préparée, en livraison, échec, report — historique jamais réécrit
        if (!same(p.dlv, o.dlv)) {
          if (!P("VALIDATE_DELIVERY")) deny("dlv", "Suivi de livraison de " + num + " sans la permission " + lib("VALIDATE_DELIVERY"));
          const hOld = (p.dlv && p.dlv.history) || [], hNew = (o.dlv && o.dlv.history) || [];
          if (hNew.length < hOld.length || hOld.some((h, i) => !same(h, hNew[i]))) deny("dlv_history", "Historique de livraison de " + num + " réécrit : interdit");
          hNew.slice(hOld.length).forEach(h => {
            if ((h.state === "echouee" || h.state === "reportee") && !motifOk(h.motif)) deny("dlv_motif", "Livraison de " + num + " : motif obligatoire pour un échec ou un report");
            ev("livraison_etape", { commande: num, etape: String(h.state || ""), livreur: String(h.driver || ""), motif: String(h.motif || "").slice(0, 200) });
          });
        }
        // contenu, remises
        if (ORDER_EDIT.some(f => !same(p[f], o[f])) && !P("commandes.modifier")) deny("order_edit", "Modification de " + num + " sans la permission " + lib("commandes.modifier"));
        if (ORDER_DISCOUNT.some(f => !same(p[f], o[f])) && !P("APPROVE_DISCOUNTS")) deny("discount", "Remise sur " + num + " sans la permission " + lib("APPROVE_DISCOUNTS"));
        // retours / avoirs : ajout contrôlé, jamais modifiés ni supprimés
        const rOld = mapOf(p.returns), rNew = mapOf(o.returns);
        for (const [rk, r] of rNew) if (!rOld.has(rk)) checkReturn(r, num);
        // factures : ajout seulement, jamais modifiées ni supprimées ; une commande facturée ne change plus
        const fOld = mapOf(p.invoices), fNew = mapOf(o.invoices);
        for (const [fk, f] of fNew) if (!fOld.has(fk)) { if (!any(["ENCASH", "comptabilite.creer"]) && !(P("VALIDATE_DELIVERY") && f.auto && (shAdded || (o.delivered && !p.delivered)))) deny("invoice_add", "Facture sur " + num + " sans la permission " + lib("ENCASH")); ev("facture_emise", { commande: num, facture: f.num || "", montant: n(f.ttc) }); }
        for (const [fk, f] of fOld) if (!fNew.has(fk) || !same(f, fNew.get(fk))) deny("invoice_change", "Facture de " + num + " modifiée ou supprimée : interdit (facture d'avoir obligatoire)");
        // livrée en partie : le reste peut changer, pas ce qui est déjà facturé (même produit, même prix)
        const parPrix = L => (L || []).reduce((m, l) => { const k = l.productId + "|" + n(l.price); m[k] = (m[k] || 0) + n(l.qty); return m; }, {}), qNew = parPrix(o.lines), cle = x => x.productId + "|" + n(x.u), du = {};
        for (const [, f] of fOld) (f.lines || []).forEach(x => { du[cle(x)] = (du[cle(x)] || 0) + n(x.qty); });
        (p.avoirsFact || []).forEach(a => (a.lines || []).forEach(x => { du[cle(x)] = (du[cle(x)] || 0) - n(x.qty); }));
        if (fOld.size && !same(p.lines, o.lines) && (p.delivered || Object.keys(du).some(k => du[k] > (qNew[k] || 0)))) deny("invoice_lines", "Commande facturée " + num + " modifiée : interdit (retour ou annulation)");
        const cOld = mapOf(p.avoirsFact), cNew = mapOf(o.avoirsFact);
        for (const [ck, c] of cNew) if (!cOld.has(ck)) { if (!any(["ENCASH", "comptabilite.creer"])) deny("invoice_add", "Facture corrigée sur " + num + " sans la permission " + lib("ENCASH")); ev("facture_corrigee", { commande: num, avoir: c.num || "", montant: n(c.amount) }); }
        for (const [ck, c] of cOld) if (!cNew.has(ck) || !same(c, cNew.get(ck))) deny("invoice_change", "Avoir de " + num + " modifié ou supprimé : interdit");
        if (p.avoirAnnul && !same(p.avoirAnnul, o.avoirAnnul)) deny("invoice_change", "Facture d'avoir de " + num + " modifiée : interdit");
        for (const [rk, r] of rOld) if (!rNew.has(rk) || !same(r, rNew.get(rk))) deny("return_change", "Retour / avoir de " + num + " modifié ou supprimé : interdit (opération corrective obligatoire)");
      }
      for (const [k, p] of O.old) if (!O.neu.has(k)) { if (!isAdm) deny("order_remove", "Suppression de la commande " + (p.num || k) + " : administrateur (archivage)"); ev("commande_retiree", { commande: p.num || k, versements: (p.payments || []).reduce((a, x) => a + n(x.amount), 0) }); }
    }
    function checkReturn(r, num) {
      if (!P("avoirs.creer")) deny("return_add", "Retour / avoir sur " + num + " sans la permission " + lib("avoirs.creer"));
      if (n(r.refund) > 0) {
        if (!P("AUTHORIZE_REFUND")) deny("refund", "Remboursement de " + n(r.refund) + " F sur " + num + " sans la permission " + lib("AUTHORIZE_REFUND"));
        ev("remboursement", { commande: num, montant: n(r.refund), moyen: r.refundMethod || "", motif: r.reason || "" });
      }
    }
    function checkPayments(o, pOld, num, cancelled) {
      const all = mapOf(o.payments);
      const dejaContre = new Set(); for (const [, x] of pOld) if (x && x.reversalOf != null) dejaContre.add(String(x.reversalOf));
      const dejaTranche = new Set(); for (const [, x] of pOld) { if (x && x.confirmOf != null) dejaTranche.add(String(x.confirmOf)); if (x && x.failOf != null) dejaTranche.add(String(x.failOf)); }
      (o.payments || []).forEach(pay => {
        if (pOld.has(keyOf(pay))) return;
        const a = +pay.amount;
        if (pay && (pay.confirmOf != null || pay.failOf != null)) {   // versement en attente : confirmé ou déclaré en échec
          const tid = String(pay.confirmOf != null ? pay.confirmOf : pay.failOf), orig = all.get("id:" + tid);
          if (!P("ENCASH")) deny("pay_resolve", "Confirmation d'un versement sur " + num + " sans la permission " + lib("ENCASH"));
          if (cancelled) deny("pay_cancelled", "Confirmation de versement sur la commande annulée " + num);
          if (!orig || orig.status !== "pending") deny("pay_resolve_target", "Versement en attente introuvable sur " + num);
          if (dejaTranche.has(tid)) deny("pay_resolve_twice", "Versement déjà confirmé ou déclaré en échec sur " + num);
          dejaTranche.add(tid);
          if (a !== 0) deny("pay_resolve_amount", "Confirmation de versement sur " + num + " : montant nul attendu (le versement d'origine porte le montant)");
          if (pay.failOf != null && !motifOk(pay.motif)) deny("pay_fail_motif", "Échec de versement sur " + num + " : motif obligatoire");
          ev(pay.confirmOf != null ? "versement_confirme" : "versement_echoue", { commande: num, origine: tid, montant: orig ? n(orig.amount) : 0, motif: String(pay.motif || "").slice(0, 200), id: pay.id });
          return;
        }
        if (pay && pay.reversalOf != null) {                      // contrepassation
          const orig = all.get("id:" + String(pay.reversalOf));
          if (!P("REVERSE_PAYMENT")) deny("reverse", "Contrepassation sur " + num + " sans la permission " + lib("REVERSE_PAYMENT"));
          if (!orig || orig.reversalOf != null || !(n(orig.amount) > 0)) deny("reverse_target", "Contrepassation sur " + num + " : versement d'origine introuvable");
          else if (orig.status === "pending" && !payResolved(o, orig.id, "confirmOf")) deny("reverse_pending", "Contrepassation sur " + num + " : un versement non confirmé ne se contrepasse pas (le déclarer en échec)");
          else if (a !== -n(orig.amount)) deny("reverse_amount", "Contrepassation sur " + num + " : le montant doit être exactement l'inverse du versement d'origine");
          if (dejaContre.has(String(pay.reversalOf))) deny("reverse_twice", "Versement déjà contrepassé sur " + num);
          dejaContre.add(String(pay.reversalOf));
          if (!motifOk(pay.motif)) deny("reverse_motif", "Contrepassation sur " + num + " : motif obligatoire");
          ev("versement_contrepasse", { commande: num, montant: a, origine: pay.reversalOf, motif: String(pay.motif || "").slice(0, 200), id: pay.id });
          return;
        }
        if (!P("ENCASH")) deny("pay_add", "Versement de " + n(pay.amount) + " F sur " + num + " sans la permission " + lib("ENCASH"));
        if (cancelled) deny("pay_cancelled", "Versement ajouté sur la commande annulée " + num);
        if (!(a > 0) || !Number.isInteger(a)) deny("pay_amount", "Versement invalide (" + pay.amount + ") sur " + num);
        if (pay.status != null && pay.status !== "pending") deny("pay_status", "Versement sur " + num + " : statut inconnu « " + pay.status + " »");
        ev("versement_ajoute", { commande: num, montant: n(pay.amount), moyen: pay.method || "", id: pay.id, statut: pay.status || "confirme" });
      });
    }

    /* ---------- Stock : stock = stock précédent + mouvements ajoutés ; jamais négatif ---------- */
    const Pr = sec("products"), M = sec("stockMoves");
    const added = {}, negAutorise = {};
    const newShips = new Map(), shipOut = {};
    if (O.touched) for (const [k, o] of O.neu) {
      const p = O.old.get(k), oldIds = new Set(((p && p.shipments) || []).map(sh => String(sh && sh.id)));
      ((o && o.shipments) || []).forEach(sh => { if (sh && !oldIds.has(String(sh.id))) newShips.set(String(sh.id), { sh, num: o.num }); });
    }
    const deliveredBefore = new Set(); for (const [, o] of O.old) if (o && o.delivered && o.num) deliveredBefore.add(String(o.num));
    if (M.touched) {
      for (const [k, m] of M.neu) {
        const was = M.old.get(k);
        if (!was) {
          if (m.type === "ouverture") { if (!isAdm) deny("move_open", "Solde d'ouverture de stock : administrateur"); continue; }
          if (!any(STOCK_PERMS) && !(m.type === "achat" && P("achats.modifier"))) deny("move_add", "Mouvement de stock sans permission sur le stock");
          if (AJUSTEMENTS.includes(m.type) && !P("VALIDATE_STOCK_ADJUSTMENT")) deny("adjust", "Ajustement / inventaire de stock sans la permission " + lib("VALIDATE_STOCK_ADJUSTMENT"));
          if (n(m.qty) < 0 && (m.type === "vente" || m.type === "comptoir") && deliveredBefore.has(String(m.ref)))
            deny("double_delivery", "La commande " + m.ref + " est déjà livrée : nouvelle sortie de stock refusée (double livraison)");
          if (n(m.qty) < 0 && m.type === "vente") {
            // P1-1 : une sortie « vente » liée à un envoi doit correspondre à un envoi NOUVEAU de ce même enregistrement
            if (m.shipId != null) {
              const sid = String(m.shipId);
              if (!newShips.has(sid)) deny("ship_move", "Sortie de stock rattachée à un envoi inconnu ou déjà enregistré (" + (m.ref || "") + ")");
              const kk = sid + "|" + String(m.productId); shipOut[kk] = (shipOut[kk] || 0) - n(m.qty);
            } else {
              const ord = [...O.neu.values()].find(x => x && String(x.num) === String(m.ref));
              if (ord && Array.isArray(ord.shipments) && ord.shipments.length) deny("ship_move", "Sortie de stock de " + m.ref + " sans envoi correspondant");
            }
          }
          const pid = String(m.productId); added[pid] = (added[pid] || 0) + n(m.qty);
          if (motifOk(m.autorisationNegatif)) negAutorise[pid] = String(m.autorisationNegatif);
          if (AJUSTEMENTS.includes(m.type)) ev("ajustement_stock", { produit: m.productId, quantite: n(m.qty), type: m.type });
        } else if (!same(was, m)) deny("move_change", "Mouvement de stock modifié : interdit (correction par un nouveau mouvement)");
      }
      for (const [sid, { sh, num }] of newShips) (sh.lines || []).forEach(l => {
        const got = shipOut[sid + "|" + String(l.productId)] || 0;
        if (got !== n(l.qty)) deny("ship_stock", "Envoi de " + num + " : " + n(l.qty) + " remis au client mais " + got + " sorti(s) du stock");
      });
      for (const [k] of M.old) if (!M.neu.has(k)) deny("move_remove", "Mouvement de stock supprimé : interdit (correction par un nouveau mouvement)");
    }
    if (!M.touched) for (const [, { sh, num }] of newShips) if ((sh.lines || []).some(l => n(l.qty) > 0)) deny("ship_stock", "Envoi de " + num + " sans sortie de stock");
    // une réception ou un frais d'achat recalcule le coût moyen des produits de CET achat (et de la fiche qui les remplace)
    const coutAchat = new Set(), Ac = sec("purchases");
    if (Ac.touched && any(["achats.modifier", "receptions.creer"])) {
      for (const [k, x] of Ac.neu) if (!same(Ac.old.get(k), x)) (x.lines || []).concat(...(x.receipts || []).map(r => r.lines || [])).forEach(l => coutAchat.add(String(l.productId)));
      if (Pr.touched) for (let i = 0; i < 3; i++) for (const [, pr] of Pr.neu) if (pr.replacedBy != null && coutAchat.has(String(pr.id))) coutAchat.add(String(pr.replacedBy));
    }
    const stockCtx = apres.produitsContexte || {};
    const checked = new Set();
    if (Pr.touched) {
      for (const [k, pr] of Pr.neu) {
        const was = Pr.old.get(k), pid = String(pr.id);
        checked.add(pid);
        if (!was) { if (!P("produits.creer")) deny("product_add", "Création du produit « " + pr.name + " » sans la permission " + lib("produits.creer")); }
        else {
          if (PRODUCT_MANAGED.some(f => !same(was[f], pr[f])) && !P("produits.modifier")) deny("product_edit", "Modification du produit « " + pr.name + " » sans la permission " + lib("produits.modifier"));
          // bloquer ou débloquer un lot : même droit que la fiche produit (noter un lot à la réception reste permis au magasinier)
          const blocs = x => (x.lots || []).filter(l => l && l.block).map(l => [l.id, l.block]);
          if (!same(blocs(was), blocs(pr)) && !P("produits.modifier")) deny("lot_block", "Lot bloqué ou débloqué sur « " + pr.name + " » sans la permission " + lib("produits.modifier"));
          if (PRODUCT_PRICES.some(f => !same(was[f], pr[f]))) { if (!P("MANAGE_PRICES") && !(coutAchat.has(pid) && PRODUCT_PRICES.every(f => f === "cost" || same(was[f], pr[f])))) deny("price", "Prix du produit « " + pr.name + " » modifié sans la permission " + lib("MANAGE_PRICES"));
            else ev("prix_modifie", { produit: pr.id, avant: n(was.price), apres: n(pr.price) }); }
        }
        const before = was ? n(was.stock) : 0, after = n(pr.stock);
        if (after < 0) {
          if (!(P("AUTHORIZE_NEGATIVE_STOCK") && negAutorise[pid])) deny("stock_negative", "Stock négatif pour « " + pr.name + " » (" + after + ") : interdit sauf autorisation motivée");
          else ev("stock_negatif_autorise", { produit: pr.id, stock: after, motif: negAutorise[pid].slice(0, 200) });
        }
        if (after - before !== (added[pid] || 0)) deny("stock_integrity", "Stock de « " + pr.name + " » : " + before + " → " + after + " sans les mouvements correspondants (" + (added[pid] || 0) + ")");
      }
      for (const [k, pr] of Pr.old) if (!Pr.neu.has(k) && !P("produits.supprimer")) deny("product_remove", "Suppression du produit « " + pr.name + " »");
    }
    Object.keys(added).forEach(pid => {
      if (checked.has(pid) || !added[pid]) return;
      if (!(pid in stockCtx)) deny("stock_integrity", "Mouvements de stock (" + added[pid] + ") sans mise à jour du produit #" + pid);
      else deny("stock_integrity", "Mouvements de stock (" + added[pid] + ") sans mise à jour du stock du produit #" + pid);
    });

    /* ---------- Caisse : dépenses et mouvements jamais modifiés ni supprimés ; corrections tracées ---------- */
    function journalCaisse(name, perm, label) {
      const S = sec(name); if (!S.touched) return;
      const corrigees = new Set(); for (const [, x] of S.old) if (x && x.correctionOf != null) corrigees.add(String(x.correctionOf));
      for (const [k, x] of S.neu) {
        if (S.old.has(k)) continue;
        if (x && x.correctionOf != null) {
          const orig = S.neu.get("id:" + String(x.correctionOf));
          if (!P("caisse.administrer")) deny(name + "_correction", label + " : correction sans la permission " + lib("caisse.administrer"));
          if (!orig || orig.correctionOf != null || n(x.amount) !== -n(orig.amount)) deny(name + "_correction", label + " : la correction doit annuler exactement une opération existante");
          if (corrigees.has(String(x.correctionOf))) deny(name + "_correction", label + " : opération déjà corrigée");
          corrigees.add(String(x.correctionOf));
          if (!motifOk(x.motif)) deny(name + "_correction", label + " : motif de correction obligatoire");
          ev("caisse_correction", { section: name, montant: n(x.amount), origine: x.correctionOf, motif: String(x.motif || "").slice(0, 200) });
          continue;
        }
        if (!any(perm)) deny(name + "_add", label + " sans permission sur la caisse");
        if (!(n(x && x.amount) > 0)) deny(name + "_amount", label + " : montant invalide");
      }
      for (const [k, x] of S.old) { const y = S.neu.get(k); if (!y || !same(x, y)) deny(name + "_change", label + " modifié ou supprimé : interdit pour tous les rôles (correction tracée obligatoire)"); }
    }
    journalCaisse("expenses", ["caisse.creer"], "Dépense");
    journalCaisse("cashMoves", ["ENCASH", "caisse.creer"], "Mouvement de caisse");
    const CS = sec("cashSessions");
    if (CS.touched) {
      for (const [k, s] of CS.neu) {
        const was = CS.old.get(k);
        if (!was) { if (!P("ENCASH")) deny("session_open", "Ouverture de caisse sans la permission " + lib("ENCASH")); }
        else if (!same(was, s)) {
          if (was.closedAt) { if (!P("REOPEN_CASH_SESSION")) deny("session_closed", "Session de caisse clôturée modifiée sans la permission " + lib("REOPEN_CASH_SESSION")); ev("caisse_reouverte", { session: s.id }); }
          else if (s.closedAt) { if (!P("CLOSE_CASH_SESSION")) deny("session_close", "Clôture de caisse sans la permission " + lib("CLOSE_CASH_SESSION")); ev("caisse_cloturee", { session: s.id }); }
          else if (!P("ENCASH")) deny("session_close", "Session de caisse modifiée sans la permission " + lib("ENCASH"));
        }
      }
      for (const [k] of CS.old) if (!CS.neu.has(k)) deny("session_remove", "Session de caisse supprimée : interdit");
    }

    /* ---------- Clients ---------- */
    const C = sec("clients");
    if (C.touched) {
      for (const [k, c] of C.neu) {
        const was = C.old.get(k);
        if (!was) { if (!any(["clients.creer", "commandes.creer", "ENCASH"])) deny("client_add", "Création du client « " + c.name + " » sans permission"); continue; }
        if (CLIENT_CREDIT.some(f => !same(was[f], c[f])) && !P("clients.valider")) deny("client_fin", "Conditions de crédit du client « " + c.name + " » modifiées sans la permission " + lib("clients.valider"));
        if (CLIENT_PRICES.some(f => !same(was[f], c[f])) && !P("MANAGE_PRICES")) deny("client_fin", "Conditions tarifaires du client « " + c.name + " » modifiées sans la permission " + lib("MANAGE_PRICES"));
      }
      for (const [k, c] of C.old) if (!C.neu.has(k) && !P("clients.supprimer")) deny("client_remove", "Suppression du client « " + c.name + " »");
    }

    /* Réception d'un achat sans droit de le modifier : une arrivée de plus, les précédentes gardent leurs quantités */
    function receptionSeule(was, x) {
      if (!P("receptions.creer")) return false;
      if (Object.keys(Object.assign({}, was, x)).some(f => !ACHAT_RECEPTION.includes(f) && !same(was[f], x[f]))) return false;
      const N = mapOf(x.receipts), qte = r => (r.lines || []).map(l => [l.k, l.productId, l.qty]);
      for (const [k, r] of mapOf(was.receipts)) { const y = N.get(k); if (!y || !same(qte(r), qte(y)) || !same(r.void, y.void) || r.date !== y.date || r.by !== y.by) return false; }
      return N.size > mapOf(was.receipts).size;
    }

    /* ---------- Règlements aux fournisseurs : jamais modifiés ni effacés ---------- */
    { const S = sec("purchases"); if (S.touched) for (const [k, p] of S.old) { const a = mapOf(p.pays), q = S.neu.get(k), b = mapOf(q && q.pays); for (const [x, r] of a) if (!b.has(x) || !same(r, b.get(x))) { deny("supplier_pay", "Règlement de l'achat " + (p.num || k) + " modifié ou supprimé : interdit (opération inverse obligatoire)"); break; } } }

    /* ---------- Sections secondaires ---------- */
    Object.keys(SECONDAIRES).forEach(name => {
      const S = sec(name); if (!S.touched) return;
      const [cr, mo, su] = SECONDAIRES[name];
      for (const [k, x] of S.neu) { const was = S.old.get(k); if (!was) { if (!P(cr)) deny(name + "_add", "Création (" + name + ") sans la permission " + lib(cr)); } else if (!same(was, x) && !P(mo) && !(name === "purchases" && receptionSeule(was, x))) deny(name + "_edit", "Modification (" + name + ") sans la permission " + lib(mo)); }
      for (const [k] of S.old) if (!S.neu.has(k) && !P(su)) deny(name + "_remove", "Suppression (" + name + ") sans la permission " + lib(su));
    });

    /* ---------- Utilisateurs, écritures et paramètres (en-tête) ---------- */
    const co = avant.core || {}, cn = apres.core || {};
    if (avant.core && apres.core) {
      const K = { old: mapOf(co.ecritures), neu: mapOf(cn.ecritures) };
      for (const [k, e] of K.neu) { const was = K.old.get(k);
        if (!was) { const cl = e.kind === "cloture"; if (!P(cl ? "comptabilite.valider" : "comptabilite.creer")) deny("entry_add", (cl ? "Clôture comptable" : "Écriture comptable") + " sans la permission " + lib(cl ? "comptabilite.valider" : "comptabilite.creer"));
          const t = (e.lines || []).reduce((a, l) => a + n(l.d) - n(l.c), 0); if (t) deny("entry_balance", "Écriture « " + (e.label || "") + " » déséquilibrée"); continue; }
        if (same(was, e)) continue;
        const rouvre = was.kind === "cloture" && !was.off && e.off && same({ ...e, off: null }, { ...was, off: null });
        if (!rouvre) deny("entry_change", "Écriture comptable modifiée : interdit (écriture inverse obligatoire)"); else if (!isAdm) deny("entry_reopen", "Réouverture d'un mois clos : administrateur"); else if (!motifOk(e.off.motif)) deny("entry_reopen", "Réouverture d'un mois clos : motif obligatoire");
      }
      for (const [k] of K.old) if (!K.neu.has(k)) deny("entry_remove", "Écriture comptable supprimée : interdit (écriture inverse obligatoire)");
      const U = { old: mapOf(co.users), neu: mapOf(cn.users) };
      for (const [k, u] of U.neu) {
        const was = U.old.get(k);
        if (!was) { if (!P("MANAGE_USERS")) deny("user_add", "Création de l'utilisateur « " + u.name + " » sans la permission " + lib("MANAGE_USERS")); continue; }
        const self = actor.userId != null && String(u.id) === String(actor.userId);
        const rightsChanged = USER_RIGHTS.some(f => !same(was[f], u[f])) || !same(was.active, u.active);
        if (self && rightsChanged) {
          // seul cas admis : la copie locale RÉALIGNÉE sur la fiche serveur du compte (synchronisation)
          const vrais = o => Object.keys(isObj(o) ? o : {}).filter(x => o[x]).sort();
          const aligne = (u.role === "admin") === !!actor.admin && u.active !== false
            && (actor.admin || same(vrais(u.perms), vrais(actor.perms))) && same(was.roleId, u.roleId) && same(was.permissions, u.permissions);
          if (!aligne) deny("user_self", "Personne ne peut modifier ses propres habilitations ni son propre statut");
        } else if (USER_RIGHTS.some(f => !same(was[f], u[f])) && !P("MANAGE_ROLES")) deny("user_rights", "Rôle ou droits de « " + u.name + " » modifiés sans la permission " + lib("MANAGE_ROLES"));
        if (!self && USER_ACCESS.some(f => !same(was[f], u[f])) && !P("MANAGE_USERS")) deny("user_rights", "Accès de « " + u.name + " » modifiés sans la permission " + lib("MANAGE_USERS"));
        if (!same(was, u) && !self && !P("MANAGE_USERS")) deny("user_other", "Fiche de « " + u.name + " » modifiée par un autre employé");
        if (!same(was.role, u.role) || !same(was.perms, u.perms)) ev("habilitations_modifiees", { utilisateur: u.id, nom: u.name, role: u.role || "" });
        if (!same(was.active, u.active)) ev(u.active === false ? "employe_desactive" : "employe_reactive", { utilisateur: u.id, nom: u.name });
      }
      for (const [k, u] of U.old) if (!U.neu.has(k)) deny("user_remove", "Suppression de l'utilisateur « " + u.name + " » : interdit (désactiver pour conserver l'historique)");
      const so = isObj(co.settings) ? co.settings : {}, sn = isObj(cn.settings) ? cn.settings : {};
      SETTINGS_SENSITIVE.forEach(f => { if (!same(so[f], sn[f]) && !P("MANAGE_COMPANY_SETTINGS")) deny("settings", "Paramètre « " + f + " » modifié sans la permission " + lib("MANAGE_COMPANY_SETTINGS")); });
      SETTINGS_PRICES.forEach(f => { if (!same(so[f], sn[f]) && !P("MANAGE_PRICES")) deny("settings", "Paramètre « " + f + " » modifié sans la permission " + lib("MANAGE_PRICES")); });
    }
    return { violations: V, evenements: EV };
  }

  const api = { verifier, stable, STOCK_PERMS, USER_SENSITIVE, SETTINGS_SENSITIVE };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.DistriviaPolitique = api;
})(typeof window !== "undefined" ? window : globalThis);
