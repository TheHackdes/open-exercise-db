# Conception de la contribution communautaire

## 1. Parcours selon le profil

| Profil | Parcours | Effort |
|---|---|---|
| Pratiquant sans Git | Formulaire d'issue « New exercise » (`.github/ISSUE_TEMPLATE/new-exercise.yml`) : champs guidés, licence à cocher | 5 min |
| Contributeur occasionnel | Fork → `python -m edb.new` (questions avec liste des choix `?`) → rédiger les textes → `validate` → PR | 10–15 min |
| Traducteur | Fichiers `i18n/<lang>/…` uniquement, `python -m edb.stamp` | quelques minutes par exercice |
| Anatomiste / mainteneur | taxonomies, relecture, passage en `validated` / `referenced` | — |

**Pourquoi trois points d'entrée ?** Le formulaire GitHub ne peut pas produire directement un fichier valide
(listes d'ids à choisir parmi ~90 muscles) ; il sert à recueillir la connaissance. Le gabarit commenté
(`docs/templates/`) sert à ceux qui préfèrent copier un fichier ; la commande `edb.new` évite les fautes
d'identifiants. Un futur robot pourra convertir les issues en PR (non prioritaire).

## 2. Garde-fous automatiques

Une PR ne peut être fusionnée que si `validate.yml` passe (protection de branche à activer sur `main`,
voir §5). Vérifications :

| Contrôle | Où |
|---|---|
| Conformité aux schémas, champs obligatoires, formats (dates, ids, extensions `.yaml`, CRLF, tabulations, clés dupliquées) | `dataset.py`, `yamlio.py` |
| Identifiants uniques, = nom de fichier, non partagés entre taxonomies | `dataset.py`, `rules.check_unique_ids_across_taxonomies` |
| Références inexistantes (muscles, matériel, catégories, vocabulaires, références, `variant_of`, `replaced_by`) | `rules.check_exercise_references` |
| Cohérence anatomique (niveau, parent/enfant, double rôle) et des arbres (parents, cycles) | `rules.check_muscle_*`, `check_taxonomy_tree` |
| Traductions obligatoires, libellés de taxonomie, textes à compléter, traductions périmées (avertissement) | `rules.check_translation_*`, `check_taxonomy_labels`, `check_placeholders` |
| Doublons : noms/synonymes identiques (erreur), signature biomécanique identique (avertissement) | `rules.check_duplicate_names`, `check_probable_duplicates` |
| Identifiants disparus depuis la dernière release | `validate --baseline` |
| Outils : tests, lint, cohérence JSON/SQLite, reproductibilité, catalogue à jour, liens de la doc | `pytest`, `ruff`, `build --check-catalog` |

## 3. Statuts de qualité

```
contribution ──► proposed ──(relecture d'un mainteneur)──► validated ──(+ références)──► referenced
traduction  ──► draft ──(relecture d'une 2e personne)──► reviewed
```

Les applications reçoivent ces statuts et peuvent les afficher ; rien n'est présenté comme démontré du seul
fait d'être dans la base.

## 4. Catalogue généré

`python -m edb.build --catalog` produit `docs/catalog/CATALOG.md` (anglais) et `CATALOG.fr.md` : tableau des
exercices, catégories, matériel principal, muscles principaux, statut. La CI échoue si le catalogue n'est pas à
jour, ce qui donne aussi aux relecteurs une vue lisible du changement.

## 5. Réglages GitHub à faire après la création du dépôt (manuel, par le propriétaire)

1. *Settings → Branches* : protéger `main` (PR obligatoire, check `Validate / validate` requis, 1 revue).
2. *Settings → General* : activer Issues ; *Discussions* facultatif.
3. Labels : `new exercise`, `translation`, `taxonomy`, `data error`, `needs triage` (créés automatiquement à la
   première utilisation des formulaires sinon).
4. *Settings → Actions* : autoriser `contents: write` pour le workflow de release.
