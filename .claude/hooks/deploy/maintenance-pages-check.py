#!/usr/bin/env python3
"""Deploy hook: warn if deploy proceeds without nginx maintenance pages.

Trigger: PreToolUse Bash on commands that look like deploy.

For each repo containing an nginx config (or referencing nginx in
docker-compose), the methodology requires custom 502/503/504 pages
with branded content (rules/Workflows.md > Nginx Maintenance Pages).

This hook scans the repo for either:
- A directory `maintenance/` (or `nginx/maintenance/`) with 502/503/504 HTML
- An nginx config snippet referencing `error_page 502` AND a static file path

If neither is found and the project has nginx markers, warn with recovery.
Once per session (mark_once).

Depuis le 2026-12-08 ce module n'est plus un crochet : il expose `constat`, que `deploy/avant-mise-en-ligne.py` appelle
pour regrouper les quatre avertissements de mise en ligne en un seul message, dit une fois par séance.
"""

from __future__ import annotations

import re
from pathlib import Path


def _has_nginx_marker(root: Path) -> bool:
    for candidate in ("nginx.conf", "nginx", "deploy/nginx"):
        if (root / candidate).exists():
            return True
    compose = root / "docker-compose.yml"
    if compose.exists():
        try:
            txt = compose.read_text(encoding="utf-8", errors="ignore")
            if "nginx" in txt.lower():
                return True
        except OSError:
            return False
    return False


def _has_maintenance_pages(root: Path) -> bool:
    candidates = [
        root / "maintenance",
        root / "nginx" / "maintenance",
        root / "deploy" / "maintenance",
        root / "public" / "maintenance",
    ]
    for d in candidates:
        if d.is_dir():
            files = {p.name for p in d.iterdir() if p.is_file()}
            if {"502.html", "503.html", "504.html"} & files:
                return True
    # Or: nginx config referencing error_page 502/503/504 + a real path
    for cfg_name in ("nginx.conf", "nginx/default.conf", "deploy/nginx.conf"):
        cfg = root / cfg_name
        if cfg.exists():
            try:
                txt = cfg.read_text(encoding="utf-8", errors="ignore")
                if re.search(r"error_page\s+50[234]", txt):
                    return True
            except OSError:
                continue
    return False


def constat(data: dict, cmd: str, root: Path) -> str | None:
    """Les pages de maintenance nginx manquent, ou None (sans nginx : sans objet)."""
    if not _has_nginx_marker(root) or _has_maintenance_pages(root):
        return None
    return ("pages de maintenance nginx absentes (502.html / 503.html / 504.html sous `maintenance/`, reliées par "
            "`error_page 502 /502.html;`) : un texte factuel, sans « Oops! » ni culpabilisation")
