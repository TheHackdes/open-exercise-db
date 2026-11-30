# Changelog

All notable changes to the dataset and its format. Versions follow the rules of
[docs/design/ARCHITECTURE.md](docs/design/ARCHITECTURE.md#versioning) (SemVer applied to data).

## [Unreleased]

### Added
- Explorer site on GitHub Pages: full-text search (fr/en, typo-tolerant), filters by equipment type, muscle
  (with hierarchy), discipline, level, mechanics, laterality and movement pattern; shareable URLs.

## [0.1.0] — not yet published

### Added
- Data model and JSON Schemas (`schema_version` 1): exercises, translations, taxonomies, references, media (reserved).
- Anatomical taxonomy (region › group › muscle › portion), equipment, categories and open vocabularies, with English and French labels.
- Initial exercises in English and French, all `status: proposed`, texts `draft`.
- Validator (`python -m edb.validate`), build of `exercise-db.json` + `exercise-db.sqlite` + `SHA256SUMS`
  (`python -m edb.build`), scaffolding (`python -m edb.new`), translation stamping (`python -m edb.stamp`).
- CI: validation, tests, catalog check, release workflow; issue forms and pull request template.
