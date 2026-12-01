"""Which commands get a deadline, and how they are rewritten.

A command that runs `wsl`, and a masked command, get ONE far cap: longer than
any tool timeout, so legitimate work is never cut (review 2026-11-29: a limit
just under the tool timeout killed a deploy halfway), short enough that nothing
lives for days.

`# SANS-LIMITE: <reason>` removes the deadline.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from shell_parse import simple_commands

FAR_LIMIT_S = 7200

PREFIX = "# __bounded_run__"
_DELIMITER = "__KATA_BOUNDED__"
_RUNNER = str(Path(__file__).resolve().parent / "bounded_run.py").replace("\\", "/")

_OPT_OUT = re.compile(r"#\s*SANS-LIMITE:\s*\S")
_WSL = re.compile(r"^(?:.*[\\/])?wsl(?:\.exe)?$", re.IGNORECASE)
# Words that stand before the program really run.
_BEFORE_PROGRAM = frozenset("if then do while until else elif ! { ( time timeout env nohup exec command sudo "
                            "nice setsid stdbuf xargs ionice watch".split())
_ASSIGNMENT = re.compile(r"^\w+=")
# `$(wsl ...)`, `<(wsl ...)` and backticks are not resolved by the parser.
_SUBSTITUTION = re.compile(r"(?:\$\(|`|[<>]\()\s*(?:[^\s`()]*[\\/])?wsl(?:\.exe)?(?=\s|\)|`)", re.IGNORECASE)
# Used for PowerShell, and for a command the Bash parser cannot read.
_COMMAND_POSITION = re.compile(
    r"(?:^|[;|({\n]|&&)\s*(?:&\s*)?(?:Start-Process\s+(?:-FilePath\s+)?|cmd(?:\.exe)?\s+/c\s+)?"
    r"""(?:"(?:[^"\n]*[\\/])?wsl(?:\.exe)?"|'(?:[^'\n]*[\\/])?wsl(?:\.exe)?'|(?:[^\s'";|]*[\\/])?wsl(?:\.exe)?)"""
    r"(?=\s|$|[;|)}])",
    re.IGNORECASE,
)
# PowerShell text that is data, not code. A quoted path after `&` is the program run: kept.
_PS_DATA = re.compile(
    r"""(?P<call>&\s*(?:'[^'\n]*'|"[^"\n]*"))"""
    r"""|@'.*?\n'@|@".*?\n"@|'[^']*'|"(?:`.|[^"`])*"|<#.*?#>|#[^\n]*""",
    re.DOTALL,
)


def opted_out(command: str) -> bool:
    return bool(_OPT_OUT.search(command))


def _words(tokens: list[str]) -> list[str]:
    words = [token.lstrip("(") for token in tokens]
    return [word for word in words if word and not _ASSIGNMENT.match(word)]


def _segment_runs_wsl(tokens: list[str]) -> bool:
    words = _words(tokens)
    if words and words[0] in _BEFORE_PROGRAM:
        # `timeout -s KILL 20 wsl`, `sudo -u x wsl`: their options take values, so look at every word.
        return any(_WSL.match(word) for word in words)
    return bool(words and _WSL.match(words[0]))


def runs_wsl(command: str) -> bool:
    if "wsl" not in command.lower():
        return False
    if _SUBSTITUTION.search(command):
        return True
    try:
        segments = simple_commands(command)
    except ValueError:
        return bool(_COMMAND_POSITION.search(command))
    return any(_segment_runs_wsl(segment) for segment in segments)


def is_wrapped(command: str) -> bool:
    """Only exactly what `wrap` writes, to its last line: a marker typed by hand, or
    a line added after the closing delimiter, skips nothing."""
    lines = command.rstrip().split("\n")
    header = re.compile(
        r'"[^"]*" "' + re.escape(_RUNNER) + r'" --limit \d+ --bash "\$BASH" <<\'(' + _DELIMITER + r"_*)'"
    )
    found = header.fullmatch(lines[1]) if len(lines) > 2 and lines[0] == PREFIX else None
    return bool(found) and lines[-1] == found.group(1) and found.group(1) not in lines[2:-1]


def powershell_runs_wsl(command: str) -> bool:
    if "wsl" not in command.lower():
        return False  # also keeps the patterns below off huge unrelated text
    code = _PS_DATA.sub(lambda m: m.group("call") or '""', command)
    return bool(_COMMAND_POSITION.search(code))


def limit_for(command: str, masked: bool) -> int | None:
    """Seconds before the whole tree is taken down, or None for no deadline."""
    if opted_out(command) or not (masked or runs_wsl(command)):
        return None
    return FAR_LIMIT_S


def wrap(command: str, limit: int) -> str:
    """The command travels as a quoted heredoc: readable, and nothing to escape."""
    delimiter = _DELIMITER
    while delimiter in command:
        delimiter += "_"
    python = (sys.executable or "python3").replace("\\", "/")
    return (
        f"{PREFIX}\n"
        f'"{python}" "{_RUNNER}" --limit {limit} --bash "$BASH" <<\'{delimiter}\'\n'
        f"{command}\n"
        f"{delimiter}"
    )
