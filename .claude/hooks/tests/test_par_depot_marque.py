# KATA-ONLY
"""A test that reads the receiving project itself (its real settings.json, its folders) carries `# PAR-DEPOT`.

Such a test is the only kind a propagation still runs in every project once the version is proven
(`scripts/propagate_lib/preuve_lot.py`): without the mark, a broken wiring would go unseen there.
"""
from __future__ import annotations

import re
from pathlib import Path

TESTS = Path(__file__).resolve().parent
RACINES = r"(?:RACINE|racine|ROOT|HOOKS\.parent|parents\[\d\])"
LIT_LE_DEPOT = re.compile(
    r"(?m)" + RACINES + r"""\)?\s*/\s*["'](?:\.claude["']\s*/\s*["']|\.claude/)?settings\.json"""
    + r"|(?:RACINE|ROOT|HOOKS_DIR)\b[^=\n]{0,40}\.r?glob\(|cwd=(?:str\()?RACINE\b"
    + r"|parents\[2\]\s*/\s*[\"'](?:agents|skills|rules|rules-ondemand)[\"']\s*$"   # a folder read whole, the project's own files with it
    + r"|(?<!\bcharger)\((?:RACINE|ROOT)\)")  # annexes.charger reads a copied file, already proven


def _marque(fichier: Path) -> bool:
    return "# PAR-DEPOT" in (ligne.strip() for ligne in fichier.read_text(encoding="utf-8").splitlines()[:30])


def test_should_mark_every_test_that_reads_the_receiving_project():
    oublies = [f.name for f in sorted(TESTS.glob("test_*.py")) if f != Path(__file__).resolve()
               and LIT_LE_DEPOT.search(f.read_text(encoding="utf-8")) and not _marque(f)]
    assert not oublies, f"lisent le depot receveur sans `# PAR-DEPOT` : {oublies}"


def test_should_recognise_the_known_forms():
    for ligne in ('x = (RACINE / ".claude/settings.json")', 'Path(__file__).resolve().parents[2] / "settings.json"',
                  '(HOOKS.parent / "settings.json")', '(ROOT / dossier).rglob("*")', "cwd=str(RACINE)", "detect.first_party_modules(RACINE)",
                  '_PARC = Path(__file__).resolve().parents[2] / "agents"'):
        assert LIT_LE_DEPOT.search(ligne), ligne


def test_should_ignore_a_settings_file_built_by_the_test():
    assert not LIT_LE_DEPOT.search('(tmp_path / ".claude" / "settings.json").write_text("{}")')
