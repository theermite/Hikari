"""lib/media_registre.py + juger(..., ctx) — un fichier se reconnaît à son CONTENU (sha256), pas à son nom.

Décision du pilote (2026-12-20), après six relectures FAIL sur « quel fichier est jugé » : une mesure n'est valable que si
l'empreinte qu'elle a enregistrée est celle du fichier au moment du « prêt ». Fichiers réels dans un dossier temporaire.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import media_mesure as mm  # noqa: E402
import media_registre as mr  # noqa: E402
from media_events import Event  # noqa: E402

DEMANDE = Event("user", text="nouvelle demande")
MESURE_BONNE = "I: -14.1 LUFS\nPeak: -1.4 dB\nsilence_duration: 0.9"
MESURE_MAUVAISE = "I: -27.2 LUFS\nPeak: -9.0 dB\nsilence_duration: 0.4"
MARQUE = "[MESURE-MEDIA] lufs=-14.1 pic=-1.4 silence=0.9 images=3 identite=intro-1-pinceau"


def appel(commande: str) -> Event:
    return Event("call", name="Bash", text=commande)


def resultat(texte: str = "") -> Event:
    return Event("result", text=texte)


def ecrire(chemin: Path, contenu: bytes) -> str:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_bytes(contenu)
    return str(chemin).replace("\\", "/")


def mesurer(tmp: Path, fichier: str, texte: str = MESURE_BONNE) -> list[Event]:
    """Mesure `fichier` : l'événement du journal ET l'entrée du registre, comme le fait le hook après l'appel."""
    commande = f"python controle.py {fichier}"
    mr.enregistrer(str(tmp), str(tmp), commande, texte, mm.chiffres)
    return [appel(commande), resultat(texte)]


def images(tmp: Path, fichier: str) -> list[Event]:
    sortie = f"{tmp.as_posix()}/revue/*.png"
    return [appel(f"ffmpeg -i {fichier} -vf fps=1 {sortie}"), resultat("")] + [
        Event("call", name="Read", path=f"{tmp.as_posix()}/revue/i{n}.png") for n in range(3)]


def ctx(tmp: Path) -> mm.Contexte:
    return mm.Contexte(str(tmp), str(tmp))


def juger(texte: str, evts: list[Event], tmp: Path):
    return mm.juger(texte, evts, ctx=ctx(tmp))


def rendre(fichier: str, depuis: str = "rush.mp4") -> list[Event]:
    return [appel(f"ffmpeg -y -i {depuis} -i intro-1-pinceau.mp4 {fichier}"), resultat("")]


def test_a_file_measured_and_unchanged_passes(tmp_path):
    f = ecrire(tmp_path / "out" / "montage.mp4", b"A" * 100)
    evts = [DEMANDE] + rendre(f) + mesurer(tmp_path, f) + images(tmp_path, f)
    assert juger(f"Le montage est prêt.\n{MARQUE}", evts, tmp_path).niveau is None


def test_a_file_measured_then_modified_is_refused_even_if_the_journal_shows_numbers(tmp_path):
    f = ecrire(tmp_path / "out" / "montage.mp4", b"A" * 100)
    evts = [DEMANDE] + rendre(f) + mesurer(tmp_path, f) + images(tmp_path, f)
    Path(f).write_bytes(b"B" * 100)   # modifié sans que le journal le dise
    v = juger(f"Le montage est prêt.\n{MARQUE}", evts, tmp_path)
    assert v.niveau == "refus" and any("modifié" in p or "empreinte" in p for p in v.problemes)


def test_a_file_never_measured_is_refused_when_another_file_was(tmp_path):
    a = ecrire(tmp_path / "out" / "a.mp4", b"A" * 100)
    b = ecrire(tmp_path / "out" / "b.mp4", b"B" * 100)
    evts = [DEMANDE] + rendre(a) + rendre(b) + mesurer(tmp_path, b) + images(tmp_path, b)
    assert juger(f"Les deux vidéos sont prêtes.\n{MARQUE}", evts, tmp_path).niveau == "refus"


def test_a_moved_file_keeps_its_measure_because_its_content_did_not_change(tmp_path):
    f = ecrire(tmp_path / "out" / "montage.mp4", b"A" * 100)
    evts = [DEMANDE] + rendre(f) + mesurer(tmp_path, f) + images(tmp_path, f)
    nouveau = tmp_path / "livrables" / "montage.mp4"
    nouveau.parent.mkdir()
    Path(f).rename(nouveau)
    evts += [appel(f"mv {f} {nouveau.parent.as_posix()}/"), resultat("")]
    assert juger(f"Le montage est prêt.\n{MARQUE}", evts, tmp_path).niveau is None


def test_two_files_with_the_same_name_in_two_folders_are_two_files(tmp_path):
    a = ecrire(tmp_path / "out" / "montage.mp4", b"A" * 100)
    b = ecrire(tmp_path / "livrables" / "montage.mp4", b"B" * 100)
    evts = [DEMANDE] + rendre(a) + mesurer(tmp_path, a) + images(tmp_path, a) + rendre(b)
    assert juger(f"Les deux vidéos sont prêtes.\n{MARQUE}", evts, tmp_path).niveau == "refus"


