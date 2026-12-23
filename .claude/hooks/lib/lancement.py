"""Lancer une séance : ce que le garde du chantier a besoin de lire (Jay 2026-12-17, refondu le 2026-12-22).

Pur, stdlib seule. Deux questions seulement, toutes deux tranchées par un FAIT écrit par l'application :
  1. le lancement est-il concerné ?                    -> lancement_a_controler (offer et own_initiative : l'application demande elle-même)
  2. Jay a-t-il cliqué « New session » sur la carte ?  -> cartes_cliquees (le clic est écrit dans le retour de l'appel)
Le reste (« Jay a-t-il ouvert le chantier ? ») est dans `temps.py`. L'ancienne version lisait les phrases de Jay (`[ACCORD-JAY]`) :
sept relectures en échec, 74 refus en une semaine pour « les mauvais mots » — retirée le 2026-12-22.
"""

from __future__ import annotations

import re

from temps import tape_par_jay
from transcript_reader import entry_message, is_copy_entry, iter_entries

OUTIL_START = "mcp__ccd_session__start_session"
OUTIL_HAND_OFF = "mcp__ccd_session__hand_off_to_session"
# L'application dit : après le clic, « proposal_id, prompt, background — no other arguments » ; un autre champ serait un autre lancement.
CHAMPS_DE_CARTE = {"proposal_id", "prompt", "background"}

_CLIC = re.compile(r'^The user chose "New session".*?exactly proposal_id "([\w-]+)"', re.DOTALL)


def lancement_a_controler(outil: str, entree: dict) -> bool:
    """Faux quand le lancement n'est pas concerné : `offer` et `own_initiative` montrent une carte, rien ne part sans le geste de Jay."""
    if outil == OUTIL_HAND_OFF:
        return True
    return outil == OUTIL_START and str(entree.get("initiation") or "") not in ("offer", "own_initiative")


def carte_cliquee(outil: str, entree: dict, transcript_path: str) -> bool:
    """Le lancement est la suite exacte d'une carte sur laquelle Jay a cliqué « New session »."""
    carte = str(entree.get("proposal_id") or "")
    return outil == OUTIL_START and bool(carte) and set(entree) <= CHAMPS_DE_CARTE and carte in cartes_cliquees(transcript_path)


def _retour_texte(bloc: dict) -> str:
    texte = bloc.get("content")
    if isinstance(texte, list):
        texte = "\n".join(b.get("text", "") for b in texte if isinstance(b, dict))
    return texte.lstrip() if isinstance(texte, str) else ""


def cartes_cliquees(transcript_path: str) -> set[str]:
    """Les `proposal_id` dont Jay a cliqué « New session » sur la carte d'un `start_session` offer. Le clic est écrit par l'APPLICATION
    dans le retour de cet appel : un bloc `tool_result` rattaché à un appel `start_session` de la séance, dont le texte S'OUVRE sur
    « The user chose "New session" ». Ni un message tapé par Jay, ni le retour d'un autre outil, ni « Proposed… » (carte non cliquée).
    Un message de Jay APRÈS le clic (« finalement non ») l'annule : le clic ne vaut que pour le tour où il a eu lieu."""
    appels: set[str] = set()
    trouves: set[str] = set()
    for entry in iter_entries(transcript_path, reverse=False):
        if is_copy_entry(entry) or not isinstance(entry, dict):
            continue
        if tape_par_jay(entry) is not None:  # y compris un message envoyé pendant le travail (« finalement non »)
            trouves.clear()
        msg = entry_message(entry)
        contenu = msg.get("content") if msg else None
        for bloc in contenu if isinstance(contenu, list) else []:
            if not isinstance(bloc, dict):
                continue
            if bloc.get("type") == "tool_use" and bloc.get("name") == OUTIL_START and msg.get("role") == "assistant":
                appels.add(str(bloc.get("id")))
            elif bloc.get("type") == "tool_result" and msg.get("role") == "user" and str(bloc.get("tool_use_id")) in appels:
                clic = _CLIC.match(_retour_texte(bloc))
                if clic:
                    trouves.add(clic.group(1))
    return trouves
