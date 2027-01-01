/* =====================================================================
   DISTRIVIA — Référentiel standard des habilitations (mission « Référentiel des employés »)
   ---------------------------------------------------------------------
   SOURCE UNIQUE, code pur sans réseau, chargée à l'identique par :
     - les Cloud Functions (functions/employes.js, functions/politique.js) ;
     - l'application Gestion (écran Employés et habilitations, contrôle d'affichage) ;
     - les tests (unitaires, émulateur, navigateur).
   Contenu :
     MODULES     : 23 modules × 8 actions possibles (consulter, créer, modifier, valider, annuler,
                   supprimer, exporter, administrer). Une case vide = action inexistante pour ce module.
                   Certaines cases portent une permission SENSIBLE (clé en majuscules) au lieu d'une
                   permission ordinaire « module.action ».
     SENSIBLES   : les 17 permissions sensibles, jamais actives d'office dans un rôle ordinaire.
     ROLES       : les 15 modèles de rôles d'entreprise (figés) + le profil technique PLATEFORME,
                   séparé, qui n'a aucun droit dans une entreprise cliente.
     ANCIENS     : correspondance avec les 18 droits historiques de Gestion (orders_pay, …), pour que
                   l'existant continue de fonctionner sans second système parallèle.
   L'interface ne fait qu'AFFICHER ces règles : la vérification a lieu sur le serveur.
   ===================================================================== */
