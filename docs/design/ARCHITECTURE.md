# Architecture

## 1. Vue d'ensemble

```
            contributeurs (PR, formulaires d'issue)
                         │
                         ▼
   ┌───────────────── dépôt Git (source de vérité) ─────────────────┐
   │ data/  YAML indépendant de la langue   i18n/<lang>/  textes     │
   │ schema/ JSON Schema                    tools/edb  (Python)      │
   └──────────────┬──────────────────────────────────────────────────┘
                  │ python -m edb.validate   (CI : chaque PR)
                  │ python -m edb.build      (CI : chaque tag vX.Y.Z)
                  ▼
   release GitHub : exercise-db.json · exercise-db.sqlite · SHA256SUMS
                  │
      ┌───────────┼──────────────┬─────────────────┐
      ▼           ▼              ▼                 ▼
  app web     app mobile     script / API     autre dépôt Git
 (JSON)    (SQLite embarqué)  (JSON/SQLite)   (fichiers épinglés)
```

Aucun composant ne tourne en production : le projet produit des **fichiers**.

## 2. Format de stockage — comparaison

| Critère | JSON | YAML | SQLite | Hybride retenu |
|---|---|---|---|---|
| Lecture humaine | moyenne (guillemets, pas de commentaires) | **bonne**, commentaires | nulle sans outil | YAML pour éditer |
| Contributions Git | diffs lisibles, conflits sur gros fichiers | **diffs lisibles**, un fichier par exercice | binaire, diffs inexploitables | YAML |
| Relations | par identifiants | par identifiants | **clés étrangères, SQL** | ids en source, SQL en sortie |
| Validation | **JSON Schema** | JSON Schema (après chargement) | contraintes SQL | JSON Schema + règles Python |
| Langages | universel | très répandu, parseurs inégaux | universel (bibliothèque C) | JSON + SQLite en sortie |
| Import dans une app | **direct** | parseur requis | **direct**, requêtable | les deux |
| Performance | chargement complet en mémoire (~0,1 Mo ici) | idem, plus lent | **requêtes indexées** | adapté à chaque usage |
| Versionnement | bon | bon | mauvais | sources dans Git, sorties dans les releases |
| Hors ligne | oui | oui | oui | oui |

**Décision :** source en YAML (un fichier par exercice et par langue), validée par JSON Schema ; distribution
**générée** en JSON (intégration universelle) et SQLite (requêtes locales, Android/iOS). Les deux sorties
viennent du même chargement en mémoire ; un test vérifie qu'elles contiennent exactement les mêmes exercices,
rôles musculaires, matériels et noms traduits (`tests/test_build.py`). La génération est déterministe
(deux builds identiques octet pour octet), ce qui rend les empreintes SHA-256 stables.

Pièges YAML neutralisés par le chargeur strict (`tools/edb/yamlio.py`) : clés dupliquées refusées, `no`/`on`
restent des chaînes, dates restent des chaînes ; CRLF, tabulations et BOM refusés.

