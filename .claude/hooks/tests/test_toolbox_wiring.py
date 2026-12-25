# PAR-DEPOT
"""Le câblage des garde-fous « la boîte à outils d'abord » dans settings.json : le bon événement, le bon filtre.

Les tests de chaque garde le lancent à la main : ils ne voient pas un garde branché sur le mauvais événement (relecture
du 2026-12-12 : l'un était sur Bash, l'autre après coup).
"""

import json
from pathlib import Path

SETTINGS = Path(__file__).resolve().parents[2] / "settings.json"


def _branches(nom: str) -> list[tuple[str, str]]:
    d = json.loads(SETTINGS.read_text(encoding="utf-8"))
    return [(evenement, groupe["matcher"]) for evenement, groupes in d["hooks"].items() for groupe in groupes
            for h in groupe["hooks"] if nom in h["command"]]


def test_le_garde_de_fichier_neuf_est_avant_l_ecriture():
    assert _branches("guards/toolbox-first-check.py") == [("PreToolUse", "Write|Edit")]


def test_le_jumeau_elixir_est_avant_l_ecriture():
    assert _branches("lego/toolbox-elixir-inventory.py") == [("PreToolUse", "Write|Edit")]


def test_le_garde_de_delegation_est_avant_le_lancement():
    assert _branches("guards/delegation-toolbox-check.py") == [
        ("PreToolUse", "Agent|Task|mcp__ccd_session__start_session")]
