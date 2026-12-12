"""lego/toolbox-elixir-inventory.py — un module serveur qui porte le nom d'une brique `elixir/` de la Toolbox avertit."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from test_toolbox_first_check import BRIQUES  # noqa: E402

HOOK = Path(__file__).resolve().parents[1] / "lego" / "toolbox-elixir-inventory.py"


@pytest.fixture()
def monde(tmp_path):
    (tmp_path / "Toolbox" / "index").mkdir(parents=True)
    (tmp_path / "Toolbox" / "index" / "briques.yaml").write_text(BRIQUES, encoding="utf-8")
    (tmp_path / "Kobo" / ".git").mkdir(parents=True)
    (tmp_path / "Kata" / ".git").mkdir(parents=True)
    return tmp_path


def _run(monde: Path, fichier: str, contenu: str, outil: str = "Write"):
    cle = "content" if outil == "Write" else "new_string"
    charge = {"tool_name": outil, "tool_input": {"file_path": str(monde / fichier), cle: contenu}}
    return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(charge).encode(), capture_output=True, timeout=15,
                          env={"PATH": "/usr/bin:/bin", "SYSTEMROOT": "C:/Windows", "FRICTION_LOG_OFF": "1",
                               "TOOLBOX_DIR": str(monde / "Toolbox")})


def test_un_module_qui_porte_le_nom_d_une_brique_avertit_sans_bloquer(monde):
    r = _run(monde, "Kobo/kobo_api/lib/kobo/ai/mcp_client.ex", "defmodule Kobo.AI.McpClient do\nend\n")
    assert r.returncode == 0 and b"ex-mcp-client" in r.stderr + r.stdout


def test_un_module_ajoute_dans_un_fichier_existant_avertit_aussi(monde):
    r = _run(monde, "Kobo/kobo_api/lib/kobo/ai.ex", "defmodule Kobo.Creations do\nend\n", outil="Edit")
    assert r.returncode == 0 and b"ex-creations" in r.stderr + r.stdout


def test_un_module_sans_rapport_ne_dit_rien(monde):
    r = _run(monde, "Kobo/kobo_api/lib/kobo/mail.ex", "defmodule Kobo.Mailer do\nend\n")
    assert r.returncode == 0 and r.stderr == b"" and r.stdout == b""


def test_le_projet_qui_depend_deja_de_la_brique_n_est_pas_averti(monde):
    (monde / "Kobo" / "kobo_api").mkdir()
    (monde / "Kobo" / "kobo_api" / "mix.exs").write_text('{:shinkofa_mcp_client, git: "x", sparse: "elixir/packages/shinkofa_mcp_client"}', encoding="utf-8")
    r = _run(monde, "Kobo/kobo_api/lib/kobo/ai/mcp_client.ex", "defmodule Kobo.AI.McpClient do\nend\n")
    assert r.stderr == b"" and r.stdout == b""


@pytest.mark.parametrize("fichier", ["Kata/lib/mcp_client.ex", "Kobo/kobo_api/test/mcp_client.ex", "Kobo/kobo_api/lib/x.exs"])
def test_ce_qui_ne_declenche_rien(monde, fichier):
    r = _run(monde, fichier, "defmodule Kobo.McpClient do\nend\n")
    assert r.returncode == 0 and r.stderr == b"" and r.stdout == b""


def test_une_brique_typescript_n_avertit_pas_un_module_elixir(monde):
    r = _run(monde, "Kobo/kobo_api/lib/kobo/ui.ex", "defmodule Kobo.Ui do\nend\n")
    assert r.stderr == b"" and r.stdout == b""


def test_un_worktree_de_claude_code_dans_le_depot_avertit_aussi(monde):
    (monde / "Kobo" / ".git" / "worktrees" / "x").mkdir(parents=True)
    (monde / "Kobo" / ".claude" / "worktrees" / "x").mkdir(parents=True)
    (monde / "Kobo" / ".claude" / "worktrees" / "x" / ".git").write_text(
        f"gitdir: {monde / 'Kobo' / '.git' / 'worktrees' / 'x'}\n", encoding="utf-8")
    r = _run(monde, "Kobo/.claude/worktrees/x/lib/kobo/ai/mcp_client.ex", "defmodule Kobo.AI.McpClient do\nend\n")
    assert r.returncode == 0 and b"ex-mcp-client" in r.stderr + r.stdout
