"""Lance toute la suite de tests DISTRIVIA (Gestion + Portail + Workspace) dans un vrai navigateur.

Prérequis : les trois dépôts côte à côte (distrivia-gestion, distrivia-portail, distrivia-workspace),
Python 3 + playwright, et `npm install` dans ce dossier (bibliothèques servies localement).
Firebase est simulé (fakefb.js) : aucune donnée réelle n'est lue ni modifiée.

    python3 tests/run_all.py            # tout
    python3 tests/run_all.py t17_alerts # une campagne
Code de sortie non nul au moindre échec.
"""
import os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SUITE = [
    ("t1_smoke",   "Gestion : 22 onglets, ordinateur et mobile"),
    ("t6_smoke2",  "Workspace et Portail : toutes les vues"),
    ("t10_phase0", "Phase 0 : archivage, double encaissement, devis, clé par nom"),
    ("t11_phase1", "Phase 1 : connexion sécurisée, comptes, e-mail confirmé"),
    ("t13_v2",     "Base découpée : migration, croissance, concurrence, suivi"),
    ("t14_race",   "Concurrence entre deux postes"),
    ("t70_lire_nouveautes", "Base au gros volume : seuls les blocs récents sont lus, fusions, suppressions, copies refusées, sans réseau, opérations au hasard sur trois écrans"),
    ("t71_photos", "Photos des produits rangées à part : anciennes photos, réseau coupé, refus, Portail, fichier vers la vraie base"),
    ("t72_anciennes_operations", "Anciennes opérations rangées en gros blocs : mêmes écrans et mêmes calculs, deux postes, ancienne version, Workspace, opérations au hasard"),
    ("t73_listes_longues", "Listes très longues : lignes écrites à la demande, tri, recherche et boutons sur toute la liste, téléphone"),
    ("t74_publication_portail", "Dossiers et suivis publiés pour le Portail : liste commune à tous les appareils, refus isolé, gros dossier"),
    ("t75_ecoute_recente", "Demandes du site et tâches : seules les récentes et celles à traiter sont relues, listes entières, opérations au hasard"),
    ("t76_lots", "Lots et péremption : réception, premier périmé premier sorti, préparation, remise, caisse, retours, inventaire, blocage et rappel, alertes, deux postes, téléphone"),
    ("t76_envoi_apres_hors_ligne", "Base de plus de 1 Mo ouverte sans réseau : la vente part toute seule au retour du réseau, une seule fois"),
    ("t78_documents", "Documents exportés : PDF, Excel et impressions de Gestion et du Portail, marges, totaux, montants en lettres, noms protégés"),
    ("t15_tables", "Tableaux : tri et pagination"),
    ("t16_phase3", "Phase 3 : stock, entrepôts, hors ligne, adresses, décisions"),
    ("t17_alerts", "Phase 4 : alertes intelligentes"),
    ("t18_sessions", "Sessions séparées entre applications, reprise des saisies"),
    ("t19_theme",  "Thème sombre et contraste WCAG AA (Gestion, Portail)"),
    ("t20_preprod", "Pré-production : base de test isolée"),
    ("t21_design", "Design System : 3 applications, menu, en-tête, contraste Workspace"),
    ("t22_logistics", "Logistique : historique des livraisons, réceptions, barre du haut, logo fixe"),
    ("t23_workflows", "Workflows inter-modules de bout en bout (vente, retour, avoir, stock, compta)"),
    ("t24_exports_filters", "Exports réels, filtres, import contrôlé, suppressions protégées"),
    ("t25_records", "Fiches détaillées, limite de crédit, notes, historique, recherche multicritère"),
    ("t26_portal_client", "Espace client : tableau de bord, finances, paiements déclarés, notifications, favoris, cloisonnement"),
    ("t27_corporate", "Norme corporate : polices, boutons, champs, tableaux, titres mesurés sur toutes les vues (ordinateur, mobile)"),
    ("t31_sauvegarde", "Lot 0 : sauvegarde complète en lecture seule, restauration vérifiée, refus de la production"),
    ("t32_droits", "Lot 0 : rôle et droits fixés par la fiche serveur (un employé ne peut pas se faire administrateur)"),
    ("t33_rapprochement", "Lot 0 : rapprochement historique en lecture seule, anomalies retrouvées et chiffrées"),
    ("t34_deploiement", "Mise en service progressive : Gestion avant la fonction serveur, sans perte ni contournement"),
    ("t35_employes", "Employés et habilitations : invitation, rôles, permissions sensibles, désactivation, ordinateur/tablette/mobile"),
    ("t36_employes_historique", "Employés sans serveur des habilitations : renvoi vers l'accès historique, passage en administrateur"),
    ("t37_kpi_controle", "Bloc KPI du Contrôle de gestion : calculs inchangés, formatage, hiérarchie, couleurs, 390/768/1024/1440 px"),
    ("t38_espaces", "Rapports, Monitoring, Contrôle, Marketing : compositions distinctes, aucun débordement, identifiants conservés, base intacte, 390/768/1024/1440 px"),
    ("t39_panier", "Panier client du Portail : quantités, calculs, stock, erreurs, envoi sans doublon, cloisonnement, 390/768/1024/1440 px"),
    ("t48_fiche_recherche", "P1-5 : fiche produit et recherche du Portail — publication sans donnée interne, 30 recherches types, quantités, liens, panier sans compte, tarif client, 390/768/1024/1440 px"),
    ("t53_portail_habillage", "Habillage du Portail : illustrations, conditionnement sans invention, ajout sur place, rappel du panier, contact transmis, 360 à 1440 px"),
    ("t40_workspace_prive", "Workspace : messages privés par requêtes ciblées, brouillons invisibles, sondages, aucune auto-approbation"),
    ("t41_argent_stock", "Lot 2 : annulation payée (avoir/remboursement), encaissements simultanés, justificatif unique, commande payée modifiée, livraison sur deux postes, stock cumulé"),
    ("t42_livraison", "P1-1 : cycle de livraison (préparée, en livraison, partielle, échec, report, livrée), livreur, Portail, annulation et modification, deux postes"),
    ("t43_calcul_partage", "P1-2 : un seul calcul — jeu de contrôle identique au franc près dans Gestion (tableau de bord, rapports, clôture, objectifs, contrôle, clients) et Workspace"),
    ("t44_workspace_gestion", "P1-3 : note de frais du Workspace remboursée à la Caisse (une fois), livraisons lues dans Gestion en direct, relances reliées aux clients"),
    ("t47_codes_barres", "Codes-barres : caméra (vraie image), lecteur USB/Bluetooth, réception, contrôle d'achat, inventaire, préparation, caisse, codes internes, étiquettes"),
    ("t60_achats", "Achats : frais répartis par produit, réception en plusieurs fois, coût rendu, frais tardifs, clôture, comptabilité sans double compte, deux postes, droits, téléphone"),
    ("t63_marges_hors_tva", "Marges hors TVA : même marge sur tous les écrans, exports, clôture et assistant, commande dispensée, TVA désactivée, vente à perte"),
    ("t62_previsions", "Prévoir les achats : ventes par jour, délais, achats en route, fêtes, arrêt des usines, quantité et date limite, historique mince, réglages, préparation d'un achat, droits, téléphone"),
    ("t53_unites_colis", "Unités et colis : pièce, paquet, carton, prix selon la quantité, changement d'unité, anciennes commandes identiques, Portail, téléphone"),
    ("t55_preparation_preuve", "Chantier 10 : préparation guidée (ordre des emplacements, scan, manque, reprise), tournée du livreur, signature et photo hors de la base commune, sans réseau, preuve modifiée signalée, droits, téléphone"),
    ("t58_creation_ventes", "Création de commandes et devis : client, recherche, quantités, stock, brouillon, modification et reprise d'un devis, droits, téléphone"),
    ("t61_terrain", "Terrain : ouvrir et vendre sans réseau, reprise après fermeture, envoi au retour du réseau sans perte ni doublon, stock pris entre-temps, accès retiré, téléphone"),
    ("t57_promos_web", "Promotions : le client du Portail paie le prix affiché (remise, prix négocié, prix par quantité, promotion arrêtée ou expirée, devis), écart signalé"),
    ("t79_comptabilite", "Comptabilité et factures : bilan toujours équilibré (calculs à la main et opérations au hasard), TVA et crédit reporté, règlements fournisseurs, écritures ajoutées, clôture figée, factures et avoirs numérotés, deux postes, hors réseau, droits, téléphone"),
    ("t80_stock_vivant", "Stock vivant : places, confiance, tournée à l'aveugle, enquête sur les écarts, rangement, question pendant la préparation, deux postes, opérations au hasard, 60 000 mouvements"),
    ("t81_stock_client", "Stock du client sur le Portail : calculs, comptage, paniers, alertes, agenda, deux appareils, sans réseau, cloisonnement, quatre langues, 360 à 1440 px"),
    ("t82_stock_outils", "Stock vivant, la suite : places à regarnir, vraies places pendant la préparation, étiquettes et scan, feuille de comptage, Excel par place, bilan"),
    ("t82_besoins_clients", "Suite de Mon stock : panier dans un budget ou jusqu'à une date, bilan du client, besoins partagés avec accord et leur écran dans Gestion"),
    ("t83_liste", "Ma liste sur le Portail : dictée, collée ou écrite, quatre langues et wolof, doutes jamais ajoutés seuls, choix retenus, voix, partage depuis WhatsApp, 360 à 1440 px"),
    ("t77_billetage", "Billetage de caisse en direct : billets reçus et rendus, dépense, banque, échange, comptage, deux postes, clôture, arrêté PDF, fonds repris, droits, téléphone"),
    ("t59_paiement_partiel", "Paiement partiel : jamais plus que le montant remis, à la Caisse et au comptoir, reste dû identique sur le Portail et le Workspace"),
    ("t55_formats_portail", "Portail : choix pièce, paquet, carton et prix par quantité, mêmes prix que Gestion au franc près, stock commun, commande, devis, renouvellement"),
    ("t46_tableau_droits", "Tableau de bord, accueil mobile et alertes de Gestion : chiffres selon les droits (5 profils)"),
    ("t45_droits_workspace", "P1-7 : droits par module dans le Workspace (7 profils), données filtrées en mémoire, retrait et ajout de droit sans reconnexion"),
    ("t49_couts_marges", "Coûts, marges et valeur du stock selon les droits : produits, fiches produit et client, logistique, recherche, négociations"),
    ("t50_assistant", "Assistant Claude : administrateur seulement (Gestion, Workspace, mobile), lecture seule, chiffres identiques, aucune coordonnée transmise, erreurs"),
    ("t51_assistant_integre", "Assistant intégré sans IA : administrateur seulement, point du jour, chiffres identiques à l'application, relances, aucune requête ni écriture, ordinateur et mobile"),
    ("t58_navigation", "Navigation de Gestion : retour à l'écran précédent (application, navigateur, téléphone), position et tri retrouvés, fenêtres fermées d'abord, saisie protégée, fiches et listes sur téléphone"),
    ("t56_ouverture_portail_workspace", "Ouverture du Portail et du Workspace : bibliothèque, session, droits, base ou serveur muet ; jamais d'attente sans fin, personne n'est déconnecté"),
    ("t59_profil", "Mon profil : déconnexion, coordonnées, photo, activité, écran d'ouverture, mot de passe, droits, téléphone"),
    ("t60_planning", "Planning d'équipe du Workspace : personne par jour, déplacement et annulation, alerte d'absence, droits, rappels privés, mois, téléphone"),
    ("t54_ouverture", "Ouverture de Gestion : bibliothèque, session, fiche ou base muette, service worker ; jamais d'attente sans fin, saisies conservées"),
    ("t52_messagerie", "Messagerie du Workspace : dossiers, retour dans le temps, phrase vers tâche, lecture partagée, hors connexion, programmé, droits, privé, téléphone"),
    ("t53_taches_auto", "Tâches automatiques du Workspace : retards, stock, clients, fermeture seule, aucun doublon entre appareils, base périmée, droits, réglages, téléphone"),
    ("t58_projets_gestion", "Projets dans Gestion : mêmes projets que le Workspace, liens avec commandes et clients, droits, historique, hors connexion, téléphone"),
    ("t57_projets_rappels", "Projets, rappels et historique du Workspace : modèles, avancement, phrases, répétition, vie privée, journal réservé à l'administrateur, droits, téléphone"),
    ("t85_point_equipe", "Workspace : point d'équipe, mot du matin, réunion suivie en direct sur plusieurs écrans, blocage confié, compte rendu, droits, téléphone"),
    ("t62_tout_retrouver", "Tout retrouver dans le Workspace : fautes, sons, numéros, phrases, droits, actions, clavier ; nouveautés depuis la dernière visite, sur un ou deux appareils ; téléphone, contraste"),
    ("t60_espace_client", "Espace client du Portail : suivi des livraisons, page d'une commande, reste dû, signalement, données publiées limitées, cloisonnement, langues, téléphone"),
    ("t67_pannes", "Alerte en cas de panne : vraies erreurs provoquées dans les trois applications, rapport sans donnée personnelle, suivi par la direction"),
    ("t64_bases", "Base réelle et base d'essais : comptes, données, saisies en attente, paniers et liens séparés dans les trois applications, reprise du catalogue, téléphone"),
    ("t55_design_workspace", "Design du Workspace : accueil, menu, contrastes, aucun débordement, navigation sur téléphone"),
    ("t86_devis_suivis", "Devis suivis : relances, contacts, devis perdus et motifs, devis expiré, demande d'ajustement ou de mise à jour depuis le Portail, réponse, commande unique, bilan, droits, téléphone"),
    ("t88_fidelite_factures", "Fidélité et factures : points gagnés, utilisés comme remise, rendus par un retour ou une annulation, demandés depuis le Portail et au comptoir ; factures et avoirs téléchargés par le client, identiques à Gestion"),
    ("t87_tournees", "Tournées : zones et jours de passage, journée préparée, ordre des arrêts et habitude, itinéraire, feuille de route, argent à rapporter, clôture, dates annoncées sur le Portail"),
    ("t86_journee", "Journée complète sur les 3 applications : commande du Portail, achat, deux livraisons, trois paiements, comptoir, retours, mêmes chiffres sur tous les écrans"),
    ("t84_pilotage", "Pilotage : argent à 90 jours, décisions chiffrées, meilleur plan, gain réel par client et zone, prévu puis constaté, droits, deux postes, 20 000 commandes, téléphone"),
    ("t90_commande_groupee", "Commandes groupées de quartier : créer, partager, rejoindre, modifier, quitter, paliers et prix le plus bas, clôture, groupe incomplet, changement pendant la lecture, coupure en route, annulation, tournée, 4 langues, téléphone"),
    ("t91_camion_direct", "Camion suivi en direct : partage par le livreur, heures d'arrivée, ce que voit chaque client, point de livraison, réseau coupé, page rouverte, positions effacées, écran de l'équipe, 4 langues, téléphone"),
    ("t89_design_2027", "Design 2027, trois applications : décor commun, chiffres reliés aux commandes, annuaire, podium, écrans vides, décor absent, mouvements réduits, 360 à 1440 px"),
]
# Campagne d'audit (Mission P0) : reproduit les anomalies connues. Ses échecs sont ATTENDUS tant que les lots
# correctifs ne sont pas faits ; elle n'est donc pas dans la suite bloquante. Lancer : python3 tests/t30_audit_probe.py
AUDIT = [("t30_audit_probe", "Audit P0 : reproduction des anomalies (échecs attendus avant correction)")]

