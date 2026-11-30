# Plan d'implémentation

État au 2026-11-30. ✅ fait · ⏳ à faire. Complexité : S < ½ j, M ≈ 1 j, L > 1 j. Priorité : P0 bloquant, P1, P2.

## Phase 0 — Fondations

| Id | Tâche | Fichiers | Dépend de | Prio | Cplx | Critère d'acceptation / tests | État |
|---|---|---|---|---|---|---|---|
| T0.1 | Audit des licences des sources | `docs/design/SOURCES_AUDIT.md` | — | P0 | S | verdict par source, RepDB exclu | ✅ |
| T0.2 | Dépôt, licences (MIT, CC BY 4.0), SECURITY, CITATION | racine | — | P0 | S | `git log` propre | ✅ |
| T0.3 | Outillage Python (pyproject, ruff, pytest) | `pyproject.toml` | T0.2 | P0 | S | `ruff check .` OK | ✅ |

## Phase 1 — Modèle et validation

| Id | Tâche | Fichiers | Dépend de | Prio | Cplx | Critère d'acceptation / tests | État |
|---|---|---|---|---|---|---|---|
| T1.1 | Schémas JSON (exercice, traduction, taxonomies, références, manifeste, médias réservés) | `schema/*.json` | T0.3 | P0 | M | gabarits et exemples valides (`test_new.py`) | ✅ |
| T1.2 | Chargeur YAML strict (clés dupliquées, booléens, dates, CRLF, BOM) | `tools/edb/yamlio.py` | T0.3 | P0 | S | `test_yaml_and_fingerprint.py` | ✅ |
| T1.3 | Chargement du jeu + contrôle de schéma par fichier | `tools/edb/dataset.py` | T1.1, T1.2 | P0 | M | fichiers invalides signalés et écartés | ✅ |
| T1.4 | Règles croisées (références, anatomie, traductions, doublons, ids supprimés) | `tools/edb/rules.py`, `validate.py` | T1.3 | P0 | L | un test par règle (`test_rules.py`) | ✅ |
| T1.5 | Empreinte des traductions + commande `stamp` | `fingerprint.py`, `stamp.py` | T1.3 | P1 | S | `test_stamp.py` | ✅ |

## Phase 2 — Taxonomies et données

