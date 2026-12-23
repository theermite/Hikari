#!/usr/bin/env python3
"""Pas de « éprouvé » sur une plateforme avec connexion sans compte d'essai.

Trigger
-------
PreToolUse Write/Edit/MultiEdit sur un rapport de session (`docs/Sessions/Session-*.md`).

Règle
-----
Décision de Jay (2026-11-19) : le pilote de projet crée un compte d'essai sur chaque plateforme, et les séances
testent avec lui, sans que Jay se connecte. Jamais branchée dans les règles (constat du 2026-12-19).
Quand le projet a une connexion ET que le rapport porte la MARQUE de preuve faite

    [EPROUVE] fait par <qui> le <AAAA-MM-JJ>

il faut l'une de ces deux choses :
  1. un compte d'essai actif déclaré au registre pour ce projet (`scripts/compte_essai.py`) ;
  2. une sortie écrite : `[COMPTE-ESSAI-SKIP] motif: <pas-de-connexion|local-sans-compte|non-eprouve|
     intrusion-production-non-accordee>`.

Pourquoi une marque (changement de méthode du 2026-12-19, après cinq relectures FAIL de la même famille) : la
méthode impose d'écrire le plan « Éprouvé : <essai prévu> » AVANT de coder, avec la même étiquette que le résultat.
Aucune lecture de l'étiquette ne sépare le plan du résultat (la moitié des refus du rejeu étaient faux). Comme
`[VEILLE]` et `[AUDIT]`, la séance pose donc une marque à elle quand la preuve est FAITE. Seule la marque bloque.
Une ligne étiquetée « Éprouvé » sans marque ni sortie écrite n'est plus qu'un AVERTISSEMENT qui nomme la marque.

Ce qu'il juge, et comment (Tests-Et-Mesures, « mesurer une chose, jamais un mot »)
---------------------------------------------------------------------------------
- La marque : `[EPROUVE] fait par <qui> le <AAAA-MM-JJ>` (date réelle, pas le gabarit), lue OÙ le rapport la met (ligne
  seule, cellule de tableau, case cochée), hors bloc de code clôturé et hors code en ligne. Le gabarit recopié ne compte pas.
  Variantes non lues (écrites ici, relecture n° 7) : tiret long ou simple après `]`, « faite par ». L'étiquette « Éprouvé » (avertissement
  seulement) se lit en tête de ligne ou de tableau, jamais dans une phrase.
- La connexion : une dépendance d'authentification déclarée dans un manifeste (champ parsé de `package.json`,
  ligne de déclaration de `mix.exs`, `requirements*.txt`, `pyproject.toml`, ou NOM de variable d'un `.env.example`), à la racine ou jusqu'à deux niveaux
  plus bas ; ou un compte d'essai déjà inscrit au registre. Jamais un nom de projet, jamais un texte qui en parle.

Limites (écrites aussi dans l'annexe Comptes-D-Essai)
-----------------------------------------------------
- Une preuve affirmée en prose, sans la marque, n'est pas bloquée : au mieux elle avertit (ligne étiquetée). La marque
  est ce qui rend la preuve vérifiable ; les compétences /dev et /deploy et l'annexe demandent de la poser.
- Une connexion écrite à la main, sans bibliothèque d'authentification, n'est pas vue : la sortie
  `[COMPTE-ESSAI-SKIP]` reste la parole de la séance, et la relecture indépendante la juge.
- Le registre est lu là où le script le met (`~/.shinkofa/comptes-essai.json`, ou `SHINKOFA_COMPTES_ESSAI`) ;
  illisible ou absent = « pas de compte déclaré », jamais un plantage. Il ne dit pas que le compte marche, seulement
  qu'il existe : le pilote le crée, la séance l'utilise.
"""

from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from common import (
    procedure_warn,  # noqa: E402
    block,
    canonical_project_name,
    find_repo_root,
    format_block,
    get_file_path,
    get_tool_input,
    pass_through,
    read_hook_input,
    warn,
)

# Liste FERMÉE des sorties. Chacune dit une chose vraie et se laisse compter.
MOTIFS = (
    "pas-de-connexion",                    # le projet n'a pas de connexion (faux négatif du détecteur)
    "local-sans-compte",                   # testé en local, sans compte : rien n'est affirmé sur une plateforme en ligne
    "non-eprouve",                         # la preuve « éprouvé » n'est pas faite, et le rapport le dit
    "intrusion-production-non-accordee",   # seul test possible = production, Jay n'a pas donné son accord
)

