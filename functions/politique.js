/* =====================================================================
   DISTRIVIA — Politique serveur des opérations sensibles (Mission P0, sécurisation)
   ---------------------------------------------------------------------
   Code PUR, sans accès réseau : compare l'état AVANT (lu sur le serveur) et l'état APRÈS (proposé par
   l'application) des seules parties modifiées, et liste les violations. Utilisé à l'identique par :
     - la Cloud Function erpCommit (functions/index.js), seul chemin d'écriture de la base Gestion ;
     - le simulateur Firebase des campagnes de tests (tests/fakefb.js).
   Les droits viennent de la fiche serveur du compte (staff/{uid} ou tenants/{t}/members/{uid}),
   jamais de la base Gestion.
   ===================================================================== */
(function (root) {
  "use strict";
  const STOCK_PERMS = ["orders_deliver", "stock_receive", "products_manage", "orders_pay", "orders_edit", "orders_cancel", "logistics", "orders_create"];
  const USER_SENSITIVE = ["role", "perms", "active", "login", "authUid", "authEmail", "salt", "hash"];
  const SETTINGS_SENSITIVE = ["tvaRate", "tvaEnabled", "pricesTTC", "priceTiers", "loyaltyEnabled", "loyaltyRate", "loyaltyPer", "ninea", "rccm", "stockMovesInit", "creditPolicy"];
  const ORDER_EDIT = ["lines", "clientId", "payMode", "dueDate", "tvaApplicable", "discount", "remise"];
  const CLIENT_FIN = ["creditLimit", "remise", "tier", "customPrices", "payTerms"];
  const PRODUCT_MANAGED = ["name", "family", "price", "cost", "alert", "min", "unit", "img"];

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

  /** actor : { admin, perms:{}, userId, name } ; avant / apres : { core:{…} | null, sections:{ nom:[…] } } (sections touchées seulement)
      options : { initial:bool } — retourne { violations:[{code, message}] } */
  function verifier(avant, apres, actor, options) {
    options = options || {};
    const V = [], EV = [];                      // EV : opérations sensibles effectuées (journal serveur immuable)
    const ev = (type, o) => { if (EV.length < 200) EV.push(Object.assign({ type }, o)); };
    const has = p => !!actor.admin || !!(actor.perms && actor.perms[p]);
    const any = ps => !!actor.admin || ps.some(p => actor.perms && actor.perms[p]);
    const deny = (code, message) => V.push({ code, message });

    if (options.initial) {
      if (!actor.admin) deny("initial", "Création ou migration de la base : réservée à un administrateur");
      return { violations: V, evenements: [{ type: "creation_base" }] };
    }
    const A = avant.sections || {}, B = apres.sections || {};
    const sec = name => ({ old: mapOf(A[name]), neu: mapOf(B[name]), touched: (name in A) || (name in B) });

    /* ---------- Commandes et versements ---------- */
    const O = sec("orders");
    if (O.touched) {
      for (const [k, o] of O.neu) {
        const p = O.old.get(k);
        const num = (o && o.num) || k;
        if (!p) {
          if (!any(["orders_create", "orders_pay"])) deny("order_create", "Création de la commande " + num + " sans le droit « Créer des commandes »");
          if ((o.payments || []).length && !has("orders_pay")) deny("pay_add", "Versement sur " + num + " sans le droit « Encaisser »");
          (o.payments || []).forEach(pay => ev("versement_ajoute", { commande: num, montant: n(pay.amount), moyen: pay.method || "", id: pay.id }));
          if (o.delivered && !(has("orders_deliver") || (o.channel === "comptoir" && has("orders_pay")))) deny("deliver", "Commande " + num + " créée livrée sans le droit « Livrer »");
          if (o.status === "cancelled" && (o.payments || []).length) deny("pay_cancelled", "Versement sur la commande annulée " + num);
          checkPayments(o, [], num);
          continue;
        }
        // versements : ajout = droit Encaisser ; retrait ou modification = administrateur (contrepassation au lot 1)
        const pOld = mapOf(p.payments), pNew = mapOf(o.payments);
        for (const [pk, pay] of pNew) {
          const was = pOld.get(pk);
          if (!was) {
            if (!has("orders_pay")) deny("pay_add", "Versement de " + n(pay.amount) + " F sur " + num + " sans le droit « Encaisser »");
            if (o.status === "cancelled" || p.status === "cancelled") deny("pay_cancelled", "Versement ajouté sur la commande annulée " + num);
            ev("versement_ajoute", { commande: num, montant: n(pay.amount), moyen: pay.method || "", id: pay.id });
          } else if (!same(was, pay)) { if (!actor.admin) deny("pay_change", "Versement modifié sur " + num + " : réservé à un administrateur");
            ev("versement_modifie", { commande: num, avant: n(was.amount), apres: n(pay.amount), id: pay.id }); }
        }
        for (const [pk, pay] of pOld) if (!pNew.has(pk)) {
          if (!(actor.admin || has("payments_cancel"))) deny("pay_remove", "Suppression d'un versement de " + n(pay.amount) + " F sur " + num + " : droit spécifique requis");
          ev("versement_retire", { commande: num, montant: n(pay.amount), moyen: pay.method || "", date: pay.date || "", id: pay.id });
        }
        checkPayments(o, [...pOld.keys()], num);
        // annulation / réouverture
        if (o.status === "cancelled" && p.status !== "cancelled") { if (!has("orders_cancel")) deny("cancel", "Annulation de " + num + " sans le droit « Annuler »"); ev("commande_annulee", { commande: num }); }
        if (p.status === "cancelled" && o.status !== "cancelled" && !actor.admin) deny("reopen", "Réouverture de la commande annulée " + num + " : administrateur");
        // livraison
        if (!p.delivered && o.delivered) { if (!has("orders_deliver")) deny("deliver", "Livraison de " + num + " sans le droit « Livrer »"); ev("commande_livree", { commande: num }); }
        if (p.delivered && !o.delivered && !(actor.admin || (o.status === "cancelled" && has("orders_cancel")))) deny("undeliver", "Livraison de " + num + " annulée hors annulation de commande");
        // contenu et montants
        if (ORDER_EDIT.some(f => !same(p[f], o[f])) && !has("orders_edit")) deny("order_edit", "Modification de " + num + " sans le droit « Modifier les commandes »");
        const rOld = mapOf(p.returns), rNew = mapOf(o.returns);
        for (const [rk] of rNew) if (!rOld.has(rk) && !has("orders_edit")) deny("return_add", "Retour / avoir sur " + num + " sans le droit « Modifier les commandes »");
        for (const [rk, r] of rOld) if (!rNew.has(rk) || !same(r, rNew.get(rk))) { if (!actor.admin) deny("return_change", "Retour / avoir de " + num + " modifié ou supprimé : administrateur"); }
      }
      for (const [k, p] of O.old) if (!O.neu.has(k)) { if (!actor.admin) deny("order_remove", "Suppression de la commande " + (p.num || k) + " : administrateur (archivage)"); ev("commande_retiree", { commande: p.num || k, versements: (p.payments || []).reduce((a, x) => a + n(x.amount), 0) }); }
    }
    function checkPayments(o, oldKeys, num) {
      (o.payments || []).forEach(pay => {
        if (oldKeys.includes(keyOf(pay))) return;
        const a = +pay.amount;
        if (!(a > 0) || !Number.isInteger(a)) deny("pay_amount", "Versement invalide (" + pay.amount + ") sur " + num);
      });
    }

    /* ---------- Stock : stock = stock précédent + mouvements ajoutés ; jamais négatif ---------- */
    const P = sec("products"), M = sec("stockMoves");
    const added = {};
    // commandes déjà livrées SUR LE SERVEUR : aucune nouvelle sortie de stock « vente » ou « comptoir » à leur nom
    const deliveredBefore = new Set(); for (const [, o] of O.old) if (o && o.delivered && o.num) deliveredBefore.add(String(o.num));
    if (M.touched) {
      for (const [k, m] of M.neu) {
        const was = M.old.get(k);
        if (!was) {
          if (m.type === "ouverture") { if (!actor.admin) deny("move_open", "Solde d'ouverture de stock : administrateur"); continue; }
          if (!any(STOCK_PERMS)) deny("move_add", "Mouvement de stock sans droit sur le stock");
          if (n(m.qty) < 0 && (m.type === "vente" || m.type === "comptoir") && deliveredBefore.has(String(m.ref)))
            deny("double_delivery", "La commande " + m.ref + " est déjà livrée : nouvelle sortie de stock refusée (double livraison)");
          const pid = String(m.productId); added[pid] = (added[pid] || 0) + n(m.qty);
        } else if (!same(was, m)) deny("move_change", "Mouvement de stock modifié : interdit (correction par un nouveau mouvement)");
      }
      for (const [k] of M.old) if (!M.neu.has(k)) deny("move_remove", "Mouvement de stock supprimé : interdit (correction par un nouveau mouvement)");
    }
    const stockCtx = apres.produitsContexte || {};           // stock actuel des produits non soumis (lu par le serveur)
    const checked = new Set();
    if (P.touched) {
      for (const [k, pr] of P.neu) {
        const was = P.old.get(k), pid = String(pr.id);
        checked.add(pid);
        if (!was) { if (!any(["products_manage"])) deny("product_add", "Création du produit « " + pr.name + " » sans le droit « Gérer les produits »"); }
        else if (PRODUCT_MANAGED.some(f => !same(was[f], pr[f])) && !has("products_manage")) deny("product_edit", "Modification du produit « " + pr.name + " » sans le droit « Gérer les produits »");
        const before = was ? n(was.stock) : 0, after = n(pr.stock);
        if (after < 0) deny("stock_negative", "Stock négatif pour « " + pr.name + " » (" + after + ")");
        if (after - before !== (added[pid] || 0)) deny("stock_integrity", "Stock de « " + pr.name + " » : " + before + " → " + after + " sans les mouvements correspondants (" + (added[pid] || 0) + ")");
      }
      for (const [k, pr] of P.old) if (!P.neu.has(k) && !has("products_manage")) deny("product_remove", "Suppression du produit « " + pr.name + " »");
    }
    Object.keys(added).forEach(pid => {
      if (checked.has(pid) || !added[pid]) return;
      if (!(pid in stockCtx)) deny("stock_integrity", "Mouvements de stock (" + added[pid] + ") sans mise à jour du produit #" + pid);
      else deny("stock_integrity", "Mouvements de stock (" + added[pid] + ") sans mise à jour du stock du produit #" + pid);
    });

    /* ---------- Caisse ---------- */
    const E = sec("expenses");
    if (E.touched) {
      for (const [k] of E.neu) if (!E.old.has(k) && !has("cash_expense")) deny("expense_add", "Sortie de caisse sans le droit « Dépenses »");
      for (const [k, e] of E.old) { const x = E.neu.get(k); if ((!x || !same(x, e)) && !actor.admin) deny("expense_change", "Dépense modifiée ou supprimée : administrateur"); }
    }
    const CM = sec("cashMoves");
    if (CM.touched) {
      for (const [k] of CM.neu) if (!CM.old.has(k) && !any(["orders_pay", "cash_expense"])) deny("cashmove_add", "Mouvement de caisse sans droit sur la caisse");
      for (const [k, m] of CM.old) { const x = CM.neu.get(k); if ((!x || !same(x, m)) && !actor.admin) deny("cashmove_change", "Mouvement de caisse modifié ou supprimé : administrateur"); }
    }
    const CS = sec("cashSessions");
    if (CS.touched) {
      for (const [k, s] of CS.neu) {
        const was = CS.old.get(k);
        if (!was) { if (!has("orders_pay")) deny("session_open", "Ouverture de caisse sans le droit « Encaisser »"); }
        else if (!same(was, s)) {
          if (was.closedAt) { if (!actor.admin) deny("session_closed", "Session de caisse clôturée modifiée : administrateur"); }
          else if (!has("orders_pay")) deny("session_close", "Clôture de caisse sans le droit « Encaisser »");
        }
      }
      for (const [k] of CS.old) if (!CS.neu.has(k) && !actor.admin) deny("session_remove", "Session de caisse supprimée : administrateur");
    }

    /* ---------- Clients : conditions financières ---------- */
    const C = sec("clients");
    if (C.touched) {
      for (const [k, c] of C.neu) {
        const was = C.old.get(k);
        if (!was) { if (!any(["clients_manage", "orders_create", "orders_pay"])) deny("client_add", "Création du client « " + c.name + " » sans droit"); }
        else if (CLIENT_FIN.some(f => !same(was[f], c[f])) && !has("clients_edit")) deny("client_fin", "Conditions financières du client « " + c.name + " » modifiées sans le droit « Modifier les clients »");
      }
      for (const [k, c] of C.old) if (!C.neu.has(k) && !has("clients_manage")) deny("client_remove", "Suppression du client « " + c.name + " »");
    }

    /* ---------- Utilisateurs et paramètres (en-tête) ---------- */
    const co = avant.core || {}, cn = apres.core || {};
    if (avant.core && apres.core) {
      const U = { old: mapOf(co.users), neu: mapOf(cn.users) };
      for (const [k, u] of U.neu) {
        const was = U.old.get(k);
        if (!was) { if (!actor.admin) deny("user_add", "Création de l'utilisateur « " + u.name + " » : administrateur"); continue; }
        if (USER_SENSITIVE.some(f => !same(was[f], u[f])) && !actor.admin) deny("user_rights", "Rôle, droits ou accès de « " + u.name + " » modifiés : administrateur");
        else if (!same(was, u) && !actor.admin && String(u.id) !== String(actor.userId)) deny("user_other", "Fiche de « " + u.name + " » modifiée par un autre employé");
      }
      for (const [k, u] of U.old) if (!U.neu.has(k) && !actor.admin) deny("user_remove", "Suppression de l'utilisateur « " + u.name + " » : administrateur");
      const so = isObj(co.settings) ? co.settings : {}, sn = isObj(cn.settings) ? cn.settings : {};
      SETTINGS_SENSITIVE.forEach(f => { if (!same(so[f], sn[f]) && !actor.admin) deny("settings", "Paramètre « " + f + " » modifié : administrateur"); });
    }
    return { violations: V, evenements: EV };
  }

  const api = { verifier, stable, STOCK_PERMS, USER_SENSITIVE, SETTINGS_SENSITIVE };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.DistriviaPolitique = api;
})(typeof window !== "undefined" ? window : globalThis);
