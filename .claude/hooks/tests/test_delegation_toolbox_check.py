"""guards/delegation-toolbox-check.py — le brief d'une délégation porte l'étape « Toolbox d'abord » (Jay 2026-12-11)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / "guards" / "delegation-toolbox-check.py"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from toolbox_first import ETAPE_BRIEF  # noqa: E402


def _run(outil: str, **entree) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(
        {"hook_event_name": "PreToolUse", "tool_name": outil, "tool_input": entree}).encode(),
                          capture_output=True, timeout=15, env={"PATH": "/usr/bin:/bin", "SYSTEMROOT": "C:/Windows",
                                                                "FRICTION_LOG_OFF": "1"})


def _rappelee(r) -> bool:
    """Agent/Task : l'étape est rappelée au modèle, le brief n'est jamais réécrit (relecture du 2026-12-23)."""
    if r.returncode != 0 or not r.stdout.strip():
        return False
    sortie = json.loads(r.stdout)["hookSpecificOutput"]
    return "updatedInput" not in sortie and "permissionDecision" not in sortie and ETAPE_BRIEF in sortie["additionalContext"]


def test_agent_qui_construit_sans_l_etape_recoit_le_texte_exact():
    r = _run("Agent", subagent_type="general-purpose", prompt="Construis le moteur de PDF dans Kobo.")
    assert _rappelee(r)


def test_agent_sans_type_est_averti():
    assert _rappelee(_run("Agent", prompt="Ajoute un client MCP."))


def test_session_lancee_sans_l_etape_est_refusee():
    r = _run("mcp__ccd_session__start_session", initiation="user_asked", prompt="Ajoute l'export PDF.",
             background="x" * 100)
    assert r.returncode == 2


def test_l_etape_dans_le_prompt_passe():
    assert _run("Agent", subagent_type="general-purpose", prompt=ETAPE_BRIEF + "\nConstruis X.").returncode == 0


def test_l_etape_dans_le_contexte_d_une_session_passe():
    r = _run("mcp__ccd_session__start_session", initiation="user_asked", prompt="Fais X.", background=ETAPE_BRIEF)
    assert r.returncode == 0


def test_mentionner_la_toolbox_sans_le_marqueur_ne_suffit_pas():
    assert _rappelee(_run("Agent", prompt="Regarde la Toolbox, INDEX.md si tu veux."))


def test_le_marqueur_sans_la_toolbox_et_son_index_ne_suffit_pas():
    assert _rappelee(_run("Agent", prompt="Dis [TOOLBOX] cherché: x -> existe: rien"))


@pytest.mark.parametrize("motif", ["lecture-seule", "documentation", "methode", "operation"])
def test_sans_objet_avec_motif_ferme_passe(motif):
    assert _run("Agent", prompt=f"Lis les journaux. [TOOLBOX-SANS-OBJET] motif: {motif}").returncode == 0


def test_sans_objet_avec_motif_libre_est_averti():
    assert _rappelee(_run("Agent", prompt="Fais X. [TOOLBOX-SANS-OBJET] motif: pressé"))


@pytest.mark.parametrize("type_", ["Explore", "Plan", "Cross Model Reviewer Master", "Veille Master", "Deep Research Master",
                                   "Test Auditor Master", "Security Master", "claude-code-guide"])
def test_agents_qui_ne_construisent_pas_ne_declenchent_rien(type_):
    assert _run("Agent", subagent_type=type_, prompt="Cherche X.").returncode == 0


def test_proposition_sans_brief_ne_declenche_rien():
    assert _run("mcp__ccd_session__start_session", initiation="offer", title="Export PDF").returncode == 0
    assert _run("mcp__ccd_session__start_session", proposal_id="task_1").returncode == 0


def test_le_marqueur_et_un_index_sans_nommer_la_toolbox_ne_suffisent_pas():
    assert _rappelee(_run("Agent", prompt="Dis [TOOLBOX] cherché: x -> existe: rien après avoir lu INDEX.md"))


def test_un_agent_dont_le_nom_contient_plan_sans_etre_plan_est_controle():
    assert _rappelee(_run("Agent", subagent_type="web-planner-builder", prompt="Construis X."))


def test_ux_design_master_est_exempte():
    assert _run("Agent", subagent_type="UX Design Master", prompt="Critique X.").returncode == 0
