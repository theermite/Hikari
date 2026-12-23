"""Quel PROGRAMME ou quel SCRIPT une commande lance, et sur quoi : jamais son texte.

Pourquoi ce module existe. La relecture du 2026-12-22 a montré que la trousse de design ne voyait pas l'appel normal
des outils qu'elle impose : `cd …/studio && python studio.py`, `"$V" run` (V = chemin de vectorcraft-cli),
`/c/ffmpeg/bin/ffmpeg.exe`. Un motif cherché dans le texte rate le dossier courant, le chemin et la variable.
Ici on part des actes (`actes`) : nom de base du programme, dossier suivi, arguments, variables affectées sur place.

Limites écrites : une variable venue d'une autre commande ne se résout pas ; un programme lancé depuis du code Python
(`subprocess`) n'est pas vu ; le dossier courant laissé par un appel Bash précédent n'est pas connu.
"""

from __future__ import annotations

import re

import actes
from actes_ecrits import resoudre

_PORTEURS = ("wsl", "powershell", "pwsh")       # ils lancent un programme sans que `actes` le déballe
_AFFECTATION = r"(?:^|[\s;&|])%s=(\$\(.*?\)|\"[^\"]*\"|'[^']*'|[^\s;&|]+)"


def nom_de_base(mot: str) -> str:
    return re.sub(r"\.(exe|cmd|bat)$", "", mot.replace("\\", "/").rsplit("/", 1)[-1].lower())


def _valeur(mot: str, commande: str) -> str:
    """`$V`, `${V}` : la valeur affectée dans la même commande, sinon le mot tel quel."""
    var = re.fullmatch(r"\$\{?(\w+)\}?", mot)
    if not var:
        return mot
    trouve = re.search(_AFFECTATION % re.escape(var.group(1)), commande, re.DOTALL)
    return trouve.group(1).strip("\"'").removeprefix("$(").removesuffix(")").strip() if trouve else mot


def _mots(acte: actes.Acte, commande: str) -> list[str]:
    """[programme, arguments…] une fois les variables résolues et les porteurs retirés."""
    mots = [_valeur(m, commande) for m in (acte.appel, *acte.args)]
    if acte.programme in _PORTEURS:
        mots = " ".join(mots[1:]).replace('"', " ").replace("'", " ").split()
    return mots


def _programme(d: dict, mots: list[str], porteur: bool) -> bool:
    for i, mot in enumerate(mots if porteur else mots[:1]):
        # `V=$(ls ../x/*/outil.exe)` : le chemin est le dernier mot de la valeur
        if nom_de_base(mot.split()[-1] if mot.split() else "") in d["programmes"]:
            return _arguments_visent(d, mots[i + 1:])
    return False


def _arguments_visent(d: dict, args: list[str]) -> bool:
    if "sauf" in d and re.search(d["sauf"], " ".join(args)):
        return False
    if "sortie" not in d:
        return True
    # ffmpeg : tout ce qui n'est pas une option est une sortie, sauf ce qui suit `-i`
    return any(re.search(d["sortie"], a, re.IGNORECASE) for avant, a in zip(["", *args], args) if avant != "-i")


def _script(d: dict, acte: actes.Acte, mots: list[str], correspond) -> bool:
    if acte.programme != "python" and not mots[0].endswith(".py"):
        return False
    rang = next((i for i, m in enumerate(mots) if m.endswith(".py")), None)
    if rang is None or not any(correspond(m, resoudre(mots[rang], acte.dossier)) for m in d["scripts"]):
        return False
    return _arguments_visent(d, [nom_de_base(mots[rang]), *mots[rang + 1:]])


def vise(lancements: list[dict], commande: str, correspond) -> bool:
    """Un des lancements déclarés correspond-il à un acte de la commande ? `correspond(motif, chemin)` juge un chemin."""
    for acte in actes.actes(commande):
        mots = _mots(acte, commande)
        if not mots or acte.lecture:
            continue
        for d in lancements:
            if "scripts" in d and _script(d, acte, mots, correspond):
                return True
            if "programmes" in d and _programme(d, mots, acte.programme in _PORTEURS):
                return True
    return False
