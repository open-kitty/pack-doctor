"""Artifact kind metadata shared across pack discovery and sidecar I/O."""

from __future__ import annotations

# Copied from spec-kitty src/doctrine/artifact_kinds.py — kinds with
# has_built_in_content_dir = True. Graph-only kinds (mission_step_contract,
# template, anti_pattern) are excluded on purpose.
KIND_PLURAL: dict[str, str] = {
    "directive": "directives",
    "tactic": "tactics",
    "styleguide": "styleguides",
    "toolguide": "toolguides",
    "paradigm": "paradigms",
    "procedure": "procedures",
    "agent_profile": "agent_profiles",
    "asset": "assets",
    "glossary_pack": "glossary_packs",
}

KIND_GLOB: dict[str, str] = {
    "directive": "*.directive.yaml",
    "tactic": "*.tactic.yaml",
    "styleguide": "*.styleguide.yaml",
    "toolguide": "*.toolguide.yaml",
    "paradigm": "*.paradigm.yaml",
    "procedure": "*.procedure.yaml",
    "agent_profile": "*.agent.yaml",
    "asset": "*.asset.yaml",
    "glossary_pack": "*.glossary-pack.yaml",
}

KIND_ID_FIELD: dict[str, str] = {
    "agent_profile": "profile-id",
}

CONTENT_KINDS: tuple[str, ...] = tuple(KIND_PLURAL)

PLURAL_TO_KIND: dict[str, str] = {plural: kind for kind, plural in KIND_PLURAL.items()}


def normalize_kind(token: str) -> str:
    normalized = token.strip().lower().replace("-", "_")
    if normalized not in KIND_PLURAL:
        valid = ", ".join(CONTENT_KINDS)
        raise ValueError(f"Unknown artifact kind {token!r}. Valid kinds: {valid}.")
    return normalized


def id_field_for(kind: str) -> str:
    return KIND_ID_FIELD.get(kind, "id")


def plural_for(kind: str) -> str:
    return KIND_PLURAL[kind]


__all__ = [
    "CONTENT_KINDS",
    "KIND_GLOB",
    "KIND_ID_FIELD",
    "KIND_PLURAL",
    "PLURAL_TO_KIND",
    "id_field_for",
    "normalize_kind",
    "plural_for",
]