Rejeté : CSV (pas de structures imbriquées), TOML (listes d'objets verbeuses), base de données comme source
(PR illisibles), API hébergée (contraire au critère prioritaire).

## 3. Organisation des langues — comparaison

| Option | Avantages | Inconvénients |
|---|---|---|
| Un fichier multilingue par exercice | tout au même endroit | conflits entre traducteurs, PR mélangées, fichier qui grossit avec chaque langue |
| Un dossier complet par langue | traductions indépendantes | **duplication** des données techniques, divergences |
| **Données techniques séparées des textes** | aucune duplication, traduction proposable seule, absence tolérée | deux fichiers à ouvrir pour un exercice |

**Décision :** `data/exercises/<id>.yaml` (non linguistique) + `i18n/<lang>/exercises/<id>.yaml` (textes) +
`i18n/<lang>/taxonomy/*.yaml` (libellés). Langue de référence : **anglais** (la plus partagée par les
contributeurs). Le français est obligatoire en v0.1 (`required: true` dans `data/dataset.yaml`).

**Statut de traduction :** `draft` / `reviewed`, plus `based_on` = empreinte du texte anglais au moment de la
traduction ; si l'anglais change, le validateur signale la traduction comme périmée.

**Repli (fallback) documenté :** pour chaque champ texte, langue demandée → `fallback` déclaré de cette langue
(ex. `fr-CA` → `fr`) → langue de référence (`en`) → identifiant. Un champ absent dans une langue n'empêche pas
d'afficher les autres champs de cette langue.

## 4. Identifiants

- Exercices : kebab-case anglais (`barbell-bench-press`), égal au nom du fichier.
- Taxonomies : snake_case anglais (`pectoralis_major_clavicular`), uniques toutes taxonomies confondues.
- Lisibles en revue (un UUID rendrait les PR illisibles) et indépendants des textes : renommer un exercice ne
  change que `name`. Un identifiant publié n'est **jamais** renommé, supprimé ni réutilisé.

## 5. Versioning

| Élément | Règle |
|---|---|
| Version des données (`data/dataset.yaml: version`, tag `vX.Y.Z`) | **MAJOR** : changement incompatible (suppression effective d'un id déprécié, changement de sens d'un champ, nouveau `schema_version`). **MINOR** : ajouts (exercices, langues, muscles, valeurs de vocabulaire), dépréciations. **PATCH** : corrections de textes ou de classifications sans changement de structure. |
| Version du schéma (`schema_version`, `PRAGMA user_version`) | Entier incrémenté seulement si la forme des fichiers distribués change de façon incompatible. Les applications le vérifient avant de lire. |
| Compatibilité | Ajouter un champ facultatif ou une valeur de vocabulaire n'est pas incompatible : les consommateurs doivent ignorer ce qu'ils ne connaissent pas. |

**Politique de dépréciation :** un exercice retiré ou fusionné reçoit
`deprecated: {since, replaced_by, reason}` et reste dans les fichiers distribués ; il ne peut être supprimé
qu'à une version MAJOR, au plus tôt deux versions MINOR après sa dépréciation. La CI compare les ids à la
dernière release (`--baseline`) et refuse toute disparition.

## 6. Outillage

Python ≥ 3.12, `pyyaml`, `jsonschema` ; `pytest`, `ruff` en développement. Module unique `tools/edb` :

| Commande | Rôle |
|---|---|
| `python -m edb.validate [--baseline vX.Y.Z] [--strict]` | schémas + règles croisées |
| `python -m edb.build [--catalog] [--check-catalog]` | JSON, SQLite, SHA256SUMS, catalogue |
| `python -m edb.new` | création guidée d'un exercice (3 fichiers) |
| `python -m edb.stamp <lang> <ids…>` | marque une traduction comme synchronisée |

GitHub Actions : `validate.yml` (PR et `main`), `release.yml` (tag : vérifie que le tag = version, publie les
fichiers). Aucune dépendance à un service propriétaire en dehors de l'hébergement GitHub, remplaçable.

## 7. Site de consultation

`https://thehackdes.github.io/open-exercise-db/` : site **statique** généré par `python -m edb.site` à partir du même
document que le JSON et le SQLite (`tools/edb/site.py` → `_site/data/catalog.json`, hiérarchies de muscles et de
matériel pré-étendues pour que les filtres soient de simples recherches). HTML/CSS/JS sans framework ni étape de
build ; recherche plein texte **MiniSearch** (MIT, copiée dans `site/vendor/`) : préfixes, fautes de frappe, sans
accents, sur les noms, synonymes, muscles et matériel des deux langues. Polices auto-hébergées (OFL), aucun CDN ni
traceur (vérifié par `tests/test_site.py`). Filtres et fiche ouverte dans l'URL (`#m=chest&t=machine&ex=dip`),
donc partageables. Déploiement par GitHub Actions (`pages.yml`) à chaque push sur `main` ; la CI des PR construit
le site et lance `node --test site/tests/*.test.js`.

## 8. Choix écartés (et pourquoi)

- **Poids musculaires numériques** (ex. 0,7 / 0,3) : impossibles à justifier rigoureusement à grande échelle ;
  trois rôles qualitatifs suffisent aux applications. Réévaluable plus tard via un champ facultatif.
- **Classification par fonction musculaire** (agoniste, synergiste, antagoniste…) : les trois rôles retenus en
  sont une version simplifiée ; l'antagoniste n'est pas utile aux applications.
- **Amplitude de mouvement chiffrée** : dépend de l'individu ; décrite dans le texte si utile.
- **Serveur/API officielle** : contraire au critère prioritaire ; toute personne peut en construire une à partir
  du fichier SQLite.