_RAPPORT_RE = re.compile(r"(?:^|\\)docs\\Sessions\\(?:[^\\]+\\)*Session-[^\\]*\.md$", re.I)
# Ce qui peut précéder une étiquette sans en changer le sens : puce, numéro, case cochée, tableau, titre, gras, emoji.
_DECOR_RE = re.compile(r"^(?:[^\w\[>«»\"“”‘’']|\d+[.)](?=\s)|\[[ xX]\](?=\s)|\[[A-ZÉ-]+\](?=\s))+")
# Majuscule initiale : « Éprouvé : … » est une étiquette, « éprouvée à l'écran » est la suite d'une phrase coupée.
_ETIQUETTE_RE = re.compile(
    r"^(?:[EÉ](?i:prouv[eé]e?s?)|T(?i:est[eé]e?s?[ \t]+en[ \t]+conditions[ \t]+r[eé]elles))(?!\w)(.*)$")
# Une preuve dite NON FAITE : le premier segment de la valeur, en entier, est l'une de ces formes (Jay veut qu'on ne
# refuse pas celui qui dit la vérité). Jamais un préfixe : « aucune erreur, connecté en ligne » est une affirmation.
# Une forme oubliée donne un refus qu'une ligne de sortie règle ; un préfixe lu de travers donnerait un passage à tort.
NON_FAIT = ("non", "non fait", "pas encore", "pas fait", "pas faite", "pas essaye", "a faire", "rien", "rien en ligne", "rien n'est en ligne",
            "rien en conditions reelles", "aucun", "aucune", "n/a", "en attente", "a venir", "reste a faire",
            "non applicable", "jamais essaye")
_A_FAIRE_RE = re.compile(r"a faire( par \w+)?( apres( la)? mise en ligne)?")
_SYMBOLES_NON_FAIT = "⬜☐❌⏳🔲✗✘"
_SYMBOLES_FAIT = "→✅✔✓☑🟢👍"
_REUSSITE = "✅✔✓☑🟢👍🎉💯"
_HEURE_RE = re.compile(r"\b\d{1,2}[:h]\d{2}\b")
_SKIP_RE = re.compile(r"^\[COMPTE-ESSAI-SKIP\][\s*_`|]*motif\s*[:：][\s*_`<]*([^\s>*_`|]+)", re.I)
_FENCE_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})(.*)$")

# Ce qui fait d'un projet une plateforme avec connexion : une bibliothèque d'authentification déclarée.
_NPM = {"jose", "jsonwebtoken", "bcryptjs", "bcrypt", "argon2", "next-auth", "@auth/core", "better-auth", "passport", "@clerk/nextjs", "@auth0/nextjs-auth0", "lucia",
        "openid-client", "oidc-client-ts", "@supabase/auth-helpers-nextjs", "@supabase/ssr"}
_NPM_PREFIXES = ("@shinkofa/auth",)
_HEX = ("jose", "shinkofa_auth_\\w+", "ueberauth", "guardian", "pow", "assent", "boruta", "phx_gen_auth", "joken", "bcrypt_elixir",
        "argon2_elixir", "oauth2", "phoenix_gen_auth")
_PY = ("bcrypt", "authlib", "fastapi-users", "python-jose", "pyjwt", "passlib", "argon2-cffi", "django-allauth",
       "flask-login", "flask-jwt-extended")
_MIX_RE = re.compile(r"^(?!\s*#).*?\{:(" + "|".join(_HEX) + r")\s*,", re.M)
_PY_RE = re.compile(r"^\s*[\"']?(" + "|".join(re.escape(n) for n in _PY) + r")(?![\w.-])", re.I | re.M)
# Une connexion écrite à la main se voit au NOM d'une variable de configuration qui ouvre une ligne d'un fichier
# d'exemple d'environnement (jamais à sa valeur) : VITE_AUTH_API_URL, SHIZEN_SSO_ISSUER, NEXT_PUBLIC_SHINKOFA_AUTH_URL.
_ENV_RE = re.compile(r"^[ \t]*(?:export[ \t]+)?(?:\w*_)?(?:AUTH|SSO|OAUTH|JWT)(?:_\w*)?[ \t]*=", re.M)
_ENV_NOM_RE = re.compile(r"(?:^|.*\.)env(?:\.[\w.-]*)?\.(?:example|sample|template)$|^\.env\.(?:example|sample|template)$", re.I)
_GRADLE_RE = re.compile(r"appauth|appAuthRedirectScheme", re.I)
_IGNORES = {"node_modules", ".git", "_build", "deps", "dist", "build", ".next", "vendor", ".venv", "venv",
            "__pycache__", "target"}
