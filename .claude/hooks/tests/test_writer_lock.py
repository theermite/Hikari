"""Un seul écrivain par dépôt: deux séances qui écrivent dans le même dépôt se voient.

Doctrine § 4: « trois collisions réelles entre sessions, faute de règle ». Le verrou est un battement
de cœur, pas une serrure: une séance qui écrit laisse son identité; une autre qui arrive est avertie,
et bloquée seulement sur les gestes qui touchent à l'état partagé (commit, branche, fusion, poussée).
Jay travaille volontairement sur plusieurs séances à la fois: bloquer toute écriture serait une faute.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RACINE / ".claude/hooks/lib"))

import writer_lock  # noqa: E402

GARDE = RACINE / ".claude/hooks/guards/writer-lock.py"


def _notes(copie: Path) -> Path:
    return writer_lock.lieu_des_notes(copie) / ".claude" / "state" / "writer-lock.json"


@pytest.fixture()
def depot(tmp_path):
    (tmp_path / ".git").mkdir()
    return tmp_path


def test_nobody_else_is_writing_when_the_repository_is_quiet(depot):
    assert writer_lock.autre_ecrivain(depot, "A", maintenant=1000.0) is None


def test_a_second_session_sees_the_first_one_who_wrote(depot):
    writer_lock.battre(depot, "A", maintenant=1000.0)
    autre = writer_lock.autre_ecrivain(depot, "B", maintenant=1060.0)
    assert (autre["session"], autre["il_y_a_s"], autre["certain"]) == ("A", 60, True)


def test_a_session_never_sees_itself(depot):
    writer_lock.battre(depot, "A", maintenant=1000.0)
    assert writer_lock.autre_ecrivain(depot, "A", maintenant=1010.0) is None


def test_a_writer_silent_for_five_minutes_is_gone(depot):
    writer_lock.battre(depot, "A", maintenant=1000.0)
    assert writer_lock.autre_ecrivain(depot, "B", maintenant=1000.0 + writer_lock.TTL_S + 1) is None


def test_the_heartbeat_is_not_rewritten_on_every_call(depot):
    writer_lock.battre(depot, "A", maintenant=1000.0)
    ecrit = writer_lock.battre(depot, "A", maintenant=1005.0)
    assert ecrit is False
    assert writer_lock.battre(depot, "A", maintenant=1000.0 + writer_lock.HEARTBEAT_S + 1) is True


def test_both_sessions_stay_known_when_they_alternate(depot):
    writer_lock.battre(depot, "A", maintenant=1000.0)
    writer_lock.battre(depot, "B", maintenant=1040.0)
    assert writer_lock.autre_ecrivain(depot, "A", maintenant=1050.0)["session"] == "B"
    assert writer_lock.autre_ecrivain(depot, "B", maintenant=1050.0)["session"] == "A"


@pytest.mark.parametrize("commande,partage", [
    ("git commit -m x", True), ("git push", True), ("git checkout -b autre", True),
    ("git rebase main", True), ("git merge feature", True), ("git reset --hard HEAD", True),
    ("git stash", True), ("python scripts/propagate-methodology.py --apply Kobo", True),
    ("git status", False), ("pytest -q", False), ("ls", False), ("git add -- a.txt", False),
])
def test_only_gestures_touching_shared_state_are_blocked(commande, partage):
    assert writer_lock.touche_etat_partage(commande) is partage


def test_a_message_quoting_git_commit_does_not_touch_shared_state():
    assert writer_lock.touche_etat_partage('echo "puis git commit plus tard"') is False


def test_the_token_writer_ok_lets_jay_authorise_the_gesture():
    assert writer_lock.autorise_par_jay("git commit -m x # WRITER-OK: l'autre séance est la mienne")
    assert not writer_lock.autorise_par_jay("git commit -m x # WRITER-OK:")
    assert not writer_lock.autorise_par_jay("git commit -m x")


# --- le vrai garde-fou -------------------------------------------------------------------------

def _lancer(depot: Path, session: str, outil: str, entree: dict):
    charge = {"tool_name": outil, "tool_input": entree, "session_id": session, "transcript_path": ""}
    return subprocess.run([sys.executable, str(GARDE)], input=json.dumps(charge), capture_output=True,
                          text=True, cwd=depot, encoding="utf-8")


def test_the_second_session_is_warned_on_a_plain_write_but_not_blocked(depot):
    assert _lancer(depot, "A", "Write", {"file_path": str(depot / "a.txt"), "content": "x"}).returncode == 0
    r = _lancer(depot, "B", "Write", {"file_path": str(depot / "b.txt"), "content": "x"})
    assert r.returncode == 0
    assert "ÉCRIVAIN" in r.stderr


def test_the_second_session_is_blocked_on_a_commit_with_two_ways_out(depot):
    _lancer(depot, "A", "Write", {"file_path": str(depot / "a.txt"), "content": "x"})
    r = _lancer(depot, "B", "Bash", {"command": "git commit -m x"})
    assert r.returncode == 2
    assert "RECOVERY" in r.stderr and "worktree" in r.stderr and "WRITER-OK" in r.stderr


def test_the_authorised_commit_goes_through(depot):
    _lancer(depot, "A", "Write", {"file_path": str(depot / "a.txt"), "content": "x"})
    r = _lancer(depot, "B", "Bash", {"command": "git commit -m x # WRITER-OK: même chantier, deux fenêtres"})
    assert r.returncode == 0


def test_a_lone_session_is_never_bothered(depot):
    for outil, entree in [("Write", {"file_path": str(depot / "a.txt"), "content": "x"}),
                          ("Bash", {"command": "git commit -m x"})]:
        r = _lancer(depot, "SOLO", outil, entree)
        assert r.returncode == 0 and r.stderr == ""


def test_reading_commands_neither_register_nor_trigger(depot):
    _lancer(depot, "A", "Write", {"file_path": str(depot / "a.txt"), "content": "x"})
    r = _lancer(depot, "B", "Bash", {"command": "git status"})
    assert r.returncode == 0 and r.stderr == ""


def test_a_payload_without_session_passes(depot):
    charge = json.dumps({"tool_name": "Write", "tool_input": {"file_path": "a.txt"}})
    r = subprocess.run([sys.executable, str(GARDE)], input=charge, capture_output=True, text=True, cwd=depot)
    assert r.returncode == 0


# --- relecture indépendante du 2026-10-26 (constat 5, rejoué avant d'agir) -----------------------------
# 1. `battre()` était appelé AVANT le refus: une séance refusée devenait écrivain et refusait l'autre à son
#    tour (blocage mutuel). 2. Une séance vidée ou redémarrée change d'identifiant: son ancienne identité
#    bloquait un quart d'heure. La vivacité se lit désormais sur le journal de l'autre séance.

def test_a_refused_session_does_not_become_a_writer(depot):
    _lancer(depot, "A", "Write", {"file_path": str(depot / "a.txt"), "content": "x"})
    assert _lancer(depot, "B", "Bash", {"command": "git commit -m x"}).returncode == 2
    assert _lancer(depot, "A", "Bash", {"command": "git commit -m x"}).returncode == 0


def _journal(depot: Path, mtime: float) -> str:
    import os
    j = depot / "journal.jsonl"
    j.write_text("{}", encoding="utf-8")
    os.utime(j, (mtime, mtime))
    return str(j)


def test_a_writer_whose_journal_keeps_moving_is_alive_without_a_new_beat(depot):
    writer_lock.battre(depot, "A", maintenant=1000.0, journal=_journal(depot, 1350.0))
    assert writer_lock.autre_ecrivain(depot, "B", maintenant=1400.0)["session"] == "A"


def test_a_writer_whose_journal_stopped_is_gone_after_five_minutes(depot):
    writer_lock.battre(depot, "A", maintenant=1000.0, journal=_journal(depot, 1000.0))
    assert writer_lock.autre_ecrivain(depot, "B", maintenant=1000.0 + writer_lock.TTL_S + 1) is None


def test_the_old_state_format_is_still_read(depot):
    from session_state import write_state
    write_state("writer-lock", {"ecrivains": {"A": 1000.0}}, repo_root=writer_lock.lieu_des_notes(depot))
    autre = writer_lock.autre_ecrivain(depot, "B", maintenant=1030.0)
    assert (autre["session"], autre["il_y_a_s"], autre["certain"]) == ("A", 30, True)   # l'ancien format compte comme certain


def test_r3_the_authorisation_is_a_trailing_comment_not_a_word_in_a_message():
    # relecture n° 3 (2026-10-26): la famille « lire le texte, pas l'acte » revenait par la porte de sortie
    assert not writer_lock.autorise_par_jay('git commit -m "docs: le marqueur # WRITER-OK: raison"')
    assert not writer_lock.autorise_par_jay("git commit -m x -m 'voir # WRITER-OK: y'")
    assert not writer_lock.autorise_par_jay("echo '# WRITER-OK: z' && git push --force")
    assert writer_lock.autorise_par_jay("git commit -m x  # WRITER-OK: même chantier")


def test_r3_two_sessions_that_only_ran_tests_never_block_each_other(depot):
    _lancer(depot, "A", "Bash", {"command": "pytest -q"})
    _lancer(depot, "B", "Bash", {"command": "pnpm test"})
    assert _lancer(depot, "A", "Bash", {"command": "git commit -m x"}).returncode == 0   # B n'a fait que tester
    assert _lancer(depot, "B", "Bash", {"command": "pnpm test"}).returncode == 0          # et B continue de tester
    assert _lancer(depot, "B", "Bash", {"command": "git commit -m x"}).returncode == 2    # A, lui, a commité: écrivain


# --- relecture n° 5 (2026-10-26): une écriture CERTAINE peut bloquer; une écriture POSSIBLE avertit seulement ---

def test_r5_a_possible_writer_warns_but_never_blocks_the_other_session(depot):
    _lancer(depot, "A", "Bash", {"command": "python scripts/build_site.py"})        # inconnu: écrit peut-être
    r = _lancer(depot, "B", "Bash", {"command": "git commit -m x"})
    assert r.returncode == 0 and "peut-être" in r.stderr


def test_r5_a_certain_writer_still_blocks_the_commit_of_the_other(depot):
    _lancer(depot, "A", "Bash", {"command": "pnpm add react"})
    assert _lancer(depot, "B", "Bash", {"command": "git commit -m x"}).returncode == 2


def test_r5_a_session_never_loses_its_certain_status_by_running_something_unknown(depot):
    _lancer(depot, "A", "Write", {"file_path": str(depot / "a.txt"), "content": "x"})
    _lancer(depot, "A", "Bash", {"command": "make"})
    assert _lancer(depot, "B", "Bash", {"command": "git commit -m x"}).returncode == 2


def test_r5_a_session_that_becomes_certain_is_noted_at_once(depot):
    _lancer(depot, "A", "Bash", {"command": "make"})
    _lancer(depot, "A", "Bash", {"command": "echo x > f.txt"})                      # moins de 30 s plus tard
    assert _lancer(depot, "B", "Bash", {"command": "git commit -m x"}).returncode == 2


def test_r6_a_certain_writer_stays_certain_after_a_later_beat_with_an_unknown_command(depot):
    # relecture n° 6: le test d'avant restait dans la fenêtre de 30 s, la ligne de non-rétrogradation ne s'exécutait pas
    writer_lock.battre(depot, "A", maintenant=1000.0, certain=True)
    assert writer_lock.battre(depot, "A", maintenant=1000.0 + writer_lock.HEARTBEAT_S + 5, certain=False) is True
    assert writer_lock.autre_ecrivain(depot, "B", maintenant=1050.0)["certain"] is True


def test_r6_a_possible_writer_becomes_certain_at_once_even_inside_the_beat_window(depot):
    writer_lock.battre(depot, "A", maintenant=1000.0, certain=False)
    assert writer_lock.battre(depot, "A", maintenant=1003.0, certain=True) is True
    assert writer_lock.autre_ecrivain(depot, "B", maintenant=1010.0)["certain"] is True


def test_r7_a_session_writing_only_outside_the_repository_never_blocks_the_other(depot):
    hors = depot.parent / "bloc-notes-hors-depot" / "x.txt"
    _lancer(depot, "A", "Write", {"file_path": str(hors), "content": "x"})
    _lancer(depot, "A", "Bash", {"command": "pytest -q > /tmp/out.txt"})
    assert _lancer(depot, "B", "Bash", {"command": "git commit -m x"}).returncode == 0


def test_r7_a_write_inside_the_repository_still_blocks(depot):
    _lancer(depot, "A", "Write", {"file_path": str(depot / "a.txt"), "content": "x"})
    assert _lancer(depot, "B", "Bash", {"command": "git commit -m x"}).returncode == 2


def test_r8_committing_in_the_neighbouring_repository_neither_blocks_nor_is_blocked(depot):
    _lancer(depot, "A", "Bash", {"command": "git -C ../Shinzo commit -m x"})
    assert _lancer(depot, "B", "Bash", {"command": "git commit -m y"}).returncode == 0     # A n'a rien écrit ici
    _lancer(depot, "C", "Write", {"file_path": str(depot / "a.txt"), "content": "x"})
    sans_ici = _lancer(depot, "D", "Bash", {"command": "cd ../Shinzo && git add -- a && git commit -m z"})
    assert sans_ici.returncode == 0                                                         # D ne touche pas ce dépôt


# --- Shinzo exempté (Jay, 2026-11-02) : le dépôt de notes écrit par toutes les séances et par un hook de mémoire ---

@pytest.fixture()
def shinzo(tmp_path):
    racine = tmp_path / "Shinzo"
    racine.mkdir()
    (racine / ".git").mkdir()
    return racine


def test_shinzo_never_reports_another_writer(shinzo):
    writer_lock.battre(shinzo, "A", maintenant=1000.0)
    assert writer_lock.autre_ecrivain(shinzo, "B", maintenant=1060.0) is None


def test_the_exemption_is_by_repository_name_not_by_substring(tmp_path):
    for nom in ("Shinzo-copie", "MonShinzo", "shinzo-test"):
        racine = tmp_path / nom
        racine.mkdir()
        (racine / ".git").mkdir()
        writer_lock.battre(racine, "A", maintenant=1000.0)
        assert writer_lock.autre_ecrivain(racine, "B", maintenant=1060.0) is not None, nom


def test_a_commit_in_shinzo_is_never_blocked_by_another_session(shinzo):
    _lancer(shinzo, "A", "Write", {"file_path": str(shinzo / "a.md"), "content": "x"})
    r = _lancer(shinzo, "B", "Bash", {"command": "git commit -m x"})
    assert r.returncode == 0
    assert "ÉCRIVAIN" not in r.stderr


def test_only_shinzo_is_exempt_other_known_repositories_keep_the_rule(tmp_path):
    assert writer_lock.DEPOTS_EXEMPTES == {"Shinzo"}
    for nom in ("Takumi", "Kata", "Kobo", "Eichi-Shinkofa"):
        racine = tmp_path / nom
        racine.mkdir()
        (racine / ".git").mkdir()
        writer_lock.battre(racine, "A", maintenant=1000.0)
        assert writer_lock.autre_ecrivain(racine, "B", maintenant=1060.0) is not None, nom


def test_shinzo_exemption_removes_the_refusal_but_the_heartbeat_is_still_written(shinzo):
    r = _lancer(shinzo, "A", "Write", {"file_path": str(shinzo / "a.md"), "content": "x"})
    assert r.returncode == 0
    assert _notes(shinzo).exists()


# --- une copie de travail rangée DANS le dossier du dépôt est une autre copie (signalé par Kobo, 2026-12-24) ---

@pytest.fixture()
def copies(tmp_path):
    """Un vrai dépôt et une vraie copie de travail rangée dedans, comme l'application les crée."""
    racine = tmp_path / "depot"
    racine.mkdir()
    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t.t", *args], cwd=racine, check=True, capture_output=True)
    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "i")
    git("worktree", "add", "-q", ".claude/worktrees/lot", "-b", "lot")
    return racine, racine / ".claude" / "worktrees" / "lot"


