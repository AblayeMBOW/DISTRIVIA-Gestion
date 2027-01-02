# DISTRIVIA — Design System (v2 « Corporate », 05/12/2026)

Un seul jeu de jetons pour les trois applications (Gestion, Portail, Workspace), en thème clair et sombre.
Source : `tools/ds-tokens.css`. Composants : `ds-gestion.css`, `ds-portail.css`, `ds-workspace.css`, puis la **norme corporate commune** `ds-corporate.css` et ses ajustements par application (`ds-gestion-corp.css`, `ds-portail-corp.css`, `ds-workspace-corp.css`).

## Appliquer / régénérer

```
python3 tools/apply_ds.py index.html tools/ds-tokens.css tools/ds-gestion.css tools/ds-corporate.css tools/ds-gestion-corp.css   # Gestion
python3 tools/darkgen.py index.html                                           # thème sombre des styles hérités
```
(Portail : `ds-portail.css ds-corporate.css ds-portail-corp.css` puis `darkgen.py` ; Workspace : `ds-workspace.css ds-corporate.css ds-workspace-corp.css`, thème sombre propre `body.dark`.)
Le Design System est injecté dans `<style id="ds">` (dernier bloc du `<head>`), le thème sombre généré dans `<style id="ds-dark">`.
Règle : un sélecteur repris par le Design System doit y être entièrement thémé (fond, texte, bordure) — `darkgen` l'ignore ensuite.

## Couleurs (clair → sombre)

| Rôle | Clair | Sombre | Usage |
|---|---|---|---|
| `--ds-primary` | #0F2A4A bleu nuit | #3E6FA6 | boutons principaux, sélection |
| `--ds-accent` | #AD4F1D terracotta AA | #AD4F1D | barre signature, menu actif, achat (Portail) — ≤ 20 % |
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

### Gestion : typographie propre
Gestion charge en dernier `tools/ds-gestion-typo.css` (`python3 tools/apply_typo.py index.html tools/ds-gestion-typo.css`), qui remplace les jetons ci-dessus :
**Figtree** pour l'interface (Montserrat reste le logotype), graisse 600 au maximum.
Titre de page 20 px, section 16, sous-titre 14, montants des cartes 20, cellules, champs et menu 13,5, secondaire 13, en-têtes de tableau 12/500, badges 11,5/500. Mobile : titre de page 19 px.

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

## Design 2027 : décor vivant (02/01/2027)
Un seul décor, Dakar au fil de la journée, dans `design/scenes.js` : **même fichier dans les trois applications**, à recopier après chaque modification (t89 le vérifie).
- Ciel selon l'heure de l'appareil (`SCENES.moment()`), passé en `--c1` et `--c2` : nuit `#0B1F38 → #17395F`, aube `#1B3D63 → #8C5A52`, jour `#1D4F80 → #3D78AC`, soir `#16304F → #A35A3E`. Textes blancs dessus, boutons sur fond marine translucide.
- Les dessins suivent les vrais chiffres (cartons à préparer, camion en marche seulement si une commande est en route). Ne jamais dessiner une activité qui n'existe pas.
- Gestion : `design/accueil.js` et `design/habillage.css` ; Portail : `design/habillage.js` et `.css` ; Workspace : `design/vivant.js` et `habillage.css`. Ces feuilles se chargent en dernier. Sans ces fichiers, chaque application s'ouvre avec un accueil simple.
- Menu de Gestion : lignes de 32 px (40 auparavant), pour voir toutes les entrées. Workspace : 26 px.
- L'entrée animée se joue au changement d'écran, jamais pendant une mise à jour ; tout s'arrête si « réduire les animations » est demandé. Aucun bouton ne se déplace au survol.

## Contrôle automatique
`tests/dsaudit.py <desktop|tablet|mobile>` mesure les styles **calculés** de chaque bouton, champ, libellé, cellule, titre, badge et élément de menu sur toutes les vues des 3 applications ; `tests/dsscore.py` donne le taux de conformité. Le test `t27_corporate` exige ≥ 98 % et aucun débordement horizontal (05/12/2026 : 100 % ordinateur, 99 % tablette, 100 % mobile).

## Composants
Boutons (principal, secondaire, accent, danger ; tailles S/M/L ; état chargement), champs avec focus visible, tableaux (en-tête clair collant, tri discret, survol), pastilles d'état (point + texte), cartes indicateurs (libellé, valeur, évolution, période), liste d'alertes, onglets segmentés, modales animées, état vide avec icône, squelettes de chargement (`.ds-skel`), avatar, boutons icônes, fil d'Ariane, barre latérale réductible.

## Carte de Dakar (02/01/2027)
`partage/distrivia-carte.js` et `.css`, dossier `carte/` : mêmes fichiers dans Gestion et le Portail (t91 le vérifie). Carte dessinée par l'application, sans service extérieur. Données OpenStreetMap et Overture (ODbL) : la mention affichée en bas de la carte est obligatoire. Mise à jour des rues : `tools/carte-dakar.py`.
