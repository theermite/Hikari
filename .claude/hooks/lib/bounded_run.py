"""Run a shell script with a deadline that takes the WHOLE process tree down.

Why (2026-11-29): dozens of `wsl.exe` and their pipe ends stayed alive for days.
A tool timeout does not kill a command (it moves it to the background), and on
Windows the Bash tool puts its processes in no kill-on-close job
(anthropics/claude-code#62659). `timeout(1)` from Git Bash only reaches the
process it started, not the grandchildren of a native program.

Windows: a Job Object (learn.microsoft.com, Job Objects). Children join it by
default and cannot leave it; KILL_ON_JOB_CLOSE also takes them down if this
supervisor is itself killed. Elsewhere: a process group.

A command that returns in time is left as it was: what it deliberately kept
running in the background survives.

CLI (script on stdin): python bounded_run.py --limit SECONDS --bash PATH
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys

TIMED_OUT = 124  # same exit code as timeout(1)

# The child waits for its script on stdin, so nothing can be started before the
# child is inside the job.
_BOOTSTRAP = 'IFS= read -r -d "" script; eval "$script"'


def _note(message: str) -> None:
    print(f"[LIMITE] {message}", file=sys.stderr, flush=True)


class _WindowsTree:
    _KILL_ON_JOB_CLOSE = 0x2000
    _EXTENDED_LIMIT_INFORMATION = 9

    def __init__(self, proc: subprocess.Popen) -> None:
        import ctypes
        from ctypes import wintypes

        self._ctypes = ctypes
        self._kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel.CreateJobObjectW.restype = wintypes.HANDLE
        self._kernel.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
        self._kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
        self._kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        self._kernel.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        self._job = self._kernel.CreateJobObjectW(None, None)
        if not self._job or not self._set_flags(self._KILL_ON_JOB_CLOSE):
            raise OSError(ctypes.get_last_error(), "job object unavailable")
        if not self._kernel.AssignProcessToJobObject(self._job, int(proc._handle)):
            raise OSError(ctypes.get_last_error(), "cannot assign the process to the job")

    def _set_flags(self, flags: int) -> bool:
        ctypes = self._ctypes
        # JOBOBJECT_EXTENDED_LIMIT_INFORMATION as raw bytes: 144 bytes on 64-bit,
        # 112 on 32-bit, LimitFlags at offset 16 in both.
        info = ctypes.create_string_buffer(144 if ctypes.sizeof(ctypes.c_void_p) == 8 else 112)
        ctypes.c_uint32.from_buffer(info, 16).value = flags
        return bool(self._kernel.SetInformationJobObject(
            self._job, self._EXTENDED_LIMIT_INFORMATION, info, len(info)))

    def kill(self) -> None:
        if not self._kernel.TerminateJobObject(self._job, TIMED_OUT):
            _note(f"arret du job refuse (erreur {self._ctypes.get_last_error()}) : verifie les processus.")

    def release(self) -> None:
        if not self._set_flags(0):
            _note("limite du job non levee : ce qui tournait en arriere-plan s'arrete avec la commande.")


class _PosixTree:
    def __init__(self, proc: subprocess.Popen) -> None:
        self._group = proc.pid
        for signum in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            signal.signal(signum, self._on_signal)

    def _on_signal(self, signum, _frame) -> None:
        self.kill()
        sys.exit(128 + signum)

    def kill(self) -> None:
        try:
            os.killpg(self._group, signal.SIGKILL)
        except ProcessLookupError:
            _note("le groupe de processus etait deja termine.")

    def release(self) -> None:
        """Nothing to undo: a process group has no kill-on-close."""


class _SingleProcess:
    """Fallback when no job can be made: said on stderr, never silent."""

    def __init__(self, proc: subprocess.Popen) -> None:
        self._proc = proc

    def kill(self) -> None:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(self._proc.pid)], capture_output=True, timeout=20)

    def release(self) -> None:
        """Nothing to undo: no job was made."""


def _tree_for(proc: subprocess.Popen):
    if os.name != "nt":
        return _PosixTree(proc)
    try:
        return _WindowsTree(proc)
    except OSError as exc:
        _note(f"job object indisponible ({exc}) : arret de repli, moins sur.")
        return _SingleProcess(proc)


def _resolve_bash(bash: str) -> str:
    """The caller passes its own bash. A bare `bash` on Windows would be the WSL one."""
    if os.path.exists(bash) or os.path.exists(bash + ".exe"):
        return bash
    git_bash = shutil.which("bash", path=r"C:\Program Files\Git\usr\bin") if os.name == "nt" else None
    return git_bash or shutil.which("bash") or bash


def _send(proc: subprocess.Popen, script: bytes) -> None:
    try:
        proc.stdin.write(script)
        proc.stdin.close()
    except OSError as exc:  # the child is already gone; its exit code says why
        _note(f"le shell n'a pas lu la commande ({exc}).")


def run(script: bytes, limit: float, bash: str) -> int:
    proc = subprocess.Popen(
        [_resolve_bash(bash), "-c", _BOOTSTRAP], stdin=subprocess.PIPE,
        start_new_session=os.name != "nt",
    )
    tree = _tree_for(proc)
    _send(proc, script)
    try:
        code = proc.wait(timeout=limit)
    except subprocess.TimeoutExpired:
        _note(
            f"commande arretee apres {limit:g} s, tout son arbre de processus avec elle : elle ne rendait "
            "pas la main (WSL bloque ?). Si le travail est vraiment plus long, ajoute "
            "`# SANS-LIMITE: <raison>` a la commande."
        )
        tree.kill()
        return TIMED_OUT
    tree.release()
    return code


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=float, required=True)
    parser.add_argument("--bash", default="bash")
    args = parser.parse_args()
    sys.exit(run(sys.stdin.buffer.read(), args.limit, args.bash))


if __name__ == "__main__":
    main()
