#!/usr/bin/env python3
"""Jumeau Elixir de shinkofa-ui-inventory.py : avertit quand un module serveur porte le nom d'une brique `elixir/` de la Toolbox.

Trigger : PreToolUse Write|Edit sur un `.ex` d'un dépôt consommateur.
Détecte : un `defmodule` dont le dernier mot est celui d'une brique de l'index (`Kobo.AI.McpClient` ~ ex-mcp-client,
`Kobo.Creations` ~ ex-creations), alors que le projet ne dépend pas déjà de cette brique (son `mix.exs` ne cite pas
le dossier de la brique).
Avertit (code 0, jamais bloquant) : le refus est tenu à part par guards/toolbox-first-check.py, qui voit le fichier
neuf ; ce garde-ci voit aussi un module ajouté dans un fichier existant. Deux garde-fous, deux gestes.

Limite : le nom seul ; un module qui réécrit une brique sous un autre nom n'est pas vu.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from common import format_warn, get_content, get_file_path, pass_through, read_hook_input, warn  # noqa: E402
from toolbox_first import SEGMENTS_IGNORES, depot_consommateur  # noqa: E402
from toolbox_index import brique_homonyme, lire_briques, trouver_toolbox  # noqa: E402

_DEFMODULE = re.compile(r"^\s*defmodule\s+([A-Z][\w.]*)\s+do\b", re.MULTILINE)


def _depend_deja(racine: Path, chemin: str) -> bool:
    """Un `mix.exs` du dépôt cite déjà le dossier de la brique : le module est probablement un branchement."""
    dossier = Path(chemin).name
    for mix in list(racine.glob("mix.exs")) + list(racine.glob("*/mix.exs")):
        try:
            if dossier in mix.read_text(encoding="utf-8", errors="replace"):
                return True
        except OSError:
            continue
    return False


def main() -> None:
    _, data = read_hook_input()
    chemin = get_file_path(data).replace("\\", "/")
    if not chemin.endswith(".ex"):
        pass_through()
    p = Path(chemin)
    depot = depot_consommateur(p)
    if depot is None:
        pass_through()
    relatif = p.resolve().relative_to(depot[0]).parts[:-1] if p.resolve().is_relative_to(depot[0]) else ()
    if any(d.casefold() in SEGMENTS_IGNORES for d in relatif):
        pass_through()
    toolbox = trouver_toolbox(chemin)
    contenu = get_content(data)
    if toolbox is None or not contenu:
        pass_through()
    briques = lire_briques(toolbox)  # le langage se lit à l'extension du nom, dans brique_homonyme
    vus: dict[str, object] = {}
    for module in _DEFMODULE.findall(contenu):
        brique = brique_homonyme(module.split(".")[-1] + ".ex", briques)
        if brique and brique.id not in vus and not _depend_deja(depot[0], brique.chemin):
            vus[brique.id] = (module, brique)
    if not vus:
        pass_through()
    lignes = ", ".join(f"{m} ~ {b.id} {b.version} ({b.chemin})" for m, b in vus.values())
    warn(format_warn(
        reason=f"le module porte le nom d'une brique de la Toolbox : {lignes}",
        action="lis la brique, branche-la (dépendance git avec son tag, voir `utilise_par` dans l'index) au lieu de la "
               "réécrire ; si elle ne couvre pas ton besoin, dis laquelle de ses capacités manque dans le rapport "
               "(« Briques réutilisées / créées », avec la raison).",
        reference=".claude/rules/03-Qualite.md § 5",
    ))
    sys.exit(0)


if __name__ == "__main__":
    main()
