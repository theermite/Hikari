#!/usr/bin/env python3
"""Clear-format inject — UserPromptSubmit. Rappelle à Takumi ce que Jay attend d'une réponse, AVANT qu'il écrive.

Décision de Jay (2026-11-04) : plus de gabarit imposé (il faisait réécrire les réponses et alourdissait les
simples). Le rappel redit les principes de Jay en 100 mots au plus, sans titre obligatoire.

Étiquette de projet (Jay 2026-11-19: une seule conversation, étiquetée par projet): le rappel donne le nom du
projet courant, celui du dépôt principal même dans un worktree (`canonical_project_name`).

Coût borné : une fois à l'ouverture de la séance, puis tous les 6 messages (environ 80 mots) (le contexte se compacte, la consigne
s'use).

Non-arrêts (entretien 2026-12-08) : 30 questions sur 62 en 7 jours demandaient un accord que le mandat ne prévoit pas,
sous la forme que propose l'outil de fin de tour de l'application. Le garde des demandes de permission ne retient plus
la réponse (rappel au tour suivant, Jay 2026-11-24) : ce rappel le dit AVANT que la séance écrive. Le filet clear-recap-check ne contrôle plus que le jargon et les numéros de commit.

Question fermée (Jay 2026-11-24 : « Je t'ai posé une question simple et on regarde la taille de ta réponse. ») : ancien
crochet `forme-reponse-inject.py`, fusionné ici le 2026-12-08 (deux crochets sur la forme des réponses, un suffit). Quand
le message de Jay est une question oui ou non (court, un seul « ? », sans code, tourné en oui/non, sans demande
d'explication, de liste ni d'action), la consigne de réponse courte s'ajoute à CE message, rappel périodique ou non.
Test lexical et déterministe sur le message de Jay ; une question tournée autrement n'est pas reconnue.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from common import canonical_project_name, read_hook_input  # noqa: E402
from session_state import read_state, write_state  # noqa: E402

STATE_NAME = "clear-format-told"
REMIND_EVERY = 6  # Jay 2026-11-09: tous les 25 messages, la consigne s'usait avant la fin des séances

MAX_MOTS = 40
_FERMEE = re.compile(
    r"(?i)(?:\best-ce (?:que|qu['’])|\b(?:as|es|peux|veux|vois|sais)-tu\b|\b(?:a|est|peut|y a)-(?:t-)?(?:on|il|elle)\b|\btu (?:peux|as|vois|sais|confirmes)\b|"
    r"\bc['’]est (?:bien )?(?:ça|normal|vrai|fusionn\w*|fait|prêt|propag\w*|pouss\w*)\b|\bn['’]est-ce pas\b|\bça (?:peut|marche|va|suffit)\b)"
)
_OUVERTE = re.compile(
    r"(?i)\b(?:pourquoi|comment|explique\w*|d[ée]taill\w*|liste\w*|montre\w*|quels?|quelles?|combien|fais\w*|construi\w*|dis-moi|donne\w*|"
    r"[ée]cris\w*|point|[ée]tat|propose\w*|corrige\w*|lance\w*|c['’]est (?:quoi|o[ùu]|qui|quand)|"
    r"aider|m['’]aide\w*|refaire|faire|montrer|donner)\b"
)
_CODE = re.compile(r"```")

CONSIGNE = (
    "[FORME — QUESTION FERMÉE] Jay pose une question à réponse oui ou non. Réponds par le oui ou le non (ou la réponse en une ligne), "
    "puis une ou deux phrases au plus. Ni tableau, ni liste, ni détail de vérification, sauf s'il le demande : tu vérifies dans tes outils, "
    "tu ne montres pas ta vérification."
)


def est_question_fermee(message: str) -> bool:
    texte = (message or "").strip()
    if not texte.endswith("?") or texte.count("?") != 1 or _CODE.search(texte) or len(texte.split()) > MAX_MOTS:
        return False
    return bool(_FERMEE.search(texte)) and not _OUVERTE.search(texte)



REMINDER = (
    "[RÉPONSES À JAY — forme libre]\n"
    "Va à l'essentiel, court. Dis de quoi tu parles, ses implications, l'impact d'une décision. "
    "Fin réussie : « fait, vérifié », le reste à décider ; détail au rapport, sur demande. Jamais "
    "le récit. Listes, tableaux, emojis modérés. Ni commande ni numéro de commit.\n"
    "Seuls les cinq arrêts se demandent : goût, acte sortant (envoi, paiement, suppression, historique poussé), "
    "blocage, secret, tiers. Mettre en ligne sur son serveur, corriger, fusionner en local : fais-le puis dis-le, "
    "même si l'application propose de demander.\n"
    "Étiquette : 🟦 {projet} seule en première ligne, puis une ligne vide."
)


def main() -> None:
    _, data = read_hook_input()
    if not isinstance(data, dict):
        return
    session_id = data.get("session_id") or None
    state = read_state(STATE_NAME, session_id=session_id)
    count = state.get("prompts", 0)
    if not isinstance(count, int):
        count = 0
    write_state(STATE_NAME, {"prompts": count + 1}, session_id=session_id)
    sortie = []
    if count % REMIND_EVERY == 0:
        sortie.append(REMINDER.format(projet=canonical_project_name()))
    if est_question_fermee(str(data.get("prompt") or "")):
        sortie.append(CONSIGNE)
    if sortie:
        sys.stdout.buffer.write(("\n".join(sortie) + "\n").encode("utf-8"))  # LF et UTF-8 : pas de \r\n sous Windows
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001 — fail open, never break a prompt
        print(f"[clear-format-inject] passing through: {exc}", file=sys.stderr)
    sys.exit(0)
