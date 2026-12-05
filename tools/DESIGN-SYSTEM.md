# DISTRIVIA — Design System (v2.1 « Corporate », P1 harmonisation — 05/12/2026)

Un seul jeu de jetons pour les trois applications (Gestion, Portail, Workspace), en thème clair et sombre.
Source : `tools/ds-tokens.css`. Composants : `ds-gestion.css`, `ds-portail.css`, `ds-workspace.css`, puis la **norme corporate commune** `ds-corporate.css` et ses ajustements par application (`ds-gestion-corp.css`, `ds-portail-corp.css`, `ds-workspace-corp.css`).

## Appliquer / régénérer

```
python3 tools/apply_ds.py index.html tools/ds-tokens.css tools/ds-gestion.css tools/ds-corporate.css tools/ds-gestion-corp.css   # Gestion
python3 tools/darkgen.py index.html                                           # thème sombre des styles hérités
python3 tools/apply_common.py index.html tools/ds-common.js                     # code commun : formats, KPI, messages
```
(Portail : `ds-portail.css ds-corporate.css ds-portail-corp.css` puis `darkgen.py` ; Workspace : `ds-workspace.css ds-corporate.css ds-workspace-corp.css`, thème sombre propre `body.dark`.)
Le Design System est injecté dans `<style id="ds">` (dernier bloc du `<head>`), le thème sombre généré dans `<style id="ds-dark">`.
Règle : un sélecteur repris par le Design System doit y être entièrement thémé (fond, texte, bordure) — `darkgen` l'ignore ensuite.

## Couleurs (clair → sombre)

| Rôle | Clair | Sombre | Usage |
|---|---|---|---|
| `--ds-primary` | #0F2A4A bleu nuit | #3E6FA6 | **toutes les actions principales** (3 applications), sélection, barres supérieures (#0F2A4A / sombre #0B1522) |
| `--ds-accent` | #AD4F1D terracotta AA | #AD4F1D | **signature de marque** (filet 3 px sous les barres, menu actif, logo) et **achat côté Portail** uniquement (`.btn.buy`, ajout au panier) |
| `--ds-bg` | #F6F4EF crème adouci | #0E1217 | fond de page |
| `--ds-surface` / `-2` | #FFFFFF / #FAF9F6 | #161B22 / #1B2129 | cartes, en-têtes de tableau |
| `--ds-sunken` | #F1EEE7 | #202733 | survol, champs désactivés |
| `--ds-border` / `-strong` | #E6E1D7 / #D3CCBE | #28303B / #384250 | séparateurs, champs |
| `--ds-text` / `-2` / `-3` | #17202B / #4F5B69 / #6B6B64 | #E7E9EC / #AEB6C0 / #A2AAB4 | texte, secondaire, légendes |
| succès / alerte / erreur / info | #2E6B3E / #7F5F18 / #A33B3B / #1B3D63 (+ fonds doux) | versions claires | états — toujours avec un libellé |
| graphiques `--ds-chart-1…6` | bleu nuit, terracotta, vert, ocre, bleu gris, gris | versions claires | palette unique des graphiques |

Tous les textes mesurés respectent le contraste WCAG AA (tests `t19_theme`, `t21_design`).

## Typographie (norme corporate)
- **Inter** pour toute l'interface (repli : Geist, Roboto). **Montserrat** est réservé au logotype DISTRIVIA.
- Chiffres tabulaires (`tnum`) pour tous les montants.

| Élément | Taille | Graisse | Jeton |
|---|---:|---|---|
| Titre principal de page | 24 px | 650 | `--ds-fs-page` / `--ds-fw-page` |
| Titre de section (panneau, modale) | 18 px | 600 | `--ds-fs-section` |
| Sous-titre (titre de carte) | 15 px | 600 | `--ds-fs-subtitle` |
| Texte courant | 14 px | 400 | `--ds-fs-body` |
| Texte secondaire | 13 px | 400 | `--ds-fs-secondary` |
| Libellés de formulaire | 13 px | 500 | `--ds-fs-label` |
| Cellules de tableau | 13 px | 400 | `--ds-fs-cell` |
| En-têtes de tableau | 12 px | 600 (sans majuscules) | `--ds-fs-th` |
| Boutons | 13 px | 600 | `--ds-btn-fs-md` |
| Badges et statuts | 11 px | 600 | `--ds-fs-badge` |
| Métadonnées | 12 px | 400 | `--ds-fs-meta` |

Exception documentée : le titre d'accueil du site public (Portail, bandeau) est à 36 px maximum. Sur mobile, titres de page 20 px et de section 16 px.

## Dimensions des composants
| Composant | Desktop | Mobile (≤ 760 px) |
|---|---|---|
| Bouton S / **M (standard)** / L | 32·12·12 px r6 / **38·16·13 px r7** / 44·20·14 px r8 (hauteur·padding·police, rayon) | 44 px minimum |
| Champ (input, select, date, recherche) | 38 px, 13 px, rayon 6, padding 12 | 44 px, 16 px (pas de zoom iOS) |
| Champ dans un tableau | 32 px | 44 px |
| Zone de texte | 88 px minimum | idem |
| Tableau | en-tête 40 px, lignes 44 px, padding 12, montants alignés à droite sur une ligne | lignes libres |
| Cartes, panneaux, modales, menus | rayon 10 (menus 8), padding 20, ombre discrète | padding 16 |
| Barre latérale | 248 px, éléments 40 px, 13 px, icônes 18 px | menu mobile dédié |
| Barre supérieure | 60 px (logo aligné), barre signature terracotta 3 px | 56 px |

