"""Quelle copie de travail un geste touche-t-il? Une copie (`git worktree`) a sa branche, son index et ses fichiers.

Le chemin est rendu complet, puis on remonte à son `.git`. Un dépôt étranger rangé dans le projet se juge aussi à part. Une
copie compte si elle partage le dépôt de la séance, où qu'elle soit rangée: dans son dossier (`.claude/worktrees/<nom>`), à côté (`../<nom>`), ou le dépôt principal vu d'une copie. Juger
« ce qui est sous ma racine » a échoué deux fois (relectures du 2026-12-24): une copie voisine n'était jamais jugée.
[TOOLBOX] cherché: worktree, copie de travail, écrivain -> rien
"""

from __future__ import annotations

import os
import posixpath
import re


def _normaliser(chemin: str) -> str:
    c = chemin.replace("\\", "/")
    en_git_bash = re.match(r"^/([A-Za-z])/(.*)", c)               # `/d/projet` pour `D:/projet`
    return posixpath.normpath(f"{en_git_bash.group(1)}:/{en_git_bash.group(2)}" if en_git_bash else c)


def _complet(chemin: str, racine: str) -> str | None:
    """Le chemin complet, un chemin relatif partant de `racine`; None s'il est illisible ici (`~`, `$VAR`, `hote:chemin`)."""
    c = chemin.replace("\\", "/")
    if c.startswith("~") or "$" in c or re.match(r"^[^/:]{2,}:", c):
        return None
    absolu = c.startswith("/") or re.match(r"^[A-Za-z]:/", c)
    return _normaliser(c if absolu else f"{_normaliser(racine)}/{c}")


def _meme(a: str, b: str) -> bool:
    return a.lower() == b.lower()


def _copie_de(chemin: str, base: str) -> str | None:
    """Le dossier le plus proche, en remontant, qui a son propre `.git`; `base` vaut le sien même sans `.git`."""
    courant = chemin
    while not _meme(courant, base) and not os.path.exists(courant + "/.git"):
        dessus = posixpath.dirname(courant)
        if dessus == courant:
            return None
        courant = dessus
    return courant


def _lire(fichier: str) -> str:
    try:
        with open(fichier, encoding="utf-8") as f:
            return f.read().strip()
    except (OSError, ValueError):
        return ""


def dossier_git(copie: str) -> str | None:
    """Le dossier interne de git propre à cette copie (`.git`, ou `.git/worktrees/<nom>` du dépôt principal)."""
    git = _normaliser(copie) + "/.git"
    if os.path.isdir(git):
        return git
    pointeur = _lire(git)
    propre = _complet(pointeur[len("gitdir:"):].strip(), copie) if pointeur.startswith("gitdir:") else None
    return propre if propre and os.path.isdir(propre) else None


def _depot_commun(copie: str) -> str | None:
    """Le dossier git partagé par toutes les copies d'un dépôt."""
    propre = dossier_git(copie)
    return _complet(_lire(propre + "/commondir") or ".", propre) if propre else None


def dans_le_depot(chemin: str, racine: str | None) -> bool:
    """Ce chemin est-il dans l'arbre de `racine`? Hors de lui (`/tmp`, bloc-notes, `~`, `$VAR`, `hote:chemin`, `../voisin`), rien
    n'est suivi; une copie rangée dedans est une autre copie (`autre_copie`)."""
    if racine is None:
        return True
    base, c = _normaliser(racine), _complet(chemin, racine)
    if c is None or not (_meme(c, base) or c.lower().startswith(base.lower() + "/")):
        return False
    return _meme(_copie_de(c, base) or "", base)


def autre_copie(chemin: str, racine: str) -> str | None:
    """L'autre arbre git qui porte ce chemin et se juge à part: une copie du même dépôt, où qu'elle soit, ou un dépôt rangé
    dans `racine` (fork, sous-module). None s'il est à `racine`, dans un dépôt voisin étranger, ou nulle part."""
    base, c = _normaliser(racine), _complet(chemin, racine)
    copie = _copie_de(c, base) if c else None
    if copie is None or _meme(copie, base):
        return None
    if copie.lower().startswith(base.lower() + "/"):
        return copie
    commun = _depot_commun(copie)
    return copie if commun and _meme(commun, _depot_commun(base) or "") else None


def _inscrites(copie: str) -> list[str]:
    """Les copies secondaires inscrites au registre du dépôt de `copie`, celles dont le dossier existe encore."""
    registre = (_depot_commun(copie) or "") + "/worktrees"
    try:
        fiches = os.listdir(registre)
    except OSError:
        return []
    liens = [_complet(_lire(f"{registre}/{fiche}/gitdir"), f"{registre}/{fiche}") for fiche in fiches]
    copies = [posixpath.dirname(lien) for lien in liens if lien]
    return [c for c in copies if os.path.exists(c + "/.git")]


def _copie_retiree(vise: str, dossier: str, racine: str) -> str | None:
    """La copie du dépôt de la séance que git retirerait: le dépôt est celui du dossier où la commande tourne, et la copie se
    trouve comme git la cherche, d'abord par une fin de chemin unique, puis par son chemin complet."""
    ici = _normaliser(racine) if dans_le_depot(dossier, racine) else autre_copie(dossier, racine)
    if ici is None or "$" in vise or vise.startswith("~"):
        return None
    inscrites, fin = _inscrites(ici), "/" + vise.replace("\\", "/").rstrip("/").lower()
    par_nom = [c for c in inscrites if c.lower().endswith(fin)]
    if len(par_nom) == 1:
        return par_nom[0]
    chemin = _complet(vise, _complet(dossier, racine) or ici)
    return next((c for c in inscrites if chemin and _meme(c, chemin)), None)


def copies_retirees(actes: list, racine: str) -> list[str]:
    """Les copies du dépôt, `racine` comprise, que ces actes retirent ou déplacent. On les juge; on n'y écrit jamais rien: un
    fichier posé dans une copie que git va retirer ferait échouer le retrait."""
    trouvees = [_copie_retiree(a.vise, a.dossier, racine) for a in actes if a.vise]
    return list(dict.fromkeys(c for c in trouvees if c))


def _sous_modules(copie: str) -> list[str]:
    """Les sous-modules présents dans cette copie, lus dans `.gitmodules`."""
    chemins = re.findall(r"(?m)^\s*path\s*=\s*(.+?)\s*$", _lire(copie + "/.gitmodules"))
    return [c for c in (_complet(chemin, copie) for chemin in chemins) if c and os.path.exists(c + "/.git")]


def copies_ecrites(actes: list, racine: str) -> dict[str, bool]:
    """Les AUTRES copies du dépôt que ces actes écrivent: {copie: son état partagé est touché}."""
    copies: dict[str, bool] = {}
    for a in actes:
        if a.sous_modules:
            ici = _normaliser(racine) if dans_le_depot(a.dossier, racine) else autre_copie(a.dossier, racine)
            copies.update(dict.fromkeys(_sous_modules(ici) if ici else [], True))
        lieux = [(a.dossier, a.partage)] * (a.certain or a.partage) + [(e, False) for e in a.ecrits]
        for chemin, partage in lieux:
            copie = autre_copie(chemin, racine)
            if copie:
                copies[copie] = copies.get(copie, False) or partage
    return copies
