"""Le fichier de droits d'un projet : écrit une fois, validé par Jay, appliqué par le code (carte de la méthode, 2026-11-19)."""

# PAR-DEPOT
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOOKS / "lib"))

import droits  # noqa: E402


@pytest.fixture
def projet(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".claude").mkdir()
    return tmp_path


def _ecrire(projet: Path, valide: str | None = "2026-12-25", **acces: str) -> None:
    contenu = {"version": 1, "valide_par_jay": valide, "acces": acces}
    (projet / ".claude/droits.json").write_text(json.dumps(contenu), encoding="utf-8")


def _lancer(garde: str, projet: Path, outil: str, entree: dict) -> subprocess.CompletedProcess:
    data = {"tool_name": outil, "tool_input": entree, "cwd": str(projet), "session_id": f"droits-{projet.name}"}
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(projet), "PYTHONUTF8": "1"}
    return subprocess.run([sys.executable, str(HOOKS / "guards" / garde)], input=json.dumps(data), text=True, encoding="utf-8",
                          capture_output=True, env=env, cwd=projet, timeout=60)


@pytest.mark.parametrize("outil,acces", [
    ("mcp__stripe__create_refund", "paiement"), ("mcp__konstelo-mail__mail_send", "courriel"),
    ("mcp__konstelo-mailing__mailing_brevo_send", "diffusion"), ("mcp__konstelo-ovh__ovhcloud_dns", "domaines"),
    ("mcp__konstelo-telegram__telegram_send", "telegram"), ("mcp__konstelo-twitch__twitch_chat", "twitch"),
    ("mcp__shinkofa-web__web_search", None), ("mcp__stripes__x", None), ("Read", None),
])
def test_should_name_the_access_a_tool_uses(outil, acces):
    assert droits.acces_de_l_outil(outil) == acces