def _ecrit(ou: Path, session: str, fichier: Path):
    return _lancer(ou, session, "Write", {"file_path": str(fichier), "content": "x"})


def _commit_dans(lot: Path) -> list[str]:
    return [f'cd "{lot.as_posix()}" && git commit -m x', f'git -C "{lot.as_posix()}" commit -m x',
            "cd .claude/worktrees/lot && git commit -m x", "git -C .claude/worktrees/lot commit -m x"]


def test_should_not_block_the_repository_when_the_other_session_writes_in_a_nested_copy(copies):
    racine, lot = copies
    _ecrit(racine, "A", lot / "a.txt")
    assert _lancer(racine, "B", "Bash", {"command": "git commit -m x"}).returncode == 0


def test_should_not_block_a_nested_copy_when_the_other_session_writes_in_the_repository(copies):
    racine, lot = copies
    _ecrit(racine, "A", racine / "a.txt")
    for commande in _commit_dans(lot):
        assert _lancer(racine, "B", "Bash", {"command": commande}).returncode == 0, commande


def test_should_still_block_when_two_sessions_share_the_same_nested_copy(copies):
    racine, lot = copies
    _ecrit(racine, "A", lot / "a.txt")                              # A part de la racine, B aussi, C de la copie
    for commande in _commit_dans(lot):
        assert _lancer(racine, "B", "Bash", {"command": commande}).returncode == 2, commande
    assert _lancer(lot, "C", "Bash", {"command": "git commit -m x"}).returncode == 2
    autorise = _commit_dans(lot)[0] + " # WRITER-OK: même chantier"
    assert _lancer(racine, "B", "Bash", {"command": autorise}).returncode == 0