def test_a_copy_has_the_measure_of_its_content_not_of_its_name(tmp_path):
    a = ecrire(tmp_path / "out" / "montage.mp4", b"A" * 100)
    evts = [DEMANDE] + rendre(a) + mesurer(tmp_path, a) + images(tmp_path, a)
    copie = tmp_path / "livrables" / "v1.mp4"
    copie.parent.mkdir()
    copie.write_bytes(b"A" * 100)
    evts += [appel(f"cp {a} {copie.as_posix()}"), resultat("")]
    assert juger(f"Les vidéos sont prêtes.\n{MARQUE}", evts, tmp_path).niveau is None
    Path(a).write_bytes(b"C" * 100)   # un nouveau rendu sous l'ancien nom, jamais mesuré
    evts += rendre(a)
    assert juger(f"Les deux vidéos sont prêtes.\n{MARQUE}", evts, tmp_path).niveau == "refus"


def test_a_grouped_move_does_not_make_the_first_file_disappear(tmp_path):
    a = ecrire(tmp_path / "out" / "a.mp4", b"A" * 100)
    b = ecrire(tmp_path / "out" / "b.mp4", b"B" * 100)
    evts = [DEMANDE] + rendre(a) + rendre(b) + mesurer(tmp_path, b) + images(tmp_path, b)
    evts += [appel(f"mv {a} {b} {tmp_path.as_posix()}/livrables/"), resultat("")]
    assert juger(f"Les deux vidéos sont prêtes.\n{MARQUE}", evts, tmp_path).niveau == "refus"


def test_without_a_registry_the_journal_alone_judges_as_before(tmp_path):
    f = ecrire(tmp_path / "out" / "montage.mp4", b"A" * 100)
    evts = ([DEMANDE] + rendre(f) + [appel(f"python controle.py {f}"), resultat(MESURE_BONNE)] + images(tmp_path, f))
    assert juger(f"Le montage est prêt.\n{MARQUE}", evts, tmp_path).niveau is None


def test_a_bad_measure_recorded_for_this_content_is_still_refused(tmp_path):
    f = ecrire(tmp_path / "out" / "montage.mp4", b"A" * 100)
    evts = [DEMANDE] + rendre(f) + mesurer(tmp_path, f, MESURE_MAUVAISE) + images(tmp_path, f)
    v = juger("Le montage est prêt.", evts, tmp_path)
    assert v.niveau == "refus" and any("-27.2" in p for p in v.problemes)


def test_the_recorder_ignores_a_command_naming_several_files_and_a_missing_file(tmp_path):
    a = ecrire(tmp_path / "a.mp4", b"A")
    b = ecrire(tmp_path / "b.mp4", b"B")
    assert mr.enregistrer(str(tmp_path), str(tmp_path), f"ffmpeg -i {a} -i {b} -af ebur128 -f null -", MESURE_BONNE, mm.chiffres) == 0
    assert mr.enregistrer(str(tmp_path), str(tmp_path), "python controle.py absent.mp4", MESURE_BONNE, mm.chiffres) == 0
    assert mr.enregistrer(str(tmp_path), str(tmp_path), f"python controle.py {a}", "rien à lire", mm.chiffres) == 0


def test_a_silencedetect_that_prints_nothing_is_recorded_as_zero(tmp_path):
    f = ecrire(tmp_path / "a.mp4", b"A")
    mr.enregistrer(str(tmp_path), str(tmp_path), f"ffmpeg -i {f} -af ebur128=peak=true,silencedetect=n=-38dB -f null -",
                   "I: -14.0 LUFS\nPeak: -1.5 dB", mm.chiffres)
    assert mr.lire(str(tmp_path))[mr.empreinte(Path(f))]["silence"] == [0.0]


def test_the_hook_after_a_measure_command_writes_the_fingerprint(tmp_path):
    import json
    import subprocess
    f = ecrire(tmp_path / "a.mp4", b"A" * 10)
    hook = Path(__file__).resolve().parents[1] / "quality" / "media-mesure-enregistre.py"
    payload = {"hook_event_name": "PostToolUse", "tool_name": "Bash", "cwd": str(tmp_path),
               "tool_input": {"command": f"python controle.py {f}"}, "tool_response": {"stdout": MESURE_BONNE}}
    r = subprocess.run([sys.executable, str(hook)], input=json.dumps(payload).encode(), capture_output=True, timeout=30,
                       cwd=str(tmp_path), env={**__import__("os").environ, "CLAUDE_PROJECT_DIR": str(tmp_path)})
    assert r.returncode == 0
    assert mr.empreinte(Path(f)) in mr.lire(str(tmp_path))


def test_the_hook_ignores_what_is_not_a_shell_command(tmp_path):
    import json
    import subprocess
    hook = Path(__file__).resolve().parents[1] / "quality" / "media-mesure-enregistre.py"
    r = subprocess.run([sys.executable, str(hook)], input=json.dumps({"tool_name": "Read", "tool_input": {}}).encode(),
                       capture_output=True, timeout=30, cwd=str(tmp_path))
    assert r.returncode == 0 and mr.lire(str(tmp_path)) is None


def test_the_unmeasured_file_is_not_hidden_by_a_measured_one_of_the_same_name_elsewhere(tmp_path):
    a = ecrire(tmp_path / "out" / "montage.mp4", b"A" * 100)
    b = ecrire(tmp_path / "livrables" / "montage.mp4", b"B" * 100)
    evts = [DEMANDE] + rendre(a) + rendre(b) + mesurer(tmp_path, b) + images(tmp_path, b)
    assert juger(f"Les deux vidéos sont prêtes.\n{MARQUE}", evts, tmp_path).niveau == "refus"
