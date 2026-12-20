"""Registre des ports : qui possède quel port, et quels ports un fichier compose demande.

Deux listes existent dans Shinkofa-Infra : `registry/infra.yaml` (lue par le comparateur de dérive) et
`docs/Port-Registry.md` (écrite à la main, avec les ports de la tour). Un port est connu s'il figure dans
l'une OU l'autre : le garde-fou qui s'en sert ne doit pas rater un port à cause de la liste qu'il lit.
Aucune dépendance (pas de PyYAML) : les garde-fous tournent avec le Python nu.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

ESCAPE = re.compile(r"#\s*PORT-OK:\s*\S")

_COMPOSE_FILE = re.compile(r"(^|[\\/])(docker-)?compose[^\\/]*\.ya?ml$", re.IGNORECASE)
_YAML_PORT = re.compile(r"^[ ]{2}(\d{2,5})(?:-(\d{2,5}))?:[ ]*(.*)$", re.MULTILINE)
_MD_ROW = re.compile(r"^\|[ ]*(\d{2,5})[ ]*\|(.*)$", re.MULTILINE)
_PORT_MAPPING = re.compile(
    r"^[ \t]*-[ \t]*[\"']?(?:(?:\d{1,3}(?:\.\d{1,3}){3}|\[[0-9a-fA-F:]*\]):)?(\d{2,5}):\d{1,5}"
    r"(?:/(?:tcp|udp))?[\"']?[ \t]*(?:#.*)?$",
    re.MULTILINE,
)
_CONTAINER_NAME = re.compile(r"^[ \t]*container_name:[ \t]*[\"']?([\w.-]+)", re.MULTILINE)


def is_compose_file(path: str) -> bool:
    return bool(path) and bool(_COMPOSE_FILE.search(path))


def host_ports(content: str) -> list[int]:
    """Ports publiés sur l'hôte par un fichier compose (forme courte `[ip:]hote:conteneur`)."""
    return sorted({int(m.group(1)) for m in _PORT_MAPPING.finditer(content)})


def container_names(content: str) -> list[str]:
    return _CONTAINER_NAME.findall(content)


def _yaml_ports_section(text: str) -> str:
    debut = text.find("\nports:\n")
    if debut < 0:
        return ""
    reste = text[debut + len("\nports:\n"):]
    fin = re.search(r"^\S", reste, re.MULTILINE)
    return reste[: fin.start()] if fin else reste


# Les sections du registre écrit à la main qui décrivent la machine de Jay, pas le serveur : le même numéro
# de port y désigne un autre service (8007 : SearXNG local ; 3004 : un serveur de développement).
_LOCAL_SECTION = re.compile(r"^## .*(ermite-game|local dev)", re.IGNORECASE)
_RETIRED_SECTION = re.compile(r"^## Ports retir", re.IGNORECASE)  # le titre de la section qui range les ports retirés ou muets


def _machine_rows(text: str, machine: str, sans_retires: bool = False):
    """Les lignes de port du registre écrit à la main qui appartiennent à `machine` ("vps" ou "local").

    `sans_retires` laisse de côté la section « Ports retirés ou muets » : ses lignes sont des notes, pas des ports déclarés."""
    garde, local, retire = [], False, False
    for ligne in text.split("\n"):
        if ligne.startswith("## "):
            local = bool(_LOCAL_SECTION.match(ligne))
            retire = bool(_RETIRED_SECTION.match(ligne))
        if local == (machine == "local") and not (sans_retires and retire):
            garde.append(ligne)
    return _MD_ROW.finditer("\n".join(garde))


def _bounds(first: str, last: str | None) -> tuple[int, int]:
    """Les deux bouts d'une plage « 9001-9024 », dans l'ordre : une plage écrite à l'envers nomme les mêmes ports."""
    debut = int(first)
    fin = int(last) if last else debut
    return (debut, fin) if debut <= fin else (fin, debut)


def read_owners(infra_root: Path, machine: str = "vps") -> dict[int, str]:
    """Port -> texte du ou des propriétaires déclarés sur `machine`. {} si aucune lisible.

    "vps" (défaut : un fichier compose se met en ligne sur le serveur) lit `infra.yaml`, seule source du serveur
    (décision du 2026-10-31 : il couvre 52 des 67 ports qui écoutent, le registre écrit à la main 43, et ses
    lignes périmées réservaient des ports libres). Le registre écrit à la main ne sert de repli que si le YAML
    est illisible. "local" ne lit que les sections de la machine de Jay (absentes d'`infra.yaml`).
    """
    owners: dict[int, list[str]] = {}
    sources = [(infra_root / "docs" / "Port-Registry.md", lambda t: _machine_rows(t, machine))]
    if machine == "vps":
        sources.insert(0, (infra_root / "registry" / "infra.yaml",
                           lambda t: _YAML_PORT.finditer(_yaml_ports_section(t))))
    for path, finder in sources:
        if owners and machine == "vps" and path.suffix != ".yaml":
            break  # le YAML a répondu : la liste écrite à la main n'ajoute rien pour le serveur
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        for m in finder(text):
            debut, fin = _bounds(m.group(1), m.group(2) if path.suffix == ".yaml" else None)
            for port in range(debut, fin + 1):
                owners.setdefault(port, []).append(m.group(m.lastindex).strip())
    return {port: " | ".join(parts) for port, parts in owners.items()}


