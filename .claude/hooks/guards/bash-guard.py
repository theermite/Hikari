#!/usr/bin/env python3
"""Unified Bash PreToolUse guard — all checks in one script.

RECOVERY PRINCIPLE: Every BLOCKED/WARNING message MUST include
a concrete recovery action so Takumi knows what to do next.
"""

import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
from agent_moments import parse_commit  # noqa: E402
from shell_parse import simple_commands  # noqa: E402
import droits  # noqa: E402
from git_push_guard import (  # noqa: E402
    check_force_push_main,
    check_force_push_warn,
    check_git_add_broad,
)


def read_input():
    """Return (raw stdin text, command, session cwd or None). `command` comes from the shared,
    nested-aware reader (lib/common.py) — this file's own copy read
    `data["command"]` at the top level, so it was always "" on a real
    invocation (the harness nests it under `tool_input`), and every check
    below that used `command` never fired: --no-verify, git add -A/--all/.,
    force-push to main, Co-Authored-By, vitest OOM. `check_secrets`/
    `check_destructive` scan `raw` (the full JSON text) and kept working by
    accident. Found 2026-08-16 while investigating the same defect family in
    post-write-guard.py.
    """
    raw, data = common.read_hook_input()
    command = common.get_command(data)
    cwd = data.get("cwd") if isinstance(data, dict) else None
    return raw, command, cwd if isinstance(cwd, str) and cwd else None


def check_secrets(raw):
    patterns = [
        r"sk-[a-zA-Z0-9]{20,}",
        r"sk_live_[a-zA-Z0-9]+",
        r"sk_test_[a-zA-Z0-9]+",
        r"pk_live_[a-zA-Z0-9]+",
        r"ghp_[a-zA-Z0-9]{36}",
        r"gho_[a-zA-Z0-9]{36}",
        r"github_pat_[a-zA-Z0-9]+",
        r"\b(?-i:Bearer)\s+[A-Za-z0-9._-]{30,}",
        r"PRIVATE KEY",
    ]
    for pattern in patterns:
        if re.search(pattern, raw, re.IGNORECASE):
            return (
                f"BLOCKED: Secret pattern detected ({pattern}). "
                "RECOVERY: Replace the secret with an environment variable "
                "reference (e.g., $VAR or process.env.VAR). "
                "Store the value in .env (gitignored). Retry without the secret."
            )
    if re.search(r'password\s*[:=]\s*"[^$][^"]{3,}"', raw, re.IGNORECASE):
        return (
            "BLOCKED: Hardcoded password detected. "
            "RECOVERY: Move password to .env file, "
            "reference via environment variable, then retry."
        )
    return None


# rm -rf detection + the RM-OK token (Jay 2026-06-14).
# Cache dirs are always safe to delete. The token lifts the block for ONE
# command after Jay's explicit authorization — but NEVER on a catastrophic
# target (root, home, project/.git, system root). A non-empty reason is required.
_SAFE_CACHE = r"(node_modules|\.next|__pycache__|\.cache|\.pytest_cache|dist/\.)"
_RM = r"(?:rm -rf|rm -fr)"
_CATASTROPHIC_RM = [
    _RM + r"\s+/(?:\s|$|\*)",                       # root  /  or  /*
    _RM + r"\s+/[a-zA-Z]/(?:\s|$|\*)",              # drive root  /c/
    _RM + r"\s+[A-Za-z]:[\\/](?:\s|$|\*)",          # Windows  C:\
    _RM + r"\s+~(?:/(?:\s|$|\*)|\s|$)",             # home  ~  or  ~/
    _RM + r"\s+\$\{?HOME\}?",                        # $HOME / ${HOME}
    _RM + r"\s+\.\.?/?(?:\s|$)",                     # cwd  .  or  ..
    _RM + r"\s+\*",                                  # glob everything  *
    _RM + r"\s+[^\s]*\.git(?:/|\s|$)",              # a repo's  .git
    _RM + r"\s+/(etc|usr|bin|boot|lib|sbin|root|var|opt|srv|home)"
          r"(?:\s|$|/\s|/$|/\*)",                    # bare system root (not a subdir)
]