_PROFONDEUR = 2


def is_session_report(chemin: str) -> bool:
    return bool(chemin) and bool(_RAPPORT_RE.search(chemin.replace("/", "\\")))


def _lignes_hors_code(contenu: str) -> list[str]:
    """Les lignes hors d'un bloc de code clôturé. L'indentation ne compte pas : une sous-puce est une vraie ligne."""
    sortie, cloture = [], None  # cloture = la clôture qui a ouvert le bloc (même signe, au moins aussi longue)
    for ligne in (contenu or "").splitlines():
        m = _FENCE_RE.match(ligne)
        if cloture is None and m and m.group(1)[0] == "`" and "`" in m.group(2):
            m = None  # « ```bash ls``` » : du code en ligne (CommonMark), pas l'ouverture d'un bloc
        if cloture is None and m:
            cloture = m.group(1)
            continue
        if cloture is not None:
            if m and m.group(1)[0] == cloture[0] and len(m.group(1)) >= len(cloture) and not m.group(2).strip():
                cloture = None
            continue
        sortie.append(ligne)
    return sortie


def _ouverture(ligne: str) -> str:
    return _DECOR_RE.sub("", ligne.strip())


def _tete(segment: str) -> str:
    """Le segment sans décor, coupé au premier signe qui ouvre un commentaire, sans accent, en minuscules."""
    segment = re.split(r"[(.,;]", re.sub(r"^[^\w]+", "", segment.strip()), maxsplit=1)[0]
    return _sans_accents(segment).lower().strip(" \t*_`'\"")


def _dit_non_fait(reste: str) -> bool:
    """Après l'étiquette (et son qualificatif), le premier segment non vide est une forme fermée de « non fait »."""
    reste = reste.replace("\u00a0", " ").replace("\u202f", " ").replace("\ufe0f", "")
    if any(c in reste for c in _REUSSITE):
        return False   # une réussite écrite plus loin dans la ligne (rapport mis à jour après coup) : une affirmation
    segments = re.split(r"[:|—–]", _HEURE_RE.sub("", reste))[1:]
    for segment in segments:
        brut = segment.strip(" \t*_`")
        if brut and not re.search(r"\w", brut):
            # Un symbole seul : seule une liste fermée dit « non fait » (case vide, croix, sablier).
            # Une coche, un pouce, un symbole inconnu : une affirmation.
            return all(c in _SYMBOLES_NON_FAIT + " " for c in brut)
        if brut[:1] in ("⬜", "☐") and not any(c in brut for c in _SYMBOLES_FAIT):
            return True   # case non cochée en tête d'un plan (« ⬜ une journée d'usage de Jay »)
        tete = _tete(segment)
        if tete:
            return tete in NON_FAIT or bool(_A_FAIRE_RE.fullmatch(tete))
    return False


def _cellules(ligne: str) -> list[str]:
    return [c.strip(" \t*_`") for c in ligne.strip().strip("|").split("|")]


def _tableau_affirme(lignes: list[str]) -> bool:
    """Un tableau dont une cellule porte l'étiquette : les cellules qui la suivent sur la ligne, ou, si elle est la
    dernière (titre de colonne), les cellules de la même colonne sur les lignes suivantes, sont des valeurs."""
    colonne, rang = None, 0
    for ligne in lignes:
        if not ligne.lstrip().startswith("|"):
            colonne = None
            continue
        cellules = _cellules(ligne)
        if all(re.fullmatch(r":?-{2,}:?", c) or not c for c in cellules):
            continue   # ligne de séparation
        if colonne is not None and colonne < len(cellules):
            if not _dit_non_fait(": " + cellules[colonne]):
                return True
        for i, c in enumerate(cellules):
            if _ETIQUETTE_RE.match(c):
                if i == len(cellules) - 1:
                    colonne = i   # titre de colonne : les valeurs sont dessous
                elif not _dit_non_fait(": " + " | ".join(cellules[i + 1:])):
                    return True
    return False


# La date réelle et le « fait par » rendent la marque sans ambiguïté : on la lit où le rapport la met (cellule de tableau,
# case cochée, après une étiquette), sauf collée à un accent grave (exemple en code en ligne). Le gabarit (`<date>`) ne
# correspond pas ; `[ÉPROUVÉ]` accentué est lu comme `[EPROUVE]`.
_MARQUE_RE = re.compile(r"(?<!`)\[EPROUVE\][\s*_`:|—–-]*faite?\s+par\s+\S.*?\s+le\s+\d{4}-\d{2}-\d{2}", re.I)


