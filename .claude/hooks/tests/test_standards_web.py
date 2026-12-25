"""The thresholds every site must reach live in ONE file (Jay 2026-12-24: at least 9/10 on every axis, 10 as target).

Goes red when the file is incomplete, when the annex is not wired, or when a rule text states another figure.
"""

from __future__ import annotations

import json
from pathlib import Path

CLAUDE = Path(__file__).resolve().parents[2]
ONDEMAND = CLAUDE / "rules-ondemand"


def _standards() -> dict:
    return json.loads((ONDEMAND / "standards-web.json").read_text(encoding="utf-8"))


def _fr(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def test_floor_is_nine_and_target_is_ten():
    data = _standards()
    assert (data["note_plancher"], data["note_cible"]) == (9, 10)


def test_every_axis_of_the_plan_is_there():
    assert set(_standards()["axes"]) == {
        "vitesse", "poids", "images", "affichage", "ergonomie", "socle", "referencement",
        "lecture_ia", "accessibilite", "securite"}


def test_a_target_is_never_looser_than_its_floor():
    speed = _standards()["axes"]["vitesse"]
    for name in ("lcp_ms", "inp_ms", "cls", "tbt_ms"):
        assert speed["cible"][name] <= speed["plancher"][name], name


def test_the_interface_annex_states_the_same_speed_figures():
    speed = _standards()["axes"]["vitesse"]
    text = (ONDEMAND / "Interface.md").read_text(encoding="utf-8")
    for bound in (speed["plancher"], speed["cible"]):
        assert f"LCP {_fr(bound['lcp_ms'] / 1000)} s" in text
        assert f"INP {bound['inp_ms']} ms" in text
        assert f"CLS {_fr(bound['cls'])}" in text


def test_the_quality_rule_points_to_the_file():
    assert "standards-web.json" in (CLAUDE / "rules" / "03-Qualite.md").read_text(encoding="utf-8")


def test_the_annex_is_wired_to_site_work():
    registry = json.loads((ONDEMAND / "annexes.json").read_text(encoding="utf-8"))
    entry = next(a for a in registry["annexes"] if a["id"] == "standards-sites")
    assert (CLAUDE.parent / entry["fichier"]).is_file()
    paths = [p for d in entry["declencheurs"] for p in d.get("chemins", [])]
    assert {"**/*.tsx", "**/*.heex", "**/docs/CDC.md"} <= set(paths)