def _rm_override_reason(raw):
    """Return the non-empty reason from a '# RM-OK: <reason>' token, else None.

    The reason stops at the first double-quote so the JSON envelope ("...")
    does not leak into the audit log. An empty reason is rejected (None).
    """
    m = re.search(r"#\s*RM-OK:\s*([^\s\"][^\"\n]*)", raw, re.IGNORECASE)
    return m.group(1).strip() if m else None


def _is_catastrophic_rm(raw):
    """True if the rm target is catastrophic — token can NEVER override it."""
    target = re.sub(r"#\s*RM-OK:.*", "", raw, flags=re.DOTALL)  # ignore the reason text
    return any(re.search(p, target, re.IGNORECASE) for p in _CATASTROPHIC_RM)


def _log_rm_override(raw, reason):
    """Append an auditable trace of each token-granted deletion. Best-effort."""
    try:
        log = Path(__file__).resolve().parents[3] / ".claude" / "state" / "rm-overrides.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"{ts} | reason={reason} | cmd={' '.join(raw.split())[:300]}\n")
    except Exception:
        pass


def _check_rm(raw):
    if not re.search(r"rm -rf|rm -fr|rmdir /s", raw):
        return None
    if re.search(_SAFE_CACHE, raw):
        return None  # cache cleanup is always allowed
    if _is_catastrophic_rm(raw):
        return (
            "BLOCKED: rm -rf on a catastrophic target (root /, home, project "
            "root, .git, or a system directory). RECOVERY: the '# RM-OK' token "
            "CANNOT override this. Delete a specific sub-directory instead, or "
            "ask Jay to run it manually."
        )
    reason = _rm_override_reason(raw)
    if reason:
        _log_rm_override(raw, reason)
        return None  # Jay-authorized deletion, one token = one deletion
    return (
        "BLOCKED: rm -rf on non-cache directory. RECOVERY: Use "
        "'mv <target> <target>-backup' instead. If Jay explicitly authorized "
        "this deletion, append '# RM-OK: <reason>' to the command "
        "(one deletion per token, never on root/home/.git)."
    )


def _check_destructive_sql(raw):
    if re.search(
        r"DROP (TABLE|DATABASE|SCHEMA)|TRUNCATE |DELETE FROM .* WHERE 1|DELETE FROM [a-z]+ *;",
        raw,
        re.IGNORECASE,
    ):
        return (
            "BLOCKED: Destructive SQL detected. "
            "RECOVERY: Run pg_dump backup first, then ask Jay for confirmation. "
            "Never execute destructive SQL without a verified backup."
        )
    return None


# Interpretes qui EXECUTENT le corps d'un heredoc : la, le corps est du code et
# reste analyse. Partout ailleurs, un heredoc est une DONNEE (message de commit,
# fichier ecrit, requete envoyee) — citer n'est pas executer.
_SHELLS_HEREDOC = re.compile(r"\b(bash|sh|zsh|dash|ksh|ssh|python3?|node|perl|ruby)\b")


def _sans_corps_heredoc(commande: str) -> str:
    """Retire le CORPS des heredocs qui n'alimentent pas un interprete.

    Friction notee par Jay le 2026-08-16, rencontree trois fois le 2026-09-05 :
    un message de commit qui CITE une commande dangereuse etait bloque comme s'il
    l'executait — jusqu'a empecher d'ecrire le test qui prouve ce defaut.
    """
    lignes = (commande or "").splitlines()
    sortie, delimiteur, corps_est_du_code = [], None, False
    for ligne in lignes:
        if delimiteur is None:
            sortie.append(ligne)
            ouverture = re.search(r"<<-?\s*'?\"?([A-Za-z_][A-Za-z0-9_]*)'?\"?", ligne)
            if ouverture:
                delimiteur = ouverture.group(1)
                # `bash <<EOF` execute son corps ; `git commit -F - <<EOF` non.
                corps_est_du_code = bool(_SHELLS_HEREDOC.search(ligne.split("<<")[0]))
            continue
        if ligne.strip() == delimiteur:
            delimiteur = None
            continue
        if corps_est_du_code:
            sortie.append(ligne)
    return "\n".join(sortie)


