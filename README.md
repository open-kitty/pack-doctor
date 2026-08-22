# Pack Doctor

Standalone CLI that answers a question Spec Kitty pack data cannot: does a doctrine pack artifact still match the upstream document it was authored from.

Detection only. No auto-repair. Provenance lives in sidecar files because every doctrine model is `extra="forbid"`.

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

Pack Composer `POST /api/packs/{id}/refresh` resyncs files on disk. It does not compare pack content against a source of truth.

## Sidecar convention

```text
<pack-root>/provenance/<kind-plural>/<ARTIFACT_ID>.provenance.yaml
```

```yaml
schema_version: "1"
artifact:
  kind: directive
  id: SOME_DIRECTIVE_ID
  path: directives/some.directive.yaml
artifact_content_hash: <sha256 of LF-normalized artifact bytes>
sources:
  - path: <upstream file>
    content_sha256: <sha256 of LF-normalized upstream bytes>
    declared_at: <ISO 8601 UTC>
```

Hashes reproduce `builtin_manifest._lf_normalized` (`CRLF`/`CR` to `LF`, then SHA-256), so a sidecar hash and a manifest `content_hash` are comparable.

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
| 0 | every artifact is `fresh` or `undeclared` |
| 1 | any `stale_source`, `missing_source`, `unknown_source`, `artifact_drifted`, or `sidecar_orphaned` |
| 2 | usage or IO error |

CI gate: undeclared packs stay green. Drift fails the build.

## Baseline (measured, not estimated)

Captured against a local `Priivacy-ai/spec-kitty` checkout. Numbers are pinned in tests (`test_manifest_parity.py`).

| Pack | Artifacts | `undeclared` | Notes |
| --- | --- | --- | --- |
| `packs/built-in` | 265 | 265 | tactic 124, directive 34, agent_profile 25, procedure 24, styleguide 23, toolguide 15, paradigm 13, asset 6, glossary_pack 1 |
| `packs/internal` | 2 | 2 | 1 procedure, 1 glossary_pack; no `pack-manifest.yaml` |

Discovery mirrors `builtin_manifest.enumerate_constituents` (`rglob`, 9 content-dir kinds), not `pack_validator` (that walker sees 176 of 265). That validator miss is a separate upstream issue; it is not this tool's job.

## Compatibility

`spec-kitty doctrine pack validate` on a copy of `packs/built-in` with a populated `provenance/` tree (one directive, one nested tactic, the glossary pack) still reports `ok: true`. Sidecars are invisible to the validator. Re-run with `PACK_DOCTOR_RUN_COMPAT=1`.

## Out of scope (v1)

HTTP and Confluence resolvers. Pack Composer integration. Schema-change PRs to spec-kitty. Auto-repair.