def marque_eprouve(contenu: str) -> bool:
    """La séance a posé la marque de preuve faite : une ligne qui S'OUVRE par `[EPROUVE] fait par <qui> le <date>`."""
    return any(_MARQUE_RE.search(_sans_accents(ligne)) for ligne in _lignes_hors_code(contenu))


def affirme_eprouve(contenu: str) -> bool:
    """AVERTISSEMENT seulement : une ligne s'ouvre par l'étiquette de la preuve « éprouvé » (ou « testé en conditions réelles »)."""
    lignes = _lignes_hors_code(contenu)
    if _tableau_affirme(lignes):
        return True
    for ligne in lignes:
        m = _ETIQUETTE_RE.match(_ouverture(ligne))
        if not m:
            continue
        if not _dit_non_fait(m.group(1)):
            return True
    return False


def sortie_ecrite(contenu: str) -> str | None:
    """Le motif de la sortie `[COMPTE-ESSAI-SKIP]` si elle OUVRE une ligne et que le motif est dans la liste."""
    for ligne in _lignes_hors_code(contenu):
        # La sortie ouvre la ligne, ou ouvre une cellule de tableau (la marque, elle, se lit déjà dans une cellule).
        debuts = [re.sub(r"^(?:[\s>*+#-]|\d+[.)](?=\s))+", "", ligne)]
        if ligne.lstrip().startswith("|"):
            debuts += _cellules(ligne)
        for debut in debuts:
            m = _SKIP_RE.match(debut)
            motif = _sans_accents(m.group(1)).lower().rstrip(".,;:!?)") if m else ""
            # « une ligne à elle » : le gabarit recopié tel quel (« <a | b | c> ») n'est pas un choix.
            if motif in MOTIFS and not re.search(r"<[^>]*\|", ligne):
                return motif
    return None


def _sans_accents(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texte) if not unicodedata.combining(c))


def chemin_registre() -> Path:
    autre = os.environ.get("SHINKOFA_COMPTES_ESSAI")
    return Path(autre) if autre else Path.home() / ".shinkofa" / "comptes-essai.json"


