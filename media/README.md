# Media

Files referenced by the `media` field of the exercises, one folder per exercise. Animations are generated from
[`animation/`](../animation/README.md) with `python -m edb.anim render <id>` (MP4 for every player, WebM with
transparency, WebP poster); do not edit them by hand. See [docs/design/MEDIA_ROADMAP.md](../docs/design/MEDIA_ROADMAP.md).

Every media file will carry its **own license, author and provenance** in the exercise metadata; the CC BY 4.0
license of the data does not automatically apply to media. Files generated with tools or models must record
`generated_by`.
