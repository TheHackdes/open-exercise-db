# Contributing to Open Exercise DB

[Français](CONTRIBUTING.fr.md)

Thank you! This guide covers every kind of contribution. If anything is unclear, open an issue: unclear
documentation is a bug.

## 1. Ground rules

1. **Write in your own words.** Never copy or translate text, lists or images from a website, an app, a book or
   another dataset — even "free" ones. Facts (that a squat works the quadriceps) are free; wording is not.
   Datasets whose license forbids redistribution (for example RepDB, ExRx) must not be used at all.
2. **Ids are permanent.** Once released, an id is never renamed or deleted; it can only be deprecated (§7).
3. **Do not overstate.** A new exercise is `status: proposed`. Only a maintainer sets `validated`; `referenced`
   requires at least one entry in `references`.
4. By contributing you agree to publish data under **CC BY 4.0** and code under **MIT**.

## 2. Setup (once)

```bash
git clone https://github.com/<you>/open-exercise-db && cd open-exercise-db
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m edb.validate     # → OK: ...
```

## 3. Add an exercise

```bash
git switch -c add-<id>
python -m edb.new          # or copy docs/templates/exercise.template.yaml by hand
```

This creates `data/exercises/<id>.yaml`, `i18n/en/exercises/<id>.yaml` and `i18n/fr/exercises/<id>.yaml`.
Fill in the texts (the validator refuses `TODO` placeholders), then:

```bash
python -m edb.stamp fr <id>      # only once the French text says the same as the English one
python -m edb.validate
python -m edb.build --catalog
git add -A && git commit -m "data: add <id>" && git push -u origin add-<id>
```

If you cannot write French, omit `--name-fr`: the validator will report the missing translation and a
maintainer or another contributor will add it before merging.

### Naming conventions

| Thing | Convention | Example |
|---|---|---|
| Exercise id | English, lowercase, hyphens, equipment first when it distinguishes variants | `incline-dumbbell-press`, `cable-curl` |
| Taxonomy id | English, lowercase, underscores | `pectoralis_major_clavicular`, `cable_high_pulley` |
| File name | `<id>.yaml` (never `.yml`) | `data/exercises/pull-up.yaml` |
| Names in texts | Sentence case, the name people actually use | "Barbell bench press", "Développé couché à la barre" |

One exercise = one movement with one main equipment set-up. A dumbbell curl and a cable curl are two exercises
(linked with `variant_of`); a dip on a dip station or on parallel bars is one exercise
(`alternatives: [parallel_bars]`).

### Required fields

Data: `id`, `status`, `categories`, `tracking`, `biomechanics.{movement_pattern, mechanics, laterality, resistance}`,
`equipment` (≥ 1 `primary`), `muscles.primary` (≥ 1), `created`, `modified`.
English text: `name`, `instructions`, `status`. Other languages: `name`, `status`.

To preview your change in the explorer site: `python -m edb.site && python -m http.server -d _site`, then open
<http://localhost:8000>.

## 4. Classify the muscles

Read [docs/anatomy-classification.md](docs/anatomy-classification.md). In short:

- **primary** — the muscles the exercise is chosen for and that do most of the work;
- **secondary** — muscles that clearly help produce the movement;
- **stabilizers** — muscles that hold a joint or the posture still without producing the movement.

Cite a **muscle** or a **portion** (groups such as `rotator_cuff` or `abdominals` only as stabilizers).
Never list a muscle together with one of its portions. Explain any non-obvious choice with a `# comment`.

## 5. Add or fix a translation

- Texts live in `i18n/<lang>/exercises/<id>.yaml`; English is the reference language.
- Translate the meaning, not word by word; use the vocabulary of gyms in that language.
- After checking that the translation matches the current English text, run
  `python -m edb.stamp <lang> <id>`. When the English text changes later, the validator warns that the
  translation may be outdated.
- `status: reviewed` means a second person has proofread it; otherwise keep `draft`.
- **New language:** add it to `languages` in `data/dataset.yaml` (`required: false` until complete), create
  `i18n/<lang>/taxonomy/` with the four label files, then translate exercises in any order.

## 6. Add a muscle, an equipment, a category or a vocabulary value

1. Add the entry to the right file of `data/taxonomy/` (keep the grouping and comments).
2. Add its label in **every required language** (`i18n/en/taxonomy/…`, `i18n/fr/taxonomy/…`).
3. Muscles: give `level`, `parent` and the Terminologia Anatomica `latin` name; cite your source in the PR.
4. Equipment: choose the `category`; use `parent` when it is a kind of an existing item.

The validator checks parents, cycles, levels, labels and that an id is not used in two taxonomies.

## 7. Change or remove something

- **Fix data**: edit the file and update `modified`.
- **Remove a duplicate or rename**: never delete the file. Mark it

  ```yaml
  deprecated: {since: 0.3.0, replaced_by: new-id, reason: "duplicate of new-id"}
  ```

  Deprecated exercises stay in releases (apps may have stored the id) and need no new translations.
  CI refuses ids that disappeared since the last release.

## 8. What the checks verify

`python -m edb.validate` (and CI on every pull request) refuses: schema errors, unknown ids (muscles, equipment,
categories, vocabularies, references, `variant_of`, `replaced_by`), duplicated ids or YAML keys, file name ≠ id,
CRLF/tabs, a muscle in two roles or with its own portion, groups outside stabilizers, missing English/French
texts or labels, placeholder texts, duplicated names or aliases, removed ids, rehabilitation exercises without
references. It warns about outdated translations and probable duplicates. `pytest` checks the tooling and that the
JSON and SQLite files contain the same data.

## 9. Sources

Prefer, in order: anatomy references (Terminologia Anatomica, Gray's Anatomy, Kendall's *Muscles: Testing and
Function*), kinesiology textbooks (Neumann), peer-reviewed studies (EMG, biomechanics), institutional guidelines.
Add a source to `data/references.yaml` with a complete citation and cite its id from the exercise.
Blogs, videos and apps are not sources.

## 10. Review process

1. CI must be green.
2. A maintainer checks the anatomy, the naming and that the texts are original.
3. Exercises are merged as `proposed`; a later review moves them to `validated`.
4. Releases are tagged by maintainers (`vX.Y.Z` = `version` in `data/dataset.yaml`); see
   [docs/design/ARCHITECTURE.md](docs/design/ARCHITECTURE.md) for the versioning rules.