def test_should_block_when_one_command_touches_both_copies_and_one_is_taken(copies):
    racine, lot = copies
    _ecrit(racine, "A", racine / "a.txt")
    r = _lancer(racine, "B", "Bash", {"command": f"git -C {lot.as_posix()} commit -m x && git commit -m y"})
    assert r.returncode == 2
    _ecrit(racine, "C", lot / "c.txt")
    r = _lancer(racine, "D", "Bash", {"command": "git -C .claude/worktrees/lot commit -m x"})
    assert r.returncode == 2


def test_should_treat_a_plain_subfolder_as_the_repository(copies):
    racine, _ = copies
    (racine / "src").mkdir()
    _ecrit(racine, "A", racine / "src" / "neuf" / "a.txt")
    assert _lancer(racine, "B", "Bash", {"command": "cd src && git commit -m x"}).returncode == 2


LOT = ".claude/worktrees/lot"


@pytest.mark.parametrize("commande", [
    f"(cd {LOT} && pytest -q); git commit -m x",
    f"(cd {LOT} && git status) && git commit -m x",
    f"((cd {LOT}); ls); git commit -m x",
    f"pushd {LOT} && pytest -q; popd; git commit -m x",
    f"pushd {LOT}; pushd src; popd; popd; git commit -m x",
    f"(pushd {LOT}); git commit -m x",
])
def test_should_judge_the_repository_once_the_command_has_come_back_to_it(copies, commande):
    """Le commit d'après la parenthèse ou `popd` part de la racine, pas de la copie (relecture du 2026-12-24)."""
    racine, lot = copies
    _ecrit(racine, "A", racine / "a.txt")
    assert _lancer(racine, "B", "Bash", {"command": commande}).returncode == 2
    _notes(racine).unlink()
    _ecrit(racine, "A", lot / "a.txt")
    assert _lancer(racine, "B", "Bash", {"command": commande}).returncode == 0


