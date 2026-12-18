"""An audit DECLARED as another repository's no longer counts against the one being shipped (2026-12-13).

Real case: one session audited Manabi (mix deps.audit), then shipped Michi (npm audit). The gate keeps the newest
audit per tool and asked each to cover the shipped HEAD: the Manabi marker blocked Michi.

The marker now names its repository (`depot: <name>`). Two reviews refused the first method (guessing the project
from the neighbouring repositories): copies, forks and truncated clones kept fooling it. Nothing is guessed any more:
an undeclared marker is judged exactly as before. Real git repositories.
"""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / "guards" / "pre-deploy-audit-check.py"
_spec = importlib.util.spec_from_file_location("pre_deploy_audit_check_depot", HOOK)
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

DEPLOY = "docker compose up -d"
RAN = ["npm audit --omit=dev", "mix deps.audit"]
ELSEWHERE = "0123456789"  # a commit the shipped repository has never seen


def _git(repo: Path, *args: str) -> str:
    out = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t.invalid",
                          "-c", "commit.gpgsign=false", *args], capture_output=True, text=True, check=True)
    return out.stdout.strip()


def _commit(repo: Path, name: str) -> str:
    (repo / name).write_text(name, encoding="utf-8")
    _git(repo, "add", name)
    _git(repo, "commit", "-q", "--no-verify", "-m", name)
    return _git(repo, "rev-parse", "HEAD")[:10]


@pytest.fixture()
def site(tmp_path, monkeypatch):
    """The shipped repository; its folder name differs from its project name, like a worktree."""
    repo = tmp_path / "df-site"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "remote", "add", "origin", "https://github.com/owner/Site.git")
    _commit(repo, "a.txt")
    monkeypatch.setattr(gate, "_target", repo)
    return repo


def _head(repo: Path) -> str:
    return _git(repo, "rev-parse", "HEAD")[:10]


def _marker(tool: str, sha: str, repo: str | None = None, high: int = 0, extra: str = "") -> str:
    named = f" depot: {repo}" if repo else ""
    return f"[AUDIT] outil: {tool} sur {sha}{named} — critiques: 0, hautes: {high}{extra}"


def _verdict(texts):
    return gate.verdict(DEPLOY, texts, ran=RAN, dirty_files=lambda: [])


def test_an_older_audit_declared_elsewhere_does_not_block(site):
    assert _verdict([_marker("npm-audit", _head(site)), _marker("mix-deps-audit", ELSEWHERE, "Service")]) is None


def test_findings_declared_elsewhere_do_not_count(site):
    texts = [_marker("mix-deps-audit", ELSEWHERE, "owner/service", high=3), _marker("npm-audit", _head(site))]
    assert _verdict(texts) is None


def test_an_undeclared_marker_is_judged_as_before(site):
    message = _verdict([_marker("npm-audit", _head(site)), _marker("mix-deps-audit", ELSEWHERE)])
    assert message is not None and "git cannot say" in message and "depot:" in message


def test_a_commit_this_repository_holds_stays_its_own_whatever_it_declares(site):
    message = _verdict([_marker("npm-audit", _head(site), "Service", high=1)])
    assert message is not None and "1 critical/high" in message


@pytest.mark.parametrize("name", ["Site", "site", "owner/Site", "someone/site.git"])
def test_the_shipped_projects_own_name_never_sets_a_marker_aside(site, name):
    """Unfetched commit of a clone, a fork or a truncated copy: same project name, so it keeps counting."""
    message = _verdict([_marker("npm-audit", ELSEWHERE, name, high=2), _marker("npm-audit", _head(site))])
    assert message is not None and "2 critical/high" in message


@pytest.mark.parametrize("url", ["D:/work/Site", "git@github.com:owner/Site.git", "ssh://git@host:22/owner/Site/"])
def test_the_project_name_is_read_from_any_remote_form(site, url):
    _git(site, "remote", "set-url", "origin", url)
    assert _verdict([_marker("npm-audit", ELSEWHERE, "Site", high=2), _marker("npm-audit", _head(site))]) is not None
    assert _verdict([_marker("npm-audit", ELSEWHERE, "Service", high=2), _marker("npm-audit", _head(site))]) is None


def test_a_shipped_repository_without_remote_sets_nothing_aside(site):
    _git(site, "remote", "remove", "origin")
    assert _verdict([_marker("npm-audit", _head(site)), _marker("mix-deps-audit", ELSEWHERE, "Service")]) is not None


def test_only_an_audit_declared_elsewhere_is_no_audit_at_all(site):
    message = _verdict([_marker("mix-deps-audit", ELSEWHERE, "Service")])
    assert message is not None and "without a dependency audit" in message


def test_a_newer_audit_declared_elsewhere_does_not_hide_this_repositorys_findings(site):
    texts = [_marker("npm-audit", ELSEWHERE, "Service"), _marker("npm-audit", _head(site), high=2)]
    message = _verdict(texts)
    assert message is not None and "2 critical/high" in message


def test_this_repositorys_stale_audit_still_blocks(site):
    old = _head(site)
    _commit(site, "package-lock.json")
    message = _verdict([_marker("mix-deps-audit", ELSEWHERE, "Service"), _marker("npm-audit", old)])
    assert message is not None and "package-lock.json" in message


def test_declaring_a_commit_once_covers_an_older_quote_of_it(site):
    texts = [_marker("mix-deps-audit", ELSEWHERE, "Service"), _marker("npm-audit", _head(site)),
             _marker("mix-deps-audit", ELSEWHERE)]
    assert _verdict(texts) is None


def test_accepted_identifiers_are_still_read_beside_the_name(site):
    accepted = _marker("npm-audit", _head(site), "Site", high=1, extra=", acceptees: GHSA-xxxx-yyyy-zzzz")
    assert _verdict([accepted]) is None


def test_a_dispense_declared_elsewhere_neither_lifts_nor_blocks(site):
    foreign = f"[AUDIT-SKIP] motif: rollback sur {ELSEWHERE} depot: Service"
    assert _verdict([foreign, _marker("npm-audit", _head(site))]) is None
    message = _verdict([foreign])
    assert message is not None and "without a dependency audit" in message
    assert _verdict([foreign, _marker("npm-audit", _head(site), high=1)]) is not None


def test_an_undeclared_dispense_for_another_commit_is_still_refused(site):
    message = _verdict([f"[AUDIT-SKIP] motif: rollback sur {ELSEWHERE}", _marker("npm-audit", _head(site))])
    assert message is not None and "dispense covers" in message
