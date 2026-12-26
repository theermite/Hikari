"""La trousse de design : au premier geste de design, les leçons et le style de la marque sont lus AVANT de produire.

Pourquoi (Jay, 2026-12-22) : « Takumi ne les utilise pas, ne s'en sert pas, les oublie ». L'audit a mesuré 36 séances
de fabrication pour 3 où une leçon avait été ouverte. Cette annexe-ci REFUSE, elle n'avertit pas.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from avertissement_helpers import avertit

RACINE = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RACINE / ".claude/hooks/lib"))

import annexes  # noqa: E402

GARDE = RACINE / ".claude/hooks/guards/annexes-gate.py"
MANIFESTE = RACINE / ".claude/rules-ondemand/annexes.json"
BASE = "Shinzo/Eichi/11-Communication-Marketing/Formation-Design/"
VECTO, PHOTO = BASE + "lecons-vectoriel-video.md", BASE + "lecons-photo-affiche.md"
ERMITE = "Shinzo/01-Vision/Charte-Graphique/References-Gout/The-Ermite/Planche-References.md"
SOCLE = ("Conduite.md", "Identite-Et-Strategie.md", "Conventions-Et-Pile.md", "Veille-Et-Savoir.md")


def _ids(outil, chemin="", commande=""):
    return {a["id"] for a in annexes.requises(annexes.charger(RACINE), outil, chemin, commande, True)}


@pytest.mark.parametrize("outil,chemin,commande", [
    ("Write", "D:/x/logo.svg", ""),
    ("Edit", "D:/x/affiche.vectorcraft", ""),
    ("Write", "D:/Montage-Videos/Atelier/31-identite/Identite-The-Ermite/a.html", ""),
    ("Write", "D:/Montage-Videos/studio/flyers.py", ""),
    ("Bash", "", "vectorcraft-cli render a.vectorcraft -o a.png"),
    ("Bash", "", "magick a.png -resize 50% b.png"),
    ("Bash", "", "ffmpeg -i a.mp4 -vf scale=1280:-1 b.mp4"),
    ("Bash", "", "python D:/Montage-Videos/studio/cartes.py"),
    # la forme d'appel NORMALE (LISEZ-MOI du studio), non vue avant la relecture du 2026-12-22
    ("Bash", "", "cd D:/Montage-Videos/studio && python studio.py video ermite-petant"),
    ("Bash", "", "cd /d/Montage-Videos/studio && python -u visuels.py"),
    ("Bash", "", "cd D:/Montage-Videos/studio && ../outils/vectorcraft/x/vectorcraft-cli.exe run --in l.vc --export l.png"),
    ("Bash", "", 'V=$(ls ../outils/vectorcraft/*/vectorcraft-cli.exe); "$V" run --in l.vc --export l.png'),
    ("Bash", "", '"C:/Program Files/IM/magick.exe" a.png b.png'),
    ("Bash", "", "/c/ffmpeg/bin/ffmpeg.exe -i a.mp4 b.mp4"),
    ("Bash", "", 'OUT=b.mp4; ffmpeg -i a.mp4 "$OUT"'),
    ("Bash", "", "ffmpeg -i a.mp4 b.mp4 -y"),
    ("Bash", "", 'ffmpeg -i a.mp4 "mon film.mp4"'),
    ("Bash", "", "ffmpeg -i a.mp4 b.mkv"),
    ("Bash", "", "wsl ffmpeg -i a.mp4 b.mp4"),
    ("Bash", "", "for f in *.png; do magick $f -resize 50% o/$f; done"),
    ("Bash", "", "C:/o/filmcraft-cli.exe projet.fc export brut.mp4"),
    ("Bash", "", "effectcraft-cli script --eval x"),
    ("Bash", "", "figcraft-cli.exe render a.fig"),
    ("Bash", "", "cd D:/Montage-Videos/studio && blender -b -P trois_d.py"),
    ("Bash", "", "cd /d/Montage-Videos/Atelier/31-identite && python composants.py"),
])
def test_should_demand_the_design_kit_on_a_design_gesture(outil, chemin, commande):
    assert "design-trousse" in _ids(outil, chemin, commande)


@pytest.mark.parametrize("outil,chemin,commande", [
    ("Write", "D:/p/lib/a.py", ""),
    ("Edit", "D:/p/src/Button.tsx", ""),
    ("Bash", "", "ffmpeg -i voix.mp4 -af ebur128 -f null -"),
    ("Bash", "", "ffmpeg -i voix.mp4 voix.wav"),
    ("Bash", "", "git commit -m 'magick logo.svg'"),
    ("Bash", "", "cat D:/x/logo.svg"),
    ("Bash", "", "magick --version"),
    ("Bash", "", "filmcraft-cli commands"),
    ("Bash", "", "effectcraft-cli --help"),
    ("Bash", "", "magick identify a.png"),
    ("Bash", "", "command -v vectorcraft-cli magick"),
    ("Bash", "", "ffmpeg -i v.mp4 2>&1 | grep Duration"),
    ("Bash", "", "git mv a.svg b.svg"),
    ("Bash", "", "git checkout -- public/logo.svg"),
    ("Bash", "", "cp logo.svg public/"),
    ("Bash", "", "cd D:/Montage-Videos/studio && python transcrire.py d v.mp4"),
    ("Bash", "", "cd D:/Montage-Videos/studio && python studio.py liste"),
    ("Bash", "", "cd D:/p/scripts && python studio.py video x"),
    ("Read", "D:/x/logo.svg", ""),
])
def test_should_stay_silent_outside_design(outil, chemin, commande):
    assert "design-trousse" not in _ids(outil, chemin, commande)


def _monde(tmp_path: Path, externes=(VECTO, PHOTO, ERMITE)) -> Path:
    depot = tmp_path / "Projet"
    (depot / ".git").mkdir(parents=True)
    cible = depot / ".claude/rules-ondemand"
    cible.mkdir(parents=True)
    # sans les exemptions : le registre ignore `/Temp/claude/`, et le dépôt factice peut y être posé (`--basetemp`)
    registre = json.loads(MANIFESTE.read_text(encoding="utf-8")) | {"exemptions": []}
    (cible / "annexes.json").write_text(json.dumps(registre), encoding="utf-8")
    for f in externes:
        p = tmp_path / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x", encoding="utf-8")
    return depot


def _lancer(depot: Path, lus, outil, entree, sid="d1"):
    t = depot.parent / f"{sid}.jsonl"
    t.write_text("".join(json.dumps({"message": {"role": "assistant", "content": [
        {"type": "tool_use", "name": "Read", "input": {"file_path": str(p)}}]}}) + "\n" for p in lus), encoding="utf-8")
    charge = {"hook_event_name": "PreToolUse", "tool_name": outil, "tool_input": entree, "session_id": sid,
              "transcript_path": str(t)}
    return subprocess.run([sys.executable, str(GARDE)], input=json.dumps(charge), capture_output=True,
                          text=True, cwd=depot, encoding="utf-8")


def _socle(depot):
    return [depot / ".claude/rules-ondemand" / n for n in SOCLE]


def _trousse(depot):
    return depot / ".claude/rules-ondemand/Design-Trousse.md"


def test_should_block_a_design_write_when_nothing_was_read(tmp_path):
    depot = _monde(tmp_path)
    r = _lancer(depot, _socle(depot), "Write", {"file_path": str(depot / "logo.svg"), "content": "x"})
    assert r.returncode == 2, r.stderr
    assert "Design-Trousse.md" in r.stderr and "lecons-vectoriel-video.md" in r.stderr
    assert "lecons-photo-affiche.md" not in r.stderr and "Planche-References.md" not in r.stderr


def test_should_open_once_the_kit_and_its_lesson_are_read(tmp_path):
    depot = _monde(tmp_path)
    lus = [*_socle(depot), _trousse(depot), tmp_path / VECTO]
    r = _lancer(depot, lus, "Write", {"file_path": str(depot / "logo.svg"), "content": "x"})
    assert r.returncode == 0, r.stderr


def test_should_still_block_when_only_the_kit_was_read(tmp_path):
    depot = _monde(tmp_path)
    r = _lancer(depot, [*_socle(depot), _trousse(depot)], "Bash", {"command": "magick a.png b.png"})
    assert r.returncode == 2
    assert "lecons-photo-affiche.md" in r.stderr


def test_should_demand_the_brand_board_when_the_gesture_names_the_brand(tmp_path):
    depot = _monde(tmp_path)
    lus = [*_socle(depot), _trousse(depot), tmp_path / VECTO]
    entree = {"file_path": str(depot / "Identite-The-Ermite/logo.svg"), "content": "x"}
    r = _lancer(depot, lus, "Write", entree)
    assert r.returncode == 2 and "Planche-References.md" in r.stderr
    assert _lancer(depot, [*lus, tmp_path / ERMITE], "Write", entree, "d2").returncode == 0


def test_should_not_deadlock_on_a_lesson_that_is_not_on_this_machine(tmp_path):
    depot = _monde(tmp_path, externes=())
    r = _lancer(depot, [*_socle(depot), _trousse(depot)], "Write",
                {"file_path": str(depot / "logo.svg"), "content": "x"})
    assert r.returncode == 0, r.stderr


def test_should_only_warn_for_the_other_annexes(tmp_path):
    depot = _monde(tmp_path)
    r = _lancer(depot, _socle(depot), "Write", {"file_path": str(depot / "docs/CDC.md"), "content": "x"})
    assert avertit(r)


def test_should_demand_lesson_and_board_on_the_documented_studio_call(tmp_path):
    depot = _monde(tmp_path)
    r = _lancer(depot, [*_socle(depot), _trousse(depot)], "Bash",
                {"command": "cd D:/Montage-Videos/studio && python studio.py video ermite-petant"})
    assert r.returncode == 2
    assert "lecons-vectoriel-video.md" in r.stderr and "Planche-References.md" in r.stderr


def test_should_find_the_lessons_from_a_worktree(tmp_path):
    """Un worktree n'est pas a cote de Shinzo : son `.git` est un fichier qui mene au depot principal."""
    depot = _monde(tmp_path)
    copie = depot / ".claude/worktrees/w1"
    shutil.copytree(depot / ".claude/rules-ondemand", copie / ".claude/rules-ondemand")
    (depot / ".git/worktrees/w1").mkdir(parents=True)
    (copie / ".git").write_text(f"gitdir: {(depot / '.git/worktrees/w1').as_posix()}\n", encoding="utf-8")
    r = _lancer(copie, [*_socle(copie), _trousse(copie)], "Write", {"file_path": str(copie / "logo.svg"), "content": "x"})
    assert r.returncode == 2 and "lecons-vectoriel-video.md" in r.stderr


