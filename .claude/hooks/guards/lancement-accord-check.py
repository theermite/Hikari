#!/usr/bin/env python3
"""Garde de lancement — PreToolUse mcp__ccd_session__start_session|hand_off_to_session.

Jay 2026-12-17 : « tu lances les sessions trop rapidement, sans même formuler ». Lancer une séance part de chez Jay (elle
travaille, coûte, écrit) ; ce n'était ni l'un des cinq arrêts ni freiné par du code, seul un souvenir le disait.
Ce garde REFUSE le lancement sauf si le texte porte `[ACCORD-JAY] "<phrase de Jay>"` et que cette phrase (1) figure dans l'un
des derniers messages réels de Jay, (2) exprime un lancement (« lance », « vas-y »… ; jamais « regarde », « dis-moi »).

Ne déclenchent rien : `initiation: offer` et `own_initiative` (l'application demande elle-même à Jay) ; ni le `proposal_id` d'une
carte `offer` sur laquelle Jay a cliqué « New session » (le clic est écrit par l'application dans le retour de l'appel, Jay 2026-12-20).
Option écartée : refuser tous les lancements — ça casserait « Jay a dit lance », qui est légitime.
LIMITE : voir lib/lancement_accord.py (un « oui » dit à autre chose passe) ; un message de Jay copié depuis une autre séance aussi.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from common import block, read_hook_input  # noqa: E402
from lancement_accord import (  # noqa: E402
    OUTIL_START, accord_verifie, cartes_cliquees, lancement_a_controler, messages_recents_de_jay, phrase_citee,
)

# L'application dit : après le clic, « proposal_id, prompt, background — no other arguments » ; un autre champ (initiation, title…) serait un autre lancement.
CHAMPS_DE_CARTE = {"proposal_id", "prompt", "background"}

CAUSES = {
    "pas-de-marqueur": "ton lancement ne cite aucune phrase de Jay.",
    "pas-un-accord": "la phrase citée n'est pas un accord de lancement (« regarde », « vérifie », « dis-moi », une question ou un refus ne comptent jamais).",
    "annule-par-jay": "la phrase de Jay est niée ou mise en attente dans son propre message.",
    "question": "Jay a posé une question : une question n'est pas un accord.",
    "phrase-introuvable": "la phrase citée ne figure dans aucun des derniers messages de Jay (une note de séance, un retour d'outil ou ton propre texte ne comptent pas).",
}


def main() -> None:
    _, data = read_hook_input()
    entree = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    texte = lancement_a_controler(str(data.get("tool_name") or ""), entree)
    if texte is None:
        sys.exit(0)
    try:
        carte = str(entree.get("proposal_id") or "")
        if data.get("tool_name") == OUTIL_START and carte and set(entree) <= CHAMPS_DE_CARTE and carte in cartes_cliquees(str(data.get("transcript_path") or "")):
            sys.exit(0)  # Jay a lui-même cliqué « New session » sur la carte de cette proposition : c'est son accord, sans citation
        messages = messages_recents_de_jay(str(data.get("transcript_path") or ""))
        ok, cause = accord_verifie(phrase_citee(texte), messages, str(entree.get("title") or ""))
    except Exception as erreur:  # un garde qui plante laisse passer : ici il refuse
        ok, cause = False, f"erreur interne du garde ({type(erreur).__name__})"
    if ok:
        sys.exit(0)
    block(
        "BLOCKED: tu ne peux pas lancer cette séance : " + CAUSES.get(cause, cause) + "\n"
        "RECOURS : (1) propose la séance à Jay en une phrase qui la nomme (ce qu'elle fait, ce qu'elle ne touche pas) et attends sa réponse ; "
        "ou relance avec `initiation: \"offer\"` : l'application lui demande elle-même ; "
        "(2) quand Jay répond « lance », « vas-y », « oui, fais-le », relance avec, dans le texte de la demande : "
        "[ACCORD-JAY] \"<sa phrase recopiée mot pour mot>\".\n"
        "Pourquoi : Jay a dû arrêter des séances lancées sans que le quoi ni le comment soient définis avec lui (2026-12-16, 2026-12-17). "
        "« Regarde » veut dire diagnostiquer et dire. Voir .claude/rules-ondemand/Conduite.md (lancer une séance)."
    )


if __name__ == "__main__":
    main()
