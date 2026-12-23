#!/usr/bin/env python3
"""Garde du chantier — PreToolUse start_session|hand_off_to_session et Write|Edit|MultiEdit|NotebookEdit.

Jay 2026-12-22 : une séance a deux temps. En PRÉPARATION on lit, on analyse, on questionne, on propose ; le CHANTIER ne s'ouvre que
par sa commande `/demarrer`, qu'il lance à chaque fois, même pour un petit geste. Ce garde tient les deux gestes qui font démarrer
un chantier sans lui :
  - lancer une séance (refusé hors chantier ; sauf `offer` / `own_initiative`, où l'application lui montre une carte, et la suite
    exacte d'une carte qu'il a cliquée) ;
  - écrire du code dans un dépôt (refusé en préparation ; notes, plans, mémoire, documents et fichiers d'essai hors dépôt restent libres).
Le temps est lu dans des faits du journal (`lib/temps.py`), jamais dans les mots de Jay.

Ne déclenchent rien : une séance déléguée (lancée par une autre, tâche programmée) ; un journal illisible ou un harnais qui ne marque
pas les messages de Jay (INCONNU : le code passe, le lancement non) ; une séance commencée avant l'activation (le code passe).
Options écartées : un simple rappel (une phrase sans code n'a pas tenu, audit du 2026-12-22) ; tenir aussi les mises en ligne (déjà
tenues par la relecture avant mise en ligne ; un contrôle de plus sur chaque commande coûtait plus qu'il ne protégeait).
LIMITE : du code écrit par une commande (redirection, script) n'est pas vu.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from common import block, read_hook_input  # noqa: E402
from lancement import OUTIL_HAND_OFF, OUTIL_START, carte_cliquee, lancement_a_controler  # noqa: E402
from session_state import read_state, write_state  # noqa: E402
from temps import CHANTIER, COMMANDE, DELEGUE, PREPARATION, Etat, temps  # noqa: E402

MEMOIRE = "temps"
OUTILS_D_ECRITURE = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
CODE = {"ts", "tsx", "js", "jsx", "mjs", "cjs", "py", "ex", "exs", "heex", "eex", "rs", "go", "kt", "swift", "java", "css", "scss",
        "html", "vue", "svelte", "sql", "sh", "ps1", "ipynb", "mts", "cts", "astro", "php", "rb", "dart", "c", "h", "cpp", "cs",
        "lua", "bat", "cmd"}


def temps_de_la_seance(data: dict) -> Etat:
    """Le temps, avec la mémoire de la séance : la lecture du journal reprend où elle s'était arrêtée."""
    session = str(data.get("session_id") or "") or None
    memo = read_state(MEMOIRE, session_id=session) if session else {}
    etat = temps(str(data.get("transcript_path") or ""), memo=memo)
    if session and memo:
        write_state(MEMOIRE, memo, session_id=session)
    return etat


MAQUETTE = {"html", "css"}


def racine_du_depot(chemin: Path) -> Path | None:
    return next((parent for parent in chemin.parents if (parent / ".git").exists()), None)


def est_une_maquette(chemin: Path, racine: Path) -> bool:
    """Une page ou sa feuille de style rangée dans le dossier `docs/` à la racine du dépôt : la conception la demande AVANT le plan."""
    relatif = chemin.relative_to(racine).parts
    return chemin.suffix.lstrip(".").lower() in MAQUETTE and len(relatif) > 1 and relatif[0].lower() == "docs"


def est_du_code_de_projet(chemin: str) -> bool:
    p = Path(chemin)
    p = p if p.is_absolute() else Path.cwd() / p
    racine = racine_du_depot(p)
    return p.suffix.lstrip(".").lower() in CODE and racine is not None and not est_une_maquette(p, racine)


def refuser_le_lancement() -> None:
    block(
        "BLOCKED: Jay n'a pas ouvert le chantier : aucune séance ne se lance en préparation.\n"
        f"RECOVERY: (1) finis la préparation avec lui (ce que la séance fait, ce qu'elle ne touche pas) ; il lance {COMMANDE} quand il veut que ça parte ; "
        "(2) ou relance avec `initiation: \"offer\"` : l'application lui montre une carte, son clic suffit.\n"
        "Pourquoi : Jay a dû arrêter des séances lancées avant la fin de la préparation (2026-12-16, 2026-12-17, 2026-12-22). "
        "Aucune de ses phrases ne vaut la commande : ne lui demande pas de reformuler. Voir .claude/rules/01-Lecture.md § 2."
    )


def refuser_le_code(chemin: str) -> None:
    block(
        f"BLOCKED: la séance est en préparation : Jay n'a pas lancé {COMMANDE}, tu n'écris pas de code ({Path(chemin).name}).\n"
        f"RECOVERY: termine la préparation (analyse, questions, plan), dis-lui en une phrase ce qui est prêt, et qu'il lance {COMMANDE} "
        "quand il veut que tu agisses. Notes, plans, mémoire, documents et fichiers d'essai hors dépôt restent libres.\n"
        "Pourquoi : Jay, 2026-12-22 : « je n'avais même pas le temps de donner les instructions de manière complète, que Takumi lance "
        "le chantier ». Voir .claude/rules/01-Lecture.md § 2."
    )


def main() -> None:
    _, data = read_hook_input()
    outil = str(data.get("tool_name") or "")
    entree = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    if outil in (OUTIL_START, OUTIL_HAND_OFF):
        if not lancement_a_controler(outil, entree):
            sys.exit(0)
        try:
            libre = carte_cliquee(outil, entree, str(data.get("transcript_path") or "")) or temps_de_la_seance(data).nom in (CHANTIER, DELEGUE)
        except Exception:  # noqa: BLE001 — un garde qui plante laisse passer : ici il refuse
            libre = False
        if not libre:
            refuser_le_lancement()
    elif outil in OUTILS_D_ECRITURE:
        chemin = str(entree.get("file_path") or entree.get("notebook_path") or "")
        try:
            tenu = bool(chemin) and est_du_code_de_projet(chemin) and temps_de_la_seance(data) == Etat(PREPARATION, False)
        except Exception:  # noqa: BLE001 — une panne de lecture ne doit pas empêcher d'écrire : ce garde n'est pas une sécurité
            tenu = False
        if tenu:
            refuser_le_code(chemin)
    sys.exit(0)


if __name__ == "__main__":
    main()