@pytest.mark.parametrize("commande", [
    f"(cd {LOT} && git commit -m x)", f"{{ cd {LOT}; ls; }}; git commit -m x", f"pushd {LOT}; git commit -m x",
    f"cd {LOT} && (ls); git commit -m x", f"cd {LOT}; echo ')'; git commit -m x",
])
def test_should_judge_the_copy_while_the_command_is_still_in_it(copies, commande):
    racine, lot = copies
    _ecrit(racine, "A", racine / "a.txt")
    assert _lancer(racine, "B", "Bash", {"command": commande}).returncode == 0
    _ecrit(racine, "A", lot / "a.txt")
    assert _lancer(racine, "C", "Bash", {"command": commande}).returncode == 2


@pytest.mark.parametrize("commande", [
    f"git worktree remove --force {LOT}", f"git worktree remove {LOT}", f"git worktree move {LOT} ../x",
    "git -C .claude/worktrees worktree remove -f lot", "cd .claude && git worktree remove -f -f worktrees/lot",
])
def test_should_refuse_to_remove_or_move_the_copy_where_another_session_writes(copies, commande):
    racine, lot = copies
    assert _lancer(racine, "B", "Bash", {"command": commande}).returncode == 0          # personne n'y écrit
    _ecrit(racine, "A", lot / "a.txt")
    assert _lancer(racine, "B", "Bash", {"command": commande}).returncode == 2
    assert _lancer(racine, "B", "Bash", {"command": "git worktree list"}).returncode == 0


