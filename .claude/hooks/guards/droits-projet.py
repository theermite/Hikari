#!/usr/bin/env python3
"""Garde des droits — PreToolUse sur les serveurs d'outils sortants, PowerShell, et l'écriture du fichier de droits.

Refuse un accès que Jay a fermé pour ce projet (`lib/droits.py`). Les commandes Bash passent par `bash-guard.py`, déjà appelé :
aucun programme de plus à chaque commande. Modifier un fichier validé n'est pas refusé, c'est signalé : la décision est à Jay.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from common import block, format_block, get_command, get_file_path, read_hook_input, warn  # noqa: E402
from droits import FICHIER, Illisible, acces_de_l_outil, juger, juger_commande, lire, racine_du_projet  # noqa: E402

RECOURS = "fais autrement sans cet accès, ou dis à Jay ce qu'il permettrait ; lui seul rouvre un accès"


def _signaler_une_retouche(chemin: str, racine: Path) -> None:
    if not chemin.replace("\\", "/").endswith(FICHIER):
        return
    try:
        d = lire(racine)
    except Illisible:
        return                               # le réparer est justement ce qu'on attend
    if d and d.get("valide_par_jay"):
        warn(f"{FICHIER} est validé par Jay : un accès rouvert, ou une date de validation, ne s'écrit que sur sa parole. Dis-le-lui.")


def main() -> None:
    _, data = read_hook_input()
    outil, racine = str(data.get("tool_name") or ""), racine_du_projet(data.get("cwd"))
    if outil in ("Write", "Edit", "MultiEdit"):
        _signaler_une_retouche(get_file_path(data), racine)
        return
    acces = acces_de_l_outil(outil)
    verdict = juger({acces}, racine) if acces else juger_commande(get_command(data), racine)
    if verdict and verdict[0] == "refus":
        block(format_block(verdict[1], RECOURS))
    if verdict:
        warn(verdict[1])


if __name__ == "__main__":
    main()
