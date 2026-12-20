"""Le registre des empreintes : « ce contenu a été mesuré, et voici ce que les outils ont dit ».

Six relectures ont rendu FAIL sur « quel fichier est jugé » : un nom de fichier ne dit pas quelle version a été mesurée
(copie qui garde le nom, nouveau rendu sous le même nom, deux dossiers, déplacement groupé). Décision du pilote
(2026-12-20) : l'identité d'un fichier est son CONTENU (sha256). Un hook après chaque commande de mesure y inscrit
l'empreinte du fichier mesuré et les chiffres lus ; le garde ne croit une mesure que si l'empreinte du fichier, au moment
du « prêt », y figure. Un déplacement ne change pas le contenu : la mesure suit. Une modification : plus de mesure.

Le registre est un fichier JSONL par projet : `<racine>/.claude/state/media-empreintes.jsonl`. Absent, il n'y a pas de
registre : le garde juge alors au journal seul (comportement d'avant). Bibliothèque standard seule.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Callable

MEDIA = {"mp4", "mov", "mkv", "webm", "avi", "m4v", "wav", "mp3", "flac", "m4a", "ogg", "aac", "opus"}
_JETON = re.compile(r"\"[^\"]*\"|'[^']*'|\S+")


def fichier_registre(racine: str) -> Path:
    return Path(racine) / ".claude" / "state" / "media-empreintes.jsonl"


def empreinte(chemin: Path) -> str | None:
    """sha256 du contenu ; None si ce n'est pas un fichier lisible."""
    try:
        if not chemin.is_file():
            return None
        h = hashlib.sha256()
        with chemin.open("rb") as f:
            for bloc in iter(lambda: f.read(8 * 1024 * 1024), b""):
                h.update(bloc)
        return h.hexdigest()
    except OSError:
        return None


def resoudre(nom: str, cwd: str) -> Path:
    p = Path(nom.strip("\"'`,;"))
    return p if p.is_absolute() else Path(cwd) / p


def _medias_nommes(commande: str, cwd: str) -> list[Path]:
    """Les fichiers média EXISTANTS que la commande nomme (sans doublon)."""
    vus, sortie = set(), []
    for t in _JETON.findall(commande):
        nom = t.strip("\"'`,;")
        if nom.startswith("-") or nom.rsplit(".", 1)[-1].lower() not in MEDIA:
            continue
        chemin = resoudre(nom, cwd)
        if chemin.is_file() and str(chemin) not in vus:
            vus.add(str(chemin))
            sortie.append(chemin)
    return sortie


def enregistrer(racine: str, cwd: str, commande: str, resultat: str, chiffres: Callable[[str], tuple[list, list, list]]) -> int:
    """Inscrit l'empreinte du fichier mesuré et les chiffres lus. Une commande qui nomme deux fichiers, ou aucun chiffre lu : rien
    (une mesure ambiguë ne vaut pas preuve). Rend le nombre d'entrées écrites."""
    fichiers = _medias_nommes(commande, cwd)
    if len(fichiers) != 1:
        return 0
    lufs, pic, silence = chiffres(resultat)
    if "silencedetect" in commande.lower() and not silence:
        silence = [0.0]
    if not (lufs or pic or silence):
        return 0
    sha = empreinte(fichiers[0])
    if sha is None:
        return 0
    cible = fichier_registre(racine)
    cible.parent.mkdir(parents=True, exist_ok=True)
    with cible.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"sha": sha, "nom": fichiers[0].name, "lufs": lufs, "pic": pic, "silence": silence,
                            "t": int(time.time())}) + "\n")
    return 1


def lire(racine: str) -> dict[str, dict[str, list[float]]] | None:
    """empreinte -> chiffres cumulés ; None s'il n'y a pas de registre."""
    chemin = fichier_registre(racine)
    if not chemin.is_file():
        return None
    sortie: dict[str, dict[str, list[float]]] = {}
    for ligne in chemin.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            e = json.loads(ligne)
            cumul = sortie.setdefault(e["sha"], {"lufs": [], "pic": [], "silence": []})
            for cle in cumul:
                cumul[cle] += [float(x) for x in e.get(cle, [])]
        except (ValueError, KeyError, TypeError):
            continue
    return sortie
