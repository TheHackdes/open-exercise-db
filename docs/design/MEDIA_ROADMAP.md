# Évolution vers les médias et la représentation anatomique

**État (v0.2.0)** : le pipeline d'animation procédurale est en place (§ 7) et le développé couché à la barre est le
premier exercice animé. Les autres exercices suivront, un fichier de mouvement à la fois.

## 1. Besoin

Pour chaque exercice, une courte animation en boucle montrant l'exécution, avec les muscles mis en surbrillance
selon trois intensités (principaux, secondaires, stabilisateurs), sous plusieurs angles, sans service propriétaire.

## 2. Formats étudiés

| Format | Avantages | Limites | Verdict |
|---|---|---|---|
| GIF | universel | 256 couleurs, lourd, pas de transparence correcte | sortie de compatibilité seulement |
| Vidéo courte en boucle (WebM VP9/AV1, MP4 H.264) | léger, net, lu partout | surbrillance figée dans l'image | **format de diffusion principal** |
| WebP / AVIF animé | léger, transparence | lecture moins universelle que la vidéo | alternative à la vidéo pour les vignettes |
| SVG animé | vectoriel, minuscule, **surbrillance dynamique par muscle** (couleur choisie par l'app) | coûteux à produire pour un mouvement réaliste | **étape 1** pour des cartes musculaires statiques |
| Modèle 3D interactif (glTF 2.0) | angle libre, surbrillance dynamique | moteur 3D dans l'app, poids, complexité | option avancée, pas par défaut |
| Squelette animé + modèle anatomique | une animation par exercice réutilisable pour tous les rendus | demande un rig et un modèle libres | **source de production** recommandée |

## 3. Architecture recommandée

```
modèle anatomique libre (glTF, muscles = maillages nommés)
        + animation du squelette par exercice (glTF / BVH)
        │  rendu automatisé (Blender en ligne de commande, open source)
        ▼
 vidéos/WebP par angle, couches de surbrillance  ──► media/<exercise-id>/…  + métadonnées `media[]`
 cartes SVG statiques (avant/arrière) ────────────► coloriées par l'app à partir de `muscles` + `model_regions`
```

1. **Étape 1 — carte musculaire SVG** (faible coût, forte valeur) : deux silhouettes (face, dos) dont chaque
   chemin porte l'id d'une région ; `model_regions` de `muscles.yaml` relie chaque muscle/portion aux chemins.
   L'application colore elle-même selon le rôle : aucun fichier par exercice n'est nécessaire.
2. **Étape 2 — animations rendues** : un fichier d'animation par exercice, rendu par Blender en vidéo en boucle
   (plusieurs angles) avec les matériaux des muscles cités en surbrillance. Les paramètres de génération sont
   enregistrés dans `generated_by` pour reproduire le rendu.
3. **Étape 3 (option)** — distribution du glTF lui-même pour les applications qui veulent la 3D interactive.

Les médias ne sont **pas** inclus dans `exercise-db.json` / `.sqlite` (seulement leurs métadonnées) : ils seront
publiés comme fichiers séparés de la release (archive `media-vX.Y.Z.zip`) pour garder la base légère.

## 4. Ce qui est déjà prévu dans le modèle

- `media[]` validé par le schéma : plusieurs médias, `main`, `variant`, `angle`, `highlights` par rôle (défaut =
  muscles de l'exercice), `annotations` (clés traduisibles, horodatage, muscle visé), `license`, `author`,
  `source_url`, `generated_by {tool, version, model, rig, params}`.
- `model_regions` dans `muscles.yaml` pour la correspondance muscle → maillage/chemin.
- Le chemin `media/…` est contraint par le schéma ; le dossier `media/` a son README de licences.

## 5. Licences et provenance

- Chaque média porte sa licence ; CC BY 4.0 ou CC0 recommandées, jamais de licence non commerciale.
- Modèles 3D et rigs : uniquement sous licence libre compatible (vérifier chaque source, comme dans
  [SOURCES_AUDIT](SOURCES_AUDIT.md)).
- Médias générés par IA : autorisés seulement si l'outil et le modèle le permettent, avec `generated_by`
  renseigné ; interdit d'utiliser des images sous licence (RepDB, etc.) comme entrée.

## 6. Prérequis avant de commencer

1. Trouver et auditer un modèle anatomique et un rig libres.
2. Remplir `model_regions` pour tous les muscles cités par au moins un exercice (test à ajouter : tout muscle
   cité a au moins une région).
3. Ajouter à la validation : existence des fichiers `media/…`, présence de la licence, taille maximale.

## 7. Réalisation : mannequin procédural (v0.2.0)

Plutôt qu'un modèle anatomique importé (licences BY-SA, rig à refaire) ou une vidéo générée par IA (personnage et
matériel qui changent d'une vidéo à l'autre), les animations sont **générées par code** :

- `animation/rig.yaml` : squelette d'un mannequin de 1,80 m ; `animation/muscles.yaml` : un « ventre » ellipsoïdal
  par muscle ou portion de la taxonomie, tendu entre origine et insertion (contrainte *Stretch To*) ;
  `animation/props.yaml` : matériel en primitives ; `animation/motions/<id>.yaml` : quelques poses-clés, le reste
  par cinématique inverse et interpolation.
- `python -m edb.anim render <id>` : plan de scène calculé et testé en Python (`tools/edb/anim/`), instancié par
  Blender en ligne de commande (`tools/blender/build_scene.py`, moteur Workbench), encodé par ffmpeg en MP4
  (H.264, fond `#F5F3EC`), WebM (VP9 avec transparence) et poster WebP, 720 × 720, 24 i/s, dans `media/<id>/`.
- Les couleurs viennent des rôles musculaires des données (principal rouge, secondaire orange, stabilisateur
  jaune) : changer la classification puis relancer le rendu suffit. `spec_hash` dans `generated_by` permet de
  savoir si une vidéo est à jour (`python -m edb.anim check`, exécuté par la CI).
- Les métadonnées vont dans `media:` de l'exercice (chemin MP4, `alternates` WebM, `poster`, angle, licence
  CC BY 4.0, `generated_by`) et donc dans `exercise-db.json` et la table `media` de `exercise-db.sqlite` ; le site
  copie les fichiers et les affiche dans la fiche.
- Limites assumées : style schématique, muscles profonds dessinés seulement quand ils sont cités (projection),
  mains sans doigts, pas de rotation fine de l'avant-bras.
