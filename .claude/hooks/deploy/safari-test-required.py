#!/usr/bin/env python3
"""Deploy hook: enforce Safari/cross-browser readiness before public deploy.

Trigger: PreToolUse Bash on deploy commands.

Checks:
1. `.browserslistrc` file exists in the repo root (cross-browser target
   declaration is mandatory per rules/Workflows.md).
2. The current assistant turn contains a Safari-test announce marker
   `[SAFARI-OK]` (free-form: e.g. `[SAFARI-OK] manual check on iOS 17`)
   or a `[SAFARI-SKIP]` marker with a reason.

If `.browserslistrc` is missing AND no skip marker → WARNING (one-shot
per session). Origin: Session 2026-05-06 — Kakusei and Shizen broken on
Safari mobile because of `color-mix()`, `crypto.randomUUID()`,
`AbortSignal.timeout()` without fallback.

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

_SAFARI_OK = re.compile(r"\[SAFARI-OK\]", re.IGNORECASE)
_SAFARI_SKIP = re.compile(r"\[SAFARI-SKIP\]", re.IGNORECASE)


def _has_browserslistrc(root: Path) -> bool:
    if (root / ".browserslistrc").exists():
        return True
    pkg = root / "package.json"
    if pkg.exists():
        try:
            txt = pkg.read_text(encoding="utf-8", errors="ignore")
            if '"browserslist"' in txt:
                return True
        except OSError:
            return False
    return False


def _has_safari_marker(transcript_path: str | None) -> tuple[bool, bool]:
    """Return (ok_marker, skip_marker) found in recent assistant text."""
    if not transcript_path:
        return False, False
    try:
        chunks = list(iter_spoken_text(transcript_path, limit=40))
    except Exception:
        return False, False
    blob = "\n".join(chunks)
    return bool(_SAFARI_OK.search(blob)), bool(_SAFARI_SKIP.search(blob))


def constat(data: dict, cmd: str, root: Path) -> str | None:
    """Ce qui manque à la vérification Safari avant une mise en ligne publique, ou None."""
    if not _PUBLIC_HINTS.search(cmd):
        return None
    has_blist = _has_browserslistrc(root)
    ok, skip = _has_safari_marker(data.get("transcript_path") or "")
    if has_blist and (ok or skip):
        return None
    manque = []
    if not has_blist:
        manque.append("pas de `.browserslistrc` (`defaults, iOS >= 15.4, Safari >= 15.4`)")
    if not ok and not skip:
        manque.append("aucun marqueur [SAFARI-OK] / [SAFARI-SKIP] : teste sur un vrai Safari puis annonce `[SAFARI-OK] <ce que tu as vérifié>`")
    return "Safari : " + " ; ".join(manque)
