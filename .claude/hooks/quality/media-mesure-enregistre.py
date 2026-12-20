#!/usr/bin/env python3
"""Après une commande de mesure (Bash) : inscrit l'empreinte du fichier mesuré et les chiffres lus dans le registre.

Sans cela le garde `media-mesure-check` ne sait pas QUELLE version d'un fichier a été mesurée (voir `lib/media_registre.py`).
Il ne juge rien, ne bloque rien, n'écrit que dans `<racine>/.claude/state/media-empreintes.jsonl`. Échoue ouvert.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from common import pass_through, read_hook_input  # noqa: E402
from media_mesure import chiffres  # noqa: E402
from media_registre import enregistrer  # noqa: E402


def _texte(reponse: object) -> str:
    if isinstance(reponse, str):
        return reponse
    if isinstance(reponse, dict):
        return "\n".join(str(v) for k, v in reponse.items() if k in ("stdout", "stderr", "output", "content") and v)
    return ""


def main() -> None:
    _, data = read_hook_input()
    entree = data.get("tool_input") if isinstance(data, dict) else None
    if not isinstance(entree, dict) or data.get("tool_name") not in ("Bash", "PowerShell"):
        pass_through()
    commande = entree.get("command")
    cwd = data.get("cwd") or os.getcwd()
    racine = os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    if isinstance(commande, str):
        enregistrer(racine, cwd, commande, _texte(data.get("tool_response")), chiffres)
    pass_through()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 — échoue ouvert
        print(f"[media-mesure-enregistre] passe sans enregistrer : {exc}", file=sys.stderr)
        sys.exit(0)
