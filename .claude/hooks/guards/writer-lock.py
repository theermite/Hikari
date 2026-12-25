#!/usr/bin/env python3
"""Un seul écrivain par dépôt — PreToolUse(Write|Edit|MultiEdit|Bash).

Avertit quand une AUTRE séance a écrit dans ce dépôt il y a moins d'un quart d'heure; bloque
seulement les gestes qui touchent à l'état partagé (commit, branche, fusion, poussée), avec deux
issues nommées. Voir `lib/writer_lock.py` pour le pourquoi et la limite.

Ne bloque jamais sans identité de séance, jamais sur une lecture, jamais sur le verrou lui-même.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

HOOK_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(HOOK_DIR.parent / "lib"))

import actes  # noqa: E402
import copies  # noqa: E402
import writer_lock  # noqa: E402
from actes_ecrits import resoudre  # noqa: E402
from common import (  # noqa: E402
    block,
    find_repo_root,
    format_block,
    get_command,
    get_file_path,
    pass_through,
    read_hook_input,
    warn,
)
from session_state import mark_once  # noqa: E402

BLOC = (
    "(1) attendre que l'autre séance ait fini, ou travailler dans un worktree séparé "
    "(`git worktree add ../<nom> -b <branche>`) ; (2) si c'est le même chantier ouvert dans deux "
    "fenêtres, relancer la commande avec `# WRITER-OK: <raison>` à la fin — Jay l'a décidé"
)


def _dossier_de_la_seance(data: dict) -> Path:
    """Où la commande part vraiment: le garde peut être lancé ailleurs que dans le dossier où la séance se trouve."""
    declare = data.get("cwd")
    return Path(declare if isinstance(declare, str) and os.path.isdir(declare) else os.getcwd()).resolve()


def _depart(dossier: Path) -> str:
    """Pour l'analyse, qui lit `$` comme une variable: d'un dossier `routes/$slug`, les chemins partent de la racine."""
    return "" if "$" in str(dossier) else dossier.as_posix()


def _niveau(data: dict, racine: str, depart: str) -> str | None:
    """"certain" (écriture connue dans le dépôt), "possible" (commande qui écrit peut-être), ou None.

    None: une lecture, le verrou lui-même, ou une écriture HORS du dépôt (bloc-notes, `/tmp`): rien de suivi n'y change.
    """
    if data.get("tool_name") != "Bash":
        chemin = resoudre(get_file_path(data), depart)
        if ".claude/state/" in chemin or not actes.dans_le_depot(chemin, racine):
            return None
        return "certain"
    commande = get_command(data)
    if actes.ecrit(commande, racine, depart):
        return "certain"
    return "possible" if actes.peut_ecrire(commande, racine, depart) else None


def _copies(data: dict, racine: str, depart: str) -> dict[str, bool]:
    """Les autres copies de travail du dépôt que ce geste écrit: {racine de la copie: état partagé touché}."""
    if data.get("tool_name") == "Bash":
        return actes.copies_ecrites(get_command(data), racine, depart)
    chemin = resoudre(get_file_path(data), depart)
    copie = None if ".claude/state/" in chemin else copies.autre_copie(chemin, racine)
    return {copie: False} if copie else {}


def _refuser(autre: dict) -> None:
    # refusée, la séance n'écrit PAS: sans cela elle deviendrait écrivain et refuserait l'autre à son tour
    block(format_block(
        f"AUTRE ÉCRIVAIN dans ce dépôt (séance {autre['session'][:8]}, il y a {autre['il_y_a_s']} s) : "
        "ce geste change l'état qu'elle utilise",
        BLOC, reference=".claude/rules/02-Parcours.md § 7 (un seul écrivain par dépôt)"))


def _prevenir(copie: Path, racine: Path, session: str, autre: dict) -> None:
    cle = "avis" if copie == racine else f"avis {copie}"
    if not mark_once("writer-lock-prevenu", cle, session_id=session, repo_root=racine):
        return
    peut = "" if autre["certain"] else "peut-être "
    warn(f"AUTRE ÉCRIVAIN : la séance {autre['session'][:8]} a {peut}écrit ici il y a {autre['il_y_a_s']} s. "
         "Écrire est permis ; commit, branche, fusion et poussée seront refusés tant qu'elle écrit"
         + ("." if autre["certain"] else " (refus seulement si elle écrit pour de bon)."))


def _retirees(commande: str, racine: str, depart: str) -> list[Path]:
    return [Path(c) for c in actes.copies_retirees(commande, racine, depart)] if commande else []


def _juger(copies_en_jeu: list[Path], session: str) -> None:
    """Refuse si une autre séance écrit pour de bon dans une des copies dont ce geste change l'état partagé."""
    for copie in copies_en_jeu:
        autre = writer_lock.autre_ecrivain(copie, session)
        if autre and autre["certain"]:
            _refuser(autre)


def _noter(copie: Path, session: str, journal: str, certain: bool) -> None:
    """Un dossier git qu'on ne peut pas écrire se dit; il ne fait pas tomber le garde sur chaque commande."""
    try:
        writer_lock.battre(copie, session, journal=journal, certain=certain)
    except OSError as erreur:
        warn(f"ÉCRIVAIN NON NOTÉ : je ne peux pas écrire la note de cette copie ({erreur.__class__.__name__}, {copie}). "
             "Une autre séance ne saura pas que celle-ci écrit ici.")


def main() -> None:
    _, data = read_hook_input()
    dossier = _dossier_de_la_seance(data)
    # deux choses distinctes: `racine` dit quel arbre on compare, `depart` d'où partent les chemins relatifs
    racine, depart = find_repo_root(dossier), _depart(dossier)
    session, niveau = data.get("session_id", ""), _niveau(data, str(racine), depart)
    commande = get_command(data) if data.get("tool_name") == "Bash" else ""
    # chaque copie de travail se juge sur ses propres écrivains: (copie, écriture certaine, état partagé touché)
    ecrites = [(Path(c), True, partage) for c, partage in _copies(data, str(racine), depart).items()]
    if niveau is not None:
        ecrites.append((racine, niveau == "certain", writer_lock.touche_etat_partage(commande, str(racine), depart)))
    retirees = _retirees(commande, str(racine), depart)
    if not session or not (ecrites or retirees):
        pass_through()
    if not writer_lock.autorise_par_jay(commande):
        _juger([copie for copie, _, partage in ecrites if partage] + retirees, session)
    for copie, certain, _ in ecrites:
        if copie in retirees:
            continue
        autre = writer_lock.autre_ecrivain(copie, session)
        # le journal prouve que la séance vit, pas qu'elle écrit encore dans un arbre où elle n'a fait que passer
        journal = (data.get("transcript_path", "") or "") if copie == racine else ""
        _noter(copie, session, journal, certain)
        if autre:
            _prevenir(copie, racine, session, autre)
    pass_through()


if __name__ == "__main__":
    main()
