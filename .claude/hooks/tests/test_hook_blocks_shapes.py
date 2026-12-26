"""Les formes de blocage que le compteur reconnaît, sur des exemples figés.

La confrontation aux journaux réels du poste a quitté la suite le 2026-12-25 : elle dépendait de ce que les séances
avaient écrit la veille. Elle vit dans la passe hebdomadaire (`scripts/garde_lib/journaux.py`, `blocages_non_reconnus`).
La leçon reste : une liste fermée ne vaut que par l'étendue de ce qu'on a regardé avant de la fermer.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[3]
HOOK = RACINE / ".claude/hooks/lifecycle/hook-blocks-stats.py"
_spec = importlib.util.spec_from_file_location("hook_blocks_stats", HOOK)
hbs = importlib.util.module_from_spec(_spec)
sys.modules["hook_blocks_stats"] = hbs
_spec.loader.exec_module(hbs)

def test_the_five_measured_shapes_are_accepted():
    """Les cinq formes viennent d'une mesure, jamais d'une supposition."""
    formes = [
        "PreToolUse:Bash hook error: [x]: BLOCKED: un motif",
        "PostToolUse:Edit hook blocking error: [x]: BLOCKED: un motif",
        "BLOCKED: un motif",
        '[bash ".../_run.sh" quality/x.py]: BLOCKED: un motif',
        '[HOOK="$(git rev-parse --show-toplevel)/.claude/hooks/guards/x.py"]: BLOCKED: un motif',
    ]
    for forme in formes:
        assert hbs.EVENEMENT_RE.match(forme), forme


def test_code_that_merely_talks_about_a_block_is_still_rejected():
    """Le garde-fou du gonflement, dans le meme fichier que celui du manque."""
    for ligne in (
        '    msg = "PreToolUse:Bash hook error: [x]: BLOCKED: un motif"',
        '+           "PreToolUse:[x]: BLOCKED: un motif"',
        "#   PreToolUse:Bash hook error: [x]: BLOCKED: un motif",
        "    'PreToolUse: [x]: BLOCKED: un motif'",
    ):
        assert not hbs.EVENEMENT_RE.match(ligne), ligne


# --- entry_role, factorisee sur entry_message (4e relecture, 2026-09-15) ----


def test_entry_role_reads_the_nested_message_shape():
    assert hbs.entry_role({"message": {"role": "assistant"}}) == "assistant"


def test_entry_role_reads_the_flat_shape():
    assert hbs.entry_role({"role": "user"}) == "user"


def test_entry_role_survives_a_non_object_entry():
    assert hbs.entry_role(None) == ""
