# Freshness concepts

Pack Doctor classifies every doctrine-pack artifact into a `FreshnessState`. Three outcomes matter most when you wire `pack-doctor check` into CI: undeclared derivation, stale upstream, and fresh.

![Mission Kitty three-panel comic: undeclared, stale source, and fresh freshness states](assets/pack-doctor-freshness-comic.png)

_Mission Kitty comic: teaching aid only. Exit codes and state names in the text below are normative._

## Undeclared (`undeclared`)

The artifact body claims derivation via a `derivationKeys` field (`source_document`, `derived_from`, `seed`, and the rest listed in the README), but no canonical sidecar exists under `<artifact_dir>/.provenance/`. Pack Doctor cannot know what upstream to compare.

`pack-doctor check` emits `undeclared` and exits **1**. Run `pack-doctor declare` to record provenance, or remove the derivation claim if the artifact is truly authored.

## Stale source (`stale_source`)

A sidecar is present and names an upstream document, but the LF-normalized SHA-256 hash of that file on disk no longer matches `pack_doctor.source_sha256` in the sidecar. The upstream moved (or the hash was never updated after an edit).

`pack-doctor check` emits `stale_source` and exits **1**. Re-import from the upstream, update the sidecar hash deliberately, or fix the path if the source file moved.

## Fresh (`fresh`)

The artifact is `declared`: a valid sidecar records the upstream path and hash, and the live upstream file still matches. The artifact itself has not drifted from its recorded `artifact_sha256` when that field is set.

`pack-doctor check` emits `fresh` for that artifact. When every artifact is non-defect, the command exits **0**.

## Related reading

- [README classification pipeline](../README.md#classification-pipeline) for the full four-stage diagram and all states.
- [Sidecar convention](../README.md#sidecar-convention-canonical) for canonical paths and YAML shape.
