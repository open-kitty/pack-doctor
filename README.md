# Pack Doctor

[![CI](https://github.com/spec-kitty/spec-kitty-pack-doctor/actions/workflows/ci.yml/badge.svg)](https://github.com/spec-kitty/spec-kitty-pack-doctor/actions/workflows/ci.yml)

Standalone CLI that answers a question Spec Kitty pack data cannot: does a doctrine pack artifact still match the upstream document it was derived from.

Detection only. No auto-repair. Provenance lives in sidecar files because every doctrine model is `extra="forbid"`.

**v0.2.0 breaking changes:** canonical sidecar path is now `<artifact_dir>/.provenance/<sanitized_id>.yaml` (not pack-root `provenance/`). `undeclared` artifacts now fail CI (exit 1). Legacy v1 `provenance/` sidecars are read-only fallback on `check`.

## Why this exists

`packs/built-in/pack-manifest.yaml` ships 265 constituents. Pack-level slots `source_url` and `fetched_at` are present and null. Per-artifact `content_hash` hashes the artifact itself, not an upstream.

The schema already has a `references` field on several kinds. On styleguides and toolguides it is a list of related file paths. On tactics, procedures, directives, and paradigms it is a typed cross-artifact link (`type` and `id`). Example of the path form:

```yaml
# styleguides/planning-and-tracking.styleguide.yaml
references:
  - ".kittify/glossaries/planning-and-tracking.yaml"
```

The glossary pack records its origin in a YAML comment instead:

```yaml
# GENERATED (migrated) from .kittify/glossaries/spec_kitty_core.yaml by
# scratchpad/migrate_glossary_pack.py ... Do not hand-edit
```

Neither form is a freshness record. There is no content hash of the named file, and no `declared_at`. A path or an id cannot tell you the upstream has moved since.

Pack Composer records provenance pointers on import ([issue #1](https://github.com/spec-kitty/spec-kitty-pack-composer/issues/1), [PR #2](https://github.com/spec-kitty/spec-kitty-pack-composer/pull/2)). It does not fetch upstreams or compare hashes. Pack Doctor does that comparison, and only for `declared` artifacts that carry a `pack_doctor:` hash overlay.

## Three-valued provenance

| `provenance_status` | Meaning | CI defect? |
| --- | --- | --- |
| `authored` | Artifact is the source of truth. No upstream document. | No |
| `declared` | Canonical sidecar records what it was derived from. | No by itself |
| `undeclared` | Body claims derivation (`derivationKeys`) but no sidecar records from what. | **Yes** |

`derivationKeys` (from Pack Composer): `source_document`, `source_documents`, `derived_from`, `seed`, `seed_document`, `upstream`. YAML comments never count.

## Sidecar convention (canonical)

```text
<artifact_dir>/.provenance/<sanitized_artifact_id>.yaml
```

Filename is sanitized (`_safe_path_component` from Spec Kitty synthesizer). Matching is on `artifact_id` in the YAML body, never by filename alone.

```yaml
artifact_id: SOME_DIRECTIVE_ID
source: retrospective          # Spec Kitty / Composer keys preserved on declare
pack_doctor:                   # Pack Doctor hash overlay (namespaced)
  artifact_content_hash: <sha256 of LF-normalized artifact bytes>
  sources:
    - path: <upstream file>
      content_sha256: <sha256 of LF-normalized upstream bytes>
      declared_at: <ISO 8601 UTC>
```

Hashes reproduce `builtin_manifest._lf_normalized` (`CRLF`/`CR` to `LF`, then SHA-256), so a sidecar hash and a manifest `content_hash` are comparable.

Legacy v1 path `<pack-root>/provenance/<kind-plural>/<ID>.provenance.yaml` is still read on `check` only. `declare` writes canonical `.provenance/` only.

## Install

```text
uv sync
uv run pack-doctor --help
```

## Usage

```text
pack-doctor declare <pack-root> --kind directive --id SOME_ID --source C:\docs\runbook.md
pack-doctor check <pack-root>
pack-doctor check <pack-root> --json
```

`--source` is repeatable. `check` exit codes:

| Code | Meaning |
| --- | --- |
| 0 | no failing states (`authored`, `fresh`, `pointer_only` are green) |
| 1 | any `undeclared`, `stale_source`, `missing_source`, `unknown_source`, `artifact_drifted`, `sidecar_orphaned`, or `sidecar_invalid` |
| 2 | usage or IO error (bad artifact YAML, missing pack, etc.) |

`pointer_only` means Composer recorded a sidecar pointer but Pack Doctor has not yet hashed sources (`declare` adds the overlay).

## Baseline (measured, not estimated)

Captured against a local `Priivacy-ai/spec-kitty` checkout. Numbers are pinned in tests (`test_manifest_parity.py`, `test_freshness.py`).

| Pack | Artifacts | `authored` | Notes |
| --- | --- | --- | --- |
| `packs/built-in` | 265 | 265 | tactic 124, directive 34, agent_profile 25, procedure 24, styleguide 23, toolguide 15, paradigm 13, asset 6, glossary_pack 1 |
| `packs/internal` | 3 | 3 | 1 directive, 1 procedure, 1 glossary_pack; no `pack-manifest.yaml` |

Discovery mirrors `builtin_manifest.enumerate_constituents` (`rglob`, 9 content-dir kinds, skips `.provenance/`), not `pack_validator` (that walker sees 176 of 265). That validator miss is a separate upstream issue; it is not this tool's job.

## Running the baseline tests

The baseline table is asserted against a real `Priivacy-ai/spec-kitty` checkout, not a bundled fixture. CI pins oracle commit `3442ca1afc20b1b83b27a7bc64fd7014050b12a1` (sparse `packs/` only). Point the suite at one of:

- a `spec-kitty` clone sibling to this repository, or
- `PACK_DOCTOR_SPEC_KITTY_ROOT=/path/to/spec-kitty`.

Without either, the six oracle-backed tests skip. They also skip when your checkout is not at the pinned commit above. Set `PACK_DOCTOR_REQUIRE_BASELINE=1` to turn that skip into a failure; CI sets it on every job. Local dev defaults to Python 3.11 via `.python-version`; CI overrides with `UV_PYTHON` per matrix job.

## Compatibility

`spec-kitty doctrine pack validate` on a copy of `packs/built-in` with nested `.provenance/` sidecars (directive, nested tactic, styleguide, glossary pack) still reports `ok: true`. Re-run with `PACK_DOCTOR_RUN_COMPAT=1`.

## Out of scope

HTTP and Confluence resolvers. Pack Composer API changes. Schema-change PRs to spec-kitty. Auto-repair.
