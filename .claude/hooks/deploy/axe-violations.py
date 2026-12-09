#!/usr/bin/env python3
"""Deploy hook: require axe-core a11y check before public deploy.

Trigger: PreToolUse Bash on deploy commands with `--prod / production /
live / public` hints.

The methodology mandates zero axe violations at AA before any public
deploy. Verifying this exhaustively in a hook would require running
axe-core itself (heavy, external). Instead, this hook enforces an
ANNOUNCE protocol: the assistant must have output one of these markers
in the current session before deploying:

  [AXE-OK] passed 0 violations on <route or build>
  [AXE-SKIP] motif: <reason>  # e.g., "API-only deploy, no UI"

If neither marker is present → WARNING (one-shot per session).

Depuis le 2026-12-08 ce module n'est plus un crochet : il expose `constat`, que `deploy/avant-mise-en-ligne.py` appelle
pour regrouper les quatre avertissements de mise en ligne en un seul message, dit une fois par séance.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from transcript_reader import iter_spoken_text  # noqa: E402


_PUBLIC_HINTS = re.compile(r"--prod\b|\b(?:production|live|public)\b", re.IGNORECASE)

_AXE_OK = re.compile(r"\[AXE-OK\]", re.IGNORECASE)
_AXE_SKIP = re.compile(r"\[AXE-SKIP\]", re.IGNORECASE)


def _scan_markers(transcript_path: str) -> tuple[bool, bool]:
    if not transcript_path:
        return False, False
    try:
        chunks = list(iter_spoken_text(transcript_path, limit=60))
    except Exception:
        return False, False
    blob = "\n".join(chunks)
    return bool(_AXE_OK.search(blob)), bool(_AXE_SKIP.search(blob))


def constat(data: dict, cmd: str, root: Path) -> str | None:
    """Le contrôle axe manque avant une mise en ligne publique, ou None."""
    if not _PUBLIC_HINTS.search(cmd):
        return None
    ok, skip = _scan_markers(data.get("transcript_path") or "")
    if ok or skip:
        return None
    return ("aucun marqueur [AXE-OK] / [AXE-SKIP] dans la séance : passe axe-core sur la version construite, puis "
            "annonce `[AXE-OK] 0 violations sur <route>`")
