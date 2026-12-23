#!/usr/bin/env python3
"""Garde de délégation — PreToolUse Agent|Task|mcp__ccd_session__start_session.

Jay 2026-12-11 : une séance ou un agent lancé avec un brief ne passe par aucun contrôle de la méthode, et le brief ne
porte pas l'étape « chercher dans la Toolbox ». Ce garde refuse une séance dont le brief ne porte pas l'ÉTAPE 0
(lib/toolbox_first.py: ETAPE_BRIEF) et rend le texte exact à coller.

Depuis le 2026-12-23 (allègement) : pour Agent et Task, un avertissement remplace le refus : l'agent peut encore recevoir
l'étape par message. Pour une séance, le refus reste : elle n'a que son brief.

Ne déclenchent rien : un agent qui ne construit pas (Explore, Plan, relecteurs, veille, recherche, audits), une
proposition sans brief (`initiation: offer`, `proposal_id` seul). Un brief qui ne construit aucune pièce déclare
`[TOOLBOX-SANS-OBJET] motif: lecture-seule|documentation|methode|operation`.

LIMITE : le garde lit l'intention écrite, pas le travail fait ; l'exécutant reste tenu par toolbox-first-check.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from common import block, read_hook_input, warn  # noqa: E402
from toolbox_first import ETAPE_BRIEF, MOTIFS_SANS_OBJET, brief_porte_l_etape, delegation_a_verifier  # noqa: E402


def _avertir(message: str) -> None:
    """Agent et Task : l'agent part, l'étape manquante est rappelée à qui l'a lancé. Pas de réécriture du brief
    (`updatedInput`) : en mode automatique, un appel modifié par un hook après son contrôle peut être refusé, avec les
    appels voisins du même message (relecture du 2026-12-23)."""
    warn(message)
    sys.exit(0)


def main() -> None:
    _, data = read_hook_input()
    entree = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    brief = delegation_a_verifier(str(data.get("tool_name") or ""), entree)
    if brief is None or brief_porte_l_etape(brief):
        sys.exit(0)
    if data.get("tool_name") in ("Agent", "Task"):
        _avertir("AVERTISSEMENT (procédure, ne bloque pas): cet agent part sans l'étape « la boîte à outils d'abord ». S'il "
                 "construit une pièce, envoie-lui ceci tout de suite (SendMessage) :\n  " + ETAPE_BRIEF)
    block(
        "BLOCKED: le brief de cette délégation ne porte pas l'étape « la boîte à outils d'abord ».\n"
        "RECOURS : ajoute ceci au brief, en première étape, puis relance :\n  " + ETAPE_BRIEF + "\n"
        "Si le brief ne construit aucune pièce : écris `[TOOLBOX-SANS-OBJET] motif: <"
        + "|".join(MOTIFS_SANS_OBJET) + ">`.\n"
        "Pourquoi : « build once, use forever » (Jay 2026-12-11) ; une séance déléguée n'a que son brief pour le savoir. "
        "Voir .claude/rules/03-Qualite.md § 5."
    )


if __name__ == "__main__":
    main()
