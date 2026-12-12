"""« La boîte à outils d'abord » : ce qui déclenche, ce qui prouve.

Deux questions, aucune décision (la décision est dans guards/toolbox-first-check.py) :

  est_nouvelle_source(chemin)  — ce Write crée-t-il un NOUVEAU fichier de code dans la source d'un dépôt consommateur ?
  dernier_marqueur(transcript) — le dernier `[TOOLBOX] cherché: <mots> -> existe: <brique version> | rien` DIT par Takumi
  recherche_faite(transcript, mots) — un appel d'outil réel a-t-il cherché dans l'index de la Toolbox ?

Le texte d'un marqueur se tape, un appel d'outil ne se simule pas : c'est l'appel qui prouve la recherche (même
principe que `has_web_veille_call` pour la veille).

Mesure de calibrage (Jay 2026-12-11) : voir tests/test_toolbox_first_check.py et le rapport de séance.
Stdlib seule. Windows et Linux.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from transcript_reader import iter_spoken_text, iter_tool_calls

# Les langages où une brique partagée peut exister (Elixir, TypeScript, Python : serveurs, clients MCP, interface).
EXTENSIONS = frozenset({"ex", "ts", "tsx", "js", "jsx", "mjs", "py", "rs", "go"})

# Un dépôt qui n'est PAS un consommateur : celui qui porte les briques, la méthode, la mémoire.
DEPOTS_EXCLUS = ("toolbox", "kata", "shinzo", "shinkofa-shared", "shinkofa-infra", "shinkofa-roadmap")

# Dossiers où vit la source d'un consommateur. Un fichier hors de ces dossiers (racine, scripts, docs) est de l'outillage.
DOSSIERS_SOURCE = frozenset({"lib", "src", "app", "apps", "server", "backend", "api", "web", "frontend", "bot", "bots",
                             "packages", "services", "core"})

# Ce qui n'est jamais « une pièce » à chercher : essais, réglages, migrations, générés, dépendances, documents.
SEGMENTS_IGNORES = frozenset({
    "test", "tests", "__tests__", "spec", "specs", "e2e", "fixtures", "mocks", "__mocks__", "stories", ".storybook",
    "config", "configs", "priv", "migrations", "node_modules", "deps", "_build", "dist", "build", ".next", "out",
    "coverage", "__pycache__", ".venv", "venv", "target", "docs", "scripts", ".claude", ".git", "tmp", "vendor",
    "generated", "gen", "assets", "static", "public", "rel", "seeds",
})
NOMS_IGNORES = re.compile(
    r"(?:^|[._-])(?:test|spec|stories|config|conf|setup|d)\.[a-z]+$"      # x.test.ts, vite.config.ts, types.d.ts
    r"|^test[_-]|_test\.[a-z]+$|^conftest\.py$|^mix\.exs$|^__init__\.py$|^setup\.py$|^manage\.py$"
    r"|^(?:vite|vitest|next|tailwind|postcss|eslint|jest|playwright|tsup|webpack|rollup)[.-]",
    re.IGNORECASE,
)

MARQUEUR = re.compile(
    r"^[ \t>*_`+-]*(?:\d+[.)][ \t]+)?[ \t>*_`]*\[TOOLBOX\][*_`]*[ \t]+cherch(?:é|e)[ \t]*:[ \t]*(?P<mots>[^\n]+?)[ \t]*(?:->|→)[ \t]*existe[ \t]*:[ \t]*(?P<res>[^\n]+?)[ \t`*_]*$",
    re.IGNORECASE | re.MULTILINE,
)
LIMITE_PAROLES = 200
OUTILS_RECHERCHE = frozenset({"Grep", "Read", "Bash", "PowerShell", "Glob"})
PREUVES_INDEX = ("index.md", "briques.yaml")


def _segments(chemin: Path) -> list[str]:
    return [p.casefold() for p in chemin.parts]


def _nom_du_depot(racine: Path) -> str:
    """Le nom du dépôt PRINCIPAL : un worktree (`.git` fichier) renvoie à son dépôt par `gitdir: <dépôt>/.git/worktrees/<x>`.

    Le nom du dossier ne dit rien d'un worktree rangé par l'outil Claude Code dans `Toolbox/.claude/worktrees/<hasard>`
    (relecture 2026-12-12) : on lit le dépôt d'origine.
    """
    git = racine / ".git"
    if git.is_file():
        try:
            ligne = git.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            return racine.name
        if ligne.startswith("gitdir:"):
            gitdir = Path(ligne.split(":", 1)[1].strip())
            if not gitdir.is_absolute():
                gitdir = (racine / gitdir).resolve()  # réglage worktree.useRelativePaths
            if gitdir.parent.name == "worktrees":
                return gitdir.parent.parent.parent.name  # <dépôt>/.git/worktrees/<x> -> <dépôt>
    return racine.name


def depot_consommateur(chemin: Path) -> tuple[Path, str] | None:
    """(racine du dépôt, nom) du dépôt qui contient `chemin`, s'il est un consommateur ; sinon None.

    Sont exclus le dépôt des briques, de la méthode, de la mémoire, et leurs worktrees (par le dépôt d'origine, ou
    par le préfixe du dossier `kata-xyz`).
    """
    ici = chemin.resolve()
    for parent in ici.parents:
        if (parent / ".git").exists():
            for nom in {_nom_du_depot(parent).casefold(), parent.name.casefold()}:
                if any(nom == d or nom.startswith(d + "-") for d in DEPOTS_EXCLUS):
                    return None
            return parent, parent.name
    return None


def est_nouvelle_source(chemin: str | Path, *, existe: bool | None = None) -> bool:
    """Vrai si écrire `chemin` crée un fichier de code neuf dans la source d'un dépôt consommateur."""
    p = Path(str(chemin).replace("\\", "/"))
    if (p.exists() if existe is None else existe):
        return False
    if p.suffix.lstrip(".").casefold() not in EXTENSIONS:
        return False
    if NOMS_IGNORES.search(p.name):
        return False
    depot = depot_consommateur(p)
    if depot is None:
        return False
    racine, _ = depot
    try:
        relatif = p.resolve().relative_to(racine)
    except ValueError:
        return False
    dossiers = [d.casefold() for d in relatif.parts[:-1]]
    if any(d in SEGMENTS_IGNORES for d in dossiers):
        return False
    return any(d in DOSSIERS_SOURCE for d in dossiers)


