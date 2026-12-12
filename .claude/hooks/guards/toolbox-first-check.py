#!/usr/bin/env python3
"""Garde « la boîte à outils d'abord » — PreToolUse Write.

Jay 2026-12-11 : « build once, use forever ». Avant de construire une pièce, on cherche dans la Toolbox si elle
existe, puis on la branche au lieu de la réécrire. Constat : la règle 03-Qualité § 5 n'était tenue par rien, et le seul
garde existant (lego/shinkofa-ui-inventory.py) ne voit que les composants React et ne fait qu'avertir.

Ce garde garde deux niveaux (décision de Jay, 2026-12-12 : « la voie du milieu ») :

  REFUSE (code 2) un fichier neuf dont le NOM est celui d'une brique de l'index (`mcp_client.ex` ~ ex-mcp-client),
  sauf si la séance a dit `[TOOLBOX] ... existe: <cette brique et sa version>` : on branche, on ne réécrit pas.
  AVERTIT (code 0, dit une fois au modèle) tout le reste : marqueur absent, recherche jamais faite, brique inconnue
  de l'index, version fausse. Le marqueur attendu :

    [TOOLBOX] cherché: <mots> -> existe: <brique et version> | rien

Ne déclenchent RIEN : un fichier qui existe déjà (modification), les essais, les réglages, les migrations, les générés,
les documents, le dépôt Toolbox lui-même, Kata, Shinzo. Un `Edit` ne crée pas de fichier.

Pourquoi deux niveaux : Jay avait décidé le 2026-11-22 que les garde-fous de procédure avertissent ; le 2026-12-11 il a
demandé que la méthode tienne « la boîte à outils d'abord » ; le 2026-12-12 il a tranché : refuser le cas certain (le nom
du fichier EST celui d'une brique, 6 modules sur 32 repérés par le nom dans la mesure du 2026-12-12) et avertir le reste,
dont le faux refus coûterait plus que la réécriture qu'il évite.

LIMITES (écrites) : le nom est reconnu quand le fichier reprend tous les mots distinctifs d'une brique (la plus précise
l'emporte, une égalité ou un nom trop général comme `auth.ex` ne refuse rien) ; un sous-agent dont le journal est introuvable
ne peut pas être crédité d'un marqueur ; une écriture par Bash ou par un outil MCP n'est pas vue ; un seul marqueur couvre tous les fichiers
neufs de la séance (il n'est pas lié au fichier) et la recherche n'est pas datée par rapport au marqueur ; un marqueur est une déclaration, la
recherche est la preuve, mais le garde ne juge pas que la brique trouvée est la bonne ; Toolbox introuvable = le travail
passe, avec l'avertissement.

Stdlib seule. Windows et Linux.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from common import block, procedure_warn, read_hook_input, warn  # noqa: E402
from agent_journal import journal_propre  # noqa: E402
from toolbox_first import (  # noqa: E402
    dernier_marqueur,
    est_nouvelle_source,
    mots_du_marqueur,
    recherche_faite,
)
from toolbox_index import brique_homonyme, lire_briques, resoudre, trouver_toolbox  # noqa: E402

GABARIT = (
    "[TOOLBOX] cherché: <mots> -> existe: <brique et version> | rien\n"
    "  ex. [TOOLBOX] cherché: client mcp -> existe: ex-mcp-client 0.1.0\n"
    "  ex. [TOOLBOX] cherché: pdf présentation -> existe: rien"
)
_VERSION = re.compile(r"\b\d+\.\d+(?:\.\d+)?\b")
_NON_VERSIONNE = re.compile(r"non[\s-]+versionn", re.IGNORECASE)


def _refus(cible: str, raison: str, recours: str) -> None:
    block(
        "BLOCKED: la boîte à outils d'abord — " + raison + "\n"
        f"Fichier neuf : {cible}\n"
        "RECOURS : " + recours + "\n"
        "Gabarit exact, à DIRE dans ta réponse (pas dans un fichier) :\n  " + GABARIT.replace("\n", "\n  ") + "\n"
        "La recherche est un appel réel : Grep sur Toolbox/INDEX.md ou Toolbox/index/briques.yaml avec l'un de tes mots,"
        " ou Read de l'INDEX.md.\n"
        "Pourquoi : « build once, use forever » (Jay 2026-12-11) — brancher une brique existante coûte moins que la "
        "réécrire, et une réécriture diverge. Voir .claude/rules/03-Qualite.md § 5."
    )


def _avertir(cible: str, raison: str, recours: str) -> None:
    """Le reste du contrôle : dit une fois au modèle, ne bloque pas."""
    procedure_warn(
        "BLOCKED: la boîte à outils d'abord — " + raison + "\n"
        f"Fichier neuf : {cible}\n"
        "RECOURS : " + recours + "\n"
        "Gabarit exact, à DIRE dans ta réponse (pas dans un fichier) :\n  " + GABARIT.replace("\n", "\n  ") + "\n"
        "La recherche est un appel réel : Grep sur Toolbox/INDEX.md ou Toolbox/index/briques.yaml avec l'un de tes mots,"
        " ou Read de l'INDEX.md. Pourquoi : « build once, use forever » (Jay 2026-12-11)."
    )


def _juger_marqueur(cible: str, marqueur: dict, transcript: str, toolbox: Path) -> None:
    briques = lire_briques(toolbox)
    res = marqueur["res"]
    mots = mots_du_marqueur(marqueur["mots"])
    if not recherche_faite(transcript, mots):
        _avertir(cible, "le marqueur est dit mais aucune recherche réelle dans l'index n'a eu lieu cette séance "
               "(ou aucun de tes mots n'y figure).",
               "cherche d'abord dans l'index, puis redis le marqueur avec ce que tu as trouvé.")
    if re.match(r"^\s*rien\b", res, re.IGNORECASE):
        return
    brique = resoudre(res, briques)
    if brique is None:
        _avertir(cible, f"brique inconnue de l'index : « {res} ».",
               "recopie l'identifiant exact (ex. ex-mcp-client) depuis l'index, ou écris « rien ».")
    attendu = brique.version
    if _NON_VERSIONNE.search(attendu) or not _VERSION.search(attendu):
        return
    vue = _VERSION.search(res)
    if not vue or vue.group(0) != _VERSION.search(attendu).group(0):
        _avertir(cible, f"version de {brique.id} non conforme à l'index (index : {attendu}, marqueur : "
               f"{vue.group(0) if vue else 'aucune'}).",
               "relis la ligne de la brique dans l'index et recopie sa version.")


def _juger_homonyme(cible: str, marqueur: dict | None, briques: list) -> None:
    """Le nom du fichier est celui d'une brique : refus, sauf marqueur `existe:` qui nomme CETTE brique."""
    homonyme = brique_homonyme(cible, briques)
    if homonyme is None:
        return
    dite = resoudre(marqueur["res"], briques) if marqueur is not None else None
    if dite is not None and dite.id == homonyme.id:
        return  # la séance a dit qu'elle branche cette brique (sa version est jugée ensuite, en avertissement)
    _refus(cible, f"ce fichier porte le nom de la brique {homonyme.id} {homonyme.version} ({homonyme.chemin}).",
           f"branche {homonyme.id} (dis `existe: {homonyme.id} {homonyme.version}`) ou, si elle ne convient pas, "
           "écris ce marqueur en nommant la brique et dis dans le rapport ce qui manque.")