def divergence(infra_root: Path) -> tuple[list[int], list[int]]:
    """(ports seulement dans infra.yaml, ports seulement dans Port-Registry.md), côté serveur."""
    try:
        yaml_text = (infra_root / "registry" / "infra.yaml").read_text(encoding="utf-8")
        md_text = (infra_root / "docs" / "Port-Registry.md").read_text(encoding="utf-8")
    except OSError:
        return [], []
    dans_yaml = {p for m in _YAML_PORT.finditer(_yaml_ports_section(yaml_text))
                 for p in range(_bounds(m.group(1), m.group(2))[0], _bounds(m.group(1), m.group(2))[1] + 1)}
    dans_md = {int(m.group(1)) for m in _machine_rows(md_text, "vps", sans_retires=True)}
    connus_du_md = dans_md | {int(m.group(1)) for m in _machine_rows(md_text, "vps")}  # un port noté retiré est connu
    return sorted(dans_yaml - connus_du_md), sorted(dans_md - dans_yaml)


def _norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def same_service(owner_text: str, names: list[str]) -> bool:
    """Le propriétaire déclaré et l'un de nos noms (projet, conteneur) se contiennent l'un l'autre."""
    owner = _norm(owner_text)
    for name in names:
        n = _norm(name)
        if len(n) >= 4 and (n in owner or any(len(w) >= 4 and w in n for w in _owner_words(owner_text))):
            return True
    return False


# Mots qui décrivent un service sans le nommer : « server » ou « prod » dans le texte du registre ne
# prouvent pas que deux services sont le même.
_MOTS_VIDES = frozenset({
    "server", "prod", "production", "docker", "container", "service", "staging", "internal", "reserve",
    "reserved", "bind", "only", "with", "from", "http", "https", "none", "port", "tour", "local",
})


def _owner_words(owner_text: str) -> list[str]:
    mots = (_norm(w) for w in re.split(r"[^A-Za-z0-9]+", owner_text))
    return [m for m in mots if len(m) >= 4 and m not in _MOTS_VIDES]


def check(content: str, project: str, owners: dict[int, str]) -> tuple[list[tuple[int, str]], list[int]]:
    """(conflits, inconnus). Conflit = port pris par un autre service ; inconnu = absent du registre."""
    if ESCAPE.search(content):
        return [], []
    names = [project, *container_names(content)]
    conflicts: list[tuple[int, str]] = []
    unknown: list[int] = []
    for port in host_ports(content):
        owner = owners.get(port)
        if owner is None:
            unknown.append(port)
        elif not same_service(owner, names):
            conflicts.append((port, owner))
    return conflicts, unknown


# --- Le registre contre la realite du serveur (2026-10-31) ---------------------------------------------

_FIRST_EPHEMERAL = 32768


def unregistered_listeners(listening: set[int], owners: dict[int, str]) -> list[int]:
    """Ports qui ecoutent sur le serveur sans figurer au registre. Hors sujet: les ports systeme (< 1024)
    et ephemeres (>= 32768). {} de proprietaires = registre illisible: on ne devine pas."""
    if not owners:
        return []
    return sorted(p for p in listening if 1024 <= p < _FIRST_EPHEMERAL and p not in owners)


def _main_checkout(repo_root: Path) -> Path:
    """Le depot principal, meme depuis une copie de travail (git worktree) rangee sous lui."""
    try:
        out = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                             cwd=str(repo_root), capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return repo_root
    common = Path(out.stdout.strip()) if out.returncode == 0 and out.stdout.strip() else None
    return common.parent if common and common.name == ".git" else repo_root


def find_infra_root(repo_root: Path, home: Path | None = None) -> Path | None:
    """Shinkofa-Infra: frere du depot, frere du depot principal (copie de travail), ou ~/apps."""
    for base in (repo_root.parent, _main_checkout(repo_root).parent, (home or Path.home()) / "apps"):
        candidat = base / "Shinkofa-Infra"
        if (candidat / "registry").is_dir() or (candidat / "docs" / "Port-Registry.md").is_file():
            return candidat
    return None
