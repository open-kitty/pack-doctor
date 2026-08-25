"""Typer CLI: ``pack-doctor declare`` and ``pack-doctor check``."""

from __future__ import annotations

import json
from pathlib import Path

import typer

from pack_doctor.declare import declare_provenance
from pack_doctor.freshness import compute_pack_freshness
from pack_doctor.models import PackFreshnessSummary
from pack_doctor.pack_reader import MissingArtifactIdError
from pack_doctor.sidecar_io import SidecarError

app = typer.Typer(no_args_is_help=True, add_completion=False)

EXIT_OK = 0
EXIT_DRIFT = 1
EXIT_ERROR = 2

LEGACY_WARNING = (
    "warning: read legacy provenance/ sidecar(s); declare rewrites to .provenance/"
)


def _die(message: str) -> None:
    typer.echo(message, err=True)
    raise typer.Exit(EXIT_ERROR)


@app.command()
def declare(
    pack_root: Path = typer.Argument(..., exists=True, file_okay=False, dir_okay=True),
    kind: str = typer.Option(..., "--kind", help="Artifact kind (singular, e.g. directive)"),
    artifact_id: str = typer.Option(..., "--id", help="Artifact id"),
    source: list[Path] = typer.Option(
        ...,
        "--source",
        help="Local upstream file. Repeatable.",
    ),
) -> None:
    """Write or refresh a provenance sidecar for one artifact."""
    try:
        path = declare_provenance(
            pack_root,
            kind=kind,
            artifact_id=artifact_id,
            sources=list(source),
        )
    except (
        FileNotFoundError,
        KeyError,
        ValueError,
        MissingArtifactIdError,
        OSError,
        SidecarError,
    ) as exc:
        _die(str(exc))
    typer.echo(str(path))


@app.command("check")
def check_cmd(
    pack_root: Path = typer.Argument(..., exists=True, file_okay=False, dir_okay=True),
    json_output: bool = typer.Option(
        False,
        "--json",
        help="Emit a single JSON envelope (schema_version 1) with ok, counts, and artifacts",
    ),
) -> None:
    """Classify every artifact and exit non-zero when drift is found."""
    try:
        summary = compute_pack_freshness(pack_root)
    except (MissingArtifactIdError, SidecarError, OSError, ValueError) as exc:
        _die(str(exc))

    if summary.legacy_used:
        typer.echo(LEGACY_WARNING, err=True)

    if json_output:
        typer.echo(json.dumps(summary.as_dict(), indent=2))
    else:
        _print_table(summary)

    raise typer.Exit(EXIT_DRIFT if summary.has_failures() else EXIT_OK)


def _print_table(summary: PackFreshnessSummary) -> None:
    rows = summary.artifacts
    kind_w = max([4] + [len(item.kind) for item in rows])
    id_w = max([2] + [len(item.id) for item in rows])
    status_w = max([6] + [len(item.provenance_status.value) for item in rows])
    state_w = max([5] + [len(item.state.value) for item in rows])
    header = (
        f"{'KIND':<{kind_w}}  {'ID':<{id_w}}  {'STATUS':<{status_w}}  "
        f"{'STATE':<{state_w}}  REASONS"
    )
    typer.echo(header)
    typer.echo("-" * len(header))
    for item in rows:
        reasons = "; ".join(item.reasons) if item.reasons else ""
        typer.echo(
            f"{item.kind:<{kind_w}}  {item.id:<{id_w}}  "
            f"{item.provenance_status.value:<{status_w}}  "
            f"{item.state.value:<{state_w}}  {reasons}"
        )
    typer.echo("")
    counts = "  ".join(f"{state}={count}" for state, count in sorted(summary.counts.items()))
    typer.echo(f"{summary.artifact_count} artifacts  {counts}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
