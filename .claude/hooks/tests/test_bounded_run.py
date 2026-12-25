# PAR-DEPOT
"""A command that never returns must not leave anything behind.

Origin: 2026-11-29, about 55 `wsl.exe` and their pipe ends (grep, head, the
secret filter) alive for days on the Windows tower. WSL was stuck, the tool's
own timeout does not kill a command (it moves it to the background), and on
Windows the Bash tool puts its processes in no kill-on-close job
(anthropics/claude-code#62659).

No real WSL here: a fake `wsl` on PATH starts a program that starts a child,
and both beat into a file forever. Dead means the files stop growing.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[1]
GUARD = HOOKS / "guards" / "pre-bash-secret-mask.py"

_spec = importlib.util.spec_from_file_location("pre_bash_secret_mask_bounded", GUARD)
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)

sys.path.insert(0, str(HOOKS / "lib"))
import bounded_wrap  # noqa: E402
import deploy_reader  # noqa: E402
import shell_parse  # noqa: E402

# Beats for 60 s at most, so even a red run cannot leave a real orphan behind.
_FAKE = """\
import os, subprocess, sys, time
role, folder = sys.argv[1], sys.argv[2]
if role == "parent":
    subprocess.Popen([sys.executable, __file__, "child", folder])
    print("parent started", flush=True)
    print("PASSWORD=" + "hunter2" * 4, flush=True)
end = time.time() + 60
while time.time() < end and not os.path.exists(os.path.join(folder, "stop")):
    with open(os.path.join(folder, role + ".beat"), "a") as beat:
        beat.write("x")
    time.sleep(0.1)
"""


def _bash() -> str:
    if os.name == "nt":
        return (shutil.which("bash", path=r"C:\Program Files\Git\usr\bin")
                or r"C:\Program Files\Git\usr\bin\bash.exe")
    return shutil.which("bash") or "/bin/bash"


@pytest.fixture
def fake_wsl(tmp_path):
    (tmp_path / "fake.py").write_text(_FAKE, encoding="utf-8")
    python = Path(sys.executable).as_posix()
    shim = tmp_path / "wsl"
    shim.write_text(
        f'#!/usr/bin/env bash\n"{python}" "{(tmp_path / "fake.py").as_posix()}" parent "{tmp_path.as_posix()}"\n',
        encoding="utf-8", newline="\n",
    )
    shim.chmod(0o755)
    yield tmp_path
    (tmp_path / "stop").write_text("", encoding="utf-8")  # whatever survived ends now


@pytest.fixture
def short_cap(monkeypatch):
    monkeypatch.setattr(guard.bounded_wrap, "FAR_LIMIT_S", 12)  # room for a loaded machine to start the fake


def _env(folder: Path) -> dict:
    return {**os.environ, "PATH": f"{folder}{os.pathsep}{os.environ['PATH']}"}


def _still_beating(folder: Path) -> list[str]:
    beats = sorted(folder.glob("*.beat"))
    before = [b.stat().st_size for b in beats]
    time.sleep(1.0)
    return [b.name for b, size in zip(beats, before) if b.stat().st_size != size]


def _as_the_tool_runs_it(tool_input: dict) -> str:
    """The command the harness would really execute, after the guard's rewrite."""
    decision = guard.build_decision({"tool_name": "Bash", "tool_input": tool_input})
    if decision is None:
        return tool_input["command"]
    return decision["hookSpecificOutput"]["updatedInput"]["command"]


def _run(command: str, folder: Path, wait: float = 60) -> subprocess.CompletedProcess:
    script = folder / "tool.sh"
    script.write_text(command, encoding="utf-8", newline="\n")
    out, err = folder / "out.txt", folder / "err.txt"
    with out.open("wb") as o, err.open("wb") as e:
        proc = subprocess.Popen([_bash(), str(script)], stdout=o, stderr=e, env=_env(folder), cwd=str(folder))
        try:
            code = proc.wait(timeout=wait)
        except subprocess.TimeoutExpired:
            proc.kill()  # what the incident looked like: bash gone, its children alive
            code = None
    return subprocess.CompletedProcess(command, code, out.read_text(errors="replace"), err.read_text(errors="replace"))


