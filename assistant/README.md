# Assistant Claude — relais protégé

Les pages de DISTRIVIA sont publiques : la clé qui paie Claude ne peut pas y figurer. Ce petit programme, hébergé chez
Cloudflare (Workers), la garde et ne répond qu'aux administrateurs.

```
Gestion / Workspace  →  relais (vérifie l'administrateur, ajoute la clé)  →  Claude
       ↑ les outils lisent les données déjà affichées ici, sans jamais écrire
```

- **Qui** : propriétaire, ou fiche `staff/{uid}` active avec le rôle `admin` (mêmes conditions que `isStaffAdmin()` dans `firestore.rules`),
  vérifié à chaque question à partir du jeton de connexion Firebase.
- **Quoi** : lecture seule. Téléphones, adresses, e-mails et messages privés ne sont pas transmis. Noms des clients, montants et stocks utiles
  à la question le sont.
- **Conservation** : le relais n'enregistre rien. Anthropic conserve les échanges 30 jours (condition du modèle Claude Opus 5.6).
- **Où changer** : consignes, outils et modèle dans `src/consignes.js` ; écran dans `partage/distrivia-claude.js` (copie identique dans DISTRIVIA-WORKSPACE).

## Mise en service (une seule fois)

1. **Clé Claude** — https://platform.claude.com : créer un compte, ajouter du crédit, fixer un **plafond de dépense mensuel**, créer une clé.
2. **Relais** — https://dash.cloudflare.com : *Workers & Pages* → *Create application* → *GitHub* → dépôt `DISTRIVIA-Gestion`,
   nom `distrivia-assistant`, dossier racine `assistant`, puis *Save and Deploy*.
3. **Déposer la clé** — dans ce Worker : *Settings* → *Variables and Secrets* → *Add* → type **Secret**, nom `ANTHROPIC_API_KEY`, coller la clé, *Deploy*.
   Ne jamais mettre la clé dans GitHub, dans une page ou dans un message.
4. **Activer** — reporter l'adresse du Worker (`https://distrivia-assistant.….workers.dev/`) dans `CLAUDE_RELAIS`, dans `index.html` de Gestion
   et de Workspace. Tant qu'elle est vide, l'assistant n'apparaît pour personne.

Pour couper l'assistant tout de suite : supprimer le secret dans Cloudflare, ou désactiver la clé dans la console Anthropic.

## Tests

`npm install && npm test` ici (relais : accès, erreurs) ; `python3 tests/run_all.py t50_assistant` à la racine (écrans, données transmises).
Aucun des deux n'appelle le vrai Claude.