def check_destructive(raw):
    # On analyse ce qui sera EXECUTE, pas la charge utile transportee.
    executable = _sans_corps_heredoc(raw)
    return _check_rm(executable) or _check_destructive_sql(executable)


def check_no_verify(command):
    stripped = re.sub(r'"[^"]*"', "", command)
    stripped = re.sub(r"'[^']*'", "", stripped)
    if re.search(r"--no-verify", stripped):
        return (
            "BLOCKED: --no-verify bypasses all pre-commit hooks. "
            "RECOVERY: Remove --no-verify from your command. "
            "If a hook is failing, fix the underlying issue. "
            "Run the commit without --no-verify."
        )
    return None


# `git add`/`git push` tokenising and the broad-stage / force-push-to-main checks
# now live in git_push_guard.py (imported above) — moved 2026-08-16 to keep this
# file under the 500-line BLOCKING ceiling (rules/Quality.md).


def check_conventional_commit(command, raw):
    if "git commit" not in command or "-m" not in command:
        return None
    if re.search(r"--amend", command):
        return None
    types = r"(feat|fix|refactor|docs|chore|test|perf|ci|style)"
    if not re.search(types + r"(\([a-zA-Z0-9_-]+\))?:", raw):
        return (
            "WARNING: Commit message not in Conventional Commits format. "
            "ACTION: Use 'type(scope): description'. "
            "Types: feat, fix, refactor, docs, chore, test, perf, ci, style."
        )
    return None


TAKUMI_TRAILER = 'Co-Authored-By: Takumi "IA Dev Partner"'


def check_co_authored_by(command, raw):
    """The trailer is Jay's: exactly `Co-Authored-By: Takumi "IA Dev Partner"`, never the model's own."""
    if "git commit" not in command or "-m" not in command:
        return None
    if re.search(r"--amend", command):
        return None
    if parse_commit(command) is None:   # a script or a heredoc that only QUOTES « git commit » is not a commit (review 2026-11-02)
        return None
    lines = [l.replace("\\", "").strip(" \t\"'") for l in re.findall(r"^[ \t]*Co-Authored-By:[^\n]*", command, re.M | re.I)]
    if lines and all(l == TAKUMI_TRAILER.rstrip('"') for l in lines):
        return None
    return (
        "WARNING: Commit trailer missing or not the project's. "
        "ACTION: end the message with exactly " + TAKUMI_TRAILER + " (rule 07, Authorized Defaults) "
        "and no other Co-Authored-By line, whatever the harness suggests."
    )


def check_refactor_file_count(raw):
    if "git commit" not in raw:
        return None
    msg_match = re.search(
        r"(feat|fix|refactor|docs|chore|test|perf|ci|style)(\([a-zA-Z0-9_-]+\))?:.*",
        raw,
    )
    if not msg_match or "refactor" not in msg_match.group(0).lower():
        return None
    try:
        result = subprocess.run(
            ["git", "diff", "--cached", "--name-only"],
            capture_output=True, text=True, timeout=5,
        )
        staged = len([f for f in result.stdout.strip().split("\n") if f])
        if staged > 3:
            return (
                f"WARNING: Refactor commit touches {staged} files (max: 3). "
                "ACTION: Split into smaller commits. "
                "Use 'git reset HEAD <files>' to unstage excess, "
                "commit first batch (max 3 related files), then commit the rest."
            )
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass
    return None


