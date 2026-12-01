"""Câblage des experts : quel expert un commit exige, et a-t-il été lancé ?

Lit `.claude/rules-ondemand/agents-wiring.json` (le registre) et le journal des lancements d'agents du dépôt
(`.claude/state/agent-invocations.jsonl`, événement SubagentStart). Rien ici ne lit une commande : tout vient de
git et du journal, pour qu'aucune forme de commande ne puisse passer à côté (leçon du garde du README, 2026-10-30).
"""

from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

REGISTRY = Path(__file__).resolve().parents[2] / "rules-ondemand" / "agents-wiring.json"
JOURNAL = Path(".claude") / "state" / "agent-invocations.jsonl"
MAX_COMMITS = 50   # a repository with no remote holds everything: look at the recent ones only


def load_registry(path: Path | None = None) -> dict:
    return json.loads((path or REGISTRY).read_text(encoding="utf-8"))


def agent_key(name: str) -> str:
    """« Payment Master » = payment-master = paymentmaster."""
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def experts_for(files: list[str], diff: str = "", registry: dict | None = None) -> set[str]:
    """The experts the blocking triggers require for these changed files (and the lines this commit added)."""
    reg = registry or load_registry()
    skip = re.compile(reg["exclusion_par_defaut"], re.IGNORECASE)
    wanted: set[str] = set()
    for trigger in reg["declencheurs"]:
        if trigger.get("mode") != "bloquant":
            continue
        path = re.compile(trigger["chemin"], re.IGNORECASE)
        hit = any(path.search(f) and not skip.search(f) for f in (p.replace("\\", "/") for p in files))
        if hit and trigger.get("diff"):
            hit = bool(re.search(trigger["diff"], diff, re.MULTILINE))
        if hit:
            wanted.add(trigger["agent"])
    return wanted


def reminders_for(path: str, registry: dict | None = None) -> list[tuple[str, str]]:
    """(agent, trigger id) of the reminder triggers one file path matches; tests and documents never remind."""
    reg = registry or load_registry()
    normal = str(path).replace("\\", "/")
    if re.search(reg["exclusion_par_defaut"], normal, re.IGNORECASE):
        return []
    return [(t["agent"], t["id"]) for t in reg["declencheurs"]
            if t.get("mode") == "rappel" and re.search(t["chemin"], normal, re.IGNORECASE)]