def test_should_leave_no_state_file_in_a_nested_repository_that_is_not_a_copy(copies):
    racine, _ = copies
    lib = racine / "deps" / "lib"
    lib.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=lib, check=True, capture_output=True)
    assert _ecrit(racine, "A", lib / "a.txt").returncode == 0
    assert not (lib / ".claude").exists()


# --- la copie touchée se trouve par son dépôt, pas par sa place : à côté, dedans, ou le dépôt vu d'une copie ---

@pytest.fixture()
def voisines(copies):
    """Le dépôt, sa copie rangée dedans, une copie rangée à côté (la forme de `git worktree add ../voisine`)."""
    racine, lot = copies
    voisine = racine.parent / "copie voisine"
    subprocess.run(["git", "worktree", "add", "-q", str(voisine), "-b", "voisine"], cwd=racine, check=True, capture_output=True)
    return racine, lot, voisine


def _touches(racine: Path, lot: Path, voisine: Path) -> list[tuple[Path, Path, str]]:
    """(d'où part B, où A écrit, la commande de B)"""
    return [
        (racine, voisine, f'git worktree remove --force "{voisine.as_posix()}"'),
        (racine, voisine, 'git worktree remove --force "../copie voisine"'),
        (racine, voisine, 'git worktree remove "copie voisine"'),                 # git accepte le nom court
        (racine, voisine, f'cd "{voisine.as_posix()}" && git commit -m x'),
        (lot, voisine, f'git worktree remove --force "{voisine.as_posix()}"'),
        (lot, racine, f"cd {racine.as_posix()} && git merge lot"),
        (voisine, lot, f"git -C {lot.as_posix()} commit -m x"),
    ]


def test_should_judge_every_copy_of_the_repository_wherever_it_is(voisines):
    for depart, ecrite, commande in _touches(*voisines):
        assert _lancer(depart, "B", "Bash", {"command": commande}).returncode == 0, commande
        _ecrit(depart, "A", ecrite / "a.txt")
        assert _lancer(depart, "C", "Bash", {"command": commande}).returncode == 2, commande
        for copie in voisines:
            _notes(copie).unlink(missing_ok=True)


def _voisin(racine: Path) -> Path:
    autre = racine.parent / "autre"
    autre.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=autre, check=True, capture_output=True)
    return autre


