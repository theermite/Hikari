#!/usr/bin/env python3
"""Rappel de mémoire — PreToolUse Bash. Rappelle, ne bloque jamais.

Plan d'action point 3, seconde brique.

L'INCIDENT QUI LE JUSTIFIE. Le 2026-09-02, une commande dangereuse a été lancée
alors qu'un souvenir vieux de 11 jours l'interdisait explicitement. Le souvenir
existait, il était juste, il n'a pas été ouvert.

Le sommaire généré rend les 601 souvenirs VISIBLES. Il ne garantit pas qu'on les
LISE au moment où ils comptent. L'audit avait mesuré le vrai chiffre : zéro
consultation tracée sur dix sessions. **Un corpus visible mais jamais rouvert
reste une archive.**

CE QU'IL FAIT. Avant une commande shell, il regarde quels PROGRAMMES elle lance
(`lib/commandes_lancees.py`, qui lit aussi derriere `ssh`) et remonte le souvenir
qui nomme ce programme ET partage un autre mot de ses arguments, ou qui est l'un
des trois seuls a nommer ce programme. Il lit le sommaire COMPLET genere.

POURQUOI PAS SEULEMENT DES MOTS PARTAGES. Mesure du 2026-12-25 : avec cette
premiere regle, il aurait parle sur 266 commandes reelles sur 300. Deux freins de
plus : deux souvenirs au maximum, et chacun une seule fois par seance.

LA PANNE DU 2026-11-02 AU 2026-12-25. Le sommaire charge a change de forme pour
tenir dans la limite de l'application ; ce garde y cherchait encore l'ancienne et
s'est tu 53 jours. Les tests lisaient un sommaire recopie a la main : l'un d'eux
passe maintenant par le vrai generateur (`lib/memory_index.py`).

LIMITE. Un souvenir qui ne nomme pas le programme (« un appel qui expire laisse
l'enfant tourner ») n'est pas retrouve ici : la recherche par le sens le ferait
(docs/Bancs/memoire-2026-12-25), mais elle demande un modele local allume.

SANS HOOK (autre harnais). Ouvrir `Shinzo/05-Memoire/README.md` avant toute
commande destructive ou inhabituelle, et le dire dans le rapport.
"""

from __future__ import annotations

import json
import math
import os
import re
import sys
import unicodedata
from pathlib import Path

HOOK_DIR = Path(__file__).resolve().parent
LIB_DIR = HOOK_DIR.parent / "lib"
sys.path.insert(0, str(LIB_DIR))

import commandes_lancees  # type: ignore  # noqa: E402
import session_state  # type: ignore  # noqa: E402
from common import get_command, pass_through, read_hook_input  # type: ignore  # noqa: E402

# Defaut D3, relecture independante du 2026-09-06 : un chemin en dur ne trouve
# rien hors du poste de Jay, et `_lignes_index` avale l'erreur — le rappel se
# tairait sur le serveur sans un mot, pendant que la sonde le compterait parmi
# les « operationnels ». Meme variable que le hook voisin qui ecrit la memoire.
SHINZO = Path(os.environ.get("SHINZO_DIR", "D:/30-Dev-Projects/Shinzo"))
INDEX = SHINZO / "05-Memoire" / "README.md"      # le sommaire complet : titres et descriptions ; MEMORY.md ne porte que des noms
ETAT = "memory-recalled"

MAX_RAPPELS = 2
RARE = 3      # un programme que trois souvenirs au plus nomment les designe a lui seul

# Mots trop courants pour prouver quoi que ce soit. Un rappel déclenché par
# « avant » ou « fichier » serait du bruit, et le bruit tue la garde.
BANALS = {
    "avant", "apres", "toujours", "jamais", "faire", "quand", "dans", "pour", "avec",
    "cette", "celui", "celle", "leur", "sont", "était", "etait", "plus", "moins",
    "tout", "tous", "toute", "sans", "sous", "chaque", "meme", "même", "aussi",
    "file", "files", "fichier", "fichiers", "code", "test", "tests", "projet",
    "session", "sessions", "jour", "jours", "chose", "quelque", "table", "base",
    "the", "and", "not", "with", "from", "that", "this", "true", "false", "null",
}


