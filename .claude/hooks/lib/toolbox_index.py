"""Lecture de l'index de la Toolbox (index/briques.yaml) pour les garde-fous « la boîte à outils d'abord ».

L'index est LU, jamais recopié (même leçon que lib/ui_inventory.py : un inventaire copié à la main vieillit et
ment). Le fichier est un YAML plat, une brique par bloc `- id:`: on le lit sans PyYAML, la bibliothèque standard
suffit, les garde-fous ne doivent rien installer.

Trouver la Toolbox : la variable TOOLBOX_DIR si elle est posée, sinon le dossier `Toolbox` frère du dépôt (ou du
dépôt parent d'un worktree) en remontant les dossiers du fichier écrit.

Stdlib seule. Windows et Linux.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

INDEX_RELATIF = Path("index") / "briques.yaml"

# Mots trop généraux pour dire qu'un fichier « est » une brique : `client.ex`, `utils.py`, `index.ts`.
GENERIQUES = frozenset({
    "client", "server", "helper", "helpers", "util", "utils", "index", "main", "app", "application", "worker",
    "controller", "view", "component", "components", "service", "handler", "plug", "plugs", "types", "type",
    "config", "schema", "web", "api", "test", "ui", "engine", "core", "base", "common", "shared", "lib", "src",
    "page", "pages", "screen", "hook", "hooks", "store", "model", "models", "context", "router", "layout",
    "shinkofa", "ex", "ts", "py", "mcp_server",
})


class Brique:
    __slots__ = ("id", "nom", "langage", "chemin", "version")

    def __init__(self, id_: str, nom: str, langage: str, chemin: str, version: str) -> None:
        self.id, self.nom, self.langage, self.chemin, self.version = id_, nom, langage, chemin, version

    def cle(self) -> list[str]:
        """Les mots qui nomment la brique : son dossier (sans `shinkofa_`) et son identifiant (sans `ex-`/`ts-`)."""
        base = Path(self.chemin).name if self.chemin else ""
        return mots(base) + mots(re.sub(r"^(?:ex|ts|bot|mcp|dt|wd|gal)-", "", self.id))

    def mots_distinctifs(self) -> frozenset[str]:
        return frozenset(m for m in set(self.cle()) if m not in GENERIQUES)


def mots(texte: str) -> list[str]:
    """`McpClient`, `mcp_client`, `shinkofa-mcp-client.ex` -> ['mcp', 'client'] (minuscules, sans extension)."""
    texte = re.sub(r"\.[A-Za-z0-9]{1,4}$", "", texte)
    texte = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", texte)
    return [m for m in re.split(r"[^A-Za-z0-9]+", texte.casefold()) if m]


def trouver_toolbox(depuis: str | Path | None = None) -> Path | None:
    """Le dossier Toolbox qui porte `index/briques.yaml`, ou None."""
    env = os.environ.get("TOOLBOX_DIR", "").strip()
    if env:
        candidat = Path(env)
        return candidat if (candidat / INDEX_RELATIF).is_file() else None
    if depuis is None:
        return None
    ici = Path(depuis).resolve()
    for parent in [ici, *ici.parents]:
        candidat = parent / "Toolbox"
        if (candidat / INDEX_RELATIF).is_file():
            return candidat
    return None


_CHAMP = re.compile(r"^  (id|nom|langage|chemin|version):[ \t]*(.*?)[ \t]*$", re.MULTILINE)


def _valeur(brut: str) -> str:
    brut = brut.strip()
    if len(brut) >= 2 and brut[0] == brut[-1] and brut[0] in "\"'":
        brut = brut[1:-1]
    return brut


def lire_briques(toolbox: Path) -> list[Brique]:
    try:
        texte = (toolbox / INDEX_RELATIF).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    briques: list[Brique] = []
    for bloc in re.split(r"(?m)^- id:[ \t]*", texte)[1:]:
        champs = {"id": _valeur(bloc.split("\n", 1)[0])}
        for nom, valeur in _CHAMP.findall(bloc):
            champs.setdefault(nom, _valeur(valeur))
        if champs.get("id"):
            briques.append(Brique(champs["id"], champs.get("nom", ""), champs.get("langage", ""),
                                  champs.get("chemin", ""), champs.get("version", "")))
    return briques


def resoudre(texte: str, briques: list[Brique]) -> Brique | None:
    """La brique nommée dans `texte` (identifiant, nom ou dossier), ou None."""
    bas = texte.casefold()
    for b in briques:
        if b.id.casefold() in bas.split() or re.search(r"(?<![\w-])" + re.escape(b.id.casefold()) + r"(?![\w-])", bas):
            return b
    for b in briques:
        if b.nom and b.nom.casefold() in bas:
            return b
        dossier = Path(b.chemin).name.casefold() if b.chemin else ""
        if dossier and dossier in bas:
            return b
    return None


_LANGAGE_DE = {"ex": "elixir", "ts": "typescript", "tsx": "typescript", "js": "typescript", "jsx": "typescript",
               "mjs": "typescript", "py": "python", "rs": "rust", "go": "go"}


_BRUIT = frozenset({"shinkofa", "ex", "ts", "py", "mcp_server"})


def _sing(mot: str) -> str:
    return mot[:-1] if len(mot) > 3 and mot.endswith("s") else mot


def brique_homonyme(fichier: str | Path, briques: list[Brique]) -> Brique | None:
    """La brique dont le fichier porte le nom, dans le même langage : il contient tous ses mots distinctifs.

    Une seule brique doit correspondre (`auth.ex` va avec trois briques de connexion : il ne dit rien de précis) et
    la brique doit être entièrement nommée : `home.ex` ne désigne pas `mcp-home-assistant`, `mcp_client.ex` désigne
    `ex-mcp-client`, `creation.ex` désigne `ex-creations` (pluriel ignoré). Le langage se lit à l'extension.
    """
    nom = Path(fichier).name
    langage = _LANGAGE_DE.get(Path(nom).suffix.lstrip(".").casefold())
    distinctifs = {_sing(m) for m in mots(nom) if m not in GENERIQUES}
    if not distinctifs:
        return None
    tous = {_sing(m) for m in mots(nom)}
    trouvees = []
    for b in briques:
        if langage and b.langage and b.langage != langage:
            continue
        cle = {_sing(m) for m in b.mots_distinctifs()}
        if not cle or not cle <= distinctifs:
            continue
        if len(cle) == 1 and not {_sing(m) for m in b.cle() if m not in _BRUIT} <= tous:
            continue  # clé d'un seul mot (`mcp` de ex-mcp-client) : le mot générique qui la complète doit y être aussi
        trouvees.append((b, cle))
    # La brique la plus précise l'emporte : `mcp_stripe.ts` est mcp-stripe, pas mcp-shared (dont la clé `mcp` y tient aussi).
    retenues = [b for b, cle in trouvees if not any(cle < autre for _, autre in trouvees)]
    return retenues[0] if len(retenues) == 1 else None