def _git(root: Path, *args: str) -> str | None:
    try:
        done = subprocess.run(["git", "-C", str(root), "-c", "core.quotepath=off", *args], capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=15, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 else None


def unpushed_commits(root: Path) -> list[tuple[str, int]]:
    """(sha, author time: amend and rebase keep it, the committer time they reset) of the commits no remote holds yet, newest first."""
    out = _git(root, "log", f"-n{MAX_COMMITS}", "--format=%H %at", "HEAD", "--not", "--remotes")
    pairs = []
    for line in (out or "").splitlines():
        sha, _, when = line.partition(" ")
        if sha and when.isdigit():
            pairs.append((sha, int(when)))
    return pairs


def commit_files(root: Path, sha: str) -> list[str]:
    out = _git(root, "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", sha)
    return [line.strip() for line in (out or "").splitlines() if line.strip()]


def commit_diff(root: Path, sha: str) -> str:
    return _git(root, "show", "--format=", "--unified=0", sha) or ""


def _journal_roots(root: Path) -> list[Path]:
    """Le dépôt, et le dépôt PRINCIPAL quand `root` est un dossier de travail séparé (`git worktree`).

    Le hook de suivi des agents écrit le journal du dépôt principal ; le garde, lui, juge le dossier séparé.
    Sans cette lecture, un expert réellement lancé restait invisible et la poussée était refusée à tort
    (Kobo, 2026-11-12). Le journal du dossier séparé, s'il existe, reste lu aussi.
    """
    roots = [root]
    common = _git(root, "rev-parse", "--git-common-dir")
    if common and common.strip():
        shared = Path(common.strip())
        main = (shared if shared.is_absolute() else root / shared).resolve().parent
        if main != root.resolve() and (main / ".git").exists():
            roots.append(main)
    return roots


def launches(root: Path) -> dict[str, list[datetime]]:
    """Launch times per agent key, read from the repository's journal (and the main one for a worktree). Unreadable lines are skipped."""
    found: dict[str, list[datetime]] = {}
    for base in _journal_roots(root):
        try:
            lines = (base / JOURNAL).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            try:
                event = json.loads(line)
                if event.get("event") != "SubagentStart":
                    continue
                found.setdefault(agent_key(event.get("agent") or ""), []).append(datetime.fromisoformat(event["at"]))
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
    return found


AGENT_TOOLS = {"Agent", "Task"}   # the harness named the delegation tool Task, then Agent
_LINE_ERRORS = (ValueError, TypeError, KeyError, AttributeError, RecursionError)   # RecursionError: a nested trap line


def _parts(event: dict, kind: str) -> list[dict]:
    """The content parts of type `kind` in this line's message, read from the structure, never from the raw text."""
    message = event.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    return [p for p in content if isinstance(p, dict) and p.get("type") == kind] if isinstance(content, list) else []


def _agent_calls(event: dict) -> list[tuple[str, str]]:
    """(tool_use id, subagent_type) of each Agent call this line OPENS: an assistant tool_use, never a quote."""
    if event.get("type") != "assistant":
        return []
    return [(str(p.get("id") or ""), str(p["input"]["subagent_type"])) for p in _parts(event, "tool_use")
            if p.get("name") in AGENT_TOOLS and isinstance(p.get("input"), dict) and p["input"].get("subagent_type")]


def _answered(event: dict) -> set[str]:
    """The tool_use ids this line answers WITHOUT error. A refused call (auto-mode classifier, a guard, an
    interruption) is still written in the transcript: only its answer says the agent really started."""
    if event.get("type") != "user":
        return set()
    return {str(p.get("tool_use_id")) for p in _parts(event, "tool_result") if p.get("tool_use_id") and not p.get("is_error")}


def _read_line(line: str) -> dict | None:
    if '"subagent_type"' not in line and '"tool_result"' not in line:   # cheap pre-filter; the structure decides
        return None
    try:
        event = json.loads(line)
    except _LINE_ERRORS:
        return None
    return event if isinstance(event, dict) else None


def _when(event: dict) -> datetime | None:
    try:
        when = datetime.fromisoformat(str(event.get("timestamp", "")).replace("Z", "+00:00"))
    except _LINE_ERRORS:
        return None
    return when if when.tzinfo is not None else None


def session_launches(transcript: str | Path | None) -> dict[str, list[datetime]]:
    """Launch times per agent key, read from the session's own transcript (hook input `transcript_path`).

    Why (Shizen, 2026-11-30 and 12-01): the tracking hook writes its journal in the repository of the SESSION, while
    the push may ship ANOTHER repository (`git -C ../Shinkofa-Backend push`): the expert really ran and stayed
    invisible. Second return of the family « the evidence is looked for in a guessed folder » (the first: a separate
    worktree, Kobo 2026-11-12). The transcript is held by the harness wherever the session works, so no folder is
    guessed. A call counts once its answer came back without error. Read line by line (transcripts reach tens of MB).
    Unreadable transcript or line → nothing found there; the journals still count.
    """
    calls: dict[str, tuple[str, datetime]] = {}
    answered: set[str] = set()
    if not transcript:
        return {}
    try:
        with open(transcript, encoding="utf-8", errors="replace") as stream:
            for line in stream:
                _take(_read_line(line), calls, answered)
    except OSError:
        pass   # an absent or unreadable transcript proves nothing: the journals still decide
    found: dict[str, list[datetime]] = {}
    for ident, (agent, when) in calls.items():
        if ident in answered:
            found.setdefault(agent_key(agent), []).append(when)
    return found


def _take(event: dict | None, calls: dict[str, tuple[str, datetime]], answered: set[str]) -> None:
    if event is None:
        return
    try:
        launched, done = _agent_calls(event), _answered(event)
    except _LINE_ERRORS:
        return
    when = _when(event) if launched else None
    for ident, agent in launched:
        if ident and when is not None:
            calls[ident] = (agent, when)
    answered.update(done)


def missing_experts(root: Path, commit_time: int, wanted: set[str], registry: dict | None = None,
                    session: dict[str, list[datetime]] | None = None) -> list[str]:
    """The experts in `wanted` with no launch since a little before the commit was made.

    A launch counts from the repository's journals or from `session` (the pushing session's own transcript)."""
    reg = registry or load_registry()
    since = datetime.fromtimestamp(commit_time).astimezone() - timedelta(minutes=reg["fenetre_avant_commit_minutes"])
    seen = launches(root)
    for key, times in (session or {}).items():
        seen.setdefault(key, []).extend(times)
    return sorted(a for a in wanted if not any(t >= since for t in seen.get(agent_key(a), [])))
