# Contribuer à Open Exercise DB

[English](CONTRIBUTING.md)

Merci ! Ce guide couvre tous les types de contribution. Si un point n'est pas clair, ouvrez une issue : une
documentation obscure est un bug.

## 1. Règles de base

1. **Écrivez avec vos propres mots.** Ne copiez ni ne traduisez jamais de texte, de liste ou d'image provenant
   d'un site, d'une application, d'un livre ou d'un autre jeu de données — même « gratuit ». Les faits (le squat
   sollicite les quadriceps) sont libres ; la formulation ne l'est pas. Les jeux de données dont la licence
   interdit la redistribution (par exemple RepDB, ExRx) ne doivent pas être utilisés du tout.
2. **Les identifiants sont permanents.** Une fois publié, un identifiant n'est jamais renommé ni supprimé ; il
   peut seulement être déprécié (§ 7).
3. **Ne surestimez pas.** Un nouvel exercice est `status: proposed`. Seul un mainteneur met `validated` ;
   `referenced` exige au moins une entrée dans `references`.
4. En contribuant, vous acceptez de publier les données sous **CC BY 4.0** et le code sous **MIT**.

## 2. Installation (une fois)

```bash
git clone https://github.com/<vous>/open-exercise-db && cd open-exercise-db
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m edb.validate     # → OK: ...
```

## 3. Ajouter un exercice

```bash
git switch -c ajout-<id>
python -m edb.new          # ou copiez docs/templates/exercise.template.yaml à la main
```

La commande crée `data/exercises/<id>.yaml`, `i18n/en/exercises/<id>.yaml` et `i18n/fr/exercises/<id>.yaml`.
Rédigez les textes (le validateur refuse les marques `TODO` / `À COMPLÉTER`), puis :

```bash
python -m edb.stamp fr <id>      # seulement quand le texte français dit la même chose que l'anglais
python -m edb.validate
python -m edb.build --catalog
git add -A && git commit -m "data: add <id>" && git push -u origin ajout-<id>
```

### Conventions de nommage

| Élément | Convention | Exemple |
|---|---|---|
| Identifiant d'exercice | anglais, minuscules, tirets ; le matériel d'abord s'il distingue des variantes | `incline-dumbbell-press`, `cable-curl` |
| Identifiant de taxonomie | anglais, minuscules, tirets bas | `pectoralis_major_clavicular`, `cable_high_pulley` |
| Nom de fichier | `<id>.yaml` (jamais `.yml`) | `data/exercises/pull-up.yaml` |
| Noms dans les textes | Majuscule initiale seulement, le nom réellement employé en salle | « Développé couché à la barre » |

Un exercice = un mouvement avec une installation de matériel principale. Le curl aux haltères et le curl à la
poulie sont deux exercices (reliés par `variant_of`) ; les dips à la station ou aux barres parallèles sont un
seul exercice (`alternatives: [parallel_bars]`).

### Champs obligatoires

Données : `id`, `status`, `categories`, `tracking`, `biomechanics.{movement_pattern, mechanics, laterality, resistance}`,
`equipment` (≥ 1 `primary`), `muscles.primary` (≥ 1), `created`, `modified`.
Texte anglais : `name`, `instructions`, `status`. Autres langues : `name`, `status`.

Pour voir votre modification dans le site de consultation : `python -m edb.site && python -m http.server -d _site`,
puis ouvrez <http://localhost:8000>.

## 4. Classer les muscles

Lisez [docs/anatomy-classification.md](docs/anatomy-classification.md). En bref :

- **primary** (principaux) — les muscles pour lesquels on choisit l'exercice et qui font l'essentiel du travail ;
- **secondary** (secondaires) — les muscles qui participent nettement au mouvement ;
- **stabilizers** (stabilisateurs) — les muscles qui maintiennent une articulation ou la posture sans produire le mouvement.

Citez un **muscle** ou une **portion** (les groupes comme `rotator_cuff` ou `abdominals` seulement en
stabilisateurs). Ne citez jamais un muscle avec l'une de ses portions. Justifiez tout choix non évident par un
`# commentaire`.

## 5. Ajouter ou corriger une traduction

- Les textes sont dans `i18n/<langue>/exercises/<id>.yaml` ; l'anglais est la langue de référence.
- Traduisez le sens, pas mot à mot ; employez le vocabulaire des salles de sport de la langue
  (en français : « développé », « tirage », « rowing », « fente », « gainage »…). Voir [docs/glossary-fr.md](docs/glossary-fr.md).
- Après avoir vérifié que la traduction correspond au texte anglais actuel, lancez `python -m edb.stamp <langue> <id>`.
  Si le texte anglais change ensuite, le validateur signale que la traduction est peut-être périmée.
- `status: reviewed` signifie qu'une deuxième personne l'a relue ; sinon gardez `draft`.
- **Nouvelle langue :** ajoutez-la dans `languages` de `data/dataset.yaml` (`required: false` tant qu'elle est
  incomplète), créez `i18n/<langue>/taxonomy/` avec les quatre fichiers de libellés, puis traduisez les exercices
  dans l'ordre de votre choix.

## 6. Ajouter un muscle, un matériel, une catégorie ou une valeur de vocabulaire

1. Ajoutez l'entrée dans le bon fichier de `data/taxonomy/` (en respectant les regroupements et commentaires).
2. Ajoutez son libellé dans **chaque langue obligatoire** (`i18n/en/taxonomy/…`, `i18n/fr/taxonomy/…`).
3. Muscles : indiquez `level`, `parent` et le nom latin de la Terminologia Anatomica (`latin`) ; citez votre source dans la PR.
4. Matériel : choisissez la `category` ; utilisez `parent` s'il s'agit d'une sorte d'élément existant.

## 7. Modifier ou retirer

- **Corriger** : modifiez le fichier et mettez à jour `modified`.
- **Supprimer un doublon ou renommer** : ne supprimez jamais le fichier. Marquez-le

  ```yaml
  deprecated: {since: 0.3.0, replaced_by: nouvel-id, reason: "doublon de nouvel-id"}
  ```

  Les exercices dépréciés restent dans les versions publiées (des applications ont pu enregistrer l'identifiant).
  La CI refuse les identifiants disparus depuis la dernière version.

## 8. Ce que vérifient les contrôles

`python -m edb.validate` (et la CI sur chaque pull request) refuse : erreurs de schéma, identifiants inconnus,
identifiants ou clés YAML en double, nom de fichier ≠ identifiant, CRLF/tabulations, muscle dans deux rôles ou
avec sa propre portion, groupe hors stabilisateurs, textes ou libellés anglais/français manquants, textes à
compléter, noms ou synonymes en double, identifiants supprimés, exercices de rééducation sans référence. Il
avertit des traductions périmées et des doublons probables.

## 9. Sources

Privilégiez, dans l'ordre : références anatomiques (Terminologia Anatomica, Gray's Anatomy, Kendall *Muscles:
Testing and Function*), manuels de kinésiologie (Neumann), études à comité de lecture (EMG, biomécanique),
recommandations institutionnelles. Ajoutez la source dans `data/references.yaml` avec une citation complète.
Les blogs, vidéos et applications ne sont pas des sources.

## 10. Processus de revue

1. La CI doit être verte.
2. Un mainteneur vérifie l'anatomie, le nommage et l'originalité des textes.
3. Les exercices sont fusionnés en `proposed` ; une revue ultérieure les passe en `validated`.
4. Les versions sont étiquetées par les mainteneurs (`vX.Y.Z` = `version` de `data/dataset.yaml`).