@pytest.mark.parametrize("forme", ["git -C {autre} commit -m x", 'cd "{autre}" && git commit -m x', "cd ../autre && git push"])
def test_should_refuse_a_commit_in_a_neighbour_where_another_session_writes(voisines, forme):
    racine = voisines[0]
    autre = _voisin(racine)
    _ecrit(autre, "A", autre / "a.txt")
    r = _lancer(racine, "B", "Bash", {"command": forme.format(autre=autre.as_posix())})
    assert r.returncode == 2 and "AUTRE ÉCRIVAIN" in r.stderr, r.stderr


def test_should_allow_a_commit_in_a_neighbour_where_nobody_writes(voisines):
    racine = voisines[0]
    autre = _voisin(racine)
    assert _lancer(racine, "B", "Bash", {"command": f"git -C {autre.as_posix()} commit -m x"}).returncode == 0


@pytest.mark.parametrize("geste", ["archive HEAD -o ../x.tar", "format-patch -1 -o ../nu", "bundle create ../x.bundle --all", "symbolic-ref HEAD"])
def test_should_let_a_session_read_or_export_a_busy_neighbour(voisines, geste):
    racine = voisines[0]
    autre = _voisin(racine)
    _ecrit(autre, "A", autre / "a.txt")
    assert _lancer(racine, "B", "Bash", {"command": f"git -C ../autre {geste}"}).returncode == 0


def test_should_still_refuse_to_move_the_head_of_a_busy_neighbour(voisines):
    racine = voisines[0]
    autre = _voisin(racine)
    _ecrit(autre, "A", autre / "a.txt")
    assert _lancer(racine, "B", "Bash", {"command": "git -C ../autre symbolic-ref HEAD refs/heads/x"}).returncode == 2


def test_should_exempt_shinzo_however_its_name_is_typed(tmp_path):
    assert writer_lock.depot_exempte(tmp_path / "shinzo") and not writer_lock.depot_exempte(tmp_path / "shinzo-as19")


def test_should_count_a_write_into_a_neighbour_for_the_session_working_there(voisines):
    racine = voisines[0]
    autre = _voisin(racine)
    assert _ecrit(racine, "B", autre / "b.txt").returncode == 0
    assert _lancer(autre, "A", "Bash", {"command": "git commit -m x"}).returncode == 2
    assert _lancer(racine, "C", "Bash", {"command": "git commit -m y"}).returncode == 0     # rien d'écrit ici


@pytest.mark.parametrize("commande", ["git worktree add ../neuve -b neuve", f"git worktree remove {LOT}", "git worktree prune"])
def test_should_allow_the_way_out_that_the_refusal_recommends(copies, commande):
    """Créer une copie, ou en retirer une libre, ne touche ni l'index ni les fichiers de l'autre séance."""
    racine, _ = copies
    _ecrit(racine, "A", racine / "a.txt")
    assert _lancer(racine, "B", "Bash", {"command": commande}).returncode == 0


# --- retirer une copie : la copie que git retirerait, jugée sans rien y écrire (troisième relecture du 2026-12-24) ---

def _git(ou: Path, *args) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ou, capture_output=True, text=True)


def test_should_let_git_finish_a_removal_that_the_guard_allowed(voisines):
    """Le garde ne pose rien dans la copie retirée: même sans `.gitignore`, git la retire ensuite sans `--force`."""
    racine, lot, voisine = voisines
    commande = f"git -C {lot.as_posix()} commit --allow-empty -m x && git worktree remove .claude/worktrees/lot"
    for ou, texte in [(racine, 'git worktree remove "../copie voisine"'), (racine, commande)]:
        assert _lancer(ou, "B", "Bash", {"command": texte}).returncode == 0
    assert _git(racine, "worktree", "remove", str(voisine)).returncode == 0
    assert _git(racine, "worktree", "remove", str(lot)).returncode == 0


def test_should_not_bring_back_a_copy_whose_folder_is_gone(voisines):
    racine, _, voisine = voisines
    voisine.rename(racine.parent / "mise de cote")
    assert _lancer(racine, "B", "Bash", {"command": 'git worktree remove "../copie voisine"'}).returncode == 0
    assert not voisine.exists()
    assert _git(racine, "worktree", "remove", "../copie voisine").returncode == 0


def test_should_not_mistake_the_copy_of_another_repository_for_ours(voisines):
    racine, lot, _ = voisines
    autre = racine.parent / "autre"
    autre.mkdir()
    _git(autre, "init", "-q")
    _git(autre, "-c", "user.name=t", "-c", "user.email=t@t.t", "commit", "-q", "--allow-empty", "-m", "i")
    assert _git(autre, "worktree", "add", "-q", "../x/lot", "-b", "lot").returncode == 0
    _ecrit(racine, "A", lot / "a.txt")
    avant = _notes(lot).read_text(encoding="utf-8")
    assert _lancer(racine, "B", "Bash", {"command": f"git -C {autre.as_posix()} worktree remove ../x/lot"}).returncode == 0
    assert _notes(lot).read_text(encoding="utf-8") == avant


