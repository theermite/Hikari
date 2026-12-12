"""Le journal PROPRE d'un sous-agent (sorti de transcript_reader le 2026-12-12 : le fichier passait la limite de taille).

Stdlib seule. Windows et Linux.
"""

from __future__ import annotations

import re
from pathlib import Path


SAFE_AGENT_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def journal_propre(data: dict) -> tuple[str, bool]:
    """(journal à lire, lisible). Un sous-agent reçoit le journal de son PARENT (mesure du 2026-07-16, voir
    `reformulate-gate.py`) : ses propres lectures et paroles sont dans `<parent>/subagents/agent-<id>.jsonl`.
    Illisible = (\"\", False) : l'appelant laisse passer, un garde qui se déclenche à tous les coups retire la
    capacité sans rien protéger. Mis en commun le 2026-12-12 (annexes-gate, garde des fichiers neufs)."""
    parent = data.get("transcript_path", "") or ""
    agent = data.get("agent_id")
    if not agent or not isinstance(agent, str) or not SAFE_AGENT_ID.match(agent):
        return parent, True
    if not parent:
        return "", False
    propre = Path(parent).with_suffix("") / "subagents" / f"agent-{agent}.jsonl"
    return (str(propre), True) if propre.exists() else ("", False)