# Les gestes de LECTURE, qui ne changent rien et n'ont donc jamais besoin d'un
# souvenir. C'est une liste BLANCHE, jamais une liste noire : une liste noire de
# commandes risquees serait « toujours une liste a rallonger » (lecon Kanee
# 2026-08-31), alors que l'ensemble des gestes inoffensifs est stable et fini.
# Mesure du 2026-09-05 : sans ce filtre, `git status` remontait deux souvenirs —
# du bruit sur la commande la plus courante de toutes.
ROUTINE = {
    "ls", "cat", "head", "tail", "grep", "rg", "find", "echo", "pwd", "wc",
    "which", "type", "stat", "du", "df", "date", "env", "printf", "sed", "awk",
    "cd", "mkdir", "sleep", "sort", "cut", "tr", "test", "true",
    "pytest", "diff", "less", "more", "tree", "file", "basename", "dirname",
    # les mots du shell lui-même : « for » ou « export » se lisaient comme des programmes (près d'un rappel sur deux, mesuré le 26 décembre)
    "for", "done", "fi", "case", "esac", "export", "seq", "set", "unset", "exit", "return", "wait", "break", "continue", "shift", "local", "read",
}
GIT_LECTURE = {"status", "log", "diff", "show", "branch", "remote", "config",
               "rev-parse", "describe", "blame", "shortlog", "ls-files"}


def _lit_seulement(nom: str, args: list[str]) -> bool:
    if nom == "git":
        reste = list(args)
        while reste[:1] in (["-C"], ["-c"]):      # `git -C <dossier> status` lit autant que `git status`
            reste = reste[2:]
        return bool(reste) and reste[0] in GIT_LECTURE
    return nom in ROUTINE and not (nom == "find" and args[:1] == ["/"])     # fouiller tout le disque n'est pas une lecture anodine


def est_routine(commande: str) -> bool:
    """Vrai si la commande ne fait que LIRE. Elle n'a alors rien a rappeler."""
    return all(_lit_seulement(nom, args) for nom, args in commandes_lancees.commandes(commande or ""))


def _mots(texte: str, minimum: int = 3) -> set[str]:
    """Les mots qui portent du sens : au moins 3 lettres (2 dans le sommaire, pour les programmes comme `gh`), sans accent, jamais un mot banal."""
    plat = "".join(c for c in unicodedata.normalize("NFKD", (texte or "").lower()) if not unicodedata.combining(c))
    return set(re.findall(rf"[a-z][a-z0-9]{{{minimum - 1},}}", plat)) - BANALS


# `commandes_lancees` rend le programme lancé DANS wsl ; le piège de wsl lui-même (un appel sans limite de temps) se lit ici.
_WSL = re.compile(r"(?:^|[\n;|&({`])[ \t]*((?:(?:if|then|elif|else|while|until|do|!|timeout|sudo|nohup|time|exec|command|env|\w+=[^\s;|&()]*|-[^\s;|&()]+|[\d.]+[smhd]?)[ \t]+)*)wsl(?:\.exe)?(?!\S)")


def _wsl_sans_limite(commande: str) -> bool:
    return "wsl" in commande and any("timeout" not in m[1] for m in _WSL.finditer(commandes_lancees.squelette(commande)))


def _lignes_index(index: Path) -> list[dict]:
    """Lit le sommaire GÉNÉRÉ. Un sommaire absent n'est pas une erreur — il faut
    juste le produire (`.claude/hooks/lib/memory_index.py`)."""
    try:
        texte = Path(index).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    entrees = []
    for ligne in texte.splitlines():
        trouve = re.match(r"^- \[(.+?)\]\((.+?)\)\s*—\s*(.*)$", ligne.strip())
        if trouve:
            entrees.append({
                "nom": trouve.group(1),
                "fichier": trouve.group(2),
                "ligne": ligne.strip(),
                "mots": _mots(f"{trouve.group(1)} {trouve.group(2)} {trouve.group(3)}", 2),
            })
    return entrees


