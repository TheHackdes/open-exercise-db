# Modèle de données

Les schémas font foi : [`schema/`](../../schema). Ce document les explique et montre comment le modèle couvre
les cas demandés.

## 1. Fichiers sources

| Fichier | Contenu | Schéma |
|---|---|---|
| `data/dataset.yaml` | nom, `version`, `schema_version`, licence, langue de référence, langues (`required`, `fallback`) | `dataset.schema.json` |
| `data/exercises/<id>.yaml` | données non linguistiques d'un exercice | `exercise.schema.json` |
| `data/taxonomy/muscles.yaml` | anatomie : `id`, `level`, `parent`, `latin`, `model_regions`, `note` | `taxonomy.schema.json#/$defs/muscles` |
| `data/taxonomy/equipment.yaml` | matériel : `id`, `category`, `parent`, `note` | `…/equipment` |
| `data/taxonomy/categories.yaml` | disciplines : `id`, `parent`, `requires_reference` | `…/categories` |
| `data/taxonomy/vocabularies.yaml` | listes ouvertes : schémas moteurs, plans, articulations, positions, environnement, mesures… | `…/vocabularies` |
| `data/references.yaml` | bibliographie | `references.schema.json` |
| `i18n/<lang>/exercises/<id>.yaml` | textes d'un exercice dans une langue | `translation.schema.json` |
| `i18n/<lang>/taxonomy/*.yaml` | libellés (`name`, `synonyms`, `description`) des ids de taxonomie | `…/labels`, `…/vocabulary_labels` |

## 2. Exercice

| Champ | Obligatoire | Description |
|---|---|---|
| `id` | oui | kebab-case anglais, permanent, = nom du fichier |
| `status` | oui | `proposed` (contribution non relue) · `validated` (relue par un mainteneur) · `referenced` (validée **et** appuyée par ≥ 1 référence) |
| `categories` | oui | ≥ 1 id de `categories.yaml` (hiérarchique : `powerlifting` ⊂ `strength`) |
| `difficulty` | non | `beginner` · `intermediate` · `advanced` · `null` |
| `tracking` | oui | ce qu'une application enregistre par série : `reps`, `weight`, `added_weight`, `assistance_weight`, `duration`, `distance` |
| `biomechanics.movement_pattern` | oui | poussée/tirage horizontal·vertical, squat, charnière, fente, porté, anti-extension, flexion du coude… |
| `biomechanics.mechanics` | oui | `compound` (polyarticulaire) · `isolation` |
| `biomechanics.laterality` | oui | `bilateral` · `unilateral` · `alternating` |
| `biomechanics.resistance` | oui | `external_load` · `bodyweight` · `elastic` · `none` |
| `biomechanics.force` | non | `push` · `pull` · `static` · `mixed` |
| `biomechanics.kinetic_chain` | non | `open` · `closed` |
| `biomechanics.contraction` | non | `concentric`, `eccentric`, `isometric` |
| `biomechanics.planes` | non | `sagittal`, `frontal`, `transverse` |
| `biomechanics.body_position` | non | debout, assis, allongé sur le dos, suspendu, en appui sur les bras, planche… |
| `biomechanics.joints` | non | articulations principalement mobilisées |
| `equipment[]` | oui (≥ 1 `primary`) | `{id, role: primary/secondary/optional, alternatives?: [ids]}` |
| `environment` | non | support ou espace requis : sol, mur, ancrage en hauteur, eau… |
| `muscles.primary / secondary / stabilizers` | oui (primary ≥ 1) | ids de `muscles.yaml` ; voir [anatomy-classification.md](../anatomy-classification.md) |
| `variant_of` | non | id de l'exercice dont celui-ci est une variante |
| `media[]` | non (vide en v0.1) | voir §6 |
| `references` | non | ids de `references.yaml` |
| `deprecated` | non | `{since, replaced_by?, reason}` |
| `created`, `modified` | oui | `AAAA-MM-JJ` |

Propriétés biomécaniques retenues parce qu'elles servent à filtrer ou à paramétrer une application
(schéma moteur, polyarticulaire, latéralité, type de résistance, mesures). Plans, chaîne cinétique, articulations
et position sont facultatifs : utiles pour l'analyse et les futurs médias, mais pas indispensables à une saisie.
L'amplitude chiffrée et les poids musculaires ont été écartés ([ARCHITECTURE §8](ARCHITECTURE.md)).

### Matériel : principal, secondaire, optionnel, variantes

