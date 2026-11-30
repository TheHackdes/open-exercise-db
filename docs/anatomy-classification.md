# Anatomy classification rules

This document explains how `data/taxonomy/muscles.yaml` is organised and how exercises cite muscles.
Changes to these rules need a maintainer's agreement.

## 1. The hierarchy

| Level | Meaning | Examples | Cited by exercises? |
|---|---|---|---|
| `region` | Large body area | `trunk`, `upper_limb`, `lower_limb`, `head_neck` | never |
| `group` | Functional group used for navigation and filters | `chest`, `back`, `shoulders`, `rotator_cuff`, `hamstrings` | as **stabilizers** only |
| `muscle` | Anatomical muscle (or a functional unit, see §3) | `pectoralis_major`, `latissimus_dorsi` | yes |
| `portion` | Head, part or fibre region with a distinct function | `pectoralis_major_clavicular`, `deltoid_lateral`, `triceps_brachii_long_head` | yes |

Every entry has exactly one parent of the level just above (portion → muscle → group → region), so there are no
anatomical duplicates and an app can expand a filter on `chest` to every descendant (`muscle_closure` view in the
SQLite file).

## 2. When to create a portion

A muscle is split into portions only when the portions **act differently in exercises** and are commonly
discussed in training: pectoralis major (clavicular / sternocostal / abdominal), deltoid (anterior / lateral /
posterior), trapezius (upper / middle / lower), triceps brachii and biceps brachii heads, quadriceps heads, biceps
femoris heads, gastrocnemius heads, iliopsoas (psoas major / iliacus).
Erector spinae is **not** split (iliocostalis, longissimus, spinalis cannot be isolated by an exercise).

Note: anatomically, rectus femoris and the vasti are separate muscles grouped as *quadriceps femoris*; they are
modelled as portions of `quadriceps_femoris` because exercises and apps treat the quadriceps as one unit.

## 3. Functional units

A few entries group several small muscles that no exercise can separate; they are marked by a `note`:
`neck_extensors`, `rhomboids` (major + minor), `wrist_flexors`, `wrist_extensors`.

## 4. Roles in an exercise

- **primary** — the muscles that do most of the work and for which the exercise is chosen. Usually 1–3.
- **secondary** — muscles that clearly contribute to producing the movement (synergists).
- **stabilizers** — muscles that act mostly isometrically to keep a joint, the scapula or the trunk in place.

Rules enforced by the validator:

1. primary and secondary cite a `muscle` or a `portion`; a `group` is allowed in stabilizers
   (e.g. `rotator_cuff`, `abdominals`); a `region` never.
2. A muscle appears in one role only.
3. A muscle and one of its own portions (or its group) never appear together in one exercise: cite either the
   whole muscle or the specific portions.

Rules checked in review:

4. **Cite the most precise level you can justify**, otherwise the parent. "The whole pectoralis major works on a
   flat bench" → `pectoralis_major`; "the incline favours the clavicular head" → `pectoralis_major_clavicular`
   primary and `pectoralis_major_sternocostal` secondary.
5. **Do not confuse involved and targeted.** Grip muscles in a deadlift are stabilizers, not primary movers.
6. **Biarticular muscles**: think about both joints. Hamstrings are not listed in the back squat (their length
   changes little and their activity stays low); only the long head of biceps femoris is a hip extensor.
7. **Variations change the classification**: a dip with an upright torso and a forward-leaning dip bias different
   muscles. When the difference is large, create a separate exercise; otherwise describe it in the text.
8. **Explain non-obvious choices** with a YAML `# comment` right above the line.
9. A classification is an expert judgement, not a measurement. `status: referenced` is reserved for exercises
   whose classification is supported by the references they cite.

## 5. Future anatomical models

`model_regions` (reserved) will map each muscle/portion to the meshes or SVG paths of an anatomical model, so
that an animation can highlight exactly the cited muscles. See [design/MEDIA_ROADMAP.md](design/MEDIA_ROADMAP.md).

## 6. Sources

Latin names and boundaries follow Terminologia Anatomica 2 (FIPAT, 2019). Functions follow standard references
(Gray's Anatomy, Neumann's *Kinesiology of the Musculoskeletal System*, Kendall's *Muscles: Testing and Function*),
listed in `data/references.yaml`.