## Espacements, rayons, ombres
- Espacements base 4 : 4 · 8 · 12 · 16 · 20 · 24 · 32 · 40.
- Ombres : 3 niveaux (`--ds-sh-1` cartes, `-2` survol, `-3` menus et modales).
- Mouvement : 150 ms / 220 ms, courbe `cubic-bezier(.2,.8,.2,1)` ; désactivé si « réduire les animations ».
- États : survol, focus visible (anneau `--ds-focus`), désactivé (opacité 48 %), chargement (`.is-loading` ou `aria-busy="true"` : spinner), erreur (`aria-invalid="true"` / `.is-invalid`, aide `.field-hint`, erreur `.field-error`).

## Contrôle automatique
`tests/dsaudit.py <desktop|tablet|mobile>` mesure les styles **calculés** de chaque bouton, champ, libellé, cellule, titre, badge et élément de menu sur toutes les vues des 3 applications ; `tests/dsscore.py` donne le taux de conformité. Le test `t27_corporate` exige ≥ 98 % et aucun débordement horizontal (05/12/2026 : 100 % ordinateur, 99 % tablette, 100 % mobile).

## Composants
Boutons (principal, secondaire, accent, danger ; tailles S/M/L ; état chargement), champs avec focus visible, tableaux (en-tête clair collant, tri discret, survol), pastilles d'état (point + texte), cartes indicateurs (libellé, valeur, évolution, période), liste d'alertes, onglets segmentés, modales animées, état vide avec icône, squelettes de chargement (`.ds-skel`), avatar, boutons icônes, fil d'Ariane, barre latérale réductible.

## P1 — Règles harmonisées (05/12/2026)

### Formats d'affichage (code commun `tools/ds-common.js`, identique dans les 3 applications)
| Fonction | Exemple | Règle |
|---|---|---|
| `dsMoney(n)` | `71 400 FCFA` | arrondi au franc, milliers et devise séparés par des espaces **insécables** (jamais coupé), signe `-` |
| `dsMoneyHTML(n)` | `71 400` + `FCFA` réduit | cartes KPI uniquement |
| `dsNum(n)` | `71 400` | nombre seul quand l'unité est dans le libellé (« impayés (FCFA) ») |
| `dsDate(d)` | `05/12/2026` | `AAAA-MM-JJ` lu tel quel (aucun décalage de fuseau) ; horodatage complet converti en heure de Dakar |
| `dsDateTime(d)` | `05/12/2026 à 10:00` | idem |
- Affichage uniquement : Firebase, sauvegardes et exports CSV/Excel gardent les valeurs techniques (nombres, `AAAA-MM-JJ`). Les factures et devis PDF gardent leur format propre ; l'export PDF des listes n'utilise que des espaces simples (la police PDF ne connaît pas l'espace fine).
- Montants dans les tableaux : cellules `td.num` alignées à droite, chiffres tabulaires, sans retour à la ligne.

### Carte d'indicateur (KPI) commune
Balisage de référence `dsKpi({label, value, trend, dir, state, airy})` ; les balisages existants (`.cards>.card`, `.stat`, `.cs-kpi`, `.rp-kpi`, caisse `.cash-kpis>.ck`) suivent la même règle CSS.
| | Standard (Gestion, Workspace) | Aérée (Portail client) |
|---|---|---|
| Padding / hauteur min. | 16×18 px / 96 px | 20×24 px / 112 px |
| Libellé | 13 px / 500, au-dessus | idem |
| Valeur | 24 px / 650, tabulaire, une ligne (réduite ensemble dans la rangée si trop longue, ≥ 15 px) | 28 px |
| Tendance | pastille 12 px : hausse vert, baisse rouge, stable gris (« ▲ +12 % », détail en info-bulle) | idem |
| État | point coloré devant le libellé : ok vert, à surveiller ocre, critique rouge (valeur rouge) | idem |
Libellés, valeurs et tendances sont alignés d'une carte à l'autre (sous-grille CSS).

### Barres supérieures
Gestion et Workspace : bleu nuit #0F2A4A (sombre #0B1522), 60 px, filet terracotta 3 px, logo du menu aligné ; textes et icônes clairs. Portail public : même barre, bouton d'accès aux espaces clair. Mobile : en-têtes bleu nuit avec le même filet ; accueil mobile Gestion en bleu nuit comme Workspace.

### Messages de confirmation (toasts)
Placés par `dsPlaceToast()` dans la première bande libre (bas au-dessus de la navigation mobile, puis haut sous l'en-tête, puis bandes intermédiaires) : jamais sur un bouton, un onglet, une action ni une barre de navigation ; ne captent aucun clic (`pointer-events:none`) ; replacés au défilement.

### Contrôle automatique P1
`tests/fmtaudit.py <desktop|tablet|mobile>` relève dans le texte réellement affiché : date technique visible, montant sans « FCFA », espace sécable, montant coupé, cellule montant non alignée ou non tabulaire, bouton plein terracotta hors achat. `tests/idaudit.py` mesure fonds, barres, boutons, polices et KPI en clair et sombre. `t28_p1` exige 0 écart sur 1440, 1024 et 390 px.
