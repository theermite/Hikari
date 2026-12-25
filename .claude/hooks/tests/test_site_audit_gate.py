"""Tests for lib/site_audit.py, called by guards/pre-deploy-audit-check.py — a site goes online only with a recent audit that holds 9 on every axis.

Jay 2026-12-24: « au moins 9 partout, critère d'exigence absolu ». The gate reads the report written by the Toolbox
audit; it never measures anything itself. The library is imported; the end-to-end tests run the real guard.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

HOOKS = Path(__file__).resolve().parents[1]
HOOK = HOOKS / "guards" / "pre-deploy-audit-check.py"
sys.path.insert(0, str(HOOKS / "lib"))
import site_audit as gate  # noqa: E402

TODAY = date(2027, 3, 1)
ALL_AXES = tuple(json.loads((HOOKS.parent / "rules-ondemand" / "standards-web.json").read_text(encoding="utf-8"))["axes"])
RULES = {"validite_jours": 7, "calibrage_jusqu_au": "2027-01-15", "axes_requis": list(ALL_AXES), "plancher": 9,
         "sans_objet_admis": ["referencement", "lecture_ia"]}
SITE = {"adresse": "https://exemple.fr/"}


def _axis(note=9.6, verdict="ok", checks=()):
    return {"note": note, "verdict": verdict, "checks": list(checks)}


def _report(day="2027-02-27", **axes):
    base = {name: _axis() for name in ALL_AXES}
    return {"target": "https://exemple.fr/", "date": day, "axes": {**base, **axes}, "apart": {"socle": _axis(None, "non-mesure")}}


def _judge(report, site=SITE, today=TODAY, urgent=False, rules=RULES):
    return gate.judge(site, report, rules, today, urgent)


def test_a_recent_audit_that_holds_every_axis_passes():
    assert _judge(_report()) == ("pass", [])


def test_no_audit_at_all_is_refused():
    level, lines = _judge(None)
    assert level == "block" and "aucun audit" in lines[0]


def test_an_old_audit_is_refused():
    level, lines = _judge(_report(day="2027-02-10"))
    assert level == "block" and "19 jours" in lines[0]


def test_an_axis_under_the_floor_is_refused_and_names_what_blocks():
    slow = _axis(8.0, "sous", [{"id": "lcp", "ok": False, "blocking": True, "detail": "3100 ms"}, {"id": "cls", "ok": True}])
    level, lines = _judge(_report(vitesse=slow))
    assert level == "block" and "vitesse" in lines[0] and "8" in lines[0] and "lcp (3100 ms)" in lines[0]


def test_an_axis_nobody_proved_is_refused_too():
    for verdict in ("non-mesure", "non-concluant"):
        level, lines = _judge(_report(vitesse=_axis(None, verdict)))
        assert level == "block" and "pas prouvé" in lines[0], verdict


def test_an_axis_without_object_and_the_part_scored_apart_do_not_count():
    assert _judge(_report(referencement=_axis(None, "sans-objet")), site={**SITE, "prive": True})[0] == "pass"


def test_an_urgent_fix_always_passes_and_says_so():
    level, lines = _judge(_report(vitesse=_axis(5.0, "sous")), urgent=True)
    assert level == "warn" and "correctif urgent" in lines[0]


def test_a_dated_exemption_set_by_jay_sets_one_axis_aside_until_its_date():
    site = {**SITE, "derogations": [{"axe": "vitesse", "jusqu_au": "2027-03-31", "motif": "vidéo d'accueil voulue"}]}
    level, lines = _judge(_report(vitesse=_axis(8.0, "sous")), site=site)
    assert level == "warn" and "dérogation" in lines[0] and "2027-03-31" in lines[0]
    expired = {**SITE, "derogations": [{"axe": "vitesse", "jusqu_au": "2027-02-01", "motif": "x"}]}
    assert _judge(_report(vitesse=_axis(8.0, "sous")), site=expired)[0] == "block"


def test_a_site_already_online_may_stay_under_nine_with_a_dated_plan_but_never_drop():
    site = {**SITE, "existant": True, "plan_jusqu_au": "2027-04-30", "notes_reference": {"vitesse": 7.5}}
    assert _judge(_report(vitesse=_axis(7.5, "sous")), site=site)[0] == "warn"
    level, lines = _judge(_report(vitesse=_axis(7.0, "sous")), site=site)
    assert level == "block" and "baissé" in lines[0]
    late = {**site, "plan_jusqu_au": "2027-02-01"}
    assert _judge(_report(vitesse=_axis(7.5, "sous")), site=late)[0] == "block"


def test_a_site_already_online_without_a_reference_note_is_not_excused():
    site = {**SITE, "existant": True, "plan_jusqu_au": "2027-04-30"}
    assert _judge(_report(vitesse=_axis(7.5, "sous")), site=site)[0] == "block"


def test_during_calibration_a_refusal_is_only_a_warning_that_names_the_end_date():
    level, lines = _judge(_report(vitesse=_axis(8.0, "sous")), today=date(2027, 1, 10))
    assert level == "warn" and "2027-01-15" in lines[-1]
    assert _judge(_report(vitesse=_axis(8.0, "sous")), today=date(2027, 1, 16))[0] == "block"


def test_the_urgent_marker_needs_a_reason():
    assert gate.is_urgent("# CORRECTIF-URGENT: faille de connexion ouverte\ndocker compose up -d")
    assert not gate.is_urgent("# CORRECTIF-URGENT: vite\ndocker compose up -d")
    assert not gate.is_urgent("docker compose up -d")


def test_the_report_is_found_by_the_host_of_the_site(tmp_path):
    folder = tmp_path / "docs" / "Audits" / "Sites" / "exemple.fr"
    folder.mkdir(parents=True)
    (folder / "rapport.json").write_text(json.dumps(_report()), encoding="utf-8")
    assert gate.read_report(tmp_path, SITE)["date"] == "2027-02-27"
    assert gate.read_report(tmp_path, {"adresse": "https://autre.fr/"}) is None
    (folder / "rapport.json").write_text("{cassé", encoding="utf-8")
    try:  # a report that is there and cannot be read is a broken file, not « no audit » (third review)
        gate.read_report(tmp_path, SITE)
    except gate.Malformed as fault:
        assert "rapport" in str(fault)
    else:
        raise AssertionError("un rapport cassé a été lu")


# --- the real guard, end to end ---------------------------------------------
# The guard also asks for a dependency audit: only what the site check says is asserted here.

SITE_REFUSAL = "sous l'exigence".encode()


def _run(repo: Path, command: str):
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "session_id": "test-site-audit", "cwd": str(repo)}
    return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload).encode(), capture_output=True, timeout=60, cwd=repo,
                          env={"PATH": "/usr/bin:/bin", "SYSTEMROOT": "C:/Windows", "FRICTION_LOG_OFF": "1", "SITE_AUDIT_TODAY": "2027-03-01"})


def _project(tmp_path: Path, report=None) -> Path:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "sites.json").write_text(json.dumps({"sites": [SITE]}), encoding="utf-8")
    if report is not None:
        folder = tmp_path / "docs" / "Audits" / "Sites" / "exemple.fr"
        folder.mkdir(parents=True)
        (folder / "rapport.json").write_text(json.dumps(report), encoding="utf-8")
    return tmp_path


def test_a_deploy_of_a_declared_site_without_audit_is_blocked(tmp_path):
    r = _run(_project(tmp_path), "docker compose up -d")
    assert r.returncode == 2 and SITE_REFUSAL in r.stderr and b"aucun audit" in r.stderr


def test_a_deploy_with_a_good_recent_audit_passes(tmp_path):
    r = _run(_project(tmp_path, _report()), "docker compose up -d")
    assert SITE_REFUSAL not in r.stderr and b"AVERTISSEMENT (audit du site)" not in r.stderr, r.stderr


def test_a_deploy_under_the_floor_is_blocked_and_names_the_axis(tmp_path):
    r = _run(_project(tmp_path, _report(vitesse=_axis(8.0, "sous"))), "docker compose up -d")
    assert r.returncode == 2 and SITE_REFUSAL in r.stderr and b"vitesse" in r.stderr


def test_a_command_that_ships_nothing_and_a_project_without_declared_site_pass(tmp_path):
    assert _run(_project(tmp_path), "git status").returncode == 0
    subprocess.run(["git", "init", "-q", str(tmp_path / "autre")], check=True)
    assert SITE_REFUSAL not in _run(tmp_path / "autre", "docker compose up -d").stderr


def test_a_package_publication_is_not_asked_for_a_site_audit(tmp_path):
    assert SITE_REFUSAL not in _run(_project(tmp_path), "npm publish").stderr


def test_an_urgent_fix_is_let_through_by_the_site_check(tmp_path):
    r = _run(_project(tmp_path), "# CORRECTIF-URGENT: faille de connexion ouverte\ndocker compose up -d")
    assert SITE_REFUSAL not in r.stderr and b"correctif urgent" in r.stderr


def test_an_unreadable_declaration_blocks_instead_of_passing(tmp_path):
    repo = _project(tmp_path)
    (repo / ".claude" / "sites.json").write_text("{cassé", encoding="utf-8")
    r = _run(repo, "docker compose up -d")
    assert r.returncode == 2 and b"sites.json" in r.stderr


# --- second review, 2026-12-24: a report that proves nothing, a guard that crashes, a warning that hid the next check ---

FULL = RULES
DEPLOY = "docker compose up -d"


def test_a_report_without_every_required_axis_is_refused():
    report = _report()
    del report["axes"]["securite"]
    level, lines = _judge(report, rules=FULL)
    assert level == "block" and "securite" in lines[0] and "absent" in lines[0]
    assert _judge({"date": "2027-02-27", "axes": {}}, rules=FULL)[0] == "block"
    assert _judge({"date": "2027-02-27"}, rules=FULL)[0] == "block"


def test_a_report_dated_in_the_future_is_refused():
    level, lines = _judge(_report(day="2099-01-01"), rules=FULL)
    assert level == "block" and "futur" in lines[0]


def test_a_verdict_ok_with_a_note_under_the_floor_is_refused():
    level, lines = _judge(_report(vitesse=_axis(3, "ok")), rules=FULL)
    assert level == "block" and "vitesse" in lines[0]
    assert _judge(_report(vitesse=_axis("9.5", "ok")), rules=FULL)[0] == "block"


def test_a_report_of_another_address_is_refused():
    report = {**_report(), "target": "https://autre.fr/"}
    level, lines = _judge(report, rules=FULL)
    assert level == "block" and "autre.fr" in lines[0]
    assert _judge({**_report(), "target": "https://exemple.fr/"}, rules=FULL)[0] == "pass"


def test_the_validity_and_the_dates_hold_at_their_exact_edges():
    assert _judge(_report(day="2027-02-22"), rules=FULL)[0] == "pass"  # 7 days old: still valid
    assert _judge(_report(day="2027-02-21"), rules=FULL)[0] == "block"  # 8 days old
    last_day = {**SITE, "derogations": [{"axe": "vitesse", "jusqu_au": "2027-03-01", "motif": "x"}]}
    assert _judge(_report(vitesse=_axis(8.0, "sous")), site=last_day, rules=FULL)[0] == "warn"
    assert _judge(_report(vitesse=_axis(8.0, "sous")), today=date(2027, 1, 15), rules=FULL)[0] == "warn"  # last calibration day


def test_an_exemption_covers_its_own_axis_only():
    site = {**SITE, "derogations": [{"axe": "poids", "jusqu_au": "2027-03-31", "motif": "x"}]}
    level, lines = _judge(_report(vitesse=_axis(8.0, "sous")), site=site, rules=FULL)
    assert level == "block" and "vitesse" in lines[0]


def test_an_exemption_needs_a_reason():
    site = {**SITE, "derogations": [{"axe": "vitesse", "jusqu_au": "2027-03-31"}]}
    assert _judge(_report(vitesse=_axis(8.0, "sous")), site=site, rules=FULL)[0] == "block"


def test_an_address_without_a_real_host_is_refused_by_name():
    for address in ("exemple.fr", "https://../", ""):
        level, lines = _judge(_report(), site={"adresse": address}, rules=FULL)
        assert level == "block" and "adresse" in lines[0], address


def _declare(repo: Path, sites) -> None:
    (repo / ".claude" / "sites.json").write_text(json.dumps(sites), encoding="utf-8")


def test_badly_formed_data_blocks_and_names_the_fault_instead_of_crashing(tmp_path):
    repo = _project(tmp_path, _report())
    report = repo / "docs" / "Audits" / "Sites" / "exemple.fr" / "rapport.json"
    cases = {
        "date absente": lambda: report.write_text(json.dumps({"axes": {}}), encoding="utf-8"),
        "date mal formée": lambda: report.write_text(json.dumps(_report(day="hier")), encoding="utf-8"),
        "rapport en liste": lambda: report.write_text("[]", encoding="utf-8"),
        "dérogation sans date": lambda: _declare(repo, {"sites": [{**SITE, "derogations": [{"axe": "vitesse"}]}]}),
        "dérogation à la française": lambda: _declare(repo, {"sites": [{**SITE, "derogations": [{"axe": "vitesse", "jusqu_au": "31/03/2027", "motif": "x"}]}]}),
        "sites en chaînes": lambda: _declare(repo, {"sites": ["https://exemple.fr/"]}),
        "déclaration en liste": lambda: _declare(repo, []),
    }
    for name, spoil in cases.items():
        report.write_text(json.dumps(_report()), encoding="utf-8")
        _declare(repo, {"sites": [SITE]})
        spoil()
        r = _run(repo, "docker compose up -d")
        assert r.returncode == 2 and b"Traceback" not in r.stderr, (name, r.returncode, r.stderr[-300:])


def test_a_site_warning_never_hides_the_dependency_audit(tmp_path):
    """The defect found by the review: the warning exited 0 before the dependency audit ran."""
    urgent = _run(_project(tmp_path), "# CORRECTIF-URGENT: faille de connexion ouverte\ndocker compose up -d")
    assert urgent.returncode == 2 and b"dependency audit" in urgent.stderr and b"correctif urgent" in urgent.stderr
    payload = {"tool_name": "Bash", "tool_input": {"command": "docker compose up -d"}, "session_id": "test-site-audit", "cwd": str(tmp_path)}
    calibrating = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload).encode(), capture_output=True, timeout=60, cwd=tmp_path,
                                 env={"PATH": "/usr/bin:/bin", "SYSTEMROOT": "C:/Windows", "FRICTION_LOG_OFF": "1", "SITE_AUDIT_TODAY": "2027-01-10"})
    assert calibrating.returncode == 2 and b"dependency audit" in calibrating.stderr


# --- third pass, 2026-12-24: the same family came back (a badly written address crashed the guard). Method changed:
# --- anything unexpected is a refusal, the shape is checked on the way in, and the wiring is tested through the real guard.

import pytest  # noqa: E402


def test_anything_unexpected_inside_the_check_is_a_refusal_never_a_crash(tmp_path, monkeypatch):
    repo = _project(tmp_path, _report())

    def boom(*_args, **_kwargs):
        raise RuntimeError("imprévu")

    monkeypatch.setattr(gate, "judge", boom)
    with pytest.raises(SystemExit) as stop:
        gate.check(DEPLOY, repo)
    assert stop.value.code == 2


def test_an_address_python_refuses_to_split_blocks_and_does_not_crash(tmp_path):
    repo = _project(tmp_path, _report())
    for address in ("https://[domaine]/", "https://[::1/", "https://exemple\u2100.fr/", 123, None, ["https://exemple.fr/"]):
        _declare(repo, {"sites": [{"adresse": address}]})
        r = _run(repo, DEPLOY)
        assert r.returncode == 2 and b"Traceback" not in r.stderr and b"adresse" in r.stderr, (address, r.returncode, r.stderr[-200:])
    _declare(repo, {"sites": [SITE]})
    (repo / "docs" / "Audits" / "Sites" / "exemple.fr" / "rapport.json").write_text(json.dumps({**_report(), "target": "https://[::1/"}), encoding="utf-8")
    r = _run(repo, DEPLOY)
    assert r.returncode == 2 and b"Traceback" not in r.stderr


def test_the_real_guard_asks_for_every_axis_and_for_the_floor(tmp_path):
    """Wiring, not function: the rules come from standards-web.json through the real guard (two mutations survived)."""
    missing = _report()
    del missing["axes"]["securite"]
    r = _run(_project(tmp_path / "a", missing), DEPLOY)
    assert r.returncode == 2 and SITE_REFUSAL in r.stderr and b"securite" in r.stderr
    r = _run(_project(tmp_path / "b", _report(vitesse=_axis(3, "ok"))), DEPLOY)
    assert r.returncode == 2 and SITE_REFUSAL in r.stderr and b"vitesse" in r.stderr
    r = _run(_project(tmp_path / "c", _report(vitesse=_axis(None, "sans-objet"))), DEPLOY)
    assert r.returncode == 2 and SITE_REFUSAL in r.stderr and b"vitesse" in r.stderr


def test_a_report_must_say_which_address_it_audited():
    report = _report()
    del report["target"]
    level, lines = _judge(report, rules=FULL)
    assert level == "block" and "adresse" in lines[0]
    assert _judge({**_report(), "target": ""}, rules=FULL)[0] == "block"


def test_a_note_is_a_real_number_between_zero_and_ten():
    for note in (95, float("inf"), float("nan"), True, "9.5", None, -1, [9]):
        level, lines = _judge(_report(vitesse=_axis(note, "ok")), rules=FULL)
        assert level == "block" and "vitesse" in lines[0], note


def test_ok_with_a_blocking_check_that_failed_is_not_believed():
    odd = _axis(9.5, "ok", [{"id": "lcp", "ok": False, "blocking": True}])
    level, lines = _judge(_report(vitesse=odd), rules=FULL)
    assert level == "block" and "lcp" in lines[0]
    assert _judge(_report(vitesse=_axis(9.5, "ok", [{"ok": False, "blocking": True}])), rules=FULL)[0] == "block"


def test_without_object_is_accepted_only_where_the_audit_may_say_it():
    assert _judge(_report(referencement=_axis(None, "sans-objet")), site={**SITE, "prive": True}, rules=FULL)[0] == "pass"
    level, lines = _judge(_report(vitesse=_axis(None, "sans-objet")), rules=FULL)
    assert level == "block" and "vitesse" in lines[0]
    everything = {name: _axis(None, "sans-objet") for name in ALL_AXES}
    assert _judge(_report(**everything), rules=FULL)[0] == "block"


def test_a_site_already_online_needs_real_values_to_be_tolerated():
    low = _report(vitesse=_axis(8.0, "sous"))
    good = {**SITE, "existant": True, "notes_reference": {"vitesse": 7.5}, "plan_jusqu_au": "2027-06-30"}
    assert _judge(low, site=good, rules=FULL)[0] == "warn"
    for change in ({"existant": "non"}, {"existant": 1}, {"notes_reference": {"vitesse": True}}, {"notes_reference": {"vitesse": float("nan")}},
                   {"notes_reference": {"vitesse": "7"}}):
        assert _judge(low, site={**good, **change}, rules=FULL)[0] == "block", change
    assert _judge(_report(vitesse=_axis(float("nan"), "sous")), site=good, rules=FULL)[0] == "block"


def test_an_exemption_reason_is_real_words():
    for motif in ("   ", True, 3, ""):
        site = {**SITE, "derogations": [{"axe": "vitesse", "jusqu_au": "2027-03-31", "motif": motif}]}
        assert _judge(_report(vitesse=_axis(8.0, "sous")), site=site, rules=FULL)[0] == "block", motif


def test_a_refusal_on_a_badly_formed_field_names_that_field(tmp_path):
    repo = _project(tmp_path, _report())
    cases = {"derogations": {**SITE, "derogations": None}, "notes_reference": {**SITE, "existant": True, "notes_reference": [1]},
             "adresse": {"adresse": 123}}
    for field, site in cases.items():
        _declare(repo, {"sites": [site]})
        r = _run(repo, DEPLOY)
        assert r.returncode == 2 and field.encode() in r.stderr, (field, r.stderr[-200:])


def test_an_urgent_fix_passes_the_site_check_even_when_the_declaration_is_unreadable(tmp_path):
    repo = _project(tmp_path)
    (repo / ".claude" / "sites.json").write_text("{ pas du json", encoding="utf-8")
    r = _run(repo, "# CORRECTIF-URGENT: faille de connexion ouverte\n" + DEPLOY)
    assert r.returncode == 2 and b"dependency audit" in r.stderr and b"correctif urgent" in r.stderr


# --- third review, 2026-12-24: a deploy the text called guarded was not; the urgent marker read too widely ---

SCRIPT = "scripts/mise-en-ligne.sh"
LINE = "sh .claude/hooks/controle-site.sh exemple.fr || exit 1"
BODY = '#!/bin/sh\ncd "$(dirname "$0")/.." || exit 1\n' + LINE + "\necho livre\n"


def _wired(tmp_path, report=None, body=BODY, scripts=(SCRIPT,)):
    """A project that carries the method (the library and the thresholds) and declares its deploy script."""
    repo = _project(tmp_path, report)
    shutil.copytree(HOOKS / "lib", repo / ".claude" / "hooks" / "lib", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(HOOKS / "controle-site.sh", repo / ".claude" / "hooks")
    (repo / ".claude" / "rules-ondemand").mkdir()
    shutil.copy(HOOKS.parent / "rules-ondemand" / "standards-web.json", repo / ".claude" / "rules-ondemand")
    _declare(repo, {"sites": [SITE], "mise_en_ligne": list(scripts)})
    (repo / "scripts").mkdir()
    (repo / SCRIPT).write_text(body, encoding="utf-8")
    return repo


def _step(repo: Path, *, host=("exemple.fr",), **env):
    """The first step of a deploy script: the check run as a program, from anywhere."""
    return subprocess.run([sys.executable, str(repo / ".claude" / "hooks" / "lib" / "site_audit.py"), *host], capture_output=True, timeout=60,
                          cwd=repo / "scripts", env={"PATH": "/usr/bin:/bin", "SYSTEMROOT": "C:/Windows", "FRICTION_LOG_OFF": "1",
                                                     "SITE_AUDIT_TODAY": "2027-03-01", **env})


def test_the_check_run_by_the_deploy_script_refuses_without_audit_and_passes_with_a_good_one(tmp_path):
    refused = _step(_wired(tmp_path / "a"))
    assert refused.returncode == 2 and b"aucun audit" in refused.stderr and b"CORRECTIF_URGENT" in refused.stderr
    held = _step(_wired(tmp_path / "b", _report()))
    assert held.returncode == 0 and held.stderr == b""


def test_in_a_script_an_urgent_fix_is_an_environment_variable_with_a_real_reason(tmp_path):
    repo = _wired(tmp_path)
    let = _step(repo, CORRECTIF_URGENT="faille de connexion ouverte")
    assert let.returncode == 0 and b"correctif urgent" in let.stderr
    for reason in ("panne", "", "<raison en trois mots ou plus>"):
        assert _step(repo, CORRECTIF_URGENT=reason).returncode == 2, reason


def test_missing_thresholds_are_not_reported_as_a_site_that_is_not_declared(tmp_path):
    repo = _wired(tmp_path, _report())
    (repo / ".claude" / "rules-ondemand" / "standards-web.json").unlink()
    r = _step(repo)
    assert r.returncode == 2 and b"ne d\xc3\xa9clare pas" not in r.stderr and b"impossible" in r.stderr


def test_the_launcher_ignores_a_search_path_for_cd(tmp_path):
    repo = _wired(tmp_path, _report())
    r = _launch(repo, repo, CDPATH=".:" + tmp_path.as_posix())
    assert r.returncode == 0 and b"livre" in r.stdout, r.stderr[-300:]


def test_a_line_that_names_a_site_in_a_project_without_declaration_is_refused(tmp_path):
    """The line names a site: a project that declares none is not the right project (seventh review)."""
    repo = _wired(tmp_path)
    (repo / ".claude" / "sites.json").unlink()
    r = _step(repo)
    assert r.returncode == 2 and "ne déclare pas le site exemple.fr".encode() in r.stderr


def test_a_declared_script_that_does_not_call_the_check_is_named_by_the_check(tmp_path):
    repo = _wired(tmp_path, _report(), body="#!/bin/sh\necho livre\n")
    r = _run(repo, DEPLOY)
    assert r.returncode == 2 and b"n'appelle pas le contr" in r.stderr and SCRIPT.encode() in r.stderr
    assert _step(repo).returncode == 2
    (repo / SCRIPT).unlink()
    gone = _run(repo, DEPLOY)
    assert gone.returncode == 2 and b"introuvable" in gone.stderr


def test_a_declared_script_that_calls_the_check_adds_nothing_to_a_good_audit(tmp_path):
    r = _run(_wired(tmp_path, _report()), DEPLOY)
    assert SITE_REFUSAL not in r.stderr and b"n'appelle pas" not in r.stderr


def test_a_badly_written_list_of_scripts_is_refused_by_name_not_ignored(tmp_path):
    repo = _wired(tmp_path, _report())
    for wrong in ("x.sh", [3], [""], None):
        _declare(repo, {"sites": [SITE], "mise_en_ligne": wrong})
        r = _step(repo)
        assert r.returncode == 2 and b"mise_en_ligne" in r.stderr, wrong


def test_no_command_line_is_read_to_guess_that_a_script_runs(tmp_path):
    """Five reviews: every way of reading the line missed a real launch or refused a commit. The guard does not try."""
    repo = _wired(tmp_path)
    for command in ("bash " + SCRIPT, "timeout 590 ssh vps 'bash ~/a/" + SCRIPT + "'", "cat " + SCRIPT, "git add " + SCRIPT,
                    'git commit -m "$(cat <<\'EOF\'\nfix: ' + SCRIPT + " attend\n\nCo\nEOF\n)\""):
        r = _run(repo, command)
        assert r.returncode == 0 and r.stderr == b"", (command, r.stderr[-200:])


def _launch(repo: Path, cwd: Path, how=None, **env):
    bash = shutil.which("bash")
    if not bash:
        pytest.skip("no shell on this machine")
    script = (repo / SCRIPT).as_posix()
    clean = {name: value for name, value in os.environ.items() if name != "CORRECTIF_URGENT"}
    return subprocess.run(how(bash, script) if how else [bash, script], capture_output=True, timeout=90, cwd=cwd,
                          env={**clean, "SITE_AUDIT_TODAY": "2027-03-01", "FRICTION_LOG_OFF": "1", **env})


def test_the_line_to_write_is_the_one_of_the_annex_and_holds_from_any_folder(tmp_path):
    """Two reviews: a line that guessed the project (current folder, then `$0`) ran the check of another project."""
    annex = (HOOKS.parent / "rules-ondemand" / "Standards-Sites.md").read_text(encoding="utf-8")
    assert gate.WIRING_LINE in annex and gate.CALL in gate.WIRING_LINE and LINE == gate.WIRING_LINE.replace("<hôte-du-site>", "exemple.fr")
    bare, held = _wired(tmp_path / "sans-audit"), _wired(tmp_path / "bon", _report())
    other = _wired(tmp_path / "autre", _report())
    (tmp_path / "nu").mkdir()
    for cwd in (bare, bare / "scripts", other, other / "scripts", tmp_path / "nu"):
        r = _launch(bare, cwd)
        assert r.returncode != 0 and b"livre" not in r.stdout and b"aucun audit" in r.stderr, (cwd, r.stderr[-300:])
        ok = _launch(held, cwd)
        assert ok.returncode == 0 and b"livre" in ok.stdout, (cwd, ok.stderr[-300:])
    relative = _launch(held, tmp_path, lambda bash, script: [bash, "bon/" + SCRIPT])
    assert relative.returncode == 0 and b"livre" in relative.stdout, relative.stderr[-300:]
    refused = _launch(bare, tmp_path, lambda bash, script: [bash, "sans-audit/" + SCRIPT])
    assert refused.returncode != 0 and b"aucun audit" in refused.stderr


def test_a_script_that_runs_the_line_in_another_project_is_refused_by_name(tmp_path):
    """The seventh review: sent through standard input (`ssh host 'bash -s' < script`) after a `cd` to another repository,
    or sourced from another project, the line ran the check of that other project and the deploy went through."""
    bash = shutil.which("bash") or pytest.skip("no shell on this machine")
    elsewhere = _wired(tmp_path / "infra", _report())
    (elsewhere / ".claude" / "sites.json").unlink()
    good_other = _wired(tmp_path / "autre", _report())
    _declare(good_other, {"sites": [{"adresse": "https://autre.fr/"}]})
    bare = _wired(tmp_path / "sans-audit", body="#!/bin/sh\ncd '" + elsewhere.as_posix() + "' || exit 1\n" + LINE + "\necho livre\n")
    clean = {name: value for name, value in os.environ.items() if name != "CORRECTIF_URGENT"}
    piped = subprocess.run([bash, "-s"], input=(bare / SCRIPT).read_bytes(), capture_output=True, timeout=90, cwd=tmp_path,
                           env={**clean, "SITE_AUDIT_TODAY": "2027-03-01", "FRICTION_LOG_OFF": "1"})
    assert piped.returncode != 0 and b"livre" not in piped.stdout and "ne déclare pas le site exemple.fr".encode() in piped.stderr
    (bare / SCRIPT).write_text("#!/bin/sh\n" + LINE + "\necho livre\n", encoding="utf-8", newline="\n")
    sourced = _launch(bare, good_other, lambda bash, script: [bash, "-c", ". '" + script + "'"])
    assert sourced.returncode != 0 and b"livre" not in sourced.stdout and "ne déclare pas le site exemple.fr".encode() in sourced.stderr


def test_the_check_run_as_a_program_wants_the_name_of_a_site_the_project_declares(tmp_path):
    repo = _wired(tmp_path, _report())
    assert _step(repo).returncode == 0 and _step(repo, host=("www.Exemple.fr",)).returncode == 0
    for names in ((), ("exemple.fr", "autre.fr"), ("",)):
        nameless = _step(repo, host=names)
        assert nameless.returncode == 2 and b"un site, et un seul" in nameless.stderr, names
    for shape in ("https://exemple.fr/", "exemple.fr:443", "exemple.fr."):
        r = _step(repo, host=(shape,))
        assert r.returncode == 2 and "l'hôte seul".encode() in r.stderr, shape
    wrong = _step(repo, host=("autre.fr",))
    assert wrong.returncode == 2 and "ne déclare pas le site autre.fr".encode() in wrong.stderr
    _declare(repo, {"sites": "x"})
    assert _step(repo).returncode == 2


def test_the_script_stops_under_a_subshell_nohup_or_timeout_and_an_urgent_fix_goes_through(tmp_path):
    repo = _wired(tmp_path)
    quoted = lambda path: '"' + path.replace("\\", "/") + '"'  # noqa: E731
    for how in (lambda bash, script: [bash, "-c", "(nohup " + quoted(bash) + " " + quoted(script) + ")"],
                lambda bash, script: [bash, "-c", "timeout 60 " + quoted(bash) + " " + quoted(script)]):
        r = _launch(repo, repo, how)
        assert r.returncode != 0 and b"livre" not in r.stdout, r.stderr[-300:]
    urgent = _launch(repo, repo, CORRECTIF_URGENT="faille de connexion ouverte")
    assert urgent.returncode == 0 and b"livre" in urgent.stdout and b"correctif urgent" in urgent.stderr


def test_a_line_that_is_only_a_comment_is_not_a_call(tmp_path):
    repo = _wired(tmp_path, _report(), body="#!/bin/sh\n  # " + LINE + "\necho livre\n")
    r = _step(repo)
    assert r.returncode == 2 and b"n'appelle pas le contr" in r.stderr


def test_during_calibration_a_script_that_lost_its_line_is_only_a_warning(tmp_path):
    repo = _wired(tmp_path, _report(), body="#!/bin/sh\necho livre\n")
    r = _step(repo, SITE_AUDIT_TODAY="2027-01-10")
    assert r.returncode == 0 and b"n'appelle pas le contr" in r.stderr and "réglage".encode() in r.stderr


def test_a_cd_written_after_the_urgent_marker_still_names_the_project(tmp_path):
    mark = "# CORRECTIF-URGENT: faille de connexion ouverte\n"
    assert gate.without_marker(mark + "cd /x && ls") == "cd /x && ls"
    assert gate.without_marker("cd /x && ls") == "cd /x && ls"
    repo = _project(tmp_path / "site")
    (tmp_path / "ailleurs").mkdir()
    payload = {"tool_name": "Bash", "tool_input": {"command": mark + "cd " + repo.as_posix() + " && " + DEPLOY}, "session_id": "t", "cwd": str(tmp_path / "ailleurs")}
    r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload).encode(), capture_output=True, timeout=60, cwd=tmp_path / "ailleurs",
                       env={"PATH": "/usr/bin:/bin", "SYSTEMROOT": "C:/Windows", "FRICTION_LOG_OFF": "1", "SITE_AUDIT_TODAY": "2027-03-01"})
    assert b"correctif urgent" in r.stderr


def test_the_urgent_marker_is_the_first_line_alone_never_a_text_quoted_further_down():
    mark = "# CORRECTIF-URGENT: faille de connexion ouverte"
    assert gate.is_urgent(mark + "\n" + DEPLOY)
    assert gate.is_urgent("  " + mark + "  \r\n" + DEPLOY)
    assert not gate.is_urgent(DEPLOY + "  " + mark)
    assert not gate.is_urgent("# CORRECTIF-URGENT: <raison en trois mots ou plus>\n" + DEPLOY)
    assert not gate.is_urgent("# CORRECTIF-URGENT:\n" + DEPLOY + " --build web")
    assert not gate.is_urgent("# CORRECTIF-URGENT: panne\n" + DEPLOY + " --build")
    assert not gate.is_urgent("echo '" + mark + "' && " + DEPLOY)
    assert not gate.is_urgent('git commit -m "docs\n' + mark + '\n" && ' + DEPLOY)
    assert not gate.is_urgent("cat > n.md <<'EOF'\n" + mark + "\nEOF\n" + DEPLOY)


def test_a_marker_quoted_in_a_commit_message_does_not_lift_the_check(tmp_path):
    r = _run(_project(tmp_path), 'git commit -m "docs\n# CORRECTIF-URGENT: panne du site\n" && ' + DEPLOY)
    assert r.returncode == 2 and b"aucun audit" in r.stderr and b"correctif urgent" not in r.stderr


def test_a_report_whose_axes_are_not_an_object_is_broken_during_calibration_too():
    for axes in ([], None, "tout"):
        report = {**_report("2027-01-08"), "axes": axes}
        level, lines = gate.judge(SITE, report, RULES, date(2027, 1, 10), False)
        assert level == "block" and "axes" in lines[0], axes
    report = _report("2027-01-08")
    del report["axes"]
    assert gate.judge(SITE, report, RULES, date(2027, 1, 10), False)[0] == "block"


def test_a_reference_note_that_is_not_a_number_is_named():
    for note in ("10", True, 11):
        site = {**SITE, "existant": True, "notes_reference": {"vitesse": note}, "plan_jusqu_au": "2027-06-30"}
        level, lines = _judge(_report(), site=site, rules=FULL)
        assert level == "block" and "notes_reference" in lines[0], note


def test_a_declaration_saved_with_a_byte_order_mark_is_read(tmp_path):
    repo = _project(tmp_path, _report())
    (repo / ".claude" / "sites.json").write_bytes(b"\xef\xbb\xbf" + json.dumps({"sites": [SITE]}).encode())
    assert SITE_REFUSAL not in _run(repo, DEPLOY).stderr and b"impossible" not in _run(repo, DEPLOY).stderr


def test_a_report_that_exists_but_cannot_be_read_is_a_broken_file_refused_during_calibration_too(tmp_path, monkeypatch):
    repo = _project(tmp_path, _report())
    monkeypatch.setenv("SITE_AUDIT_TODAY", "2027-01-10")
    path = repo / "docs" / "Audits" / "Sites" / "exemple.fr" / "rapport.json"
    for content in ("", '{"target": "https://exemple.fr/", "da', "null"):
        path.write_text(content, encoding="utf-8")
        r = subprocess.run([sys.executable, str(HOOK)], capture_output=True, timeout=60, cwd=repo,
                           input=json.dumps({"tool_name": "Bash", "tool_input": {"command": DEPLOY}, "session_id": "t", "cwd": str(repo)}).encode(),
                           env={"PATH": "/usr/bin:/bin", "SYSTEMROOT": "C:/Windows", "FRICTION_LOG_OFF": "1", "SITE_AUDIT_TODAY": "2027-01-10"})
        assert r.returncode == 2 and b"rapport" in r.stderr, (content, r.stderr[-200:])


def test_a_folder_in_place_of_the_declaration_is_refused(tmp_path):
    repo = _project(tmp_path, _report())
    (repo / ".claude" / "sites.json").unlink()
    (repo / ".claude" / "sites.json").mkdir()
    r = _run(repo, DEPLOY)
    assert r.returncode == 2 and "contrôle du site impossible".encode() in r.stderr


def test_without_object_is_believed_only_on_a_site_declared_private():
    private = {name: _axis(None, "sans-objet") for name in ("referencement", "lecture_ia")}
    assert _judge(_report(**private), rules=FULL)[0] == "block"
    assert _judge(_report(**private), site={**SITE, "prive": True}, rules=FULL)[0] == "pass"
    assert _judge(_report(**private), site={**SITE, "prive": "oui"}, rules=FULL)[0] == "block"


def test_the_real_guard_never_believes_security_without_object(tmp_path):
    repo = _project(tmp_path, _report(securite=_axis(None, "sans-objet")))
    _declare(repo, {"sites": [{**SITE, "prive": True}]})
    r = _run(repo, DEPLOY)
    assert r.returncode == 2 and b"securite" in r.stderr


def test_thresholds_that_cannot_be_read_are_a_refusal(tmp_path, monkeypatch):
    broken = tmp_path / "standards-web.json"
    good = json.loads(gate.STANDARDS.read_text(encoding="utf-8"))
    repo = _project(tmp_path / "depot", _report()) if (tmp_path / "depot").mkdir() is None else None
    for damage in ({"axes": {}}, {"note_plancher": None}, {"controle": {**good["controle"], "sans_objet_admis": "tout"}}):
        broken.write_text(json.dumps({**good, **damage}), encoding="utf-8")
        monkeypatch.setattr(gate, "STANDARDS", broken)
        try:
            gate._load(repo)
        except gate.Malformed:
            continue
        raise AssertionError(damage)


def test_checks_that_are_not_a_list_are_a_broken_report():
    odd = _axis(9.6, "ok")
    odd["checks"] = {"a": {"id": "x", "ok": False, "blocking": True}}
    level, lines = _judge(_report(vitesse=odd), rules=FULL)
    assert level == "block" and "checks" in lines[0]


def test_a_site_already_online_that_drops_but_stays_above_the_floor_is_told(tmp_path):
    site = {**SITE, "existant": True, "notes_reference": {"vitesse": 10}, "plan_jusqu_au": "2027-06-30"}
    level, lines = _judge(_report(vitesse=_axis(9.2, "ok")), site=site, rules=FULL)
    assert level == "warn" and "vitesse" in lines[0] and "baissé" in lines[0]


def test_an_empty_list_of_sites_is_said(tmp_path):
    repo = _project(tmp_path)
    _declare(repo, {"sites": []})
    assert b"aucun site" in _run(repo, DEPLOY).stderr
