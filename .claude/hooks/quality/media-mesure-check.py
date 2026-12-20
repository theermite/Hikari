#!/usr/bin/env python3
"""Pas de « prêt » sur une image, un son ou une vidéo sans la mesure — PreToolUse sur le rapport de séance (le rappel de fin de tour est dans `media-mesure-rappel.py`).

Décision de Jay (2026-12-20) : un montage a été annoncé « prêt » à −27 LUFS (cible −14), avec une intro et une fin génériques
sans identité, sans qu'une leçon du studio ait été lue. Rien ne forçait la mesure avant de dire « prêt ». Ce garde lit le
journal de la séance (jamais le récit) et applique l'annexe `Video-Son-Mesure` : voir `lib/media_mesure.py` pour ce qu'il juge.

Où il agit
----------
- Fin de tour : `media-mesure-rappel.py` (un Stop ne refuse plus, règle de Jay du 2026-11-24 : il garde un rappel).
- Écriture d'un rapport de séance (`docs/Sessions/**/Session-*.md`) : AVERTISSEMENT (jamais de blocage depuis le 2026-12-20, sept relectures FAIL) quand une dimension requise n'a aucune
  mesure ou qu'un chiffre est hors cible ou inventé ; simple avertissement quand seule la marque manque. Le rapport est la
  trace d'acceptation : il ne porte pas un « prêt » que le journal contredit.

Limites écrites (aussi dans l'annexe)
-------------------------------------
- Un rendu est reconnu à la forme de la commande (ffmpeg, sox, magick, inkscape, vectorcraft-cli, scripts du studio). Un fichier
  écrit autrement n'est pas vu : sans rendu vu, la porte ne juge pas.
- « Prêt » est reconnu par des tournures françaises et anglaises dans la phrase d'un objet média. Une formulation hors liste
  (« tu peux publier ») passe : la règle l'écrit, le garde ne le devine pas.
- Il vérifie que les chiffres de la marque existent dans les réponses des outils et que des images ont été OUVERTES ; il ne sait
  pas si l'œil les a bien regardées, ni si le gabarit d'identité est le bon : c'est le rôle de la relecture à contexte neuf.
- Un journal absent ou illisible n'est pas jugé (échec ouvert).
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from common import (  # noqa: E402
    get_file_path,
    get_tool_input,
    pass_through,
    read_hook_input,
    warn,
)
from media_events import evenements  # noqa: E402
from media_mesure import Contexte, juger, message  # noqa: E402

_RAPPORT = re.compile(r"(?:^|/)docs/Sessions/(?:[^/]+/)*Session-[^/]*\.md$", re.I)
REFERENCE = ".claude/rules-ondemand/Video-Son-Mesure.md"


def est_rapport(chemin: str) -> bool:
    return bool(chemin) and bool(_RAPPORT.search(chemin.replace("\\", "/")))


def _appliquer(texte: str, edits: list[dict]) -> str | None:
    for e in edits:
        ancien, nouveau = e.get("old_string", ""), e.get("new_string", "")
        if not ancien or ancien not in texte:
            return None
        texte = texte.replace(ancien, nouveau) if e.get("replace_all") else texte.replace(ancien, nouveau, 1)
    return texte


def contenu_complet(data: dict) -> str | None:
    """Le rapport tel qu'il sera sur le disque après l'appel ; None si on ne peut pas le savoir (la porte ne juge pas)."""
    entree = get_tool_input(data)
    if data.get("tool_name") == "Write" or "content" in entree:
        contenu = entree.get("content")
        return contenu if isinstance(contenu, str) else None
    try:
        actuel = Path(get_file_path(data)).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    return _appliquer(actuel, entree.get("edits") or [entree])


def _contexte(data: dict) -> Contexte:
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else ""
    return Contexte(os.environ.get("CLAUDE_PROJECT_DIR") or cwd, cwd)


def _journal(data: dict) -> str:
    chemin = data.get("transcript_path")
    return chemin if isinstance(chemin, str) and chemin and Path(chemin).is_file() else ""


def _rapport(data: dict) -> None:
    chemin, contenu, journal = get_file_path(data), contenu_complet(data), _journal(data)
    if not est_rapport(chemin) or contenu is None or not journal:
        pass_through()
    verdict = juger(contenu, evenements(journal), toute_la_seance=True, ctx=_contexte(data))
    # Décision du 2026-12-20 : sept relectures FAIL sur « quel fichier est jugé » ; un refus automatique qui se trompe coûte plus
    # qu'il ne rapporte. Le garde AVERTIT (refus comme avis) : la mesure manquante est dite, jamais imposée.
    if verdict.niveau in ("refus", "avis"):
        warn(message(verdict))
    pass_through()


def main() -> None:
    _, data = read_hook_input()
    if not isinstance(data, dict):
        pass_through()
    _rapport(data)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 — échoue ouvert, ne casse jamais une réponse ni une écriture
        print(f"[media-mesure-check] passe sans juger : {exc}", file=sys.stderr)
        sys.exit(0)