@pytest.mark.parametrize("commande,attendu", [
    ("ssh vps 'docker ps'", {"serveur"}), ("timeout 20 ssh -o BatchMode=yes vps uptime", {"serveur"}),
    ("cd x && scp a vps:/tmp/", {"serveur"}), ("FOO=1 rsync -a a vps:b", {"serveur"}), ("ssh.exe vps ls", {"serveur"}),
    ("curl -s https://api.stripe.com/v1/refunds", {"paiement"}), ("stripe listen", {"paiement"}),
    ("curl https://api.telegram.org/botX/sendMessage", {"telegram"}),
    ("echo 'ssh vps'", set()), ("git commit -m 'ssh et stripe'", set()), ("grep api.stripe.com src/a.ts", set()),
    ("ls ~/.ssh", set()), ("echo 'non fermé", set()),
    # Formes courantes que la première version ne voyait pas (relecture du 2026-12-25)
    ("x=$(ssh vps uptime); echo $x", {"serveur"}), ('for c in a b; do ssh vps "docker restart $c"; done', {"serveur"}),
    ("(ssh vps uptime)", {"serveur"}), ("if ssh vps true; then echo a; fi", {"serveur"}), ("! ssh vps true", {"serveur"}),
    ('ssh vps "cd /app\necho \\"ok\\""', {"serveur"}), ('ssh vps "cd /app\necho $(date)"', {"serveur"}),
    ('echo "charge : $(ssh vps uptime)"', {"serveur"}), ("echo `ssh vps uptime`", {"serveur"}), ("wsl ssh vps ls", {"serveur"}),
    ('eval "ssh vps ls"', {"serveur"}), ("echo a | xargs ssh vps", {"serveur"}), ("timeout -s KILL 20 ssh vps ls", {"serveur"}),
    ("timeout 1.5 ssh vps ls", {"serveur"}), ("sudo -u jay ssh vps ls", {"serveur"}), ("npx stripe listen", {"paiement"}),
    ('powershell -c "ssh vps ls"', {"serveur"}), ('bash -c "a && ssh vps ls"', {"serveur"}), ("bash <<E\nssh vps ls\nE", {"serveur"}),
    ("cat <<E\n$(ssh vps ls)\nE", {"serveur"}), ("cat a | ssh vps 'cat > b'", {"serveur"}), ('ssh vps "stripe listen"', {"serveur", "paiement"}),
    ("$r = ssh vps uptime", {"serveur"}), ("if ($true) { ssh vps uptime }", {"serveur"}), ("$r=ssh vps uptime", {"serveur"}),
    ("$r = Invoke-RestMethod https://api.stripe.com/v1/refunds", {"paiement"}), ('curl "https://api.stripe.com/v1?a=1&b=2"', {"paiement"}),
    ("irm -Uri 'https://api.stripe.com/v1'", {"paiement"}), ('cd "C:\\x\\"; ssh vps ls', {"serveur"}), ("rsync -a a ${H}:/b", {"serveur"}),
    ("ssh \\\n  vps ls", {"serveur"}), ("echo $((1<<A)); ssh vps ls\nssh vps", {"serveur"}), ('ssh "$H" "ls"', {"serveur"}),
    ('curl -H "x: $(date)" https://api.stripe.com/v1', {"paiement"}), ('ssh "vps"', {"serveur"}), ("< /dev/null ssh vps ls", {"serveur"}),
    # Seconde relecture du 2026-12-25
    ('f=(a b); echo ${#f[@]}; ssh vps "ls"', {"serveur"}), ('[ ${#f[@]} -gt 0 ] && scp "${f[@]}" vps:/tmp/', {"serveur"}),
    ('timeout "$T" ssh vps ls', {"serveur"}), ('timeout "${T:-280}" ssh vps ls', {"serveur"}), ("cmd /c ssh vps ls", {"serveur"}),
    ("ssh vps ssh -T git@github.com", {"serveur"}), ("2>/dev/null ssh vps ls", {"serveur"}), ("setsid ssh vps ls", {"serveur"}),
    ("powershell -NoProfile -Command ssh vps ls", {"serveur"}), ("ssh `\n  vps ls", {"serveur"}), ("ssh -i k -p 22 vps ls", {"serveur"}),
    ("python.exe x/bounded_run.py --bash \"$B\" <<'E'\nssh vps ls\nE", {"serveur"}),
    ("ssh -i k -T git@github.com", set()), ("ssh -T github.com", set()), ("ssh -G vps", set()), ("ssh -Q cipher", set()),
    # Ce qui cite, vérifie ou reste sur le poste
    ("rsync -a a/ b/", set()), ("scp C:/a C:/b", set()), ("command -v ssh", set()), ("which ssh", set()), ("ssh -V 2>&1", set()), ("ssh -V", set()),
    ("ssh -T git@github.com", set()), ("rsync --version", set()), ('curl -d "see api.stripe.com" http://localhost', set()),
    ("cat > n.md <<'E'\nssh vps ls\n$(ssh vps)\nE", set()), ("cat > n.md <<E\nssh vps ls\nE", set()), ("# ssh vps ls\nls", set()),
    ("git -c core.sshCommand='ssh -v' fetch", set()), ("GIT_SSH_COMMAND='ssh -v' git fetch", set()), ("sudo apt install ssh", set()),
    ("grep -n 'a; ssh vps' f", set()), ("python x.py ssh vps", set()), ("echo a \\; ssh", set()), ("", set()),
])
def test_should_read_what_a_command_does_not_what_it_says(commande, attendu):
    assert droits.acces_de_la_commande(commande) == attendu


def test_should_read_a_large_command_quickly():
    import time
    debut = time.perf_counter()
    assert droits.acces_de_la_commande("cat > a <<'E'\n" + "x 'y' \"z\"\n" * 9000 + "E\nssh vps ls") == {"serveur"}
    assert droits.acces_de_la_commande("echo '" + "a b\n" * 20000) == set()
    assert droits.acces_de_la_commande("echo " + "a 'b' " * 9000) == set()
    assert time.perf_counter() - debut < 5


