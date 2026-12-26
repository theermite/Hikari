"""Les droits d'un projet : quels accès ses séances peuvent utiliser (`.claude/droits.json`, propre à chaque projet).

Carte de la méthode, 2026-11-19 : écrits une fois, validés par Jay à l'ouverture du projet, appliqués par le code et non par un
texte que le modèle peut oublier. Forme : {"version": 1, "valide_par_jay": "AAAA-MM-JJ" ou null, "acces": {"paiement": "non"}}.
  - `non` sur un fichier validé : refusé. Sur un brouillon (`null`) : averti seulement, Jay n'a encore rien décidé.
  - Accès absent du fichier : permis. Ajouter un accès ici ne doit pas bloquer d'un coup tous les projets.
  - Fichier illisible, valeur ou accès inconnu : les accès listés sont refusés, une faute de frappe n'ouvre rien.
LIMITES : un script qui appelle une API de l'intérieur n'est pas vu, ni une séance lancée sans garde-fous, ni les formes listées en
tête de `commandes_lancees.py`. Pousser vers GitHub par ssh n'est pas « le serveur ». Ce fichier évite l'usage par erreur ; contre un attaquant, seule compte la clé qu'on ne donne pas.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from commandes_lancees import commandes
from common import find_repo_root

FICHIER = ".claude/droits.json"

# nom -> (ce que c'est, serveurs d'outils, programmes, adresses d'API)
ACCES: dict[str, tuple[str, tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {
    "serveur": ("le serveur de Jay", (), ("ssh", "scp", "sftp", "rsync"), ()),
    "paiement": ("le paiement (Stripe)", ("stripe",), ("stripe",), ("api.stripe.com",)),
    "courriel": ("la boîte de courriel", ("konstelo-mail",), (), ()),
    "diffusion": ("l'envoi en nombre (Brevo)", ("konstelo-mailing",), (), ("api.brevo.com",)),
    "domaines": ("les noms de domaine (OVH)", ("konstelo-ovh",), (), ("eu.api.ovh.com", "api.ovh.com")),
    "telegram": ("le bot Telegram", ("konstelo-telegram",), (), ("api.telegram.org",)),
    "twitch": ("la chaîne Twitch", ("konstelo-twitch",), (), ("api.twitch.tv",)),
}
_APPELS_WEB = {"curl", "wget", "http", "https", "invoke-restmethod", "invoke-webrequest", "irm", "iwr"}


class Illisible(ValueError):
    """Le fichier existe mais on ne peut pas s'y fier."""


def acces_de_l_outil(outil: str) -> str | None:
    morceaux = outil.split("__")
    serveur = morceaux[1] if len(morceaux) > 2 and morceaux[0] == "mcp" else ""
    return next((nom for nom, (_, serveurs, _, _) in ACCES.items() if serveur in serveurs), None)


def _hote(args: list[str]) -> str:
    """L'hôte d'un `ssh` : le premier argument qui n'est ni une option ni la valeur d'une option."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if re.fullmatch(r"-\w*[BbcDEeFIiJLlmOopQRSWw]", args[i]) else 1
    return args[i] if i < len(args) else ""


def _sort_du_poste(programme: str, args: list[str]) -> bool:
    """`rsync a/ b/` reste ici, `ssh -V` n'appelle personne, `ssh git@github.com` n'est pas le serveur de Jay."""
    if programme in ("rsync", "scp"):
        return any(re.match(r"[\w.@$-]{2,}:|rsync://", a) for a in args)
    return bool(args) and args[0] not in ("-V", "-G", "-Q") and not re.search(r"(^|@)github\.com$", _hote(args))


def _appelle(args: list[str], hotes: tuple[str, ...]) -> bool:
    """Une adresse visée est un argument entier : la citer au milieu d'un message n'est pas l'appeler."""
    return any(re.search(rf"^(?:-\S*=)?(?:https?://)?(?:[^/\s]*@)?{re.escape(h)}(?:[:/?]|$)", a) for a in args for h in hotes)


def acces_de_la_commande(commande: str) -> set[str]:
    trouves = set()
    for programme, args in commandes(commande):
        for nom, (_, _, programmes, hotes) in ACCES.items():
            lance = programme in programmes and (nom != "serveur" or _sort_du_poste(programme, args))
            if lance or (programme in _APPELS_WEB and _appelle(args, hotes)):
                trouves.add(nom)
    return trouves


def racine_du_projet(cwd: str | None = None) -> Path:
    """Le projet de la SÉANCE : un `cd` chez le voisin ne change pas de droits."""
    declare = os.environ.get("CLAUDE_PROJECT_DIR")
    return find_repo_root(Path(declare or cwd or Path.cwd()))


def lire(racine: Path) -> dict | None:
    chemin = racine / FICHIER
    if not chemin.is_file():
        return None
    try:
        d = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, ValueError) as erreur:
        raise Illisible(str(erreur)) from erreur
    acces = d.get("acces") if isinstance(d, dict) else None
    if not isinstance(acces, dict):
        raise Illisible("pas de liste « acces »")
    if inconnus := [f"{k}={v}" for k, v in acces.items() if k not in ACCES or v not in ("oui", "non")]:
        raise Illisible(f"entrée inconnue : {', '.join(inconnus)}")
    return d


def juger(utilises: set[str], racine: Path) -> tuple[str, str] | None:
    """("refus" | "avis", raison), ou None quand rien n'est à dire."""
    if not utilises:
        return None
    try:
        d = lire(racine)
    except Illisible as erreur:
        return "refus", f"le fichier de droits du projet ({FICHIER}) est illisible ({erreur}) : je ne sais pas ce que Jay a permis"
    fermes = sorted(a for a in utilises if d and d["acces"].get(a) == "non")
    if not fermes:
        return None
    noms = ", ".join(f"{a} ({ACCES[a][0]})" for a in fermes)
    if not d.get("valide_par_jay"):
        return "avis", f"le brouillon de droits de ce projet exclut {noms} ; il n'est pas encore validé par Jay ({FICHIER})"
    return "refus", f"ce projet n'a pas droit à {noms} : Jay l'a décidé le {d['valide_par_jay']} ({FICHIER})"


def juger_commande(commande: str, racine: Path) -> tuple[str, str] | None:
    """Comme `juger`, pour une ligne de commande. Sans fichier de droits, rien n'est même analysé."""
    if not (racine / FICHIER).is_file():
        return None
    try:
        utilises = acces_de_la_commande(commande)
    except RecursionError:
        return "refus", "cette commande est trop imbriquée pour savoir quels accès elle utilise : découpe-la"
    return juger(utilises, racine)


def brouillon() -> dict:
    return {"version": 1, "valide_par_jay": None, "acces": dict.fromkeys(ACCES, "oui")}