@pytest.mark.parametrize("cible", [".", "lot", "chemin complet", "../lot"])
def test_should_refuse_to_remove_the_copy_one_stands_in_when_another_session_writes_there(voisines, cible):
    _, lot, _ = voisines
    commande = f"git worktree remove --force {lot.as_posix() if cible == 'chemin complet' else cible}"
    _ecrit(lot, "A", lot / "a.txt")
    assert _lancer(lot, "B", "Bash", {"command": commande}).returncode == 2


def test_should_find_the_right_copy_when_two_share_their_last_name(voisines):
    racine, lot, _ = voisines
    assert _git(racine, "worktree", "add", "-q", "../w/lot", "-b", "lot2").returncode == 0
    _ecrit(racine, "A", lot / "a.txt")
    assert _lancer(racine, "B", "Bash", {"command": "git worktree remove ../w/lot"}).returncode == 0
    assert _lancer(racine, "B", "Bash", {"command": f"git worktree remove {LOT}"}).returncode == 2
    assert _lancer(racine, "B", "Bash", {"command": f"git worktree remove {lot.as_posix()}/"}).returncode == 2


# --- un dépôt rangé dans le projet (fork, sous-module) se juge à part, et les notes ne salissent jamais une copie ---

@pytest.mark.parametrize("commande", ["cd fork && git commit -m x", "git -C fork commit -m x", "cd fork && git checkout -b autre"])
def test_should_protect_a_repository_kept_inside_the_project(copies, commande):
    racine, _ = copies
    (racine / "fork").mkdir()
    _git(racine / "fork", "init", "-q")
    _ecrit(racine, "A", racine / "a.txt")
    assert _lancer(racine, "B", "Bash", {"command": commande}).returncode == 0          # A n'écrit qu'à la racine
    _ecrit(racine, "C", racine / "fork" / "deC.kt")
    assert _lancer(racine, "D", "Bash", {"command": commande}).returncode == 2
    assert _lancer(racine / "fork", "E", "Bash", {"command": "git commit -m x"}).returncode == 2


def test_should_never_show_its_notes_to_git(voisines):
    """Sans aucun `.gitignore`: ni la copie, ni le dépôt rangé dedans ne paraissent modifiés, et git retire la copie."""
    racine, lot, voisine = voisines
    (racine / "fork").mkdir()
    _git(racine / "fork", "init", "-q")
    for arbre in (lot, voisine, racine / "fork"):
        assert _lancer(racine, "B", "Bash", {"command": f'git -C "{arbre.as_posix()}" commit --allow-empty -m x'}).returncode == 0
        assert _notes(arbre).exists()
        assert _git(arbre, "status", "--porcelain").stdout == ""
    assert _lancer(racine, "B", "Bash", {"command": 'git worktree remove "../copie voisine"'}).returncode == 0
    assert _git(racine, "worktree", "remove", "../copie voisine").returncode == 0


def test_should_find_a_copy_registered_with_a_relative_path(voisines):
    racine, _, voisine = voisines
    fiche = racine / ".git" / "worktrees" / voisine.name.replace(" ", "-")
    fiche = fiche if fiche.exists() else next(f for f in fiche.parent.iterdir() if voisine.name in (f / "gitdir").read_text())
    (fiche / "gitdir").write_text("../../../../copie voisine/.git\n", encoding="utf-8")
    _ecrit(racine, "A", voisine / "a.txt")
    assert _lancer(racine, "B", "Bash", {"command": 'git worktree remove "../copie voisine"'}).returncode == 2


# --- la portée d'un écrivain: dans le temps (il n'a fait que passer) et dans les sous-modules (cinquième relecture) ---

def test_should_free_a_copy_where_a_living_session_only_passed(voisines):
    """A prépare une copie puis travaille ailleurs des heures: son journal bouge toujours, la copie n'est plus prise."""
    racine, lot, voisine = voisines
    journal = racine.parent / "A.jsonl"
    journal.write_text("{}", encoding="utf-8")
    for copie in (lot, voisine):
        charge = {"session_id": "A", "tool_name": "Write", "transcript_path": str(journal),
                  "tool_input": {"file_path": str(copie / "BRIEF.md"), "content": "x"}}
        subprocess.run([sys.executable, str(GARDE)], input=json.dumps(charge), cwd=racine, capture_output=True, text=True)
        assert _lancer(copie, "B", "Bash", {"command": "git commit -m x"}).returncode == 2      # A vient d'écrire
        note = json.loads(_notes(copie).read_text(encoding="utf-8"))
        note["ecrivains"]["A"]["t"] -= writer_lock.TTL_S + 60
        _notes(copie).write_text(json.dumps(note), encoding="utf-8")
        assert _lancer(copie, "B", "Bash", {"command": "git commit -m x"}).returncode == 0


