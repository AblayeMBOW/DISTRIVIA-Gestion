# DISTRIVIA — Design System (v1, 29/11/2026)

Un seul jeu de jetons pour les trois applications (Gestion, Portail, Workspace), en thème clair et sombre.
Source : `tools/ds-tokens.css`. Composants : `ds-gestion.css`, `ds-portail.css`, `ds-workspace.css`.

## Appliquer / régénérer

```
python3 tools/apply_ds.py index.html tools/ds-tokens.css tools/ds-gestion.css   # Gestion
python3 tools/darkgen.py index.html                                           # thème sombre des styles hérités
```
(Portail : `ds-portail.css` puis `darkgen.py` ; Workspace : `ds-workspace.css`, thème sombre propre `body.dark`.)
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

## Typographie
- **Montserrat** (charte) : titres, boutons, chiffres clés. 700 pour les titres, 600 pour les boutons.
- **Inter** : texte, libellés, tableaux. Chiffres tabulaires (`tnum`) pour tous les montants.
- Échelle : 11 · 12 · 13 · 14 (corps) · 16 · 20 · 24 (titre de page, chiffres KPI) · 28.

## Espacements, rayons, hauteurs
- Espacements base 4 : 4 · 8 · 12 · 16 · 20 · 24 · 32 · 40.
- Rayons : 6 · 8 (contrôles) · 12 (cartes) · 16 (modales) · plein (pastilles).
- Contrôles : 32 (petit) · 38 (standard) · 44 (grand, et minimum tactile sur mobile).
- Ombres : 3 niveaux (`--ds-sh-1` cartes, `-2` survol, `-3` menus et modales).
- Mouvement : 150 ms / 220 ms, courbe `cubic-bezier(.2,.8,.2,1)` ; désactivé si « réduire les animations ».

## Composants
Boutons (principal, secondaire, accent, danger, petit), champs avec focus visible, tableaux (en-tête clair collant, tri discret, survol), pastilles d'état (point + texte), cartes indicateurs (libellé, valeur, évolution, période), liste d'alertes, onglets segmentés, modales animées, état vide avec icône, squelettes de chargement (`.ds-skel`), avatar, boutons icônes, fil d'Ariane, barre latérale réductible.