def _rarete(entrees: list[dict]) -> dict:
    compte: dict = {}
    for entree in entrees:
        for mot in entree["mots"]:
            compte[mot] = compte.get(mot, 0) + 1
    return compte


def souvenirs_pertinents(commande: str, index: Path | None = None) -> list[dict]:
    lances = [(nom, _mots(" ".join(a for a in args if "/" not in a and "\\" not in a)))
              for nom, args in commandes_lancees.commandes(commande or "") if not _lit_seulement(nom, args)]
    if _wsl_sans_limite(commande or ""):
        lances.append(("wsl", {"borne", "borner"}))
    entrees = _lignes_index(index or INDEX) if lances else []
    rarete = _rarete(entrees)
    notes: dict[str, tuple[float, dict]] = {}
    for nom, args in lances:
        for entree in entrees:
            if nom not in entree["mots"]:
                continue
            partages = (args - {nom}) & entree["mots"]
            if not partages and rarete[nom] > RARE:
                continue
            note = sum(math.log(1 + len(entrees) / rarete[mot]) for mot in {nom, *partages})
            if note > notes.get(entree["fichier"], (0.0,))[0]:
                notes[entree["fichier"]] = (note, entree)
    return [entree for _, entree in sorted(notes.values(), key=lambda couple: -couple[0])[:MAX_RAPPELS]]


def doit_rappeler(fichier: str, chemin_etat: Path) -> bool:
    """Une fois par souvenir et par session. Un état illisible ne fait jamais
    taire le rappel — mieux vaut un rappel de trop qu'un silence par panne."""
    chemin = Path(chemin_etat)
    try:
        deja = json.loads(chemin.read_text(encoding="utf-8"))
        deja = deja if isinstance(deja, list) else []
    except (OSError, ValueError):
        deja = []
    if fichier in deja:
        return False
    deja.append(fichier)
    try:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(json.dumps(deja, ensure_ascii=False), encoding="utf-8", newline="\n")
    except OSError as error:
        print(f"[DEBUG][memory-recall] etat non ecrit: {error}", file=sys.stderr)
    return True


def build_decision(data: dict, index: Path | None = None, deja_rappele=None) -> dict | None:
    """Rend le rappel, ou None. Ne lève jamais."""
    if not isinstance(data, dict) or not isinstance(data.get("tool_input"), dict):
        return None
    commande = get_command(data)
    if not commande:
        return None
    trouves = souvenirs_pertinents(commande, index)
    if not trouves:
        return None
    verifie = deja_rappele or (lambda fichier: doit_rappeler(fichier, session_state.state_path(ETAT, data.get("session_id"))))
    retenus = [t for t in trouves if verifie(t["fichier"])]
    if not retenus:
        return None
    corps = "\n".join(f"  {t['ligne']}" for t in retenus)
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "additionalContext": (
                "[MEMOIRE] Un souvenir parle de ce que tu t'apprêtes à faire :\n"
                f"{corps}\n"
                "  Ouvre-le avant d'exécuter si la commande est destructive ou "
                "inhabituelle. Dossier : Shinzo/05-Memoire/"
            ),
        }
    }


def main() -> None:
    try:
        _, data = read_hook_input()
        decision = build_decision(data)
        if decision is not None:
            print(json.dumps(decision, ensure_ascii=False))
            return
    except Exception as error:  # noqa: BLE001 — un rappel ne casse jamais une commande
        print(f"[DEBUG][memory-recall] {type(error).__name__}: {error}", file=sys.stderr)
    pass_through()


if __name__ == "__main__":
    main()
