"""Un seul écrivain par dépôt: un battement de cœur, pas une serrure.

Doctrine § 4: « trois collisions réelles entre sessions, faute de règle ». Chaque séance qui écrit
laisse son identité et l'heure; une autre qui arrive la voit. La note est rangée dans le dossier interne de git de la copie
touchée (`.git`, ou `.git/worktrees/<nom>`): jamais suivie ni visible, elle ne gêne pas `git worktree remove` et part avec la
copie. Dans `.claude/state/`, elle salissait la copie d'un projet qui n'ignore pas ce dossier (relectures du 2026-12-24).

Pourquoi un battement et pas une serrure: Jay travaille volontairement sur plusieurs séances à la
fois. Interdire toute écriture concurrente retirerait cette capacité. Le coût réel d'une collision est
ailleurs: un commit qui embarque le travail de l'autre, une branche changée sous ses pieds. Le garde-
fou bloque donc ces gestes-là seulement (voir `touche_etat_partage`).

Limite connue: la lecture-modification-écriture du fichier n'est pas atomique entre deux processus;
au pire un battement est perdu et rétabli au suivant (30 s). C'est un avis, pas une preuve.
Limites de durée: une copie VISITÉE (pas l'arbre de la séance) se libère cinq minutes après la dernière écriture, même si la
séance y revient plus tard; l'arbre de la séance reste pris tant que son journal bouge, même si elle n'y écrit plus.
Les notes de l'ancien rangement (`.claude/state/`) ne sont pas lues: pendant la bascule, deux versions du garde s'ignorent.
Limites de portée: un dossier donné par une variable ou `$(…)` n'est pas jugé; `git -c submodule.recurse=true` ne compte pas
comme un geste sur les sous-modules. Un autre projet touché depuis le voisin est jugé depuis le 2026-12-25, par `cd` et `-C`
seulement: `--git-dir`, `GIT_DIR=` et `env -C` passent encore.
"""

from __future__ import annotations

import re
import time
from pathlib import Path

import actes
import copies
from session_state import read_state, write_state

NOM = "writer-lock"
TTL_S = 300        # une séance dont ni le dernier battement ni le journal n'ont bougé depuis 5 min n'écrit plus
HEARTBEAT_S = 30   # on ne réécrit pas le fichier à chaque appel d'outil

_AUTORISATION = re.compile(r"#\s*WRITER-OK:\s*\S")


def lieu_des_notes(racine: Path) -> Path:
    """Où noter les écrivains de cette copie: son dossier git, sinon la copie elle-même."""
    return Path(copies.dossier_git(str(racine)) or racine)


def _entree(brut) -> dict:
    """Une entrée du fichier: `{"t": date, "journal": chemin, "certain": bool}`; l'ancien format était la seule date."""
    if isinstance(brut, dict):
        return {"certain": True, **brut}
    return {"t": brut, "journal": "", "certain": True}


def _vivacite(entree: dict) -> float:
    """La dernière preuve de vie: le battement, ou la dernière écriture du journal de la séance.

    Une séance vidée ou redémarrée change d'identifiant; son journal, lui, s'arrête de bouger. Une séance qui
    réfléchit longtemps n'écrit pas de battement mais son journal avance: elle reste vivante.
    """
    try:
        modifie = Path(entree["journal"]).stat().st_mtime if entree["journal"] else 0.0
    except OSError:
        modifie = 0.0
    return max(float(entree["t"]), modifie)


def _ecrivains(racine: Path, maintenant: float) -> dict[str, dict]:
    try:
        brut = read_state(NOM, repo_root=lieu_des_notes(racine)).get("ecrivains", {})
    except OSError:      # dossier des notes impossible à créer: aucune note ici, et le garde le dit en voulant noter
        brut = {}
    entrees = {sid: _entree(v) for sid, v in brut.items()}
    return {sid: e for sid, e in entrees.items() if maintenant - _vivacite(e) < TTL_S}


def battre(racine: Path, session: str, maintenant: float | None = None, journal: str = "",
           certain: bool = True) -> bool:
    """Note que cette séance écrit. `certain=False`: elle a lancé une commande qui écrit peut-être (avis seulement).

    Une séance déjà certaine le reste; devenir certaine se note tout de suite, sans attendre le prochain battement.
    Retourne True si le fichier a été réécrit.
    """
    maintenant = time.time() if maintenant is None else maintenant
    ecrivains = _ecrivains(racine, maintenant)
    avant = ecrivains.get(session, {"t": -TTL_S, "certain": False})
    if maintenant - avant["t"] < HEARTBEAT_S and (avant["certain"] or not certain):
        return False
    ecrivains[session] = {"t": maintenant, "journal": journal, "certain": certain or avant["certain"]}
    write_state(NOM, {"ecrivains": ecrivains}, repo_root=lieu_des_notes(racine))
    return True


# Dépôts écrits par toutes les séances à la fois, où un seul écrivain n'a pas de sens (Jay, 2026-11-02):
# Shinzo reçoit les notes, les rapports et les mémoires de chaque séance, dont un hook qui enregistre et pousse tout seul.
# L'exemption est par nom exact du dossier. Elle ne retire que le refus; le battement reste écrit.
# Ce qui reste exposé dans Shinzo (relecture indépendante, 2026-11-02): un `git commit` SANS chemins emporte ce qu'une autre
# séance a déjà indexé; `git add -u`, `./`, `*` et `commit -am` passent bash-guard; rien n'interdit de changer de branche ni de
# réécrire l'historique. À faire dans Shinzo: committer avec `git commit -- <chemins>` (comme le hook de mémoire) et ne jamais
# changer de branche ni réécrire l'historique. Seul `git add -A`, `.` et `--all` sont refusés par bash-guard.
DEPOTS_EXEMPTES = frozenset({"Shinzo"})


def depot_exempte(racine: Path) -> bool:
    return Path(racine).name.lower() in {nom.lower() for nom in DEPOTS_EXEMPTES}     # Windows ignore la casse


def autre_ecrivain(racine: Path, session: str, maintenant: float | None = None) -> dict | None:
    """L'autre séance qui a écrit ici récemment; une écriture certaine l'emporte sur une écriture possible."""
    if depot_exempte(racine):
        return None
    maintenant = time.time() if maintenant is None else maintenant
    autres = [(e["certain"], _vivacite(e), sid) for sid, e in _ecrivains(racine, maintenant).items() if sid != session]
    if not autres:
        return None
    certain, t, sid = max(autres)
    return {"session": sid, "il_y_a_s": int(maintenant - t), "certain": certain}


def touche_etat_partage(commande: str, racine: str | None = None, depart: str = "") -> bool:
    """Le geste change l'historique, la branche ou l'arbre de travail que l'autre séance utilise, dans ce dépôt."""
    return actes.touche_etat_partage(commande, racine, depart)


def autorise_par_jay(commande: str) -> bool:
    """`# WRITER-OK: <raison>` en fin de commande: même chantier, deux fenêtres — Jay l'a dit."""
    return any(_AUTORISATION.match(c) for c in actes.commentaires(commande))
