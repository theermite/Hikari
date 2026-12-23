"""Registre des annexes: quelle annexe doit avoir été lue avant quel travail.

Les huit règles sont courtes et toujours chargées; le détail vit dans des annexes
(`.claude/rules-ondemand/`). Une annexe que personne n'est forcé de lire n'est pas lue: le
registre `annexes.json` dit, pour chaque annexe, le moment qui la requiert, et le garde-fou
`guards/annexes-gate.py` refuse l'écriture tant qu'elle n'a pas été lue.

Ce module est pur (aucune entrée/sortie hors le chargement du registre): le garde-fou le
branche à l'outil réel, les tests le branchent à des cas.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import actes
import lancements

MANIFESTE = Path(".claude") / "rules-ondemand" / "annexes.json"

OUTILS_TRAVAIL = ("Write", "Edit", "MultiEdit", "NotebookEdit", "Bash")

ETAT_LUES = "annexes-lues"  # état de séance partagé par le garde et la pré-lecture du démarrage

# Un de ces fichiers à la racine = projet de code (même liste que l'étape 0 de /session-start).
MARQUEURS_CODE = ("package.json", "pyproject.toml", "Cargo.toml", "go.mod", "Makefile",
                  "docker-compose.yml", "pom.xml", "build.gradle", "pytest.ini", "mix.exs",
                  "tsconfig.json", "requirements.txt")


class Registre(list):
    """La liste des annexes, avec les chemins exemptés (les annexes elles-mêmes)."""

    exemptions: tuple[str, ...] = ()
    au_demarrage: dict = {}


def charger(racine: Path) -> Registre:
    """Le registre du dépôt, vide s'il est absent ou illisible: ne jamais rendre une session impossible."""
    registre = Registre()
    try:
        doc = json.loads((Path(racine) / MANIFESTE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return registre
    registre.extend(doc.get("annexes", []))
    registre.exemptions = tuple(doc.get("exemptions", []))
    registre.au_demarrage = doc.get("au_demarrage") or {}
    return registre


def a_precharger(registre: Registre, racine: Path) -> list[dict]:
    """Les annexes dont le démarrage demande la lecture d'entrée: le socle toujours, et celles du code si le projet en est un."""
    groupes = registre.au_demarrage
    ids = list(groupes.get("toujours", []))
    if any((Path(racine) / m).exists() for m in MARQUEURS_CODE):
        ids += groupes.get("projet_code", [])
    par_id = {a["id"]: a for a in registre}
    return [par_id[i] for i in ids if i in par_id]


def _regex(motif: str) -> str:
    sortie, i = "", 0
    while i < len(motif):
        if motif.startswith("**/", i):
            sortie += "(?:.*/)?"
            i += 3
        elif motif.startswith("**", i):
            sortie += ".*"
            i += 2
        elif motif[i] == "*":
            sortie += "[^/]*"
            i += 1
        elif motif[i] == "?":
            sortie += "[^/]"
            i += 1
        else:
            sortie += re.escape(motif[i])
            i += 1
    return sortie


def correspond_chemin(motif: str, chemin: str) -> bool:
    """`**/` = n'importe quel dossier parent (ou aucun), `*` = un nom sans séparateur.

    Sans égard à la casse: Windows ne la respecte pas (`Docs/cdc.md` est `docs/CDC.md`), et sur un
    serveur Linux sur-déclencher est sans danger alors que sous-déclencher laisse écrire le socle.
    """
    return re.fullmatch(_regex(motif), chemin.replace("\\", "/"), re.IGNORECASE) is not None


def lecture_seule(commande: str) -> bool:
    """Chaque acte de la commande est une lecture connue (liste fermée, voir `actes`)."""
    return actes.est_lecture(commande)


def chemins_de_commande(commande: str) -> list[str]:
    """Les chemins que la commande ÉCRIT, relatifs au dossier courant suivi (`cd x && …`)."""
    return actes.chemins_ecrits(commande)


def _outils_du(d: dict) -> tuple:
    return tuple(d.get("outils") or (OUTILS_TRAVAIL if d.get("travail") else ()))


def _vise_chemin(d: dict, chemin: str, existe: bool) -> bool:
    if not chemin:
        return False
    if any(correspond_chemin(m, chemin) for m in d.get("chemins", [])):
        return True
    return not existe and any(correspond_chemin(m, chemin) for m in d.get("nouveaux_fichiers", []))


def _vise_chemins_commande(d: dict, commande: str, exemptions: tuple = ()) -> bool:
    """Une commande qui écrit est jugée sur les fichiers qu'elle nomme, comme un Write (sauf les dossiers exemptés)."""
    sauf = d.get("sauf_programmes", ())       # déplacer ou copier un visuel n'est pas le dessiner
    ecrits = ([e for a in actes.actes(commande) if a.programme not in sauf for e in a.ecrits if "$" not in e]
              if sauf else chemins_de_commande(commande))
    chemins = [j for j in ecrits if not any(e in j.replace("\\", "/") for e in exemptions)]
    return any(_vise_chemin(d, j, Path(j).exists()) for j in chemins)


def _vise_commande(d: dict, commande: str) -> bool:
    """Un motif s'applique à la forme de chaque acte, jamais au texte d'un message ; `lancements` juge le programme réel."""
    if d.get("lancements") and lancements.vise(d["lancements"], commande, correspond_chemin):
        return True
    return any(re.search(m, t) for t in actes.textes(commande) for m in d.get("commandes", []))


def _declencheur_vise(d: dict, outil: str, chemin: str, commande: str, existe: bool, exemptions: tuple = ()) -> bool:
    if d.get("travail"):
        return outil in _outils_du(d) and not (outil == "Bash" and lecture_seule(commande))
    if outil == "Bash":
        # une écriture par Bash n'est jugée que par les déclencheurs qui nomment Bash: `cp tpl/package.json x/`
        # copie un modèle, elle n'écrit pas du code à veiller
        if "Bash" not in _outils_du(d) or lecture_seule(commande):
            return False
        return _vise_commande(d, commande) or _vise_chemins_commande(d, commande, exemptions)
    return outil in _outils_du(d) and (_vise_chemin(d, chemin, existe) or _vise_commande(d, commande))


def parents_du_depot(racine: Path) -> list[Path]:
    """Où chercher le dépôt frère : à côté du dépôt, et à côté du dépôt principal quand `racine` est un worktree.

    Dans un worktree `.git` est un fichier `gitdir: <principal>/.git/worktrees/<nom>` (gitrepository-layout).
    """
    racine = Path(racine)
    parents = [racine.parent]
    try:
        lien = (racine / ".git").read_text(encoding="utf-8").strip()
    except OSError:                                          # un dossier : dépôt ordinaire
        return parents
    principal = re.match(r"gitdir:\s*(.+?)[/\\]\.git[/\\]worktrees[/\\]", lien)
    return parents + [Path(principal.group(1)).parent] if principal else parents


def lectures_dues(annexe: dict, outil: str, chemin: str, commande: str, existe: bool, racine: Path) -> list[tuple]:
    """Les fichiers (nom au registre, chemin complet) hors du dépôt (dépôt frère) que cette annexe exige pour CE geste.

    Chaque entrée de `lectures` reprend la grammaire des déclencheurs, plus `si` : un motif cherché dans le chemin ou
    la commande (la marque). Un fichier absent de cette machine n'est pas exigé : un refus sans issue est un défaut.
    """
    geste = f"{chemin}\n{commande}"
    parents = parents_du_depot(racine)
    trouves = [(e, next((p / e["fichier"] for p in parents if (p / e["fichier"]).is_file()), None))
               for e in annexe.get("lectures", [])]
    dues = [(e, f) for e, f in trouves
            if f and ("si" not in e or re.search(e["si"], geste, re.IGNORECASE))
            and any(_declencheur_vise(d, outil, chemin, commande, existe) for d in e.get("declencheurs", []))]
    remplaces = {r for e, _ in dues for r in e.get("remplace", [])}   # une fiche courte remplace les longues lectures
    return [(e["fichier"], f.as_posix()) for e, f in dues if e["fichier"] not in remplaces]


def requises(registre: Registre, outil: str, chemin: str = "", commande: str = "", existe: bool = True) -> list[dict]:
    """Les annexes qu'il faut avoir lues avant cet appel d'outil."""
    norme = chemin.replace("\\", "/")
    if norme and any(e in norme for e in registre.exemptions):
        return []
    return [a for a in registre
            if any(_declencheur_vise(d, outil, chemin, commande, existe, registre.exemptions)
                   for d in a.get("declencheurs", []))]
