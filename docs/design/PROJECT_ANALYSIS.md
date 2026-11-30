# Analyse du projet

> Documents de conception (en français) : [PROJECT_ANALYSIS](PROJECT_ANALYSIS.md) · [ARCHITECTURE](ARCHITECTURE.md) ·
> [DATA_MODEL](DATA_MODEL.md) · [CONTRIBUTION_DESIGN](CONTRIBUTION_DESIGN.md) · [IMPLEMENTATION_PLAN](IMPLEMENTATION_PLAN.md) ·
> [INTEGRATION_GUIDE](INTEGRATION_GUIDE.md) · [MEDIA_ROADMAP](MEDIA_ROADMAP.md) · [SOURCES_AUDIT](SOURCES_AUDIT.md)

## 1. Besoin

Constituer un référentiel **indépendant, ouvert, multilingue et anatomiquement détaillé** d'exercices physiques,
exploitable par n'importe quelle application (web, mobile, logiciel de suivi, API, usage hors ligne, autre dépôt
Git, tout langage) et alimenté par des contributions communautaires via GitHub.

Premier consommateur : l'application Android **TheHackdes Gym**. Le référentiel ne doit pourtant contenir aucune
dépendance, aucun identifiant ni aucune hypothèse propre à cette application.

## 2. Périmètre

| Dans le périmètre (v0.1) | Prévu, hors v0.1 |
|---|---|
| Modèle de données, schémas, taxonomies (anatomie, matériel, catégories, vocabulaires biomécaniques) | Médias : animations, images, modèles 3D ([MEDIA_ROADMAP](MEDIA_ROADMAP.md)) |
| ~140 exercices fr + en couvrant musculation, callisthénie, haltérophilie, kettlebell, gainage, mobilité, cardio | Langues supplémentaires |
| Validation automatique, génération JSON + SQLite, catalogue | Paquets par langage (npm, PyPI, Maven) |
| Workflow de contribution GitHub (formulaires, PR, CI) | Site web de consultation |
| Guide d'intégration, exemple TheHackdes Gym | Passage des exercices en `validated` / `referenced` (relecture humaine) |

Toutes disciplines admises sans changement de structure : catégories, matériel et vocabulaires sont des
listes ouvertes. Seule la rééducation est contrainte (références obligatoires).

## 3. Contexte constaté (phase 1)

- Aucun dépôt existant pour ce référentiel : création de zéro dans `~/Projects/open-exercise-db`.
- TheHackdes Gym (Kotlin, 100 % hors ligne, aucune permission Internet) embarque aujourd'hui un pack généré
  au build depuis **RepDB Free** (708 exercices, ids `repdb:<slug>`, 29 muscles, rôles primaire/secondaire,
  traductions avec repli vers l'anglais et indicateur « relu »).
- **La licence RepDB Free interdit de republier son jeu de données, même modifié ou traduit.** Ni RepDB, ni la
  traduction française dérivée, ni ses images ne peuvent entrer dans ce dépôt. Le référentiel est donc rédigé
  de façon originale ([SOURCES_AUDIT](SOURCES_AUDIT.md)).
- Le besoin hors ligne de l'application confirme le critère prioritaire : **fichiers téléchargeables, aucun
  serveur, aucune API**.

## 4. Contraintes

1. Indépendance totale vis-à-vis de TheHackdes Gym.
2. Formats ouverts, outils open source, aucune dépendance propriétaire.
3. Identifiants stables, indépendants des langues et des textes.
4. Multilingue dès la v1 (fr, en), traductions proposables séparément, statut de traduction connu.
5. Précision anatomique et honnêteté sur le niveau de preuve.
6. Contribution possible en quelques minutes par un débutant ; contribution invalide impossible à fusionner.
7. Pas de sur-ingénierie : Python + YAML + JSON Schema, rien d'autre.

## 5. Décisions validées par Bart (2026-11-30)

| # | Question | Décision |
|---|---|---|
| 1 | Source des données | Partir d'un jeu libre compatible, vérifié ; en pratique rédaction originale (voir SOURCES_AUDIT) |
| 2 | Licence | Données CC BY 4.0, code MIT, médias licence propre à chaque fichier |
| 3 | Hébergement | `github.com/TheHackdes/open-exercise-db`, auteur affiché : TheHackdes |
| 4 | Intégration dans l'app | Release GitHub épinglée (version + SHA-256), pas de sous-module |
| 5 | Périmètre v1 | Taxonomies et schémas complets, 100–150 exercices fr + en, CI complète, médias seulement prévus |
| 6 | Mise en ligne | D'abord en local (branche `feat/bootstrap`), push par Bart |