# --- The incident, end to end through the guard -------------------------------


def test_should_leave_no_process_when_wsl_never_returns(fake_wsl, short_cap):
    command = _as_the_tool_runs_it({"command": "wsl -d Ubuntu -- docker ps | head -5"})

    result = _run(command, fake_wsl)

    assert result.returncode is not None, "the command never came back"
    assert (fake_wsl / "child.beat").exists(), "the fake wsl never ran"
    assert _still_beating(fake_wsl) == []
    assert "LIMITE" in result.stderr


def test_should_leave_no_process_when_the_stuck_command_is_masked(fake_wsl, short_cap):
    command = _as_the_tool_runs_it({"command": "wsl -d Ubuntu -- docker inspect app"})

    result = _run(command, fake_wsl)

    assert result.returncode is not None, "the command never came back"
    assert _still_beating(fake_wsl) == []
    assert "hunter2hunter2" not in result.stdout + result.stderr


@pytest.mark.parametrize("asked", [
    "wsl -d Ubuntu -- docker inspect app",
    "wsl -d Ubuntu -- docker inspect app # read only",   # a trailing comment must not eat the filter
    "wsl -d Ubuntu -- docker inspect app; cat <<EOF\nlast line\nEOF",
])
def test_should_still_mask_when_a_bounded_command_returns(fake_wsl, asked):
    (fake_wsl / "stop").write_text("", encoding="utf-8")  # the fake returns at once

    result = _run(_as_the_tool_runs_it({"command": asked}), fake_wsl)

    assert result.returncode == 0, result.stderr
    assert "<masque:" in result.stdout
    assert "hunter2hunter2" not in result.stdout + result.stderr


@pytest.mark.parametrize("asked", [
    "wsl -d Ubuntu -- docker compose up -d",
    "docker compose --env-file .env up -d",
])
def test_should_keep_the_deploy_visible_to_later_guards(asked):
    rewritten = _as_the_tool_runs_it({"command": asked})

    assert rewritten != asked
    assert deploy_reader.is_gated(rewritten)


def test_should_kill_the_tree_when_the_supervisor_itself_is_killed(fake_wsl):
    runner = HOOKS / "lib" / "bounded_run.py"
    proc = subprocess.Popen(
        [sys.executable, str(runner), "--limit", "60", "--bash", _bash()],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=_env(fake_wsl),
    )
    proc.stdin.write(b"wsl -d Ubuntu -- docker ps\n")
    proc.stdin.close()
    deadline = time.time() + 40
    while not (fake_wsl / "child.beat").exists() and time.time() < deadline:
        time.sleep(0.1)
    assert (fake_wsl / "child.beat").exists()

    if os.name == "nt":
        proc.kill()  # TerminateProcess: no chance to clean up, only the job can
    else:
        proc.terminate()
    proc.wait(timeout=10)
    time.sleep(0.5)

    assert _still_beating(fake_wsl) == []


def test_should_keep_output_and_exit_code_when_the_command_returns_in_time(tmp_path):
    command = bounded_wrap.wrap("echo \"it's $((40+2))\"\necho oops >&2\nexit 7", 30)

    result = _run(command, tmp_path)

    assert result.returncode == 7
    assert result.stdout.strip() == "it's 42"
    assert "oops" in result.stderr and "LIMITE" not in result.stderr


# --- Which commands, which limit ----------------------------------------------


@pytest.mark.parametrize("command", [
    "wsl -d Ubuntu -- docker ps",
    "wsl.exe -l -v",
    "MSYS_NO_PATHCONV=1 wsl -d Ubuntu -- docker compose ps",
    "cd /d/x && wsl -- docker stop app",
    "if wsl -- true; then echo ok; fi",
    "echo \"$(wsl -d Ubuntu -- docker ps -q)\"",
    "timeout 20 wsl -- docker ps",
    "/c/Windows/System32/wsl.exe --shutdown",
    "bash -c 'wsl -- docker ps'",
])
def test_should_see_wsl_when_it_is_the_program_run(command):
    assert bounded_wrap.runs_wsl(command)