@pytest.mark.parametrize("commande, attendu", [
    ("git submodule update --init --recursive", 2), ("git pull --recurse-submodules", 2),
    ("git checkout main --recurse-submodules", 2), ("git submodule status", 0), ("git fetch --recurse-submodules", 0),
    ("git pull --recurse-submodules=no", 0), ("git pull --recurse-submodules=yes", 2),
    ("git clone --recurse-submodules https://example.invalid/x.git ../neuf", 0),
])
def test_should_judge_the_submodules_a_command_changes(copies, commande, attendu):
    racine, _ = copies
    (racine / "sub").mkdir()
    _git(racine / "sub", "init", "-q")
    (racine / ".gitmodules").write_text('[submodule "sub"]\n\tpath = sub\n\turl = ../sub\n', encoding="utf-8")
    assert _lancer(racine, "E", "Bash", {"command": commande}).returncode == 0      # personne d'autre n'écrit
    _ecrit(racine / "sub", "C", racine / "sub" / "c.txt")
    assert _lancer(racine, "E", "Bash", {"command": commande}).returncode == attendu


# --- d'où part la commande: le dossier où se trouve la séance, pas la racine du dépôt (sixième relecture) ---
# Les deux façons de lancer le garde: dans le dossier de la séance, ou à la racine avec ce dossier dans `cwd`.

def _depuis(ou: Path, session: str, commande: str, lance_dans: Path):
    charge = {"tool_name": "Bash", "tool_input": {"command": commande}, "session_id": session, "transcript_path": "", "cwd": str(ou)}
    return subprocess.run([sys.executable, str(GARDE)], input=json.dumps(charge), capture_output=True, text=True,
                          cwd=lance_dans, encoding="utf-8")


@pytest.mark.parametrize("commande", [
    "git commit -am x", "cd ../.. && git commit -am x", "git -C ../.. commit -am x", "git -C .. checkout -b autre",
    "cd ../api && git commit -am x", 'cd "../../../copie voisine" && git commit -am x',
])
def test_should_judge_a_relative_command_from_the_folder_of_the_session(voisines, commande):
    racine, _, voisine = voisines
    for dossier in ("apps/web", "apps/api"):
        (racine / dossier).mkdir(parents=True)
    _ecrit(racine, "A", racine / "apps/web/a.txt")
    _ecrit(racine, "A2", voisine / "b.txt")
    ici = racine / "apps/web"
    assert [_depuis(ici, "B", commande, lance).returncode for lance in (ici, racine)] == [2, 2]


def test_should_note_a_relative_write_that_climbs(voisines):
    racine, _, _ = voisines
    (racine / "apps/web").mkdir(parents=True)
    _depuis(racine / "apps/web", "A", "echo x > ../../partage.txt", racine)
    assert _lancer(racine, "B", "Bash", {"command": "git commit -m x"}).returncode == 2


def test_should_judge_the_copy_the_session_stands_in_not_the_one_the_guard_starts_in(voisines):
    racine, _, voisine = voisines
    _ecrit(racine, "A", racine / "a.txt")
    assert _depuis(voisine, "B", "git commit -m x", racine).returncode == 0
    assert _depuis(voisine, "B", "cd ../projet; git status", racine).returncode == 0
    _ecrit(voisine, "C", voisine / "c.txt")
    assert _depuis(voisine, "B", "git commit -m x", racine).returncode == 2


def test_should_leave_a_command_that_climbs_out_of_the_repository_alone(voisines):
    racine, _, _ = voisines
    (racine / "apps").mkdir()
    _ecrit(racine, "A", racine / "a.txt")
    assert _depuis(racine / "apps", "B", "echo x > ../../dehors.txt", racine).returncode == 0


def test_should_still_judge_from_a_folder_with_a_dollar_or_a_folder_that_is_gone(voisines):
    racine, _, _ = voisines
    route = racine / "routes" / "$slug"
    route.mkdir(parents=True)
    _ecrit(racine, "A", racine / "a.txt")
    assert _depuis(route, "B", "git commit -m x", racine).returncode == 2
    assert _depuis(racine / "disparu", "B", "git commit -m x", racine).returncode == 2


def test_should_say_it_when_the_note_cannot_be_written_instead_of_crashing(copies):
    racine, _ = copies
    (racine / ".git" / ".claude").write_text("un fichier à la place du dossier", encoding="utf-8")
    r = _ecrit(racine, "A", racine / "a.txt")
    assert r.returncode == 0
    assert "NON NOTÉ" in r.stderr and "Traceback" not in r.stderr
