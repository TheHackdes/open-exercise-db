# Guide d'intégration

Ce guide s'adresse à toute application qui veut utiliser Open Exercise DB. TheHackdes Gym sert d'exemple
concret (§5) ; rien dans le référentiel ne dépend de cette application.

## 1. Principes

1. **Épinglez une version et son empreinte.** Téléchargez `exercise-db.json` ou `.sqlite` d'une release précise
   (`vX.Y.Z`) au moment du build et vérifiez le SHA-256 publié dans `SHA256SUMS`. L'application n'a besoin
   d'aucun accès réseau à l'exécution.
2. **Stockez les identifiants, pas les noms.** Les ids (`barbell-bench-press`, `pectoralis_major`) sont
   permanents ; les noms peuvent être corrigés à chaque version.
3. **Vérifiez `schema_version`** (champ JSON ou `PRAGMA user_version`) et refusez une version que vous ne
   connaissez pas ; ignorez les champs et valeurs de vocabulaire inconnus.
4. **Gérez les dépréciations.** Un exercice déprécié reste présent avec `deprecated.replaced_by` : masquez-le du
   catalogue mais gardez-le lisible pour l'historique, ou migrez l'historique vers `replaced_by`.
5. **Appliquez le repli linguistique** champ par champ : langue de l'utilisateur → son `fallback` → `en`.
6. **Créditez** : « Données d'exercices : contributeurs d'Open Exercise DB, CC BY 4.0 » + lien.

## 2. Méthodes d'intégration comparées

| Méthode | Avantages | Inconvénients | Pour qui |
|---|---|---|---|
| **Téléchargement d'une release** (JSON/SQLite + SHA-256) | aucun couplage Git, fichiers prêts à l'emploi, empreinte vérifiable, indépendant du langage | une étape de script au build | **recommandé pour toutes les applications** |
| Import JSON direct (copie du fichier dans le dépôt de l'app) | le plus simple | mise à jour manuelle, pas de vérification automatique | prototypes |
| Import SQLite (fichier embarqué) | requêtes SQL, index, aucun parsing | taille un peu supérieure, schéma SQL à suivre | Android/iOS/desktop |
| Git submodule | version exacte référencée par commit | sources YAML et non fichiers prêts : il faut lancer le build ; expérience Git pénible | outils qui veulent les sources |
| Git subtree | sources copiées dans le dépôt de l'app | historique mélangé, mises à jour lourdes | rarement utile |
| Dépendance Git (pip/npm vers une URL Git) | familier aux développeurs | dépend de l'écosystème, toujours les sources | scripts Python/JS |
| Paquet distribuable (npm, PyPI, Maven) | installation en une ligne | à publier et maintenir pour chaque écosystème | **plus tard**, si la demande existe (le paquet ne ferait qu'embarquer les fichiers de release) |

## 3. Versionnement côté consommateur

| Changement de version | Action côté application |
|---|---|
| PATCH (`0.1.0 → 0.1.1`) | mettre à jour sans revue : textes et classifications corrigés |
| MINOR (`0.1 → 0.2`) | nouveaux exercices/langues/ids ; traiter les nouvelles dépréciations |
| MAJOR (`0.x → 1.0`, ou `schema_version` différent) | lire le CHANGELOG, adapter le code de lecture |

Tant que la version est `0.x`, la règle de dépréciation s'applique déjà : aucun id publié ne disparaît sans
avoir été déprécié auparavant.

## 4. Exemples de lecture

Voir le [README](../../README.md#use-it) (Python, JavaScript, SQL, Kotlin). Requête SQLite par matériel disponible
— exercices faisables avec uniquement le matériel de l'utilisateur :

```sql
SELECT e.id FROM exercise e
WHERE e.deprecated_since IS NULL
  AND NOT EXISTS (
    SELECT 1 FROM exercise_equipment x
    WHERE x.exercise_id = e.id AND x.role IN ('primary', 'secondary')
      AND x.equipment_id NOT IN ('bodyweight', 'dumbbell', 'bench_adjustable'));
```

## 5. Exemple concret : TheHackdes Gym

**Situation actuelle de l'application** (relevée le 2026-11-30, sans rien modifier) : le script
`tools/dataset/build_pack.py` télécharge l'archive RepDB Free (empreinte SHA-256 figée), la convertit au format
`thehackdes-gym-exercise-pack` (`assets/exercise-pack/pack.json`, ids `repdb:<slug>`) et l'application
l'importe en base Room à l'installation d'une nouvelle version, sans toucher à l'historique.

**Intégration proposée (à faire dans le dépôt de l'application, après accord) :**

1. **Nouveau convertisseur** `tools/dataset/build_pack_edb.py` dans l'application : télécharge
   `https://github.com/TheHackdes/open-exercise-db/releases/download/vX.Y.Z/exercise-db.json`, vérifie
   l'empreinte épinglée (`EDB_VERSION`, `EDB_SHA256`), puis produit le même `pack.json` qu'aujourd'hui :
   - id d'exercice `edb:<id>` (espace de noms distinct de `repdb:` : pas de collision) ;
   - rôles `primary`/`secondary` repris tels quels ; `stabilizers` ignorés tant que l'application n'a pas de
     rôle STABILIZER (ou ajoutés en `MuscleRole.STABILIZER`, migration Room à prévoir) ;
   - muscles : ids repris (`pectoralis_major_clavicular`…) ; le groupe d'affichage de l'application
     (`MuscleGroup` : CHEST, BACK…) se calcule par une table de correspondance tenue **dans l'application**
     (ex. tout descendant de `chest` → CHEST, `trapezius*` → TRAPS, `erector_spinae` → LOWER_BACK) ;
   - `resistance` + `tracking` → `ResistanceType` de l'application : `tracking` contient `duration` →
     DURATION ; `added_weight`/`assistance_weight` → BODYWEIGHT_LOADABLE ; `bodyweight` → BODYWEIGHT ;
     sinon EXTERNAL_LOAD ;
   - textes `fr` puis repli `en`, `status: reviewed` → `reviewed = true` ;
   - crédit CC BY 4.0 dans l'écran « À propos » et `THIRD_PARTY_NOTICES.md`.
2. **Images** : la base n'a pas encore de médias ; l'application garde ses vignettes génériques pour les
   exercices `edb:` jusqu'à l'étape 1 de la [feuille de route médias](MEDIA_ROADMAP.md).
3. **Transition RepDB → Open Exercise DB** : les deux packs peuvent coexister (ids différents). Une table
   de correspondance `repdb:<slug> → edb:<id>`, tenue **uniquement dans le dépôt de l'application** (elle
   relève de l'application, et la licence RepDB interdit de la publier comme jeu de données), permettra de
   migrer l'historique des séances ; les exercices RepDB sans équivalent restent tels quels.
4. **Hors ligne préservé** : le téléchargement a lieu au build ; l'APK n'obtient aucune permission réseau.

Le référentiel n'a aucune connaissance de ces choix : ils vivent entièrement dans l'application.
