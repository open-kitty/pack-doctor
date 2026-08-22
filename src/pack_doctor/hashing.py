"""LF-normalized SHA-256, byte-compatible with spec-kitty manifest hashes.

Reproduced from ``builtin_manifest._lf_normalized`` plus
``charter.synthesizer.manifest.hash_content_bytes``. Not imported from
spec-kitty so this package installs without it.
"""

from __future__ import annotations

import hashlib
from pathlib import Path


def lf_normalized(raw: bytes) -> bytes:
    """Normalize CRLF / CR line endings to LF for cross-platform hashes."""
    return raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def sha256_of_bytes(raw: bytes) -> str:
    return hashlib.sha256(lf_normalized(raw)).hexdigest()


def sha256_of_file(path: Path) -> str:
    return sha256_of_bytes(path.read_bytes())