def test_should_refuse_a_command_too_nested_to_read_but_only_where_rights_exist(projet):
    tordue = {"command": 'echo "$(' * 400 + "ls" + ')"' * 400}
    assert _lancer("bash-guard.py", projet, "Bash", tordue).returncode == 0
    _ecrire(projet, serveur="non")
    r = _lancer("bash-guard.py", projet, "Bash", tordue)
    assert r.returncode == 2 and "imbriquée" in r.stderr


def test_should_refuse_a_tool_jay_ruled_out(projet):
    _ecrire(projet, paiement="non")
    r = _lancer("droits-projet.py", projet, "mcp__stripe__create_refund", {})
    assert r.returncode == 2 and "paiement" in r.stderr and "droits.json" in r.stderr


def test_should_refuse_a_command_jay_ruled_out(projet):
    _ecrire(projet, serveur="non")
    assert _lancer("bash-guard.py", projet, "Bash", {"command": "ssh vps uptime"}).returncode == 2
    assert _lancer("droits-projet.py", projet, "PowerShell", {"command": "ssh vps uptime"}).returncode == 2


@pytest.mark.parametrize("acces", [{"paiement": "oui"}, {}, {"serveur": "non"}])
def test_should_let_through_what_is_allowed_or_not_mentioned(projet, acces):
    _ecrire(projet, **acces)
    assert _lancer("droits-projet.py", projet, "mcp__stripe__list", {}).returncode == 0


def test_should_do_nothing_without_a_rights_file(projet):
    r = _lancer("droits-projet.py", projet, "mcp__stripe__list", {})
    assert (r.returncode, r.stdout, r.stderr) == (0, "", "")


def test_should_only_warn_until_jay_has_validated(projet):
    _ecrire(projet, valide=None, paiement="non")
    r = _lancer("droits-projet.py", projet, "mcp__stripe__list", {})
    assert r.returncode == 0 and "pas encore validé" in r.stdout + r.stderr


@pytest.mark.parametrize("texte", ["{", "[]", '{"acces": []}', '{"valide_par_jay": "2026-12-25", "acces": {"paiement": "peut-être"}}',
                                   '{"valide_par_jay": "2026-12-25", "acces": {"paiment": "non"}}'])
def test_should_refuse_listed_accesses_when_the_file_cannot_be_trusted(projet, texte):
    """Une faute de frappe ne doit pas ouvrir en silence un accès que Jay a fermé."""
    (projet / ".claude/droits.json").write_text(texte, encoding="utf-8")
    r = _lancer("droits-projet.py", projet, "mcp__stripe__list", {})
    assert r.returncode == 2 and "illisible" in r.stderr
    assert _lancer("bash-guard.py", projet, "Bash", {"command": "git status"}).returncode == 0


def test_should_say_when_the_validated_file_is_being_changed(projet):
    _ecrire(projet, paiement="non")
    cible = {"file_path": str(projet / ".claude/droits.json"), "content": "{}"}
    r = _lancer("droits-projet.py", projet, "Write", cible)
    assert r.returncode == 0 and "Jay" in r.stdout + r.stderr


def test_should_offer_a_draft_that_names_every_access():
    brouillon = droits.brouillon()
    assert set(brouillon["acces"]) == set(droits.ACCES) and brouillon["valide_par_jay"] is None


def test_should_be_wired_on_every_tool_it_judges():
    import re
    reglages = json.loads((HOOKS.parent / "settings.json").read_text(encoding="utf-8"))
    motifs = [b["matcher"] for b in reglages["hooks"]["PreToolUse"] if any("droits-projet.py" in h["command"] for h in b["hooks"])]
    for outil in ["mcp__stripe__x", "mcp__konstelo-mail__x", "mcp__konstelo-ovh__x", "mcp__konstelo-twitch__x", "PowerShell", "Write", "Edit"]:
        assert any(re.fullmatch(m, outil) for m in motifs), outil