def test_should_list_only_what_blocks_with_the_full_path(tmp_path):
    depot = _monde(tmp_path)
    r = _lancer(depot, [], "Write", {"file_path": str(depot / "logo.svg"), "content": "x"})
    assert r.returncode == 2
    assert "Conduite.md" not in r.stderr
    assert (tmp_path / VECTO).as_posix() in r.stderr.replace("\\", "/")


FICHE = "Shinzo/01-Vision/Charte-Graphique/References-Gout/The-Ermite/Fiche-Miniature.md"
MINIATURE = "cd D:/x/Atelier/31-identite/Identite-The-Ermite/11-Videos/miniatures && python miniature_fiche.py out guide 'A|B' c"


def _ecrit_lances(depot):
    return {"command": MINIATURE}


def test_should_ask_only_the_thumbnail_sheet_for_an_ermite_thumbnail(tmp_path):
    depot = _monde(tmp_path, externes=(VECTO, PHOTO, ERMITE, FICHE))
    lus = [*_socle(depot), _trousse(depot)]
    r = _lancer(depot, lus, "Bash", _ecrit_lances(depot))
    assert r.returncode == 2 and "Fiche-Miniature.md" in r.stderr
    assert "lecons-" not in r.stderr and "Planche-References.md" not in r.stderr
    assert _lancer(depot, [*lus, tmp_path / FICHE], "Bash", _ecrit_lances(depot), "d2").returncode == 0


def test_should_keep_the_lessons_when_the_sheet_is_not_on_this_machine(tmp_path):
    depot = _monde(tmp_path)
    r = _lancer(depot, [*_socle(depot), _trousse(depot)], "Bash", _ecrit_lances(depot))
    assert r.returncode == 2 and "Planche-References.md" in r.stderr


def test_should_keep_the_lessons_for_another_ermite_visual(tmp_path):
    depot = _monde(tmp_path, externes=(VECTO, PHOTO, ERMITE, FICHE))
    r = _lancer(depot, [*_socle(depot), _trousse(depot)], "Write",
                {"file_path": str(depot / "Identite-The-Ermite/banniere.svg"), "content": "x"})
    assert "Planche-References.md" in r.stderr and "Fiche-Miniature.md" not in r.stderr
