#!/usr/bin/env python3
"""Fin de tour (Stop) : rappel quand la réponse dit « prêt » d'un livrable média que le journal ne prouve pas.

Un Stop ne refuse jamais (règle de Jay du 2026-11-24 : la réponse serait montrée deux fois) : il garde un RAPPEL, dit au tour
suivant. L'avertissement du rapport de séance est dans `media-mesure-check.py` (il ne bloque rien non plus). Même jugement : `lib/media_mesure.py`.
Échoue ouvert : un journal absent ou illisible n'est pas jugé.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from common import pass_through, rappel, read_hook_input  # noqa: E402
from media_events import evenements  # noqa: E402
from media_mesure import Contexte, juger, message  # noqa: E402


def _contexte(data: dict) -> Contexte:
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else ""
    return Contexte(os.environ.get("CLAUDE_PROJECT_DIR") or cwd, cwd)


def main() -> None:
    _, data = read_hook_input()
    if not isinstance(data, dict) or data.get("stop_hook_active"):
        pass_through()
    reponse, chemin = data.get("last_assistant_message"), data.get("transcript_path")
    if not isinstance(reponse, str) or not isinstance(chemin, str) or not Path(chemin).is_file():
        pass_through()
    verdict = juger(reponse, evenements(chemin), ctx=_contexte(data))
    if verdict.niveau:
        rappel("mesure", message(verdict))
    pass_through()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 — échoue ouvert
        print(f"[media-mesure-rappel] passe sans juger : {exc}", file=sys.stderr)
        sys.exit(0)