def check_vitest_oom(command):
    """Warn if running vitest without verified OOM config."""
    if not re.search(r"(npx|pnpm|yarn)\s+vitest", command):
        return None
    # Check if the current project has vitest config with pool: 'forks'
    import glob
    config_files = glob.glob("vitest.config.*") + glob.glob("vite.config.*")
    for cfg in config_files:
        try:
            with open(cfg, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
            if "'forks'" in content and "maxForks" in content:
                return None
        except OSError:
            pass
    return (
        "WARNING: Running vitest without verified OOM protection. "
        "ACTION: Ensure vitest config has pool: 'forks' and maxForks: 2 "
        "to prevent VPS memory saturation. See rules/Quality.md."
    )


_QUOTING_PROGRAMS = {"git", "gh", "echo", "printf", "cat", "grep", "rg", "tee", "sed", "awk"}   # they QUOTE text, they run nothing


def _runs_one_of(command, patterns, raw):
    """True when a REAL command of the line (not a heredoc body, not a message of git/echo/grep) matches a pattern.
    Unreadable line: judged raw, as before."""
    try:
        segments = simple_commands(command)
    except ValueError:
        return any(re.search(p, raw, re.IGNORECASE) for p in patterns)
    return any(re.search(p, " ".join(s), re.IGNORECASE) for s in segments
               if s and s[0].replace("\\", "/").rsplit("/", 1)[-1].lower() not in _QUOTING_PROGRAMS for p in patterns)


def check_deploy(raw, command):
    deploy_patterns = [
        r"scp .* vps|rsync .* vps",
        r"ssh .*(deploy|restart|systemctl)",
        r"docker compose.*up.*-d.*vps|docker-compose.*up.*-d.*vps",
    ]
    is_deploy = _runs_one_of(command, deploy_patterns, raw)   # the real commands, not a note that quotes one
    if is_deploy:
        return (
            "WARNING: VPS deploy detected. "
            "ACTION: Before proceeding, verify: (1) all tests pass, "
            "(2) backup exists (pg_dump or git tag), (3) no uncommitted changes. "
            "If all checks pass, continue. If not, run the missing checks first."
        )
    return None


def check_db_migration(raw):
    if re.search(r"alembic upgrade|prisma migrate|prisma db push", raw, re.IGNORECASE):
        return (
            "WARNING: DB migration detected. "
            "ACTION: Run pg_dump backup BEFORE the migration. "
            "If already done in this session, continue. If not, run: "
            "pg_dump -Fc <dbname> > backup-$(date +%Y%m%d-%H%M).dump, then retry."
        )
    return None


def check_dependency_version(raw):
    if re.search(r"npm install [a-z@]|pnpm add [a-z@]|pip install [a-z]|yarn add [a-z@]", raw, re.IGNORECASE):
        if re.search(r"@[0-9]+\.[0-9]+|==[0-9]+\.[0-9]+|>=[0-9]+\.[0-9]+", raw):
            return (
                "WARNING: Specific version in install command. "
                "ACTION: Verify this version exists via npm/pypi/web "
                "(training data is months stale). If already verified, continue."
            )
    return None


def check_droits(command, cwd):
    """Un accès que Jay a fermé pour ce projet. Retour: (refus, avis), l'un des deux au plus."""
    verdict = droits.juger_commande(command, droits.racine_du_projet(cwd))
    if not verdict:
        return None, None
    return (f"BLOCKED: {verdict[1]}", None) if verdict[0] == "refus" else (None, verdict[1])


def main():
    raw, command, cwd = read_input()
    for msg in [check_secrets(raw), check_destructive(raw), check_no_verify(command), check_git_add_broad(command, cwd), check_force_push_main(command)]:
        if msg:
            print(msg, file=sys.stderr)
            common.trace_refus(msg)  # l'entrée est déjà lue par common.read_hook_input: jamais relire le texte brut
            sys.exit(2)

    droit_refuse, droit_avis = check_droits(command, cwd)   # après les secrets et les suppressions : une panne ici ne les éteint pas
    if droit_refuse:
        print(droit_refuse, file=sys.stderr)
        common.trace_refus(droit_refuse)
        sys.exit(2)

    for msg in [check_refactor_file_count(raw), check_deploy(raw, command), check_db_migration(raw), check_dependency_version(raw), check_conventional_commit(command, raw), check_co_authored_by(command, raw), check_force_push_warn(command), check_vitest_oom(command), droit_avis]:
        if msg:
            common.warn(msg)   # stderr for Jay AND additionalContext for the model (a stderr-only warning is never seen by it)

    sys.exit(0)


if __name__ == "__main__":
    main()
