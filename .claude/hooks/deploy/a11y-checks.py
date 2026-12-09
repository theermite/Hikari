#!/usr/bin/env python3
"""Deploy hook: scan CSS for a11y essentials before public deploy.

Trigger: PreToolUse Bash on deploy commands with public hints.

Static, low-cost checks performed on repo CSS files (not exhaustive —
axe-violations.py is the heavy check). This hook covers:

1. `prefers-reduced-motion` rule is present somewhere in the CSS.
2. At least one touch-target sized rule (min-width/height >= 44px) on
   buttons/links — heuristic, signals mobile a11y consideration.

Both checks are non-blocking WARNs (one-shot per session). Skips when
the repo has no CSS files.

Depuis le 2026-12-08 ce module n'est plus un crochet : il expose `constat`, que `deploy/avant-mise-en-ligne.py` appelle
pour regrouper les quatre avertissements de mise en ligne en un seul message, dit une fois par séance.
"""

from __future__ import annotations

import re
from pathlib import Path


_PUBLIC_HINTS = re.compile(r"--prod\b|\b(?:production|live|public)\b", re.IGNORECASE)

_REDUCED_MOTION = re.compile(r"@media\s*\([^)]*prefers-reduced-motion", re.IGNORECASE)
# Touch target: min-(width|height) with value >= 44px (or 2.75rem)
_TOUCH_TARGET = re.compile(
    r"min-(?:width|height)\s*:\s*(?:4[4-9]|[5-9]\d|\d{3,})px|"
    r"min-(?:width|height)\s*:\s*(?:2\.[7-9]\d?|[3-9])rem",
    re.IGNORECASE,
)

# Limits to keep the scan cheap.
_MAX_CSS_FILES = 50
_MAX_BYTES_PER_FILE = 200_000


def _collect_css_files(root: Path) -> list[Path]:
    out: list[Path] = []
    for pattern in ("**/*.css", "**/*.scss"):
        for p in root.glob(pattern):
            # Skip vendored / build output
            parts = {part.lower() for part in p.parts}
            if {"node_modules", "dist", "build", ".next", ".turbo"} & parts:
                continue
            out.append(p)
            if len(out) >= _MAX_CSS_FILES:
                return out
    return out


def _scan(files: list[Path]) -> tuple[bool, bool, bool]:
    """Return (any_css, reduced_motion_seen, touch_target_seen)."""
    has_css = bool(files)
    rm = False
    tt = False
    for f in files:
        try:
            txt = f.read_text(encoding="utf-8", errors="ignore")[:_MAX_BYTES_PER_FILE]
        except OSError:
            continue
        if not rm and _REDUCED_MOTION.search(txt):
            rm = True
        if not tt and _TOUCH_TARGET.search(txt):
            tt = True
        if rm and tt:
            break
    return has_css, rm, tt


def constat(data: dict, cmd: str, root: Path) -> str | None:
    """Ce qui manque à l'accessibilité CSS avant une mise en ligne publique, ou None."""
    if not _PUBLIC_HINTS.search(cmd):
        return None
    has_css, rm, tt = _scan(_collect_css_files(root))
    if not has_css:  # API seule ou projet sans interface : sans objet
        return None
    manque = []
    if not rm:
        manque.append("aucune règle `@media (prefers-reduced-motion)` (couper les animations)")
    if not tt:
        manque.append("aucune cible tactile de 44px au moins (`min-width/min-height: 44px` sur boutons et liens)")
    return ("accessibilité CSS : " + " ; ".join(manque) + " — minimums WCAG 2.2 AA") if manque else None
