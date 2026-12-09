#!/usr/bin/env python3
"""Avant une mise en ligne — PreToolUse Bash. Un seul avertissement, au lieu de quatre crochets sur la même commande.

Plan d'alignement (2026-12-08) : accessibilité CSS, contrôle axe, pages de maintenance et Safari étaient quatre crochets,
chacun avec son message sur la même commande de mise en ligne. Les quatre détections restent dans leurs modules
(`a11y-checks`, `axe-violations`, `maintenance-pages-check`, `safari-test-required`, chacun une fonction `constat`) ; ce
crochet les appelle et dit ce qui manque en un message, une fois par séance. Ne bloque jamais (avertissement).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / "lib"))
from common import (  # noqa: E402
    find_repo_root,
    format_warn,
    get_command,
    looks_like_deploy,
    pass_through,
    read_hook_input,
    warn,
)
from session_state import mark_once  # noqa: E402

STATE_NAME = "deploy-avant-mise-en-ligne"
MODULES = ("maintenance-pages-check", "a11y-checks", "axe-violations", "safari-test-required")


def _charger(nom: str):
    spec = importlib.util.spec_from_file_location(nom.replace("-", "_"), ICI / f"{nom}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def constats(data: dict, cmd: str, root: Path) -> list[str]:
    sortie = []
    for nom in MODULES:
        try:
            constat = _charger(nom).constat(data, cmd, root)
        except Exception as exc:  # noqa: BLE001 — une détection cassée se dit, elle ne fait pas taire les autres
            constat = f"détection {nom} en échec : {exc}"
        if constat:
            sortie.append(constat)
    return sortie


def main() -> None:
    _, data = read_hook_input()
    cmd = get_command(data)
    if not cmd or not looks_like_deploy(cmd):
        pass_through()
    trouves = constats(data, cmd, find_repo_root())
    if not trouves or not mark_once(STATE_NAME, "warned", data.get("session_id") or None):
        pass_through()
    warn(format_warn(
        reason="mise en ligne — " + str(len(trouves)) + " point(s) à vérifier :\n  - " + "\n  - ".join(trouves),
        action="traite chaque point, ou écris son marqueur de dispense ([AXE-SKIP] / [SAFARI-SKIP] motif) pour un "
               "service sans interface.",
        reference="rules/03-Qualite.md (accessibilité) + annexe Mise-En-Service (maintenance, Safari)",
    ))
    sys.exit(0)


if __name__ == "__main__":
    main()