def dernier_marqueur(transcript: str | None) -> dict | None:
    """Le dernier marqueur DIT (jamais celui d'un résultat d'outil), sans gabarit vide : {mots, res}."""
    if not transcript or not os.path.isfile(transcript):
        return None
    for texte in iter_spoken_text(transcript, limit=LIMITE_PAROLES):
        trouves = [m for m in MARQUEUR.finditer(texte) if "<" not in m.group(0) and "{" not in m.group(0)]
        if trouves:
            m = trouves[-1]
            return {"mots": m.group("mots").strip(), "res": m.group("res").strip().strip("`*_ ")}
    return None


def mots_du_marqueur(mots: str) -> list[str]:
    return [m for m in re.split(r"[^\w]+", mots.casefold()) if len(m) >= 3]


def recherche_faite(transcript: str | None, mots: list[str]) -> bool:
    """Un appel d'outil réel a cherché dans l'index de la Toolbox, avec au moins un des mots du marqueur.

    Lire l'index entier (outil Read) vaut recherche : il n'a pas de motif à comparer. Grep, Bash, PowerShell et Glob
    doivent porter l'un des mots, sinon une recherche sur autre chose passerait pour la bonne.
    """
    if not transcript or not os.path.isfile(transcript):
        return False
    for appel in iter_tool_calls(transcript):
        nom = appel.get("name") or ""
        if nom not in OUTILS_RECHERCHE:
            continue
        brut = json.dumps(appel.get("input") or {}, ensure_ascii=False).casefold().replace("\\\\", "/")
        if "toolbox" not in brut or not any(preuve in brut for preuve in PREUVES_INDEX):
            continue
        if nom == "Read" or any(m in brut for m in mots):
            return True
    return False


# --- Le brief d'une délégation (agent ou séance lancée) -----------------------------------------------------------

ETAPE_BRIEF = (
    "ÉTAPE 0 (obligatoire) — la boîte à outils d'abord : avant de construire une pièce, cherche dans la Toolbox "
    "(D:/30-Dev-Projects/Toolbox/INDEX.md, index/briques.yaml), dis ce qui existe, et branche-le plutôt que de le "
    "reconstruire. Dis le marqueur [TOOLBOX] cherché: <mots> -> existe: <brique et version> | rien, puis seulement "
    "construis ce qui manque."
)
MOTIFS_SANS_OBJET = ("lecture-seule", "documentation", "methode", "operation")
_SANS_OBJET = re.compile(r"\[TOOLBOX-SANS-OBJET\][ \t]+motif[ \t]*:[ \t]*(" + "|".join(MOTIFS_SANS_OBJET) + r")\b",
                         re.IGNORECASE)
# Agents qui lisent, cherchent ou jugent sans construire : l'étape ne leur sert pas.
# Mots entiers du type (« web-planner-builder » n'est PAS « plan »).
TYPES_SANS_CONSTRUCTION = frozenset({"explore", "plan", "guide", "fetch", "statusline", "reviewer", "auditor", "veille",
                                     "research", "accessibility", "brand", "ux", "security", "compliance"})


def brief_porte_l_etape(texte: str) -> bool:
    """Le brief nomme la Toolbox, son index ET le marqueur à dire ; ou il déclare sans objet avec un motif fermé."""
    bas = (texte or "").casefold()
    if _SANS_OBJET.search(texte or ""):
        return True
    return ("[toolbox]" in bas and "toolbox" in bas.replace("[toolbox]", "")
            and ("index.md" in bas or "briques.yaml" in bas))


def delegation_a_verifier(outil: str, entree: dict) -> str | None:
    """Le texte du brief à contrôler, ou None quand la délégation n'est pas concernée (pas de brief, agent sans construction)."""
    if outil in ("Agent", "Task"):
        type_ = set(re.split(r"[^a-z0-9]+", str(entree.get("subagent_type") or "").casefold()))
        if type_ & TYPES_SANS_CONSTRUCTION:
            return None
        return str(entree.get("prompt") or "")
    prompt = str(entree.get("prompt") or "")
    if not prompt:
        return None  # une proposition sans brief, ou un démarrage de proposition déjà posée : rien à lire
    return prompt + "\n" + str(entree.get("background") or "")
