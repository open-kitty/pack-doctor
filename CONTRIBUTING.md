# Contributing

## Setup

```text
uv sync --group dev
```

Use module invocation locally (venv shim ACL issues on some Windows trees):

```text
uv run python -m pack_doctor.cli --help
uv run python -m ruff check .
uv run python -m mypy src/pack_doctor
uv run python -m pytest -q -rs
```

## Baseline oracle

Six oracle-backed tests assert counts against a real `spec-kitty` checkout at pinned commit `3442ca1afc20b1b83b27a7bc64fd7014050b12a1` (sparse `packs/` only). Without that checkout they **skip silently** — a partial local run is not a full CI run.

Point the suite at an oracle checkout:

```text
$env:PACK_DOCTOR_SPEC_KITTY_ROOT = "C:\path\to\spec-kitty"
$env:PACK_DOCTOR_REQUIRE_BASELINE = "1"
uv run python -m pytest -q -rs
```

CI sets both variables on every matrix job (Ubuntu and Windows × Python 3.11, 3.12, 3.13).

## Strict mode

`PACK_DOCTOR_REQUIRE_BASELINE=1` turns oracle skips into failures. Use it before opening a PR.

## Compatibility proof

`PACK_DOCTOR_RUN_COMPAT=1` enables the isolated `spec-kitty doctrine pack validate --json` compatibility test (seventh skip by default).

## Quality gates

| Gate | Command |
| --- | --- |
| Lint | `uv run python -m ruff check .` |
| Types | `uv run python -m mypy src/pack_doctor` |
| Tests + coverage | `uv run python -m pytest -q -rs` |

Coverage is enforced at 88% (`--cov-fail-under=88` via pytest addopts).

## Pull requests

- Do not hand-write canonical `.provenance/` sidecars in examples; generate them with `declare`.
- Pack Doctor is detection only; it must not rewrite artifact bodies.
- Oracle SHA changes require explicit owner approval.

## Maintaining README diagrams

README tables are normative; `docs/assets/` SVGs are explanatory only.

When you change classification behavior, keep the diagrams aligned:

- **Classification pipeline** (`docs/assets/pack-doctor-classification-pipeline.svg`): update after edits to `FreshnessState` in `models.py`, exit-code mapping in `cli` / README, or stage logic in `freshness.py`. Show all ten states and place each outcome in the stage that emits it per `freshness.py`.
- **Provenance gap** (`docs/assets/pack-doctor-provenance-gap.svg`): update when the provenance-gap narrative changes (manifest fields, sidecar overlay).

Optional hygiene: parse each SVG as XML before committing and keep files under 20 KB.