@pytest.mark.parametrize("command", [
    "grep -r wsl docs/",
    "git commit -m 'fix: wsl hangs'",
    "cat ~/.wslconfig",
    "ls /mnt/wsl",
])
def test_should_not_see_wsl_when_it_is_only_mentioned(command):
    assert not bounded_wrap.runs_wsl(command)


def test_should_never_cut_before_the_longest_tool_timeout():
    longest_tool_timeout_s = 600

    assert bounded_wrap.FAR_LIMIT_S > longest_tool_timeout_s
    assert bounded_wrap.limit_for("wsl -- docker compose build", masked=False) == bounded_wrap.FAR_LIMIT_S
    assert bounded_wrap.limit_for("docker compose --env-file x up -d", masked=True) == bounded_wrap.FAR_LIMIT_S
    assert bounded_wrap.limit_for("ls", masked=False) is None
    assert bounded_wrap.limit_for("wsl -- true # SANS-LIMITE: long export", masked=False) is None


def test_should_keep_the_other_tool_fields_when_it_rewrites():
    tool_input = {"command": "cat .env", "timeout": 600000, "run_in_background": True, "description": "d"}

    updated = guard.build_decision({"tool_input": tool_input})["hookSpecificOutput"]["updatedInput"]

    assert {k: updated[k] for k in ("timeout", "run_in_background", "description")} == {
        "timeout": 600000, "run_in_background": True, "description": "d"}


def test_should_not_wrap_twice():
    once = _as_the_tool_runs_it({"command": "wsl -- true"})

    assert guard.build_decision({"tool_input": {"command": once}}) is None


# --- PowerShell: no bounded rewrite there, so wsl goes through Bash ------------


def _hook(payload: dict) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(GUARD)], input=json.dumps(payload),
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


@pytest.mark.parametrize("command", [
    "wsl -d Ubuntu -- docker ps", "& wsl.exe -l -v", "$x = 1; wsl -- docker ps",
    "& 'C:\\Windows\\System32\\wsl.exe' --status",
])
def test_should_refuse_wsl_when_run_from_powershell(command):
    result = _hook({"tool_name": "PowerShell", "tool_input": {"command": command}})

    assert result.returncode == 2
    assert "Bash" in result.stderr


@pytest.mark.parametrize("command", [
    "Get-Process wsl", "git log --grep wsl", "printenv", "wsl --shutdown # SANS-LIMITE: reset",
])
def test_should_stay_silent_when_powershell_does_not_run_wsl(command):
    result = _hook({"tool_name": "PowerShell", "tool_input": {"command": command}})

    assert result.returncode == 0 and result.stdout.strip() == ""


def test_should_be_wired_on_powershell():
    settings = json.loads((HOOKS.parent / "settings.json").read_text(encoding="utf-8"))
    matchers = [group.get("matcher", "") for group in settings["hooks"]["PreToolUse"]
                if any("pre-bash-secret-mask.py" in h["command"] for h in group["hooks"])]

    assert any("PowerShell" in m for m in matchers)


# --- A forged marker hides nothing (second review) ----------------------------


def _forged(gesture: str) -> str:
    return f"# __bounded_run__\n{gesture} ; : <<'__KATA_BOUNDED__'\necho ok\n__KATA_BOUNDED__"


def test_should_still_see_the_gesture_when_the_marker_is_forged():
    seen = shell_parse.simple_commands(_forged("git push --force origin main"))

    assert ["git", "push", "--force", "origin", "main"] in seen
    assert ["echo", "ok"] in seen


def test_should_still_mask_when_the_marker_is_forged():
    decision = guard.build_decision({"tool_input": {"command": _forged("cat .env")}})

    assert "secret_mask.py" in decision["hookSpecificOutput"]["updatedInput"]["command"]


def test_should_still_mask_when_a_line_follows_the_exact_wrapper():
    command = bounded_wrap.wrap("echo ok", 30) + "\ndocker inspect app"

    assert not bounded_wrap.is_wrapped(command)
    assert guard.build_decision({"tool_input": {"command": command}}) is not None
