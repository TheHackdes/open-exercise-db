# Audit des sources

Date : 2026-11-30. Objectif : savoir quelles sources peuvent alimenter un référentiel publié sous CC BY 4.0.

| Source | Licence constatée | Verdict |
|---|---|---|
| **RepDB Free** (utilisé par TheHackdes Gym) | Licence propriétaire « Free Tier » : usage dans une application autorisé, **republication du jeu (même modifié ou traduit) interdite** (terme 3), images interdites comme entrée d'IA générative (terme 5) | **Exclu** : aucune donnée, image, traduction dérivée ni correspondance d'identifiants dans ce dépôt |
| **yuhonas/free-exercise-db** (commit `f00c92c`) | Unlicense (domaine public), fichier `LICENSE.md` vérifié | Licence compatible. Mais ce jeu dérive de `wrkout/exercises.json` (Unlicense) dont l'origine des textes n'est pas documentée ; muscles trop grossiers (17 groupes, pas de stabilisateurs) |
| **wrkout/exercises.json** | Unlicense (API GitHub) | Même remarque sur l'origine des textes |
| **wger** | Code AGPL-3.0 ; README : « Exercise/Ingredient Data: Creative Commons (see individual entries) », en pratique entrée par entrée CC BY-SA 3.0, CC BY-SA 4.0 ou CC0 (très majoritairement BY-SA) | **Exclu** : le partage à l'identique (BY-SA) est incompatible avec une redistribution CC BY sans condition ; les rares entrées CC0 ne justifient pas la complexité de tri |
| Ouvrages d'anatomie (TA2, Gray's, Neumann, Kendall) | Droit d'auteur | Utilisables comme **références** (faits, nomenclature), jamais copiés |

## Décision

1. Les textes (descriptions, instructions, conseils, erreurs) sont **rédigés de façon originale** pour ce dépôt ;
   aucune phrase n'est copiée ni paraphrasée d'une source.
2. free-exercise-db (domaine public) sert uniquement d'**inventaire de noms d'exercices** pour choisir les
   exercices initiaux ; il est cité dans `data/references.yaml` (`free_exercise_db`). Aucun texte ni image n'en
   est repris, ce qui évite le doute sur l'origine de ses textes.
3. Les classifications musculaires sont établies à partir des connaissances anatomiques standard et documentées
   par des commentaires ; elles restent `status: proposed` jusqu'à relecture.
4. Toute nouvelle source doit être ajoutée à ce tableau avec sa licence avant usage.
