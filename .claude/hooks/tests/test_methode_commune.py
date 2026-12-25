"""The shared method file says what the rule texts say, and the guards read it (Jay's plan, 2026-12-23)."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parent.parent
CLAUDE = HOOKS.parent
sys.path.insert(0, str(HOOKS / "lib"))
import methode  # noqa: E402


def rule(name: str) -> str:
    return (CLAUDE / "rules" / name).read_text(encoding="utf-8")


def test_the_five_stops_are_those_of_rule_01():
    line = re.search(r"\*\*Cinq arrêts, liste fermée\*\* : ([^.]+)\.", rule("01-Lecture.md").replace("\n", " ")).group(1)
    assert [a["texte"] for a in methode.charger()["arrets"]] == [p.strip() for p in line.split("·")]


def test_risk_levels_and_floors_are_those_of_rule_03():
    section = rule("03-Qualite.md").split("## 2 bis")[1].split("\n## 3")[0]
    rows = re.findall(r"^\| \*\*(\w+)\*\* \|[^|]*\| \*\*(\d+) %\*\*", section, re.MULTILINE)
    assert [(n["texte"], n["couverture"]) for n in methode.charger()["risques"]] == [(n, int(c)) for n, c in rows]


def test_the_stages_are_those_of_rule_02():
    section = rule("02-Parcours.md").split("## 1.")[1].split("\n## 2")[0]
    rows = re.findall(r"^\| \d \| \*\*([^*]+)\*\* \|", section, re.MULTILINE)
    assert [e["texte"] for e in methode.charger()["etapes"]] == rows


def test_every_sheet_a_work_type_serves_exists():
    registry = json.loads((CLAUDE / "rules-ondemand" / "annexes.json").read_text(encoding="utf-8"))
    known = {a["id"] for a in registry["annexes"]}
    served = {f for t in methode.charger()["types"] for f in t["fiches"]}
    assert served and served <= known


def test_the_three_proofs_are_those_of_rule_03():
    section = rule("03-Qualite.md").split("## 1.")[1].split("\n## 2")[0]
    assert [p["texte"] for p in methode.charger()["preuves"]] == re.findall(r"^\| \*\*(\w+)\*\* \|", section, re.MULTILINE)


@pytest.mark.parametrize("content", ["{", "[]", '{"version": 1}'])
def test_a_broken_file_is_said_never_read_as_empty(tmp_path, content):
    broken = tmp_path / "methode.json"
    broken.write_text(content, encoding="utf-8")
    with pytest.raises(methode.MethodeIllisible):
        methode.charger(broken)


@pytest.mark.parametrize("key, entries", [
    ("chemins_critiques", [1]), ("chemins_critiques", [{"id": "auth"}]), ("chemins_critiques", [""]),
    ("chemins_critiques", ["auth"]),
    ("questions_en_plus", ["quoi"]), ("questions_en_plus", [{"id": ""}]), ("questions_en_plus", [{"id": ".*"}]),
    ("arrets", [{"texte": "sans id"}]), ("arrets", [{"id": 3}]), ("arrets", [{"id": "sortant("}]),
    ("arrets", [{"id": "gout", "variantes": None}]), ("arrets", [{"id": "gout", "variantes": [".*"]}]), ("arrets", [{"id": "gout", "leve_le_registre": "false"}]),
])
def test_a_badly_written_entry_is_refused_as_unreadable(tmp_path, key, entries):
    data = json.loads(methode.FICHIER.read_text(encoding="utf-8"))
    data[key] = entries
    broken = tmp_path / "methode.json"
    broken.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(methode.MethodeIllisible):
        methode.charger(broken)


def test_lists_no_rule_table_holds_are_frozen_here():
    assert methode.motifs_de_question() == [
        "sortant", "secret", "blocage", "tiers", "gout", "goût", "quoi", "plan", "perimetre", "périmètre"]
    assert methode.chemins_critiques() == (
        "/auth/", "/authentication/", "/authorization/", "/payment/", "/payments/", "/billing/", "/crypto/",
        "/encryption/", "/security/", "/sessions/")


def load_hook(rel: str, name: str):
    import importlib.util

    spec = importlib.util.spec_from_file_location(name, HOOKS / rel)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def with_file(monkeypatch, path: Path):
    """Point the guards at another definition, for a fresh load of each."""
    real = methode.charger.__wrapped__
    monkeypatch.setattr(methode, "charger", lambda fichier=path: real(fichier))


def test_the_guards_follow_the_file(monkeypatch, tmp_path):
    data = json.loads(methode.FICHIER.read_text(encoding="utf-8"))
    data["chemins_critiques"] = ["/vault/"]
    data["questions_en_plus"].append({"id": "essai"})
    data["arrets"].append({"id": "nouveau", "texte": "x", "leve_le_registre": True})
    changed = tmp_path / "methode.json"
    changed.write_text(json.dumps(data), encoding="utf-8")
    with_file(monkeypatch, changed)
    write = load_hook("guards/write-guard.py", "write_followed")
    ask = load_hook("quality/permission-ask-check.py", "ask_followed")
    gate = load_hook("guards/question-registre-gate.py", "gate_followed")
    assert write.CRITICAL_PATHS == ("/vault/",)
    assert ask._DECLARATION.search("[ARRET] essai : une raison assez longue")
    assert gate._ARRET_NON_DECISION.search("[ARRET] nouveau : une raison assez longue")


def test_an_unreadable_file_leaves_every_guard_on_its_strict_side(monkeypatch, tmp_path):
    with_file(monkeypatch, tmp_path / "absent.json")
    write = load_hook("guards/write-guard.py", "write_blind")
    ask = load_hook("quality/permission-ask-check.py", "ask_blind")
    gate = load_hook("guards/question-registre-gate.py", "gate_blind")
    swallowed = "try:\n    x()\nexcept Exception:\n    pass\n"
    assert write.check_bare_except("py", swallowed, "/r/ui/f.py").startswith("BLOCKED")
    for line in ("[ARRET] sortant : envoi à quarante personnes", "[ARRET] : une raison assez longue"):
        assert not ask._DECLARATION.search(line)
        assert not gate._ARRET_NON_DECISION.search(line)
