# Open Exercise DB

**An open, multilingual and anatomically detailed database of physical exercises — usable offline by any app, in any language.**

**[Browse the exercises online →](https://thehackdes.github.io/open-exercise-db/)** (search, filter by muscle and equipment)

[Français](README.fr.md) · [Catalog](docs/catalog/CATALOG.md) · [Contributing](CONTRIBUTING.md) · Data: CC BY 4.0 · Tooling: MIT

Open Exercise DB describes exercises (strength training, calisthenics, weightlifting, kettlebell, core, mobility...)
with their equipment, the muscles they work (primary, secondary, stabilizers) down to the muscle portion,
their biomechanics, and step-by-step instructions in several languages. It is a plain dataset: no server,
no account, no API key.

- **Stable ids** — `barbell-bench-press` never changes, whatever the language or wording.
- **Anatomy you can filter** — region › group › muscle › portion (e.g. *trunk › chest › pectoralis major › clavicular head*).
- **Multilingual from day one** — English (reference) and French; any language can be added.
- **Quality you can see** — every exercise says whether it is `proposed`, `validated` by a maintainer, or `referenced` (backed by sources).
- **Two ready-to-use files** per release, generated from the same sources: JSON and SQLite.

> Status: **0.1.0, early**. All data is currently `proposed` and the texts are `draft`: review is in progress.

## Get the data

Download the files of the [latest release](https://github.com/TheHackdes/open-exercise-db/releases/latest):

| File | Use it when |
|---|---|
| `exercise-db.json` | you want everything in one document (web, mobile, scripts) |
| `exercise-db.sqlite` | you want to query locally with SQL (Android, iOS, desktop, data analysis) |
| `SHA256SUMS` | you want to check the download (`sha256sum -c SHA256SUMS`) |

```bash
curl -LO https://github.com/TheHackdes/open-exercise-db/releases/latest/download/exercise-db.json
```

Pin a version (`/releases/download/v0.1.0/...`) and its checksum in your build: your app never depends on
the network at run time. Other ways to integrate (Git submodule, subtree, package...) are compared in
[docs/design/INTEGRATION_GUIDE.md](docs/design/INTEGRATION_GUIDE.md).

## Use it

**Python**
```python
import json
db = json.load(open("exercise-db.json", encoding="utf-8"))
for ex in db["exercises"]:
    text = ex["i18n"].get("fr") or ex["i18n"]["en"]          # language fallback
    print(ex["id"], text["name"], ex["muscles"]["primary"])
```

**JavaScript**
```js
const db = await (await fetch("exercise-db.json")).json();
const chest = db.exercises.filter(e => e.muscles.primary.some(m => m.startsWith("pectoralis_major")));
```

**SQL** — every exercise whose primary muscles belong to the *chest* group, with its French name:
```sql
SELECT e.id, t.name
FROM exercise e
JOIN exercise_translation t ON t.exercise_id = e.id AND t.lang = 'fr'
JOIN exercise_muscle m ON m.exercise_id = e.id AND m.role = 'primary'
WHERE m.muscle_id IN (SELECT descendant_id FROM muscle_closure WHERE ancestor_id = 'chest');
```

**Kotlin (Android, with the SQLite file copied into assets)**
```kotlin
val db = SQLiteDatabase.openDatabase(file.path, null, SQLiteDatabase.OPEN_READONLY)
check(db.version == 1) { "unsupported schema_version" }   // PRAGMA user_version = schema_version
```

**Language fallback** — ask for the user's language, then its declared `fallback`, then English, field by field.
Translations whose `status` is `draft` are usable but not reviewed yet; you may show a hint.

Attribution (required by CC BY 4.0): *"Exercise data: Open Exercise DB contributors, CC BY 4.0"* with a link to this repository.

## How the repository works

```
data/                     language-independent data (source of truth, YAML)
  dataset.yaml            version, languages
  exercises/<id>.yaml     one file per exercise
  taxonomy/               muscles, equipment, categories, vocabularies (movement patterns, joints...)
  references.yaml         bibliography
i18n/<lang>/              texts: exercises/<id>.yaml and taxonomy labels
schema/                   JSON Schemas of every file
tools/edb/                validation, build, scaffolding (Python)
docs/                     design documents, catalog, templates
media/                    reserved for future animations (separate licenses)
```

Each exercise is one small YAML file for the data plus one file per language for the texts, so a translation can
be proposed on its own and Git diffs stay readable. A build turns the sources into the JSON and SQLite files;
tests check that both contain exactly the same data. Details: [docs/design/ARCHITECTURE.md](docs/design/ARCHITECTURE.md)
and [docs/design/DATA_MODEL.md](docs/design/DATA_MODEL.md).

## Explorer site

[https://thehackdes.github.io/open-exercise-db/](https://thehackdes.github.io/open-exercise-db/) is a static site generated from the same data as the release files and deployed on every
push to `main` (`.github/workflows/pages.yml`). Sources in `site/` (plain HTML/CSS/JS, no build step);
preview locally with `python -m edb.site && python -m http.server -d _site`.

## Contribute

You do not need to know the architecture to add an exercise:

- **No Git?** Open a [*New exercise* issue](https://github.com/TheHackdes/open-exercise-db/issues/new/choose) and fill in the form.
- **With Git** (about 10 minutes):

```bash
git clone https://github.com/<you>/open-exercise-db && cd open-exercise-db
python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
git switch -c add-cable-fly
python -m edb.new                     # answers a few questions, creates data + en + fr files
# write the texts in i18n/en/exercises/<id>.yaml and i18n/fr/exercises/<id>.yaml
python -m edb.stamp fr <id>           # marks the French text as in sync with the English one
python -m edb.validate                # must print OK
python -m edb.build --catalog         # refreshes docs/catalog/
git add -A && git commit -m "data: add cable fly" && git push -u origin add-cable-fly
```

Then open a pull request: the checks run automatically and a maintainer reviews the anatomy.
Adding a **translation**, a **muscle**, an **equipment** or a **language** is explained in [CONTRIBUTING.md](CONTRIBUTING.md).

## Licenses

- Data (`data/`, `i18n/`, generated files): [CC BY 4.0](LICENSE-DATA).
- Tooling and schemas: [MIT](LICENSE).
- Media (future): each file carries its own license in its metadata.

This dataset is informational and is not medical advice.