(function (root) {
  "use strict";
  const VERSION = 1;
  const ACTIONS = [
    ["consulter", "Consulter"], ["creer", "Créer"], ["modifier", "Modifier"], ["valider", "Valider"],
    ["annuler", "Annuler"], ["supprimer", "Supprimer"], ["exporter", "Exporter"], ["administrer", "Administrer"]
  ];

  /* ---------- permissions sensibles ---------- */
  const SENSIBLES = {
    MANAGE_USERS:              "Gérer les employés (inviter, modifier la fiche, désactiver)",
    MANAGE_ROLES:              "Gérer les rôles et habilitations",
    MANAGE_COMPANY_SETTINGS:   "Modifier les paramètres de l'entreprise",
    MANAGE_PRICES:             "Modifier les prix, tarifs et conditions tarifaires",
    APPROVE_DISCOUNTS:         "Accorder ou valider une remise",
    APPROVE_PURCHASES:         "Valider un achat fournisseur",
    VALIDATE_STOCK_ADJUSTMENT: "Valider un ajustement ou un inventaire de stock",
    AUTHORIZE_NEGATIVE_STOCK:  "Autoriser un stock négatif (exception motivée, décision de Direction)",
    ENCASH:                    "Encaisser un versement",
    REVERSE_PAYMENT:           "Contrepasser un versement (annulation tracée, jamais d'effacement)",
    AUTHORIZE_REFUND:          "Autoriser un remboursement",
    CLOSE_CASH_SESSION:        "Clôturer une session de caisse",
    REOPEN_CASH_SESSION:       "Rouvrir ou corriger une session de caisse clôturée",
    CANCEL_ORDER:              "Annuler une commande",
    VALIDATE_DELIVERY:         "Valider une livraison",
    EXPORT_FINANCIAL_DATA:     "Exporter des données financières",
    VIEW_AUDIT_LOG:            "Consulter le journal d'audit"
  };
  const estSensible = k => Object.prototype.hasOwnProperty.call(SENSIBLES, k);

  /* ---------- modules : action → permission (true = « module.action ») ---------- */
  const T = true;
  const MODULES = [
    ["tableau_de_bord", "Tableau de bord",                { consulter: T, exporter: T }],
    ["utilisateurs",    "Utilisateurs et employés",       { consulter: T, creer: "MANAGE_USERS", modifier: "MANAGE_USERS", annuler: "MANAGE_USERS", exporter: T, administrer: "MANAGE_ROLES" }],
    ["clients",         "Clients et prospects",           { consulter: T, creer: T, modifier: T, valider: T, supprimer: T, exporter: T }],
    ["fournisseurs",    "Fournisseurs",                   { consulter: T, creer: T, modifier: T, supprimer: T, exporter: T }],
    ["produits",        "Produits et catégories",         { consulter: T, creer: T, modifier: T, supprimer: T, exporter: T }],
    ["tarifs",          "Tarifs et remises",              { consulter: T, modifier: "MANAGE_PRICES", valider: "APPROVE_DISCOUNTS", exporter: T }],
    ["devis",           "Devis",                          { consulter: T, creer: T, modifier: T, valider: T, annuler: T, supprimer: T, exporter: T }],
    ["commandes",       "Commandes",                      { consulter: T, creer: T, modifier: T, valider: T, annuler: "CANCEL_ORDER", exporter: T }],
    ["achats",          "Achats et approvisionnements",   { consulter: T, creer: T, modifier: T, valider: "APPROVE_PURCHASES", annuler: T, exporter: T }],
    ["receptions",      "Réceptions",                     { consulter: T, creer: T, valider: T, exporter: T }],
    ["stocks",          "Stocks et inventaires",          { consulter: T, creer: T, valider: "VALIDATE_STOCK_ADJUSTMENT", exporter: T, administrer: "AUTHORIZE_NEGATIVE_STOCK" }],
    ["preparation",     "Préparation des commandes",      { consulter: T, modifier: T, valider: T }],
    ["livraisons",      "Livraisons et retours",          { consulter: T, creer: T, modifier: T, valider: "VALIDATE_DELIVERY", annuler: T, exporter: T }],
    ["encaissements",   "Encaissements",                  { consulter: T, creer: "ENCASH", annuler: "REVERSE_PAYMENT", exporter: "EXPORT_FINANCIAL_DATA" }],
    ["caisse",          "Caisse et dépenses",             { consulter: T, creer: T, valider: "CLOSE_CASH_SESSION", annuler: "REOPEN_CASH_SESSION", exporter: "EXPORT_FINANCIAL_DATA", administrer: T }],
    ["paiements",       "Paiements et remboursements",    { consulter: T, creer: "AUTHORIZE_REFUND", annuler: "REVERSE_PAYMENT", exporter: "EXPORT_FINANCIAL_DATA" }],
    ["avoirs",          "Avoirs clients",                 { consulter: T, creer: T, valider: "AUTHORIZE_REFUND", exporter: "EXPORT_FINANCIAL_DATA" }],
    ["rapports",        "Rapports et statistiques",       { consulter: T, exporter: T }],
    ["comptabilite",    "Comptabilité et rapprochements", { consulter: T, creer: T, valider: T, exporter: "EXPORT_FINANCIAL_DATA" }],
    ["parametres",      "Paramètres de l'entreprise",     { consulter: T, modifier: "MANAGE_COMPANY_SETTINGS", administrer: "MANAGE_COMPANY_SETTINGS" }],
    ["journal_audit",   "Journal d'audit",                { consulter: "VIEW_AUDIT_LOG", exporter: "VIEW_AUDIT_LOG" }],
    ["marketing",       "Marketing et annonces",          { consulter: T, creer: T, modifier: T, supprimer: T, exporter: T }],
    ["rh",              "Ressources humaines",            { consulter: T, creer: T, modifier: T, exporter: T }]
  ];
  const cle = (mod, act) => { const m = MODULES.find(x => x[0] === mod); if (!m || !m[2][act]) return null; return m[2][act] === true ? mod + "." + act : m[2][act]; };
  /** toutes les permissions existantes (ordinaires et sensibles), sans doublon, ordre stable */
  const TOUTES = (() => { const s = []; MODULES.forEach(([m, , a]) => ACTIONS.forEach(([act]) => { const k = cle(m, act); if (k && !s.includes(k)) s.push(k); })); Object.keys(SENSIBLES).forEach(k => { if (!s.includes(k)) s.push(k); }); return s; })();
  const ORDINAIRES = TOUTES.filter(k => !estSensible(k));
  const existe = k => TOUTES.includes(k);
  function libelle(k) {
    if (estSensible(k)) return SENSIBLES[k];
    const [m, a] = String(k).split("."); const mod = MODULES.find(x => x[0] === m); const act = ACTIONS.find(x => x[0] === a);
    return mod && act ? act[1] + " — " + mod[1] : k;
  }

  /* ---------- 15 modèles de rôles d'entreprise ----------
     permissions : actives dès l'attribution du rôle (jamais de permission sensible, sauf pour l'administrateur
                   d'entreprise qui gère, par définition, les employés, les rôles et les paramètres) ;
     sensibles   : RECOMMANDÉES pour la fonction, mais inactives tant qu'un administrateur autorisé ne les a pas
                   attribuées une par une (motif obligatoire, journal d'audit). */
  const lire = mods => mods.map(m => m + ".consulter");
  const R = (cleRole, nom, departement, resp, permissions, sensibles, opts) => Object.assign({ id: cleRole, nom, departement, responsabilite: resp,
    permissions: permissions.filter((k, i, a) => a.indexOf(k) === i), sensibles: sensibles || [] }, opts || {});
  const TOUT_LIRE = MODULES.map(m => cle(m[0], "consulter")).filter(k => k && !estSensible(k));
  const ROLES = [
    // l'administrateur gère, par définition, toute son entreprise : toutes les permissions, SAUF le stock négatif
    // (interdit par défaut à tous les profils, exception attribuée individuellement sur décision de Direction).
    R("administrateur", "Administrateur entreprise", "Direction", "Administration complète de son entreprise",
      TOUTES.filter(k => k !== "AUTHORIZE_NEGATIVE_STOCK"), ["AUTHORIZE_NEGATIVE_STOCK"], { administrateur: true }),
    R("directeur_exploitation", "Directeur d'exploitation", "Direction", "Supervision globale des opérations",
      TOUT_LIRE.concat(["tableau_de_bord.exporter", "rapports.exporter", "commandes.valider", "devis.valider", "achats.creer", "achats.modifier", "receptions.valider",
        "preparation.valider", "livraisons.modifier", "clients.valider", "caisse.administrer", "comptabilite.valider"]),
      ["APPROVE_DISCOUNTS", "APPROVE_PURCHASES", "VALIDATE_STOCK_ADJUSTMENT", "CANCEL_ORDER", "VALIDATE_DELIVERY", "AUTHORIZE_REFUND", "EXPORT_FINANCIAL_DATA", "VIEW_AUDIT_LOG", "REOPEN_CASH_SESSION"]),
    R("responsable_commercial", "Responsable commercial", "Commercial", "Gestion commerciale et supervision des ventes",
      lire(["tableau_de_bord", "clients", "produits", "tarifs", "devis", "commandes", "livraisons", "encaissements", "avoirs", "rapports", "marketing", "stocks"])
        .concat(["clients.creer", "clients.modifier", "clients.valider", "clients.exporter", "devis.creer", "devis.modifier", "devis.valider", "devis.annuler", "devis.supprimer", "devis.exporter",
          "commandes.creer", "commandes.modifier", "commandes.valider", "commandes.exporter", "avoirs.creer", "rapports.exporter", "marketing.creer", "marketing.modifier", "marketing.supprimer"]),
      ["APPROVE_DISCOUNTS", "MANAGE_PRICES", "CANCEL_ORDER"]),
    R("responsable_achats", "Responsable des achats", "Achats", "Gestion des fournisseurs et approvisionnements",
      lire(["tableau_de_bord", "fournisseurs", "produits", "tarifs", "achats", "receptions", "stocks", "rapports"])
        .concat(["fournisseurs.creer", "fournisseurs.modifier", "fournisseurs.exporter", "achats.creer", "achats.modifier", "achats.annuler", "achats.exporter", "produits.creer", "produits.modifier", "receptions.creer"]),
      ["APPROVE_PURCHASES", "MANAGE_PRICES"]),
    R("responsable_stock", "Responsable de stock", "Logistique / entrepôt", "Gestion des stocks et mouvements",
      lire(["tableau_de_bord", "produits", "achats", "receptions", "stocks", "preparation", "livraisons", "rapports"])
        .concat(["stocks.creer", "stocks.exporter", "receptions.creer", "receptions.valider", "receptions.exporter", "preparation.modifier", "preparation.valider", "produits.modifier"]),
      ["VALIDATE_STOCK_ADJUSTMENT"]),
    R("magasinier", "Magasinier", "Logistique / entrepôt", "Réception, rangement et mouvements autorisés",
      lire(["produits", "receptions", "stocks", "preparation"]).concat(["receptions.creer", "stocks.creer", "preparation.modifier"]), []),
    R("preparateur", "Préparateur de commandes", "Logistique / entrepôt", "Préparation et contrôle des commandes",
      lire(["commandes", "produits", "stocks", "preparation"]).concat(["preparation.modifier", "preparation.valider"]), []),
    R("responsable_livraisons", "Responsable des livraisons", "Livraison", "Planification et supervision des livraisons",
      lire(["tableau_de_bord", "commandes", "clients", "preparation", "livraisons", "stocks", "rapports"])
        .concat(["livraisons.creer", "livraisons.modifier", "livraisons.annuler", "livraisons.exporter", "preparation.valider"]),
      ["VALIDATE_DELIVERY"]),
    R("livreur", "Livreur", "Livraison", "Consultation et exécution des livraisons attribuées",
      ["livraisons.consulter", "livraisons.modifier"], ["VALIDATE_DELIVERY"], { perimetre: "livraisons attribuées" }),
    R("responsable_caisse", "Responsable de caisse", "Administratif / finance", "Supervision des caisses et contrôle des opérations",
      lire(["tableau_de_bord", "commandes", "clients", "encaissements", "caisse", "paiements", "avoirs", "rapports"]).concat(["caisse.creer", "caisse.administrer"]),
      ["ENCASH", "CLOSE_CASH_SESSION", "REOPEN_CASH_SESSION", "REVERSE_PAYMENT", "AUTHORIZE_REFUND", "EXPORT_FINANCIAL_DATA"]),
    R("caissier", "Caissier", "Administratif / finance", "Encaissements et opérations de caisse autorisées",
      ["commandes.consulter", "clients.consulter", "encaissements.consulter", "caisse.consulter", "caisse.creer"],
      ["ENCASH", "CLOSE_CASH_SESSION"], { perimetre: "sa propre session de caisse" }),
    R("comptable", "Comptable", "Administratif / finance", "Consultation financière, rapprochements et suivi comptable",
      lire(["tableau_de_bord", "clients", "fournisseurs", "commandes", "achats", "encaissements", "caisse", "paiements", "avoirs", "rapports", "comptabilite"])
        .concat(["comptabilite.creer", "comptabilite.valider", "rapports.exporter"]),
      ["EXPORT_FINANCIAL_DATA", "VIEW_AUDIT_LOG"]),
    R("commercial", "Commercial / Vendeur", "Commercial", "Clients, devis et commandes selon habilitations",
      lire(["clients", "produits", "tarifs", "devis", "commandes", "livraisons"])
        .concat(["clients.creer", "clients.modifier", "devis.creer", "devis.modifier", "devis.valider", "commandes.creer", "commandes.modifier"]),
      ["APPROVE_DISCOUNTS", "ENCASH"]),
    R("service_client", "Agent de service client", "Commercial", "Consultation des commandes et suivi des réclamations autorisées",
      lire(["clients", "commandes", "livraisons", "devis", "avoirs"]).concat(["clients.modifier", "livraisons.annuler"]), []),
    R("auditeur", "Auditeur / Contrôleur", "Direction", "Consultation et contrôle en lecture seule",
      TOUT_LIRE.concat(["rapports.exporter"]), ["VIEW_AUDIT_LOG", "EXPORT_FINANCIAL_DATA"], { lectureSeule: true })
  ];
  /** profil technique de la plateforme : séparé, hors de toute entreprise, aucune permission d'entreprise */
  const PLATEFORME = { id: "plateforme", nom: "Administrateur plateforme DISTRIVIA", permissions: ["PLATFORM_CREATE_TENANT", "PLATFORM_VIEW_TENANTS"], horsEntreprise: true };
  const role = id => ROLES.find(r => r.id === id) || null;

  /* ---------- droits historiques de Gestion ↔ référentiel ---------- */
  const ANCIENS = {
    orders_create:   ["commandes.creer", "devis.creer", "devis.modifier", "devis.valider", "clients.creer"],
    orders_edit:     ["commandes.modifier", "APPROVE_DISCOUNTS", "avoirs.creer"],
    orders_cancel:   ["CANCEL_ORDER"],
    orders_deliver:  ["VALIDATE_DELIVERY", "livraisons.modifier"],
    orders_pay:      ["ENCASH", "CLOSE_CASH_SESSION", "AUTHORIZE_REFUND"],
    payments_cancel: ["REVERSE_PAYMENT"],
    clients_manage:  ["clients.creer", "clients.modifier", "clients.supprimer"],
    clients_edit:    ["clients.modifier", "clients.valider", "MANAGE_PRICES"],
    products_manage: ["produits.creer", "produits.modifier", "produits.supprimer", "MANAGE_PRICES", "VALIDATE_STOCK_ADJUSTMENT", "stocks.creer"],
    stock_receive:   ["receptions.creer", "stocks.creer"],
    cash_view:       ["caisse.consulter", "encaissements.consulter"],
    cash_expense:    ["caisse.creer"],
    suppliers:       ["fournisseurs.creer", "fournisseurs.modifier", "fournisseurs.supprimer", "achats.creer", "achats.modifier", "achats.annuler", "APPROVE_PURCHASES"],
    accounting:      ["comptabilite.consulter"],
    accounting_edit: ["comptabilite.creer", "comptabilite.valider"],
    control:         ["rapports.consulter"],
    logistics:       ["livraisons.creer", "livraisons.modifier", "livraisons.annuler", "preparation.modifier", "preparation.valider"],
    marketing:       ["marketing.consulter", "marketing.creer", "marketing.modifier", "marketing.supprimer"],
    hr:              ["rh.consulter", "rh.creer", "rh.modifier"],
    monitoring:      ["tableau_de_bord.consulter", "rapports.consulter"]
  };
  /** droits historiques actifs → permissions du référentiel */
  function depuisAnciens(perms) {
    const s = new Set(); Object.keys(perms || {}).forEach(k => { if (perms[k] && ANCIENS[k]) ANCIENS[k].forEach(p => s.add(p)); });
    // consultations implicites de l'ancien modèle (tout le personnel voyait les listes)
    ["tableau_de_bord.consulter", "clients.consulter", "produits.consulter", "commandes.consulter", "devis.consulter", "stocks.consulter", "livraisons.consulter"].forEach(p => s.add(p));
    return [...s];
  }
  /** permissions du référentiel → droits historiques (pour l'affichage existant de Gestion et les règles) :
      un droit historique est accordé si sa PREMIÈRE permission correspondante est détenue. */
  function versAnciens(permissions) {
    const s = new Set(permissions || []), o = {};
    Object.keys(ANCIENS).forEach(k => { if (s.has(ANCIENS[k][0])) o[k] = true; });
    if (s.has("caisse.consulter") || s.has("ENCASH")) o.cash_view = true;
    return o;
  }

  /** permissions effectives d'une fiche employé : rôle (+ permissions sensibles attribuées) − retraits individuels.
      fiche : { roleId, permissionsRole?:[], accordees:{CLE:{…}}, retirees:[CLE], actif }
      roleDoc (facultatif) : rôle personnalisé de l'entreprise { permissions:[…] } — sinon modèle standard. */
  function effectives(fiche, roleDoc) {
    if (!fiche || fiche.actif === false || fiche.active === false) return [];
    const base = roleDoc && Array.isArray(roleDoc.permissions) ? roleDoc.permissions : ((role(fiche.roleId) || {}).permissions || []);
    const s = new Set(base.filter(existe));
    Object.keys(fiche.accordees || {}).forEach(k => { if (existe(k)) s.add(k); });
    (fiche.retirees || []).forEach(k => s.delete(k));
    return TOUTES.filter(k => s.has(k));
  }
  /** acteur : { admin?, permissions?:[…], perms?:{ancien:true} } → a-t-il la permission « k » ? */
  function peut(acteur, k) {
    if (!acteur) return false;
    if (Array.isArray(acteur.permissions)) return acteur.permissions.includes(k);
    if (acteur.admin) return role("administrateur").permissions.includes(k);          // ancien administrateur : modèle Administrateur
    return depuisAnciens(acteur.perms).includes(k);
  }

  /** contrôle d'un changement d'habilitations (utilisé par le serveur ; l'interface l'affiche seulement).
      acteur : { uid, permissions:[…], administrateur:bool } ; cible : fiche actuelle (ou null pour une invitation)
      changement : { roleId?, roleDoc?, accorder?:[{cle, motif}], retirer?:[cle], actif?:bool, profil?:{…} }
      → liste de refus [{code, message}] */
  function controlerChangement(acteur, cible, changement, cibleUid) {
    const V = [], deny = (code, message) => V.push({ code, message });
    const a = new Set(acteur.permissions || []);
    const touchesDroits = changement.roleId !== undefined || (changement.accorder || []).length || (changement.retirer || []).length;
    const touchesStatut = changement.actif !== undefined;
    if (cibleUid && acteur.uid === cibleUid && (touchesDroits || touchesStatut)) deny("soi_meme", "Personne ne peut modifier ses propres habilitations ni son propre statut : demandez à un autre administrateur");
    if ((touchesStatut || changement.profil || !cible) && !a.has("MANAGE_USERS")) deny("manage_users", "Permission « " + SENSIBLES.MANAGE_USERS + " » requise");
    if (touchesDroits && !a.has("MANAGE_ROLES")) deny("manage_roles", "Permission « " + SENSIBLES.MANAGE_ROLES + " » requise");
    if (changement.roleId !== undefined) {
      const modele = changement.roleDoc || role(changement.roleId);
      if (!modele) deny("role_inconnu", "Rôle inconnu : " + changement.roleId);
      else {
        if ((modele.administrateur || changement.roleId === "administrateur") && !acteur.administrateur) deny("escalade_admin", "Seul un administrateur d'entreprise peut attribuer le rôle Administrateur");
        const manquantes = (modele.permissions || []).filter(k => !a.has(k));
        if (manquantes.length && !acteur.administrateur) deny("escalade", "Vous ne pouvez pas attribuer des permissions que vous ne détenez pas : " + manquantes.slice(0, 5).map(libelle).join(", ") + (manquantes.length > 5 ? "…" : ""));
      }
    }
    (changement.accorder || []).forEach(g => {
      if (!existe(g.cle)) return deny("permission_inconnue", "Permission inconnue : " + g.cle);
      // on n'attribue que ce que l'on détient ; seule exception : l'administrateur d'entreprise peut attribuer
      // une permission sensible qu'il ne détient pas d'office (stock négatif), sur décision motivée et tracée
      if (!a.has(g.cle) && !(acteur.administrateur && estSensible(g.cle))) deny("escalade", "Vous ne détenez pas la permission « " + libelle(g.cle) + " » : vous ne pouvez pas l'attribuer");
      if (estSensible(g.cle) && String(g.motif || "").trim().length < 5) deny("motif", "Motif obligatoire (5 caractères minimum) pour attribuer « " + libelle(g.cle) + " »");
    });
    (changement.retirer || []).forEach(k => { if (!existe(k)) deny("permission_inconnue", "Permission inconnue : " + k); });
    return V;
  }

  /** contrôle d'un rôle personnalisé (duplication d'un modèle) */
  function controlerRole(acteur, roleDoc) {
    const V = [], a = new Set(acteur.permissions || []);
    if (!a.has("MANAGE_ROLES")) V.push({ code: "manage_roles", message: "Permission « " + SENSIBLES.MANAGE_ROLES + " » requise" });
    if (!roleDoc || !String(roleDoc.nom || "").trim()) V.push({ code: "nom", message: "Nom du rôle requis" });
    const perms = (roleDoc && roleDoc.permissions) || [];
    perms.forEach(k => { if (!existe(k)) V.push({ code: "permission_inconnue", message: "Permission inconnue : " + k }); });
    if (perms.some(estSensible)) V.push({ code: "sensible_dans_role", message: "Un rôle personnalisé ne contient jamais de permission sensible : attribuez-les individuellement" });
    const manquantes = perms.filter(k => !a.has(k));
    if (manquantes.length && !acteur.administrateur) V.push({ code: "escalade", message: "Permissions non détenues : " + manquantes.slice(0, 5).map(libelle).join(", ") });
    return V;
  }

  /** contrôles de cohérence du référentiel lui-même (exécutés par les tests) */
  function coherence() {
    const E = [];
    if (ROLES.length !== 15) E.push("15 rôles attendus, " + ROLES.length + " trouvés");
    if (Object.keys(SENSIBLES).length !== 17) E.push("17 permissions sensibles attendues");
    ROLES.forEach(r => {
      r.permissions.forEach(k => { if (!existe(k)) E.push(r.id + " : permission inconnue " + k); });
      r.sensibles.forEach(k => { if (!estSensible(k)) E.push(r.id + " : « " + k + " » n'est pas sensible"); });
      if (!r.administrateur) r.permissions.forEach(k => { if (estSensible(k)) E.push(r.id + " : permission sensible active d'office " + k); });
      if (r.permissions.includes("AUTHORIZE_NEGATIVE_STOCK")) E.push(r.id + " : stock négatif autorisé d'office");
      if (r.lectureSeule) r.permissions.forEach(k => { if (!/\.(consulter|exporter)$/.test(k)) E.push(r.id + " : lecture seule mais « " + k + " »"); });
    });
    return E;
  }

  const api = { VERSION, ACTIONS, MODULES, SENSIBLES, ROLES, PLATEFORME, ANCIENS, TOUTES, ORDINAIRES,
    cle, existe, estSensible, libelle, role, effectives, peut, depuisAnciens, versAnciens, controlerChangement, controlerRole, coherence };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.DistriviaHabilitations = api;
})(typeof window !== "undefined" ? window : globalThis);
