# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.3.0] - 2026-08-25

### Added

- Public library API exported from `pack_doctor` with explicit `__all__`.
- `spec-kitty-pack-doctor` console-script alias alongside `pack-doctor`.
- `mypy` strict mode and `pytest-cov` coverage gate in CI.
- PyPI publish workflow (OIDC trusted publishing; inert until a GitHub release is published).
- `examples/demo-pack/` demonstrating all three provenance states.

### Changed

- **BREAKING:** `--json` output is now a single object envelope (`ok`, `schema_version`, `counts`, `artifacts`, `legacy_used`, `pack_root`) instead of a bare artifact array.
- **BREAKING:** Distribution renamed from `pack-doctor` to `spec-kitty-pack-doctor` (import package remains `pack_doctor`).
- Ruff selection widened to include bugbear and security rules.
- GitHub Actions in CI pinned by full commit SHA.

### Fixed

- Malformed legacy and canonical sidecars reported as per-artifact `sidecar_invalid` outcomes instead of raising uncaught exceptions.
- Core library no longer emits stdout/stderr or calls `sys.exit`; `cli.py` is the sole exit-code translation layer.

## [Unreleased]

## [0.2.0] - 2026-08-24

### Added

- GitHub Actions CI matrix: Ubuntu and Windows across Python 3.11, 3.12, and 3.13.
- Baseline oracle tests pinned to `Priivacy-ai/spec-kitty@3442ca1` (sparse `packs/` checkout).
- `PACK_DOCTOR_SPEC_KITTY_ROOT` and `PACK_DOCTOR_REQUIRE_BASELINE` environment variables for oracle resolution.
- PEP 639 license metadata, PyPI classifiers, and repository URLs.

### Changed

- **BREAKING:** Three-valued provenance model aligned with Pack Composer PR #2: `authored`, `declared`, and `undeclared`.
- **BREAKING:** Canonical sidecar path is now `<artifact_dir>/.provenance/<sanitized_id>.yaml` (replacing pack-root `provenance/`).
- **BREAKING:** `undeclared` artifacts now fail `check` (exit 1).
- `declare` writes canonical `.provenance/` sidecars only.

### Deprecated

- Legacy v1 pack-root `provenance/` sidecars remain readable on `check` as a read-only fallback; a stderr warning is emitted when legacy layout is used.

> **Migration (0.1.x → 0.2.0):** Re-run `declare` for derived artifacts so sidecars live under each artifact's `.provenance/` directory. Legacy `provenance/` files at the pack root are still read during `check` but are not written by `declare`.

## [0.1.0] - 2026-08-22

### Added

- Initial `pack-doctor` CLI with `declare` and `check` commands.
- SHA-256 provenance sidecars for doctrine pack artifacts.
- Artifact discovery aligned with `builtin_manifest` (not `pack_validator`).
- `check --json` machine-readable freshness output.
- Compatibility tests against `spec-kitty doctrine pack validate --json`.
- MIT license.

### Fixed

- Hardening after implementation review: guard `NoneType` crash on missing sidecar index entries, wrap `YAMLError` for clean CLI exit 2, centralize kind maps in `kinds.py`.
- README provenance claims and hash attribution corrected.

[Unreleased]: https://github.com/spec-kitty/spec-kitty-pack-doctor/compare/v0.3.0...main
[0.3.0]: https://github.com/spec-kitty/spec-kitty-pack-doctor/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/spec-kitty/spec-kitty-pack-doctor/releases/tag/v0.2.0
[0.1.0]: https://github.com/spec-kitty/spec-kitty-pack-doctor/commit/77de071acbc83c53c1bd6c65fbcc1c3d497bbea6