def run(name):
    t0 = time.time()
    p = subprocess.run([sys.executable, "-I", os.path.join(HERE, name + ".py")], capture_output=True, text=True, timeout=1500)
    out = p.stdout + p.stderr
    fails = [l for l in out.splitlines() if l.startswith("FAIL")]
    m = re.search(r"échecs:\s*(\d+)", out)
    crashed = p.returncode != 0 or "Traceback" in out
    bad = bool(fails) or crashed or (m and int(m.group(1)) > 0)
    ok_count = len([l for l in out.splitlines() if l.startswith("OK")])
    return bad, ok_count, fails, out, time.time() - t0

def main():
    only = sys.argv[1:]
    failed = 0
    for name, label in SUITE:
        if only and name not in only:
            continue
        bad, n, fails, out, dt = run(name)
        print(f"{'ÉCHEC' if bad else 'OK   '} {name:<11} {label} — {n} vérifications réussies ({dt:.0f} s)")
        if bad:
            failed += 1
            for l in fails[:10]:
                print("       ", l)
            if "Traceback" in out:
                print("\n".join("        " + l for l in [x for x in out[out.index("Traceback"):].splitlines() if '"GET /' not in x][:30]))
    print(f"\n{'Tout est vert.' if not failed else str(failed) + ' campagne(s) en échec.'}")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