def main() -> None:
    _, data = read_hook_input()
    if str(data.get("tool_name") or "") != "Write":
        sys.exit(0)
    entree = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    cible = str(entree.get("file_path") or "").replace("\\", "/")
    if not cible or not est_nouvelle_source(cible):
        sys.exit(0)
    toolbox = trouver_toolbox(cible)
    if toolbox is None:
        warn("AVERTISSEMENT : Toolbox introuvable (variable TOOLBOX_DIR ou dossier Toolbox frère du dépôt) : "
             "impossible de chercher une brique existante avant ce fichier neuf. Cherche à la main dans "
             f"Toolbox/INDEX.md. Fichier : {cible}")
        sys.exit(0)
    transcript, lisible = journal_propre(data)
    # journal propre du sous-agent illisible : transcript vaut "", donc pas de marqueur ; le nom d'une brique se juge quand même
    marqueur = dernier_marqueur(transcript)
    _juger_homonyme(cible, marqueur, lire_briques(toolbox))
    if not lisible:
        sys.exit(0)
    if marqueur is None:
        _avertir(cible, "aucun marqueur [TOOLBOX] dit dans cette séance.",
               f"cherche dans {toolbox.as_posix()}/INDEX.md (Grep d'un mot de ce que tu construis), puis dis le marqueur.")
    _juger_marqueur(cible, marqueur, transcript, toolbox)
    sys.exit(0)


if __name__ == "__main__":
    main()
