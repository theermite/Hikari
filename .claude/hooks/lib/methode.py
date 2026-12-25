"""The method's shared definition (rules-ondemand/methode.json), read by the guards.

One place for the lists several guards used to copy. An unreadable file raises: a guard must
then take its strict side, never go on with an empty list.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

FICHIER = Path(__file__).resolve().parents[2] / "rules-ondemand" / "methode.json"
_LISTES = ("arrets", "questions_en_plus", "risques", "chemins_critiques", "preuves", "etapes", "types")
# These words enter the guards' patterns: letters and hyphens only, so none can widen one.
_MOT = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")
_CHEMIN = re.compile(r"/[a-z0-9_-]+/")


class MethodeIllisible(Exception):
    """The shared definition is missing, malformed or incomplete."""


def _est(motif: re.Pattern, valeur: object) -> bool:
    return isinstance(valeur, str) and motif.fullmatch(valeur) is not None


def _entree_valide(entree: object) -> bool:
    if not isinstance(entree, dict) or not _est(_MOT, entree.get("id")):
        return False
    if not isinstance(entree.get("leve_le_registre", False), bool):
        return False
    variantes = entree.get("variantes", [])
    return isinstance(variantes, list) and all(_est(_MOT, v) for v in variantes)


@lru_cache(maxsize=4)
def charger(fichier: Path = FICHIER) -> dict:
    try:
        data = json.loads(Path(fichier).read_text(encoding="utf-8"))
    except (OSError, ValueError) as erreur:
        raise MethodeIllisible(f"{fichier} : {erreur}") from erreur
    if not isinstance(data, dict) or not all(isinstance(data.get(k), list) and data[k] for k in _LISTES):
        raise MethodeIllisible(f"{fichier} : listes attendues {', '.join(_LISTES)}")
    for cle in _LISTES:
        valide = (lambda c: _est(_CHEMIN, c)) if cle == "chemins_critiques" else _entree_valide
        if not all(valide(e) for e in data[cle]):
            raise MethodeIllisible(f"{fichier} : entrée mal écrite dans {cle}")
    return data


def _noms(entree: dict) -> list[str]:
    return [entree["id"], *entree.get("variantes", [])]


def motifs_de_question() -> list[str]:
    """Every motive an [ARRET] line may name: the stops, then what the rules also leave to Jay."""
    data = charger()
    ordre = ("sortant", "secret", "blocage", "tiers", "gout")
    arrets = sorted(data["arrets"], key=lambda a: ordre.index(a["id"]) if a["id"] in ordre else len(ordre))
    return [n for e in arrets + data["questions_en_plus"] for n in _noms(e)]


def arrets_qui_levent_le_registre() -> list[str]:
    """Stops that are a fact Jay holds: asking them needs no open decision."""
    return [n for a in charger()["arrets"] if a.get("leve_le_registre") for n in _noms(a)]


def chemins_critiques() -> tuple[str, ...]:
    return tuple(charger()["chemins_critiques"])
