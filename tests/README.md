# Tests DISTRIVIA

Suite de non-régression des trois applications (Gestion, Portail, Workspace), exécutée dans un vrai navigateur
avec un Firebase simulé (`fakefb.js`) : aucune donnée réelle n'est lue ni modifiée.

Elle tourne automatiquement à chaque modification (GitHub Actions, `.github/workflows/tests.yml`).
En local : placer les trois dépôts côte à côte, puis

```
pip install playwright && python -m playwright install chromium
cd distrivia-gestion/tests && npm install
python3 run_all.py
```

| Campagne | Ce qui est vérifié |
| --- | --- |
| t1_smoke, t6_smoke2 | Tous les écrans des trois applications, ordinateur et mobile, sans erreur |
| t10_phase0 | Archivage sûr, anti double encaissement, devis réservé à son client, clé par nom |
| t11_phase1 | Connexion du personnel, accès, désactivation, sessions forgées, e-mail confirmé |
| t13_v2, t14_race | Base découpée : migration sans perte, croissance, concurrence entre postes |
| t70_lire_nouveautes | Lecture des seuls blocs récents dans Gestion et le Workspace : écrans identiques au serveur après fusions, suppressions, coupures, copies refusées et opérations au hasard ; lectures comptées |
| t71_photos | Photos des produits rangées à part : sorties des fiches une seule fois, réseau coupé puis revenu, refus du serveur, appareil sans mémoire, Portail (photos visibles seulement), fichier vers la vraie base |
| t72_anciennes_operations | Opérations de plus de 90 jours rangées en gros blocs : aucune donnée changée, mêmes écrans et calculs, moins de lectures, rangement pendant une modification ailleurs, copie d'une ancienne version, Workspace |
| t73_listes_longues | Listes très longues (livraisons, à encaisser, à livrer) : seules les lignes visibles sont dans la page ; tri, totaux, recherche et boutons portent sur toute la liste, ordinateur et téléphone |
| t74_publication_portail | Dossiers clients et suivis publiés pour le Portail : un nouvel appareil ne réécrit rien, deux postes, poste en retard, document refusé, dossier de plus de 1 Mo |
| t75_ecoute_recente | Demandes du site (Gestion) et tâches (Workspace) : copie gardée sur l'appareil, listes égales au serveur après des opérations au hasard, copie périmée ou abîmée, déconnexion |
| t76_lots | Lots et péremption : choix des produits, stock déjà présent, réception lot par lot, code GS1 (texte et caméra), premier périmé premier sorti, préparation, remise, bon, caisse, retour, correction, annulation, inventaire, transfert, blocage et rappel, alertes, perte, unité changée, deux postes, téléphone |
| t76_envoi_apres_hors_ligne | Base de plus de 1 Mo ouverte sans réseau : vente gardée, partie toute seule au retour du réseau, une seule fois |
| t78_documents | Documents exportés : PDF, Excel et impressions de Gestion et du Portail, rien hors des marges, totaux égaux aux données, montants en lettres, noms protégés, polices ou fichier commun non reçus |
| t15_tables | Tri et pagination des tableaux |
| t16_phase3 | Mouvements de stock, entrepôts, hors ligne, carnet d'adresses, décisions |
| t17_alerts | Alertes intelligentes et détection d'anomalies |
| t51_assistant_integre | Assistant intégré sans IA (admin seulement) : point du jour, réponses identiques aux écrans, relances, aucune requête ni écriture |
| t52_messagerie | Messagerie du Workspace : dossiers et faits de Gestion, retour dans le temps, phrase → tâche, « À moi de jouer », lecture partagée entre appareils, envoi hors connexion, message programmé, droits, échanges privés, téléphone |
| t63_marges_hors_tva | Marges hors TVA : même marge au tableau de bord, au contrôle de gestion, dans les rapports, les fiches, les exports, la clôture et l'assistant ; commande dispensée de TVA, TVA désactivée, vente à perte cachée par la TVA |
| t60_achats | Achats : frais (transport, douane) répartis par valeur, quantité, volume, poids ou à la main, réception en plusieurs fois, coût rendu, frais tardifs identiques à des frais connus d'avance (120 suites au hasard), clôture, annulation, comptabilité sans double compte, fusion entre deux postes, droits, téléphone |
| t62_previsions | Prévoir les achats : date limite et quantité vérifiées à la main et sur 150 cas au hasard, jours sans stock écartés, estimations qui s'effacent devant les ventes, fêtes (dates, hausse par famille, mesure), Nouvel An chinois, réglages, préparation d'un achat, fusion entre deux postes, droits, téléphone |
| t53_unites_colis | Unités et colis : pièce, paquet, carton, prix selon la quantité, commande, devis, caisse, achat, scan, livraison, retour, changement d'unité avec et sans historique, anciennes commandes identiques, Portail, téléphone |
| t58_navigation | Bouton Retour de l'application, du navigateur et du téléphone : écran précédent, position, tri et lignes affichées retrouvés, fenêtre fermée d'abord, saisie protégée, page actualisée, lien direct, fiches et recherche sur téléphone |
| t59_profil | Mon profil : déconnexion, coordonnées, photo réduite, activité identique au Monitoring, dossiers à suivre, écran d'ouverture selon les droits, mot de passe, saisies en attente, 390 à 1440 px |
| t57_promos_web | Promotions : une commande ou un devis du Portail est chiffré au prix affiché au client, à la date de la demande ; écart signalé à l'acceptation |
| t79_comptabilite | Comptabilité et factures : bilan toujours équilibré (calculs à la main et opérations au hasard), TVA et crédit reporté, règlements fournisseurs, écritures ajoutées, clôture figée, factures et avoirs numérotés, deux postes, hors réseau, droits, téléphone |
| t80_stock_vivant | Stock vivant : plan du dépôt, places, confiance, tournée de comptage à l’aveugle, enquête sur les écarts et preuve par une autre place, rangement, question pendant la préparation, retour dans le temps, deux entrepôts, lots, deux postes, comptabilité inchangée, 600 opérations au hasard, 60 000 mouvements, téléphone |
| t81_stock_client | Stock du client sur le Portail : calculs et dates de fin, livraisons reprises avec leurs formats, comptage, corrections, panier prêt puis commande vérifiée, paniers gardés, alertes, agenda, feuille PDF, deux appareils, sans réseau, cloisonnement entre clients, quatre langues, 360 à 1440 px |
| t82_stock_outils | Stock vivant, la suite : places à regarnir, vraies places et chemin du dépôt pendant la préparation guidée, étiquettes de places relues par le lecteur, scan, feuille de comptage en PDF puis saisie, lignes vendues depuis, Excel par place, bilan, 60 000 mouvements, téléphone |
| t82_besoins_clients | Suite de « Mon stock » : panier dans un budget ou jusqu’à une date, bilan (consommé + perdu + restant = livré), économies, PDF, besoins partagés seulement avec l’accord du client, écran et devis dans Gestion, arrêt du partage, langues, 360 à 1440 px |
| t83_liste | Ma liste sur le Portail : liste dictée, collée ou écrite (quantités, formats, budget, fautes, wolof, anglais, espagnol, chinois), lignes douteuses jamais ajoutées seules, choix retenus entre appareils, voix simulée, partage depuis WhatsApp, annulation, 360 à 1440 px |
| t77_billetage | Billetage de caisse en direct : contenu du tiroir par coupure après chaque opération, monnaie proposée, opérations à préciser, échange, comptage avec écart, contrepassation, deux postes, clôture, arrêté PDF, fonds repris le lendemain, droits, téléphone |
| t59_paiement_partiel | Paiement partiel : le montant encaissé ne dépasse jamais le montant remis (Caisse, comptoir, téléphone), plusieurs versements, Wave, correction d'une commande soldée par erreur, mêmes restes dus sur le Portail et le Workspace |
| t55_formats_portail | Choix du format sur le Portail : mêmes prix que Gestion, stock commun aux formats, panier, commande, devis, renouvellement, catalogue sans formats |
| t53_taches_auto | Tâches automatiques du Workspace : retards, stock bas, client sans réponse, réclamation ; fermeture seule, aucun doublon entre appareils, droits, réglages, téléphone |
| t57_projets_rappels | Projets, rappels et historique du Workspace : modèles, avancement en direct, phrase → rappel, répétition, rappel pour un collègue, vie privée, journal réservé à l'administrateur, droits, saisie conservée, téléphone |
| t62_tout_retrouver | Recherche unique du Workspace (fautes, sons, numéros, phrases, droits par profil, actions, clavier, 8 000 messages, sans réseau) et « Depuis votre dernière visite » (absence, deux appareils, onglet resté ouvert), téléphone, contraste |
| t55_design_workspace | Design du Workspace : accueil, menu, contrastes, aucun débordement de 390 à 1440 px, navigation sur téléphone |
| t53_portail_habillage | Portail : illustrations par type de produit, unités jamais inventées, ajout au panier sur place, rappel du panier à la connexion, contact transmis, suivi, langues, 360 à 1440 px |
| t58_creation_ventes | Création de commandes et de devis : recherche du client et du produit au clavier, client ajouté pendant la vente, prix saisis gardés, stock réservé, crédit, brouillon repris, commande ↔ devis, modification et reprise d'un devis, droits, téléphone |
| t54_ouverture | Ouverture de Gestion quand un maillon ne répond pas (bibliothèques, session, fiche du personnel, base, page) : message et bouton Réessayer, ouverture sur la copie locale, employé non déconnecté, saisies conservées |
| t56_ouverture_portail_workspace | Même vérification pour le Portail (4 langues, suivi, session client) et le Workspace (droits, base), service workers compris |
| t47_codes_barres | Codes-barres : caméra (vraie image, vraie bibliothèque), lecteur USB/Bluetooth, réception, contrôle d'achat, inventaire, préparation, caisse, codes internes, étiquettes |
| t58_projets_gestion | Projets dans Gestion : mêmes documents que le Workspace (les deux applications ouvertes ensemble), commandes et clients rattachés, droits, historique commun, écriture refusée, hors connexion, téléphone |
| t55_preparation_preuve | Préparation guidée et preuve de livraison : ordre des emplacements, scan, manque confirmé, reprise après fermeture, départ groupé, signature, photo réduite, preuve hors de la base commune, coupure réseau, preuve modifiée signalée, bon de livraison signé, droits, téléphone |
| t60_planning | Planning d'équipe du Workspace : tâches, livraisons, absences, projets et rappels par personne et par jour, déplacement et annulation, alerte d'absence, droits et vie privée, mois, téléphone |
| t60_espace_client | Espace client du Portail : suivi daté des livraisons, livraison partielle ou reportée, page d'une commande et ses PDF, reste dû, signalement sans écraser une réponse, liste stricte de ce que Gestion publie, cloisonnement entre clients, ancien dossier, langues, 360 à 1440 px |
| t67_pannes | Alerte en cas de panne : vraies erreurs provoquées dans les trois applications, rapport sans donnée personnelle, réseau coupé, application illisible, alerte en direct, regroupement, correction et retour, droits, rapport hostile, téléphone |
| t61_terrain | Terrain : ouverture sans réseau avec les droits gardés sur l'appareil (7 jours), vente, client et visite hors connexion, application fermée puis rouverte, envoi automatique, réponse du serveur perdue sans vente en double, stock pris par une autre vente, accès retiré, service worker réel, téléphone et ordinateur |
| t86_devis_suivis | Devis suivis, Gestion et Portail reliés : relances et leur ordre, contacts et rappels, devis perdu et son motif, devis expiré, ajustement et mise à jour demandés par le client, réponse de l'équipe, réponse d'un autre compte ignorée, commande passée une seule fois, bilan, réglages, 4 langues, téléphone |
| t91_camion_direct | Camion suivi en direct, Gestion et Portail : réglage, position du livreur, ordre et heures d'arrivée, camion visible par le seul client concerné, point de livraison posé ou appris, arrêt livré, réseau coupé, position ancienne, page rouverte, effacement des positions, carte et trajet, 4 langues, 360 px |
| t90_commande_groupee | Commandes groupées de quartier, Portail et Gestion : créer, partager, rejoindre, modifier, quitter ; paliers, prix le plus bas, produits hors remise ; clôture par l'équipe, groupe incomplet, part changée pendant la lecture, coupure en route, annulation, tournée, 4 langues, 360 px |
| t89_design_2027 | Design 2027, trois applications : même décor partout, ciel selon l'heure, dessins reliés aux vrais chiffres, camion en marche seulement si une commande est en route, annuaire et podium du Workspace, écrans vides, applications utilisables sans le décor, mouvements réduits, 360 à 1440 px |
| t88_fidelite_factures | Fidélité et factures, Gestion et Portail : points gagnés, utilisés comme remise au franc près, rendus par un retour ou une annulation, demandés depuis le Portail et au comptoir ; factures et avoirs définitifs, mêmes documents des deux côtés |
| t87_tournees | Tournées, Gestion et Portail : zones et jours de passage, heure limite, jours sans tournée, journée préparée, ordre des arrêts et habitude, itinéraire, feuille de route, argent à rapporter, clôture avec report, mêmes dates des deux côtés, 4 langues, téléphone |
| t84_pilotage | Pilotage : argent disponible à 90 jours compté à la main puis sur 60 entreprises au hasard, décisions chiffrées, meilleur plan comparé à toutes les combinaisons, gain réel égal aux rapports, suivi prévu puis constaté, droits, deux postes, 20 000 commandes, téléphone (données inventées : `jeu_pilotage.js`) |
| t86_journee | Une journée complète à travers les trois applications : commande du Portail avec « Ma liste », arrivage partiel, livraison en deux fois, acompte, règlement fournisseur, comptoir, retours, avoir utilisé ; ventes, TVA, marge, argent reçu, créances, caisse, stock réservé, quantités par produit et bilan calculés à la main puis comparés sur tous les écrans, à midi et le soir |
| t64_bases | Base réelle et base d'essais : deux projets, rien ne passe de l'une à l'autre (comptes, données, saisies en attente, paniers, liens), reprise du catalogue, sauvegarde d'essais refusée dans la vraie base, téléphone |

`DISTRIVIA_REELLE=1 python3 run_all.py` rejoue toute la suite comme si la base réelle était ouverte, même quand sa configuration n'est pas encore dans `partage/distrivia-base.js`.
Après toute modification de ce fichier : `node tools/sync-base.mjs index.html ../distrivia-portail/index.html ../distrivia-workspace/index.html`.
