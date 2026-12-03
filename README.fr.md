<p align="center">
  <img src="docs/assets/logo.svg" width="112" height="112" alt="Logo Open Exercise DB : un haltère au-dessus de lignes de données">
</p>

<h1 align="center">Open Exercise DB</h1>

<p align="center">
  <b>Une base d'exercices ouverte et multilingue, avec l'anatomie jusqu'à la portion musculaire.</b><br>
  Des fichiers JSON + SQLite à embarquer dans votre application — ni serveur, ni compte, ni clé d'API.
</p>

<div align="center">

[![Validate](https://img.shields.io/github/actions/workflow/status/TheHackdes/open-exercise-db/validate.yml?branch=main&label=validate)](https://github.com/TheHackdes/open-exercise-db/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/TheHackdes/open-exercise-db?color=c5f23a&labelColor=1b1d17)](https://github.com/TheHackdes/open-exercise-db/releases/latest)
[![Exercices](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fthehackdes.github.io%2Fopen-exercise-db%2Fdata%2Fcatalog.json&query=%24.exercises.length&label=exercices&color=c5f23a&labelColor=1b1d17)](https://thehackdes.github.io/open-exercise-db/#lang=fr)
[![Licence des données](https://img.shields.io/badge/donn%C3%A9es-CC%20BY%204.0-lightgrey)](LICENSE-DATA)
[![Licence du code](https://img.shields.io/badge/code-MIT-lightgrey)](LICENSE)

</div>

<p align="center">
  <a href="https://thehackdes.github.io/open-exercise-db/#lang=fr"><b>Parcourir les exercices →</b></a> ·
  <a href="https://github.com/TheHackdes/open-exercise-db/releases/latest">Télécharger</a> ·
  <a href="docs/catalog/CATALOG.fr.md">Catalogue</a> ·
  <a href="CONTRIBUTING.fr.md">Contribuer</a> ·
  <a href="README.md">English</a>
</p>

<p align="center">
  <img src="media/barbell-bench-press/three-quarter.webp" width="360" alt="Image d'une animation générée : un mannequin aspect bois fait un développé couché à la barre, pectoraux en rouge, deltoïdes antérieurs et triceps en orange">
</p>

> [!NOTE]
> **Statut : 0.3.0, début du projet.** Tous les exercices sont `proposed` et tous les textes `draft` pendant la
> relecture anatomique. Les identifiants sont déjà stables : jamais renommés ni supprimés, seulement dépréciés.

## Contenu

| | |
|---|---|
| 🏋️ **Exercices** | musculation, machines, poids libres, callisthénie, haltérophilie, kettlebell, gainage, mobilité |
| 🫀 **Anatomie** | région › groupe › muscle › portion, avec les rôles `primary`, `secondary`, `stabilizers` |
| 🧰 **Matériel** | 67 types hiérarchisés (ex. *machine › machine à abdominaux*), avec un rôle par exercice |
| 📐 **Biomécanique** | schéma moteur, force, mécanique, latéralité, plans, articulations, position du corps |
| 🌍 **Langues** | anglais (référence) et français, repli champ par champ ; toute langue peut être ajoutée |
| 🎞️ **Animations** | courtes boucles générées par code, muscles sollicités colorés sur le mannequin |
| 🔑 **Identifiants stables** | `barbell-bench-press` ne change jamais, quelle que soit la langue ou la formulation |

## Pourquoi celle-ci

- **Utilisable dans une application commerciale** : données en CC BY 4.0 (attribution seule, sans partage à l'identique), outils en MIT.
- **Filtrable par vraie anatomie** : demandez la *portion claviculaire du grand pectoral* ou tout le groupe *pectoraux*.
- **Hors ligne par conception** : épinglez une version et son SHA-256 ; rien n'est téléchargé à l'exécution.

Quand choisir autre chose : s'il vous faut dès aujourd'hui plusieurs centaines d'exercices en anglais, partez de
[free-exercise-db](https://github.com/yuhonas/free-exercise-db) ; s'il vous faut une API hébergée et un carnet
d'entraînement, regardez [wger](https://github.com/wger-project/wger) (ses données sont en CC BY-SA).

## Récupérer les données

| Fichier | À utiliser si |
|---|---|
| `exercise-db.json` | vous voulez tout dans un seul document (web, mobile, scripts) |
| `exercise-db.sqlite` | vous voulez interroger localement en SQL (Android, iOS, bureau, analyse) |
| `media-vX.Y.Z.zip` | vous voulez les fichiers d'animation (MP4, WebM avec transparence, image WebP) |
| `SHA256SUMS` | vous voulez vérifier le téléchargement (`sha256sum -c SHA256SUMS`) |

```bash
curl -LO https://github.com/TheHackdes/open-exercise-db/releases/download/v0.3.0/exercise-db.json
curl -LO https://github.com/TheHackdes/open-exercise-db/releases/download/v0.3.0/SHA256SUMS
sha256sum -c --ignore-missing SHA256SUMS
```

Épinglez une version et son empreinte dans votre build. Les autres méthodes (sous-module Git, subtree, paquet…)
sont comparées dans [docs/design/INTEGRATION_GUIDE.md](docs/design/INTEGRATION_GUIDE.md).

## L'utiliser

**Python**
```python
import json
db = json.load(open("exercise-db.json", encoding="utf-8"))
for ex in db["exercises"]:
    texte = ex["i18n"].get("fr") or ex["i18n"]["en"]          # repli linguistique
    print(ex["id"], texte["name"], ex["muscles"]["primary"])
```

**SQL** — tous les exercices dont un muscle principal appartient au groupe *pectoraux*, avec leur nom français :
```sql
SELECT e.id, t.name
FROM exercise e
JOIN exercise_translation t ON t.exercise_id = e.id AND t.lang = 'fr'
JOIN exercise_muscle m ON m.exercise_id = e.id AND m.role = 'primary'
WHERE m.muscle_id IN (SELECT descendant_id FROM muscle_closure WHERE ancestor_id = 'chest');
```

**Repli linguistique** — langue de l'utilisateur, puis son `fallback` déclaré, puis l'anglais, champ par champ.
Une traduction `draft` est utilisable mais pas encore relue ; vous pouvez l'indiquer.

Attribution (exigée par CC BY 4.0) : *« Données d'exercices : contributeurs d'Open Exercise DB, CC BY 4.0 »* avec un lien vers ce dépôt.

## Organisation du dépôt

```
data/                     données indépendantes de la langue (source de vérité, YAML)
  dataset.yaml            version, langues
  exercises/<id>.yaml     un fichier par exercice
  taxonomy/               muscles, matériel, catégories, vocabulaires (schémas moteurs, articulations…)
  references.yaml         bibliographie
i18n/<langue>/            textes : exercises/<id>.yaml et libellés des taxonomies
schema/                   schémas JSON de chaque fichier
tools/edb/                validation, génération, création d'exercice (Python)
docs/                     documents de conception, catalogue, modèles
media/                    animations générées (licence indiquée par fichier)
```

## Animations

Les exercices peuvent avoir une courte animation en boucle, **générée par code** (même mannequin et même matériel
partout), avec les muscles sollicités colorés sur le corps : voir [animation/README.md](animation/README.md). Les
fichiers sont dans `media/`, leurs métadonnées dans le champ `media` (JSON) et la table `media` (SQLite). Premier
exercice animé : le développé couché à la barre.

## Site de consultation

[https://thehackdes.github.io/open-exercise-db/](https://thehackdes.github.io/open-exercise-db/#lang=fr) est un site statique généré à partir des mêmes données que les fichiers de release et
redéployé à chaque push sur `main` (`.github/workflows/pages.yml`). Sources dans `site/` (HTML/CSS/JS sans
étape de build) ; aperçu local : `python -m edb.site && python -m http.server -d _site`.

## Contribuer

Pas besoin de connaître l'architecture pour ajouter un exercice :

- **Sans Git ?** Ouvrez une [issue « New exercise »](https://github.com/TheHackdes/open-exercise-db/issues/new/choose) et remplissez le formulaire.
- **Avec Git** (une dizaine de minutes) :

```bash
git clone https://github.com/<vous>/open-exercise-db && cd open-exercise-db
python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
git switch -c ajout-ecarte-poulie
python -m edb.new                     # quelques questions, crée les fichiers data + en + fr
# rédigez les textes dans i18n/en/exercises/<id>.yaml et i18n/fr/exercises/<id>.yaml
python -m edb.stamp fr <id>           # indique que le texte français suit le texte anglais
python -m edb.validate                # doit afficher OK
python -m edb.build --catalog         # met à jour docs/catalog/
git add -A && git commit -m "data: add cable fly" && git push -u origin ajout-ecarte-poulie
```

Ouvrez ensuite une pull request : les vérifications tournent automatiquement et un mainteneur relit l'anatomie.
Ajouter une **traduction**, un **muscle**, un **matériel** ou une **langue** : voir [CONTRIBUTING.fr.md](CONTRIBUTING.fr.md).

## Licences

- Données (`data/`, `i18n/`, fichiers générés) : [CC BY 4.0](LICENSE-DATA).
- Outils et schémas : [MIT](LICENSE).
- Médias : chaque fichier porte sa propre licence dans ses métadonnées (animations générées : CC BY 4.0).

Ces données sont informatives et ne constituent pas un avis médical.
