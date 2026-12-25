# PAR-DEPOT
"""deploy/avant-mise-en-ligne.py — un seul avertissement avant une mise en ligne publique, au lieu de quatre.

Plan d'alignement (2026-12-08) : accessibilité CSS, contrôle axe, pages de maintenance et Safari étaient quatre crochets sur
la même commande, chacun avec son message. Le regroupement garde les quatre constats, en un message.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HOOKS = Path(__file__).resolve().parents[1]
HOOK = HOOKS / "deploy" / "avant-mise-en-ligne.py"
REGLAGES = HOOKS.parent / "settings.json"
ANCIENS = ("a11y-checks.py", "axe-violations.py", "maintenance-pages-check.py", "safari-test-required.py")


def _depot(tmp_path: Path, *, css: str | None = None, nginx: bool = False, browserslist: bool = False) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    if css is not None:
        (tmp_path / "style.css").write_text(css, encoding="utf-8")
    if nginx:
        (tmp_path / "nginx.conf").write_text("server {}", encoding="utf-8")
    if browserslist:
        (tmp_path / ".browserslistrc").write_text("defaults", encoding="utf-8")
    return tmp_path


def _transcript(tmp_path: Path, texte: str) -> str:
    p = tmp_path / "t.jsonl"
    p.write_text(json.dumps({"type": "assistant", "message": {"role": "assistant",
                                                              "content": [{"type": "text", "text": texte}]}}) + "\n",
                 encoding="utf-8")
    return str(p)


def _lancer(depot: Path, commande: str, transcript: str = "", session: str = "s1"):
    entree = {"session_id": session, "tool_name": "Bash", "tool_input": {"command": commande},
              "transcript_path": transcript, "hook_event_name": "PreToolUse"}
    r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(entree).encode(), capture_output=True,
                       timeout=30, cwd=depot)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def test_un_seul_crochet_est_branche_a_la_place_des_quatre():
    reglages = REGLAGES.read_text(encoding="utf-8")
    assert "deploy/avant-mise-en-ligne.py" in reglages
    for ancien in ANCIENS:
        assert f"deploy/{ancien}" not in reglages, ancien


def test_une_mise_en_ligne_publique_donne_les_quatre_constats_en_un_message(tmp_path):
    depot = _depot(tmp_path, css="a { color: red }", nginx=True)
    code, sortie = _lancer(depot, "vercel deploy --prod")
    assert code == 0
    for constat in ("prefers-reduced-motion", "44px", "AXE-OK", "502", "SAFARI-OK"):
        assert constat in sortie, constat


def test_l_avertissement_n_est_dit_qu_une_fois_par_seance(tmp_path):
    depot = _depot(tmp_path, css="a {}", nginx=True)
    _lancer(depot, "vercel deploy --prod")
    _, sortie = _lancer(depot, "vercel deploy --prod")
    assert "AXE-OK" not in sortie


def test_rien_a_dire_quand_tout_est_en_place(tmp_path):
    css = "@media (prefers-reduced-motion: reduce) {} button { min-height: 44px }"
    depot = _depot(tmp_path, css=css, browserslist=True)
    (depot / "maintenance").mkdir()
    (depot / "maintenance" / "502.html").write_text("x", encoding="utf-8")
    (depot / "nginx.conf").write_text("server {}", encoding="utf-8")
    t = _transcript(tmp_path, "[AXE-OK] 0 violations sur / — [SAFARI-OK] accueil vérifié sur iPhone")
    code, sortie = _lancer(depot, "vercel deploy --prod", transcript=t)
    assert code == 0 and "AXE" not in sortie and "SAFARI" not in sortie and "502" not in sortie


def test_une_mise_en_ligne_non_publique_ne_dit_que_la_maintenance(tmp_path):
    depot = _depot(tmp_path, css="a {}", nginx=True)
    _, sortie = _lancer(depot, "docker compose up -d --build")
    assert "502" in sortie and "AXE-OK" not in sortie and "SAFARI-OK" not in sortie


def test_une_commande_qui_n_est_pas_une_mise_en_ligne_passe_en_silence(tmp_path):
    depot = _depot(tmp_path, css="a {}", nginx=True)
    code, sortie = _lancer(depot, "git status")
    assert code == 0 and sortie.strip() == ""


def test_une_entree_illisible_ne_casse_rien(tmp_path):
    r = subprocess.run([sys.executable, str(HOOK)], input=b"pas du json", capture_output=True, timeout=30,
                       cwd=_depot(tmp_path))
    assert r.returncode == 0
