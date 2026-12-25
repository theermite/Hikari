# PAR-DEPOT
"""Chaque gabarit de verdict proposé — par le garde de relecture ou par une fiche de la méthode — est accepté
par ce même garde une fois rempli.

NÉ DU 2026-12-09 : quatre refus d'affilée avant une propagation. Le message de refus proposait
« '[REVIEW] ... sur <empreinte> — verdict: PASS' » ; recopié, ce verdict était rejeté, parce que le
motif exige « par <relecteur> le <date> » et que les points de suspension ne le disaient pas. Le
garde demandait une forme qu'il refusait ensuite.

La relecture indépendante du correctif a trouvé la même famille ailleurs : le gabarit de dispense du
garde sans empreinte, la fiche du relecteur sans empreinte, la procédure de mise en ligne avec des
points de suspension. Cause racine : le gabarit est recopié en plusieurs endroits. Le test les lit
donc tous — messages du garde ET fiches — et rejoue le garde de bout en bout sur chacun.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[3]
GARDE = RACINE / ".claude/hooks/guards/pre-deploy-review-check.py"
_spec = importlib.util.spec_from_file_location("pre_deploy_review_check_gabarits", GARDE)
gate = importlib.util.module_from_spec(_spec)
sys.modules["pre_deploy_review_check_gabarits"] = gate
_spec.loader.exec_module(gate)

DEPLOY = "python scripts/propagate-methodology.py --apply --all-projects"
HEAD = "abcdef1234567890abcdef1234567890abcdef12"
BRIEF = (
    "[REVIEW-BRIEF]\n- objectif: propager\n- perimetre: le lot\n"
    "- zones suspectes: les gabarits\n- consigne: réfute, ne valide pas"
)
_DANS_UN_MESSAGE = re.compile(r"['\"](\[REVIEW(?:-SKIP)?\][^'\"]*)")
# Un gabarit entre accents graves (même coupé sur deux lignes) ou en début de ligne (bloc de code).
_DANS_UNE_FICHE = re.compile(r"`(\[REVIEW(?:-SKIP)?\][^`]*)`|^\s*(\[REVIEW(?:-SKIP)?\][^`\n]*)", re.M)
# Nommés un par un : un gabarit qui disparaît ou apparaît fait rougir, pas seulement un total.
ATTENDUS = {
    "agents/cross-model-reviewer-master.md": 2,
    "skills/deploy/SKILL.md": 2,
    "skills/sync-repo/SKILL.md": 2,
    "rules-ondemand/Independent-Review.md": 4,
}
FICHES = [p for d in ("agents", "skills", "rules", "rules-ondemand") for p in (RACINE / ".claude" / d).rglob("*.md")]


def _messages():
    fail = "[REVIEW] par Relecteur le 2026-12-09 sur abcdef1 — verdict: FAIL, deux defauts"
    vieux = "[REVIEW] par Relecteur le 2026-12-09 sur 1234567 — verdict: PASS, rien"
    return {
        "sans relecture": gate._block_message(DEPLOY),
        "sans brief": gate._missing_brief_message(),
        "sans empreinte": gate._couvre_le_code_actuel("[REVIEW] PASS", HEAD),
        "empreinte depassee": gate._couvre_le_code_actuel(vieux, HEAD),
        "dernier verdict FAIL": gate.verdict(DEPLOY, [fail], head=HEAD),
    }


def _remplir(gabarit):
    gabarit = gabarit.replace("<empreinte>", HEAD[:7]).replace("<relecteur>", "Relecteur Neuf")
    gabarit = re.sub(r"<(?:YYYY-MM-DD|date)>", "2026-12-09", gabarit)
    gabarit = re.sub(r"<?PASS\s*\|\s*FAIL>?", "PASS", gabarit)
    gabarit = re.sub(r"verdict:\s*(?:\.\.\.)?\s*$", "verdict: PASS", gabarit.rstrip())
    gabarit = re.sub(r"<[^>]*\|[^>]*>|<enum>", "no-code-change", gabarit)
    return re.sub(r"<[^>]*>", "x", gabarit)


def _refus(gabarit):
    """None quand le garde accepte le gabarit rempli (PASS ou dispense), sinon la raison."""
    if "..." in gabarit.split("verdict")[0]:
        return "points de suspension à la place des champs exigés"
    rempli = _remplir(gabarit)
    textes = [rempli] if gabarit.startswith("[REVIEW-SKIP]") else [rempli, BRIEF]
    return gate.verdict(DEPLOY, textes, head=HEAD)


def _gabarits_pass(textes):
    for lieu, texte, motif in textes:
        for gabarit in motif.findall(texte):
            if "-SKIP" in gabarit or ("verdict" in gabarit and "FAIL, famille" not in gabarit):
                yield lieu, gabarit


def test_chaque_message_de_refus_propose_un_gabarit():
    for nom, message in _messages().items():
        assert message and _DANS_UN_MESSAGE.search(message), nom


def test_chaque_gabarit_d_un_message_du_garde_est_accepte_de_bout_en_bout():
    textes = [(nom, message, _DANS_UN_MESSAGE) for nom, message in _messages().items()]
    vus = 0
    for lieu, gabarit in _gabarits_pass(textes):
        vus += 1
        assert _refus(gabarit) is None, f"{lieu} : {gabarit} -> {_refus(gabarit)}"
    assert vus >= 6


def _gabarits_des_fiches():
    for p in FICHES:
        for m in _DANS_UNE_FICHE.finditer(p.read_text(encoding="utf-8")):
            yield p.relative_to(RACINE / ".claude").as_posix(), " ".join((m.group(1) or m.group(2)).split())


def _est_un_echec(gabarit):
    return "FAIL" in gabarit and "PASS" not in gabarit


def test_les_fiches_portent_exactement_les_gabarits_attendus():
    vus = {}
    for lieu, _ in _gabarits_des_fiches():
        vus[lieu] = vus.get(lieu, 0) + 1
    assert vus == ATTENDUS


def test_chaque_gabarit_ecrit_dans_une_fiche_est_accepte_de_bout_en_bout():
    for lieu, gabarit in _gabarits_des_fiches():
        if _est_un_echec(gabarit):
            lu = gate.find_marker(_remplir(gabarit))
            assert lu and lu.group("verdict").upper() == "FAIL", f"{lieu} : échec illisible : {gabarit}"
        else:
            assert _refus(gabarit) is None, f"{lieu} : {gabarit} -> {_refus(gabarit)}"