def compte_declare(projet: str, registre: Path | None = None) -> bool:
    """Un compte d'essai ACTIF est inscrit pour ce projet. Registre absent ou illisible : non, sans planter."""
    try:
        donnees = json.loads((registre or chemin_registre()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(donnees, dict):
        return False
    # Le script du registre accepte n'importe quelle casse : « kakusei » doit valoir pour le dossier « Kakusei ».
    return any(isinstance(e, dict) and e.get("etat") == "actif" and str(nom).lower() == projet.lower()
               for nom, e in donnees.items())


def _manifestes(racine: Path):
    base = len(racine.parts)
    for dossier, sous, fichiers in os.walk(racine):
        sous[:] = [d for d in sous if d not in _IGNORES]
        if len(Path(dossier).parts) - base >= _PROFONDEUR:
            sous[:] = []
        for nom in fichiers:
            if (nom in ("package.json", "mix.exs", "pyproject.toml") or re.fullmatch(r"requirements[\w.-]*\.txt", nom)
                    or _ENV_NOM_RE.match(nom) or nom in ("build.gradle", "build.gradle.kts")):
                yield Path(dossier) / nom


def _manifeste_a_connexion(f: Path) -> bool:
    try:
        texte = f.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    if f.name == "package.json":
        try:
            donnees = json.loads(texte)
        except ValueError:
            return False
        if not isinstance(donnees, dict):
            return False
        noms: set[str] = set()
        for cle in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
            bloc = donnees.get(cle)
            if isinstance(bloc, dict):
                noms.update(bloc)
        return any(n in _NPM or n.startswith(_NPM_PREFIXES) for n in noms)
    if f.name.startswith("build.gradle"):
        return bool(_GRADLE_RE.search(texte))
    if _ENV_NOM_RE.match(f.name):
        return bool(_ENV_RE.search(texte))
    if f.name == "mix.exs":
        return bool(_MIX_RE.search(texte))
    return bool(_PY_RE.search(texte.replace("_", "-")))


def a_une_connexion(racine: Path, registre: Path | None = None) -> bool:
    """Le projet a une connexion : un compte d'essai déjà inscrit, ou une dépendance d'authentification déclarée."""
    if compte_declare(canonical_project_name(racine), registre):
        return True
    return any(_manifeste_a_connexion(f) for f in _manifestes(racine))


def _concerne(chemin: str, registre: Path | None):
    """(racine, nom du projet) si le rapport est celui d'un projet AVEC connexion, sinon None."""
    if not is_session_report(chemin):
        return None
    racine = find_repo_root(Path(chemin).parent)
    return (racine, canonical_project_name(racine)) if a_une_connexion(racine, registre) else None


def verdict(chemin: str, contenu: str, registre: Path | None = None) -> str | None:
    """Le message de refus, ou None quand la porte laisse passer. `contenu` est le rapport COMPLET.

    Ne bloque que la MARQUE de preuve faite, sur un projet avec connexion, sans compte déclaré ni sortie écrite."""
    if not marque_eprouve(contenu):
        return None
    cible = _concerne(chemin, registre)
    if not cible or compte_declare(cible[1], registre) or sortie_ecrite(contenu):
        return None
    return _refus(cible[1])


def avertissement(chemin: str, contenu: str, registre: Path | None = None) -> str | None:
    """Une ligne étiquetée « Éprouvé » sans la marque ni sortie écrite, sur un projet avec connexion : un avis."""
    if not affirme_eprouve(contenu) or marque_eprouve(contenu) or sortie_ecrite(contenu):
        return None
    cible = _concerne(chemin, registre)
    if not cible or compte_declare(cible[1], registre):
        return None
    return (f"« {cible[1]} » a une connexion et ce rapport a une ligne « Éprouvé » sans compte d'essai déclaré. Si la "
            "preuve est FAITE, pose la marque sur une ligne à elle : [EPROUVE] fait par <qui> le <date> — elle exige "
            "alors un compte d'essai (compte_essai.py declarer) ou [COMPTE-ESSAI-SKIP] motif: <"
            + " | ".join(MOTIFS) + ">. Si c'est le plan de la preuve, ignore cet avis.")


def _appliquer(texte: str, edits: list[dict]) -> str | None:
    for e in edits:
        ancien, nouveau = e.get("old_string", ""), e.get("new_string", "")
        if not ancien or ancien not in texte:
            return None
        texte = texte.replace(ancien, nouveau) if e.get("replace_all") else texte.replace(ancien, nouveau, 1)
    return texte


def contenu_complet(data: dict) -> str | None:
    """Le rapport tel qu'il sera sur le disque après l'appel; None si on ne peut pas le savoir (la porte ne juge pas)."""
    entree = get_tool_input(data)
    if data.get("tool_name") == "Write" or "content" in entree:
        contenu = entree.get("content") or ""
        return contenu if isinstance(contenu, str) else None  # une entrée invalide : la porte ne juge pas
    try:
        actuel = Path(get_file_path(data)).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    return _appliquer(actuel, entree.get("edits") or [entree])


def _refus(projet: str) -> str:
    return format_block(
        reason=(f"le rapport pose la marque [EPROUVE] sur « {projet} », une plateforme avec connexion, sans compte d'essai "
                "déclaré ni sortie écrite. Décision de Jay (2026-11-19) : le pilote crée le compte d'essai, les "
                "séances testent avec lui, Jay ne se connecte pas."),
        recovery=("Deux voies :\n"
                  "  1. Compte d'essai : le pilote le crée sur la plateforme (jamais Jay, jamais un mot de passe "
                  "dans le chat), puis `python scripts/compte_essai.py declarer <projet> <essai|production> "
                  "<identifiant> <vault:reference>` ; la séance teste ensuite avec lui.\n"
                  "  2. Sortie écrite, sur une ligne à elle :\n"
                  f"  [COMPTE-ESSAI-SKIP] motif: <{' | '.join(MOTIFS)}>\n"
                  "     (« non-eprouve » : retire l'étiquette « Éprouvé » ou dis que la preuve n'est pas faite.)"),
        reference=".claude/rules-ondemand/Comptes-D-Essai.md",
    )


def _deja_averti(chemin: str) -> bool:
    """Le rapport sur le disque portait déjà la ligne qui vaut l'avis : on ne le répète pas à chaque écriture."""
    try:
        actuel = Path(chemin).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    return avertissement(chemin, actuel) is not None


def main() -> None:
    _, data = read_hook_input()
    chemin, contenu = get_file_path(data), contenu_complet(data)
    if contenu is None:
        pass_through()
    message = verdict(chemin, contenu)
    if message:
        procedure_warn(message, a_chaque_fois=True)
    avis = avertissement(chemin, contenu)
    if avis and not _deja_averti(chemin):
        warn(avis)
    pass_through()


if __name__ == "__main__":
    main()