| Id | Tâche | Fichiers | Dépend de | Prio | Cplx | Critère d'acceptation / tests | État |
|---|---|---|---|---|---|---|---|
| T2.1 | Taxonomie anatomique (4 niveaux, latin TA2) + règles | `data/taxonomy/muscles.yaml`, `docs/anatomy-classification.md` | T1.4 | P0 | L | arbre valide, libellés en/fr | ✅ |
| T2.2 | Matériel, catégories, vocabulaires + libellés en/fr | `data/taxonomy/*.yaml`, `i18n/*/taxonomy/` | T1.4 | P0 | M | `validate` OK | ✅ |
| T2.3 | 12 exercices de référence (modèle mis à l'épreuve) | `data/exercises/`, `i18n/*/exercises/` | T2.1, T2.2 | P0 | M | `DATA_MODEL.md §7` | ✅ |
| T2.4 | ~125 exercices supplémentaires (5 lots) | idem | T2.3 | P1 | L | `validate` sans erreur ni avertissement | ✅ |
| T2.5 | Relecture anatomique humaine, passage en `validated` | `data/exercises/` | T2.4 | P1 | L | revue de Bart / anatomiste | ⏳ |
| T2.6 | Relecture des textes français, passage en `reviewed` | `i18n/fr/` | T2.4 | P1 | M | revue humaine | ⏳ |
| T2.7 | Références bibliographiques par exercice, passage en `referenced` | `data/references.yaml` | T2.5 | P2 | L | sources réellement consultées | ⏳ |

## Phase 3 — Distribution

| Id | Tâche | Fichiers | Dépend de | Prio | Cplx | Critère d'acceptation / tests | État |
|---|---|---|---|---|---|---|---|
| T3.1 | Génération JSON + SQLite + SHA256SUMS, déterministe | `tools/edb/build.py` | T1.4 | P0 | M | `test_build.py` (cohérence, reproductibilité, clés étrangères) | ✅ |
| T3.2 | Catalogue généré fr/en | `docs/catalog/` | T3.1 | P1 | S | `build --check-catalog` | ✅ |
| T3.3 | Workflow de release (tag = version) | `.github/workflows/release.yml` | T3.1 | P0 | S | première release publiée | ⏳ (après push) |

## Phase 4 — Contribution

| Id | Tâche | Fichiers | Dépend de | Prio | Cplx | Critère d'acceptation / tests | État |
|---|---|---|---|---|---|---|---|
| T4.1 | Commande `edb.new` + gabarits commentés | `tools/edb/new.py`, `docs/templates/` | T1.4 | P1 | M | `test_new.py` | ✅ |
| T4.2 | Formulaires d'issue, modèle de PR, CODEOWNERS | `.github/` | — | P1 | S | — | ✅ |
| T4.3 | CI de validation | `.github/workflows/validate.yml` | T1.4, T3.1 | P0 | S | passe sur GitHub après push | ⏳ (après push) |
| T4.4 | README / CONTRIBUTING fr + en, glossaire | racine, `docs/` | — | P0 | M | `test_docs.py` (liens) | ✅ |
| T4.5 | Réglages GitHub (protection de `main`…) | — | push | P0 | S | voir CONTRIBUTION_DESIGN §5 | ⏳ (Bart) |

## Phase 5 — Publication (Bart)

```bash
# 1. Créer le dépôt vide https://github.com/new  →  TheHackdes/open-exercise-db (public, sans README)
cd ~/Projects/open-exercise-db
git switch main && git merge --ff-only feat/bootstrap
git remote add origin https://github.com/TheHackdes/open-exercise-db.git
git push -u origin main
# 2. Vérifier que l'action « Validate » passe, régler la protection de branche
# 3. Publier la première version
git tag v0.1.0 && git push origin v0.1.0
```

## Phase 6 — Intégration TheHackdes Gym (dépôt de l'application, accord préalable)

| Id | Tâche | Dépend de | Prio | Cplx | Critère d'acceptation |
|---|---|---|---|---|---|
| T6.1 | `tools/dataset/build_pack_edb.py` (téléchargement épinglé → `pack.json` existant, ids `edb:`) | release v0.1.0 | P1 | M | tests du convertisseur ; pack chargé par l'app sans changement Kotlin |
| T6.2 | Table de correspondance muscles edb → `MuscleGroup` de l'app | T6.1 | P1 | S | chaque muscle cité a un groupe |
| T6.3 | Rôle STABILIZER dans l'app (facultatif) | T6.1 | P2 | M | migration Room testée |
| T6.4 | Correspondance `repdb:` → `edb:` et migration de l'historique | T6.1 | P2 | L | historique intact sur une sauvegarde réelle |
| T6.5 | Crédits CC BY 4.0 (À propos, THIRD_PARTY_NOTICES) | T6.1 | P1 | S | — |

## Phase 6 bis — Site de consultation (GitHub Pages)

| Id | Tâche | Fichiers | Prio | Cplx | Critère d'acceptation / tests | État |
|---|---|---|---|---|---|---|
| TS.1 | Générateur du site + `catalog.json` | `tools/edb/site.py`, `tests/test_site.py` | P1 | S | catalogue = document, site sans ressource externe | ✅ |
| TS.2 | Filtres à facettes, recherche, état d'URL | `site/js/{filter,search,state,i18n}.js`, `site/tests/` | P1 | M | `node --test site/tests/*.test.js` | ✅ |
| TS.3 | Interface fr/en, clair/sombre, mobile | `site/index.html`, `site/css/`, `site/js/app.js` | P1 | M | vérification navigateur 1280×800 et 390×844 | ✅ |
| TS.4 | Déploiement Pages + contrôle en PR | `.github/workflows/{pages,validate}.yml` | P1 | S | site en ligne | ⏳ (activer Pages : Bart) |

## Phase 7 — Évolutions

Médias (voir [MEDIA_ROADMAP](MEDIA_ROADMAP.md)), langues supplémentaires, robot de conversion issue → PR,
paquets npm/PyPI embarquant les fichiers de release, site de consultation statique généré depuis le JSON.