- `primary` : sans lui l'exercice n'existe pas (barre, poulie basse, barre de traction).
- `secondary` : nécessaire mais accessoire (banc, poignée de poulie, rack).
- `optional` : améliore ou adapte (ceinture de lest, élastique d'assistance, tapis).
- `alternatives` : équipement **interchangeable sans changer l'exercice** (station de dips ↔ barres parallèles).
- Un changement de matériel qui modifie le mouvement ou la courbe de résistance (haltères ↔ poulie) crée **un autre
  exercice**, relié par `variant_of`. Une application peut ainsi proposer « les variantes » et filtrer par matériel.
- `parent` dans `equipment.yaml` : `cable_high_pulley` est une sorte de `cable_station` ; filtrer sur la poulie
  inclut ses enfants.

## 3. Traduction

`name` (obligatoire), `aliases`, `description`, `instructions` (obligatoire en anglais), `tips`,
`common_mistakes`, `status` (`draft`/`reviewed`), `based_on` (empreinte du texte anglais, langues autres que
l'anglais). L'empreinte = 8 premiers caractères hexadécimaux du SHA-256 du JSON trié de
`{name, description, instructions, tips, common_mistakes}` (`tools/edb/fingerprint.py`).

## 4. Fichier JSON distribué (`exercise-db.json`)

```jsonc
{
  "name": "Open Exercise DB", "version": "0.1.0", "schema_version": 1,
  "license": "CC-BY-4.0", "attribution": "…", "reference_language": "en",
  "languages": [{"code": "en", "required": true}, {"code": "fr", "required": true}],
  "taxonomies": {
    "muscles":    [{"id": "pectoralis_major", "level": "muscle", "parent": "chest", "latin": "…",
                    "labels": {"en": {"name": "Pectoralis major"}, "fr": {"name": "Grand pectoral"}}}],
    "equipment":  [ … ], "categories": [ … ],
    "vocabularies": {"movement_pattern": [{"id": "horizontal_push", "labels": { … }}], …}
  },
  "references": [ … ],
  "exercises": [{ …champs de l'exercice…, "i18n": {"en": { … }, "fr": { … }} }]
}
```

Clés triées, listes triées par id : deux builds identiques produisent le même fichier.

## 5. Fichier SQLite distribué (`exercise-db.sqlite`)

`PRAGMA user_version` = `schema_version`. Tables : `meta`, `language`, `muscle`, `equipment`, `category`,
`vocabulary`, `label(kind, id, lang, name, synonyms_json, description)`, `reference`, `exercise`,
`exercise_category`, `exercise_muscle(exercise_id, muscle_id, role ∈ primary|secondary|stabilizer)`,
`exercise_equipment(…, role, alternatives_json, position)`, `exercise_attribute(exercise_id, vocabulary, value)`
pour les champs multivalués (tracking, contraction, plane, joint, environment), `exercise_reference`,
`exercise_translation`, `media`. Vue `muscle_closure(ancestor_id, descendant_id)` pour filtrer par région,
groupe ou muscle. Index sur `exercise_muscle(muscle_id, role)` et `exercise_equipment(equipment_id)`.

## 6. Médias (réservé, vide en v0.1)

```yaml
media:
  - id: side-loop                # unique dans l'exercice
    kind: animation              # image | animation | video | svg | model3d
    path: media/barbell-bench-press/side-loop.webm
    main: true                   # média principal
    variant: "close grip"        # variante visuelle (facultatif)
    angle: side                  # front | back | side | three_quarter | top | other
    highlights:                  # par défaut : les muscles de l'exercice
      primary: [pectoralis_major]
      secondary: [deltoid_anterior, triceps_brachii]
      stabilizers: [rotator_cuff]
    annotations: [{key: bar_touches_chest, time_s: 1.2}]   # libellés dans i18n (clé)
    license: CC-BY-4.0
    author: "…"
    source_url: https://…
    generated_by: {tool: blender, version: "4.2", rig: "…", params: { … }}
```

Le lien muscle → zone affichée passe par `model_regions` dans `muscles.yaml` ([MEDIA_ROADMAP](MEDIA_ROADMAP.md)).

## 7. Mise à l'épreuve du modèle (12 exercices de référence)

| Exercice | Ce qu'il teste | Choix |
|---|---|---|
| Développé couché barre | muscle entier vs portions | `pectoralis_major` primaire (toutes portions travaillent) ; banc `secondary`, rack `optional` |
| Développé incliné haltères | portion précise ; variante | `pectoralis_major_clavicular` primaire, sternocostale secondaire ; `variant_of: barbell-bench-press` |
| Squat | muscles biarticulaires | quadriceps + grand fessier primaires ; ischio-jambiers **non** cités (activité faible), grand adducteur secondaire |
| Soulevé de terre | portions fonctionnelles ; stabilisateurs | chef **long** du biceps fémoral seulement (le court ne croise pas la hanche) ; trapèze, dorsaux, avant-bras en stabilisateurs |
| Curl haltères / curl poulie | même muscles, matériel différent | deux exercices, `variant_of`, barre de poulie avec `alternatives: [ez_bar]` |
| Tractions / tirage vertical | poids du corps vs charge ; chaîne fermée vs ouverte | traction : `bodyweight`, mesures `reps, added_weight, assistance_weight`, chaîne fermée ; tirage : `external_load`, chaîne ouverte |
| Élévations latérales | portion ; conflit parent/enfant | `deltoid_lateral` primaire ; supra-épineux secondaire donc pas `rotator_cuff` en stabilisateur (refusé par le validateur) |
| Dips | équipement interchangeable ; variation de posture | `dip_station` avec `alternatives: [parallel_bars]` ; triceps + portion sternocostale primaires, l'effet de l'inclinaison du buste est décrit dans le texte |
| Pompes | omoplates libres ; environnement | dentelé antérieur secondaire ; `environment: [floor]` ; groupe `abdominals` en stabilisateur |
| Gainage | isométrie, durée | `contraction: [isometric]`, `tracking: [duration]`, `force: static`, schéma `anti_extension` |
