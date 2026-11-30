# Open Exercise DB

**Une base de données d'exercices physiques ouverte, multilingue et anatomiquement détaillée — utilisable hors ligne par n'importe quelle application.**

**[Parcourir les exercices en ligne →](https://thehackdes.github.io/open-exercise-db/#lang=fr)** (recherche, filtres par muscle et par matériel)

[English](README.md) · [Catalogue](docs/catalog/CATALOG.fr.md) · [Contribuer](CONTRIBUTING.fr.md) · Données : CC BY 4.0 · Outils : MIT

Open Exercise DB décrit des exercices (musculation, callisthénie, haltérophilie, kettlebell, gainage, mobilité…)
avec leur matériel, les muscles sollicités (principaux, secondaires, stabilisateurs) jusqu'à la portion musculaire,
leur biomécanique et des instructions pas à pas en plusieurs langues. C'est un simple jeu de données : ni serveur,
ni compte, ni clé d'API.

- **Identifiants stables** — `barbell-bench-press` ne change jamais, quelle que soit la langue ou la formulation.
- **Anatomie filtrable** — région › groupe › muscle › portion (ex. *tronc › pectoraux › grand pectoral › portion claviculaire*).
- **Multilingue dès le départ** — anglais (langue de référence) et français ; toute langue peut être ajoutée.
- **Qualité visible** — chaque exercice indique s'il est `proposed` (proposé), `validated` (validé par un mainteneur) ou `referenced` (appuyé par des sources).
- **Deux fichiers prêts à l'emploi** à chaque version, générés depuis les mêmes sources : JSON et SQLite.

> Statut : **0.1.0, début du projet**. Toutes les données sont `proposed` et les textes `draft` : la relecture est en cours.

## Récupérer les données

Téléchargez les fichiers de la [dernière version](https://github.com/TheHackdes/open-exercise-db/releases/latest) :

| Fichier | À utiliser si |
|---|---|
| `exercise-db.json` | vous voulez tout dans un seul document (web, mobile, scripts) |
| `exercise-db.sqlite` | vous voulez interroger localement en SQL (Android, iOS, bureau, analyse) |
| `SHA256SUMS` | vous voulez vérifier le téléchargement (`sha256sum -c SHA256SUMS`) |

```bash
curl -LO https://github.com/TheHackdes/open-exercise-db/releases/latest/download/exercise-db.json
```

Épinglez une version (`/releases/download/v0.1.0/...`) et son empreinte dans votre build : votre application ne
dépend jamais du réseau à l'exécution. Les autres méthodes (sous-module Git, subtree, paquet…) sont comparées dans
[docs/design/INTEGRATION_GUIDE.md](docs/design/INTEGRATION_GUIDE.md).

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
media/                    réservé aux futures animations (licences séparées)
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
- Médias (à venir) : chaque fichier porte sa propre licence dans ses métadonnées.

Ces données sont informatives et ne constituent pas un avis médical.
