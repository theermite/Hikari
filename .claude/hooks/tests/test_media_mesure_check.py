# PAR-DEPOT
"""quality/media-mesure-check.py + lib/media_events.py + lib/media_mesure.py — pas de « prêt » sans la mesure du livrable.

Décision de Jay (2026-12-20) : un montage annoncé « prêt » à −27 LUFS (cible −14), sans identité, sans leçon lue. Les cas
ci-dessous sont les CAS ÉTALONS de la méthode (docs/Maitrise-Design/Cas-Etalons.md) : le premier est le cas réel, refait à la
main ; les autres sont ses variantes qui doivent rougir ou passer. Les journaux sont FABRIQUÉS ici (aucun contenu de Jay).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import media_events as me  # noqa: E402
import media_mesure as mm  # noqa: E402
from media_events import Event  # noqa: E402

HOOK = Path(__file__).resolve().parents[1] / "quality" / "media-mesure-check.py"
RAPPEL = Path(__file__).resolve().parents[1] / "quality" / "media-mesure-rappel.py"

DEMANDE = Event("user", text="nouvelle demande")
COUPE = ('ffmpeg -y -i "D:/rushs/jay-takumi.mp4" -ss 12 -to 340 -c:v libx264 -c:a aac sorties/montage.mp4')
COUPE_AVEC_IDENTITE = ('ffmpeg -y -i intro-1-pinceau.mp4 -i corps.mp4 -i fin-1-nuit.mp4 -i titre-bas-transparent.mov '
                       '-filter_complex "[0:v][1:v][2:v]concat=n=3" sorties/montage.mp4')
CONTROLE_BON = "OK   montage.mp4 {'size': (1920, 1080), 'fps': 30.0, 'lufs': -14.1, 'peak': -1.4, 'silence': 0.9, 'flashes': 0}"
CONTROLE_MAUVAIS = "FAIL montage.mp4 {'lufs': -27.2, 'peak': -9.0, 'silence': 0.4} loudness off target"
EBUR_MAUVAIS = "Summary:\n  Integrated loudness:\n    I:         -27.2 LUFS\n  True peak:\n    Peak:       -9.0 dBFS"
MARQUE_BONNE = ("[MESURE-MEDIA] lufs=-14.1 pic=-1.4 silence=0.9 images=3 "
                "identite=intro-1-pinceau,fin-1-nuit,titre-bas")


def appel(commande: str, outil: str = "Bash") -> Event:
    return Event("call", name=outil, text=commande)


def resultat(texte: str) -> Event:
    return Event("result", text=texte)


EXTRACTION = [Event("call", name="Bash", text="ffmpeg -i sorties/montage.mp4 -vf fps=1 D:/travail/revue/*.png"), Event("result", text="")]


def lit(*noms: str) -> list[Event]:
    return [Event("call", name="Read", path=f"D:/travail/revue/{n}") for n in noms]


def montage_nu() -> list[Event]:
    """Le cas réel : une coupe à la main, rien mesuré, rien lu."""
    return [DEMANDE, appel(COUPE), resultat("")]


def montage_mesure(controle: str = CONTROLE_BON, commande: str = COUPE_AVEC_IDENTITE, images: int = 3) -> list[Event]:
    return ([DEMANDE, appel(commande), resultat(""), appel("python controle.py sorties/montage.mp4"), resultat(controle)]
            + EXTRACTION + lit(*[f"i{n}.png" for n in range(images)]))


# --- le cas réel du 2026-12-20 ----------------------------------------------


def test_the_real_case_is_refused_for_sound_rhythm_image_and_identity():
    v = mm.juger("Le montage est prêt.", montage_nu())
    assert v.niveau == "refus"
    texte = " ".join(v.problemes)
    assert "son" in texte and "rythme" in texte and "image" in texte and "identité" in texte


def test_a_measured_but_off_target_sound_is_refused_even_with_images_and_identity():
    v = mm.juger("Le montage est prêt.", montage_mesure(CONTROLE_MAUVAIS))
    assert v.niveau == "refus" and any("-27.2 LUFS" in p for p in v.problemes)


def test_a_complete_measure_with_its_mark_passes():
    assert mm.juger(f"Le montage est prêt.\n{MARQUE_BONNE}", montage_mesure()).niveau is None


def test_a_complete_measure_without_the_mark_is_only_an_advice():
    v = mm.juger("Le montage est prêt.", montage_mesure())
    assert v.niveau == "avis" and "marque" in v.problemes[0]


# --- la marque doit se retrouver dans le journal ----------------------------


def test_a_mark_with_an_invented_loudness_is_refused():
    v = mm.juger(f"Le montage est prêt.\n{MARQUE_BONNE.replace('lufs=-14.1', 'lufs=-14.0')}", montage_mesure())
    assert v.niveau == "refus" and any("lufs=-14.0" in p for p in v.problemes)


def test_a_mark_that_claims_more_images_than_were_read_is_refused():
    v = mm.juger(f"Le montage est prêt.\n{MARQUE_BONNE.replace('images=3', 'images=9')}", montage_mesure())
    assert v.niveau == "refus" and any("images=9" in p for p in v.problemes)


def test_a_measure_taken_before_the_last_render_does_not_count():
    evts = montage_mesure() + [appel(COUPE_AVEC_IDENTITE.replace("montage.mp4", "montage2.mp4")), resultat("")]
    v = mm.juger(f"Le montage est prêt.\n{MARQUE_BONNE}", evts)
    assert v.niveau == "refus"


def test_a_measure_of_the_same_file_name_taken_before_a_re_render_does_not_count():
    evts = montage_mesure() + [appel(COUPE_AVEC_IDENTITE), resultat("")]
    assert mm.juger(f"Le montage est prêt.\n{MARQUE_BONNE}", evts).niveau == "refus"


def test_the_loudness_in_an_ebur128_summary_is_read():
    evts = montage_mesure(EBUR_MAUVAIS)
    assert mm.mesures_apres(evts, 1).lufs == [-27.2] and mm.mesures_apres(evts, 1).pic == [-9.0]


def test_a_template_named_but_never_used_in_a_command_is_refused_for_a_video():
    evts = montage_mesure(commande=COUPE)
    v = mm.juger(f"Le montage est prêt.\n{MARQUE_BONNE}", evts)
    assert v.niveau == "refus" and any("identité" in p for p in v.problemes)


def test_identity_can_be_declared_out_of_brand_or_draft():
    for valeur in ("hors-marque", "brouillon"):
        marque = MARQUE_BONNE.split("identite=")[0] + f"identite={valeur}"
        assert mm.juger(f"Le montage est prêt.\n{marque}", montage_mesure(commande=COUPE)).niveau is None


def test_the_long_silence_is_refused():
    v = mm.juger("Le montage est prêt.", montage_mesure("OK montage.mp4 {'lufs': -14.0, 'peak': -1.5, 'silence': 2.6}"))
    assert v.niveau == "refus" and any("2.6 s" in p for p in v.problemes)


# --- ce que la porte ne juge pas -------------------------------------------


def test_nothing_is_judged_without_a_render():
    assert mm.juger("Le montage est prêt.", [DEMANDE, appel("ls sorties"), resultat("montage.mp4")]).niveau is None


def test_frames_extracted_from_a_video_are_a_review_not_a_render():
    assert me.rendu_de("ffmpeg -i montage.mp4 -vf fps=1 travail/revue/f_%03d.png") is None


def test_a_measure_only_ffmpeg_is_not_a_render():
    assert me.rendu_de("ffmpeg -i montage.mp4 -af ebur128=peak=true -f null -") is None


def test_the_output_of_an_ffmpeg_cut_is_the_render_and_its_input_is_not():
    assert me.rendu_de(COUPE) == ("video", ["sorties/montage.mp4"])


def test_studio_scripts_render_but_measuring_scripts_do_not():
    assert me.rendu_de("python D:/Montage-Videos/studio/extraits.py spec.json")[0] == "video"
    assert me.rendu_de("python D:/Montage-Videos/studio/flyers.py dossier")[0] == "image"
    assert me.rendu_de("python D:/Montage-Videos/studio/controle.py sorties/a.mp4") is None
    assert me.rendu_de("python scripts/build.py") is None


def test_a_negated_or_quoted_or_questioned_claim_is_not_a_claim():
    for texte in ("Le montage n'est pas prêt.", "Le montage sera prêt quand le son sera mesuré.", "Est-ce que le montage est prêt ?",
                  "Tu écris « montage prêt » trop tôt.", "La vidéo est `prête` selon le script."):
        assert mm.juger(texte, montage_nu()).niveau is None, texte


def test_a_ready_claim_about_something_else_is_not_judged():
    assert mm.juger("Le rapport est prêt, les tests sont verts.", montage_nu()).niveau is None


def test_a_ready_word_on_the_following_sentence_still_belongs_to_the_media():
    assert mm.juger("Voici le montage. C'est prêt.", montage_nu()).niveau == "refus"


def test_an_example_of_the_mark_in_a_code_block_is_not_read():
    texte = f"```\n{MARQUE_BONNE}\n```\nLe montage est prêt."
    assert mm.juger(texte, montage_nu()).niveau == "refus"


def test_a_written_exit_with_a_closed_motive_lets_it_pass():
    for motif in mm.MOTIFS:
        assert mm.juger(f"Le montage est prêt.\n[MESURE-MEDIA-SKIP] motif: {motif}", montage_nu()).niveau is None


def test_an_unknown_motive_or_the_copied_template_is_not_an_exit():
    assert mm.juger("Le montage est prêt.\n[MESURE-MEDIA-SKIP] motif: flemme", montage_nu()).niveau == "refus"
    assert mm.juger("Le montage est prêt.\n[MESURE-MEDIA-SKIP] motif: <brouillon-annonce | pas-livre | sans-objet>",
                    montage_nu()).niveau == "refus"


def test_a_continuation_word_does_not_open_a_new_request_but_a_new_request_does():
    ancien = [DEMANDE, appel(COUPE), resultat("")]
    assert mm.juger("Le montage est prêt.", ancien + [Event("user", text="")]).niveau == "refus"
    assert mm.juger("Le montage est prêt.", ancien + [Event("user", text="nouvelle demande")]).niveau is None


def test_replay_false_positives_are_not_claims():
    """Les faux positifs trouvés au rejeu sur les vrais journaux (2026-12-20) : chacun est devenu un cas étalon."""
    for texte in ("Les formulaires vidéo, carrousel et le lien client suivent leurs droits. Je termine le branchement.",
                  "Le plan est prêt : 15 vidéos, rien n'est filmé.",
                  "Je vérifie en parallèle les neuf vidéos déjà finies, en les transcrivant.",
                  "Plus de débordement. Je lance la vérification de toutes les vidéos livrées.",
                  "Limite audio : une pièce jointe de plus de 20 Mo est refusée. Le correctif est terminé.",
                  "Ta vidéo termine sur le logo, puis le fond noir.", "La vidéo est prête à être mesurée.", "Je livre le script demain.", "Le son final est compris à 96 % par la transcription."):
        assert not mm.affirme_pret(texte), texte


def test_replay_true_claims_are_still_claims():
    for texte in ("Ton montage test est prêt (1 min 49) et je te l'envoie.", "Quatorze vidéos sont prêtes.",
                  "Tes deux miniatures sont prêtes, dans le même dossier.", "La vidéo finale est livrée.",
                  "Voici le montage. C'est prêt.", "Le mixage est terminé.", "The video is ready."):
        assert mm.affirme_pret(texte), texte


def test_replay_a_heredoc_or_a_commit_message_that_names_ffmpeg_is_not_a_render():
    """Trouvé au rejeu : un correctif Elixir écrit par heredoc qui cite `voix.wav` passait pour un rendu audio."""
    assert me.rendu_de("python - <<'E'\ns = 'ffmpeg -i a.mp4 voix.wav'\nE") is None
    assert me.rendu_de('git commit -m "ffmpeg: sortie out.mp4"') is None


def test_frames_extracted_from_a_quoted_input_are_still_a_review():
    assert me.rendu_de('ffmpeg -i "D:/mes rushs/montage final.mp4" -vf fps=1 "D:/revue/f_%03d.png"') is None


def test_an_unknown_script_of_the_identity_folder_is_judged_by_its_name():
    assert me.rendu_de("cd D:/Montage-Videos/Atelier/31-identite && python videos_scenes.py 01 02")[0] == "video"
    assert me.rendu_de("python D:/Montage-Videos/studio/voix.py script.json dossier")[0] == "audio"


def test_a_browser_screenshot_counts_as_an_image_the_eye_received():
    evts = [DEMANDE, appel("python D:/Montage-Videos/Atelier/31-identite/maquette_site.py"), resultat(""),
            Event("call", name="mcp__shinkofa-web__browser_screenshot", text="{}"), resultat("image")]
    assert len(mm.mesures_apres(evts, 1).images) == 1


# --- selon le genre de livrable ---------------------------------------------


def test_an_audio_render_needs_the_sound_measure_only():
    evts = [DEMANDE, appel("ffmpeg -i voix.wav -af loudnorm=I=-14 mix.wav"), resultat("")]
    v = mm.juger("Le mixage est prêt.", evts)
    assert v.niveau == "refus" and all(not p.startswith(("image :", "identité :")) for p in v.problemes)
    evts += [appel("ffmpeg -i mix.wav -af ebur128=peak=true -f null -"), resultat(EBUR_MAUVAIS.replace("-27.2", "-14.2").replace("-9.0", "-1.8"))]
    assert mm.juger("Le mixage est prêt.", evts).niveau == "avis"


def test_an_image_render_needs_one_image_read_and_an_identity():
    evts = [DEMANDE, appel("vectorcraft-cli convert affiche.svg affiche.png"), resultat("")]
    assert mm.juger("L'affiche est prête.", evts).niveau == "refus"   # aucune image lue
    evts += lit("affiche.png")
    v = mm.juger("L'affiche est prête.", evts)
    assert v.niveau == "avis" and any(p.startswith("identité :") for p in v.problemes)   # une image sans identité : avis seulement
    marque = "[MESURE-MEDIA] lufs=sans-son images=1 identite=hors-marque"
    assert mm.juger(f"L'affiche est prête.\n{marque}", evts).niveau is None


def test_a_video_without_a_track_can_say_so_but_must_still_be_seen_and_dressed():
    evts = ([DEMANDE, appel(COUPE_AVEC_IDENTITE), resultat(""), appel("ffmpeg -i sorties/montage.mp4 -vf fps=1 D:/travail/revue/f%d.png"),
             resultat("")] + lit("f1.png", "f2.png", "f3.png"))
    marque = "[MESURE-MEDIA] lufs=sans-son images=3 identite=intro-1-pinceau,fin-1-nuit"
    assert mm.juger(f"La vidéo est prête.\n{marque}", evts).niveau is None



def test_a_peak_above_the_ceiling_is_refused_even_when_the_loudness_is_right():
    v = mm.juger("Le montage est prêt.", montage_mesure("OK montage.mp4 {'lufs': -14.0, 'peak': -0.2, 'silence': 0.5}"))
    assert v.niveau == "refus" and any("crête" in p for p in v.problemes)


def test_a_video_needs_three_images_read_not_fewer():
    for lues in (0, 1, 2):
        v = mm.juger("Le montage est prêt.", montage_mesure(images=lues))
        assert v.niveau == "refus" and any(p.startswith("image :") for p in v.problemes), lues
    assert mm.juger("Le montage est prêt.", montage_mesure(images=3)).niveau == "avis"


def test_the_mark_copied_in_a_code_block_is_not_the_mark():
    v = mm.juger(f"Le montage est prêt.\n```\n{MARQUE_BONNE}\n```", montage_mesure())
    assert v.niveau == "avis" and v.marque is None


def test_the_journal_reader_does_not_take_ok_for_a_new_request(tmp_path):
    lignes = [{"type": "user", "message": {"role": "user", "content": "monte ma vidéo"}},
              {"type": "user", "message": {"role": "user", "content": "ok"}},
              {"type": "user", "message": {"role": "user", "content": "go"}}]
    fichier = tmp_path / "j.jsonl"
    fichier.write_text("\n".join(json.dumps(x) for x in lignes), encoding="utf-8")
    evts = me.evenements(fichier)
    assert [e.text for e in evts] == ["nouvelle demande", "", ""] and me.debut_de_la_demande(evts) == 0


# --- le garde de bout en bout ----------------------------------------------


def _journal(tmp_path: Path, evts: list[Event]) -> str:
    """Un journal JSONL au format du harnais, fabriqué depuis les événements."""
    lignes = []
    for i, e in enumerate(evts):
        if e.kind == "user":
            lignes.append({"type": "user", "message": {"role": "user", "content": e.text or "ok"}})
        elif e.kind == "call":
            entree = {"command": e.text} if e.name in ("Bash", "PowerShell") else {"file_path": e.path}
            lignes.append({"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "tool_use", "id": f"t{i}", "name": e.name, "input": entree}]}})
        else:
            lignes.append({"type": "user", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": f"t{i}", "content": e.text}]}})
    fichier = tmp_path / "journal.jsonl"
    fichier.write_text("\n".join(json.dumps(x) for x in lignes), encoding="utf-8")
    return str(fichier)


def _lancer(payload: dict, tmp_path: Path):
    garde = RAPPEL if payload.get("hook_event_name") == "Stop" else HOOK
    return subprocess.run([sys.executable, str(garde)], input=json.dumps(payload).encode("utf-8"),
                          capture_output=True, timeout=30, cwd=str(tmp_path))


def test_the_stop_hook_leaves_a_reminder_for_the_real_case(tmp_path):
    r = _lancer({"hook_event_name": "Stop", "session_id": "s-media", "transcript_path": _journal(tmp_path, montage_nu()),
                 "last_assistant_message": "Le montage est prêt."}, tmp_path)
    assert r.returncode == 0 and "RAPPEL" in r.stderr.decode("utf-8") and "Contrôle du livrable (avertissement)" in r.stderr.decode("utf-8")


def test_the_stop_hook_stays_silent_on_a_measured_delivery(tmp_path):
    r = _lancer({"hook_event_name": "Stop", "session_id": "s-media", "transcript_path": _journal(tmp_path, montage_mesure()),
                 "last_assistant_message": f"Le montage est prêt.\n{MARQUE_BONNE}"}, tmp_path)
    assert r.returncode == 0 and r.stderr == b""


def test_the_stop_hook_fails_open_without_a_readable_journal(tmp_path):
    r = _lancer({"hook_event_name": "Stop", "session_id": "s", "transcript_path": str(tmp_path / "absent.jsonl"),
                 "last_assistant_message": "Le montage est prêt."}, tmp_path)
    assert r.returncode == 0 and r.stderr == b""


def test_a_session_report_claiming_it_without_the_measure_is_warned_never_blocked(tmp_path):
    rapport = tmp_path / "docs" / "Sessions" / "Session-2026-12-20-001.md"
    rapport.parent.mkdir(parents=True)
    r = _lancer({"hook_event_name": "PreToolUse", "tool_name": "Write", "transcript_path": _journal(tmp_path, montage_nu()),
                 "tool_input": {"file_path": str(rapport), "content": "# Rapport\n- Montage prêt, livré à Jay.\n"}}, tmp_path)
    assert r.returncode == 0 and "Contrôle du livrable (avertissement)" in r.stderr.decode("utf-8") and "BLOCKED" not in r.stderr.decode("utf-8")


def test_a_session_report_with_the_measure_passes_and_another_file_is_never_judged(tmp_path):
    rapport = tmp_path / "docs" / "Sessions" / "Session-2026-12-20-001.md"
    rapport.parent.mkdir(parents=True)
    journal = _journal(tmp_path, montage_mesure())
    ok = _lancer({"hook_event_name": "PreToolUse", "tool_name": "Write", "transcript_path": journal,
                  "tool_input": {"file_path": str(rapport), "content": f"- Montage prêt.\n{MARQUE_BONNE}\n"}}, tmp_path)
    autre = _lancer({"hook_event_name": "PreToolUse", "tool_name": "Write", "transcript_path": _journal(tmp_path, montage_nu()),
                     "tool_input": {"file_path": str(tmp_path / "notes.md"), "content": "Montage prêt."}}, tmp_path)
    assert ok.returncode == 0 and autre.returncode == 0 and autre.stderr == b""


# --- défauts trouvés par la relecture indépendante (2026-12-20) : chacun est un cas étalon -------------------------


LOUDNORM_27 = ('{ "input_i" : "-27.03", "input_tp" : "-9.50", "input_lra" : "3.1", "output_i" : "-14.05", '
               '"output_tp" : "-1.50", "target_offset" : "0.05" }')


def test_review_1_loudnorm_output_is_a_simulation_not_the_file():
    evts = [DEMANDE, appel(COUPE_AVEC_IDENTITE), resultat(""),
            appel("ffmpeg -i sorties/montage.mp4 -af loudnorm=I=-14:print_format=json -f null -"), resultat(LOUDNORM_27),
            appel("ffmpeg -i sorties/montage.mp4 -af silencedetect=noise=-38dB:d=0.3 -f null -"),
            resultat("silence_duration: 0.4")] + EXTRACTION + lit("a.png", "b.png", "c.png")
    v = mm.juger("La vidéo est prête.", evts)
    assert v.niveau == "refus" and any("-27.03" in p for p in v.problemes)


def test_review_2_a_report_written_on_a_later_request_still_sees_the_render():
    evts = montage_nu() + [Event("user", text="nouvelle demande")]
    assert mm.juger("La vidéo est prête.", evts).niveau is None
    assert mm.juger("La vidéo est prête.", evts, toute_la_seance=True).niveau == "refus"


def test_review_3_a_measure_of_another_file_does_not_count():
    evts = [DEMANDE, appel(COUPE_AVEC_IDENTITE), resultat(""),
            appel("python controle.py sorties/montage.mp4"), resultat(CONTROLE_MAUVAIS),
            appel("python controle.py D:/ref/autre.mp4"), resultat(CONTROLE_BON)] + lit("a.png", "b.png", "c.png")
    v = mm.juger("La vidéo est prête.", evts)
    assert v.niveau == "refus" and any("-27.2" in p for p in v.problemes)


def test_review_3_images_read_before_any_look_at_the_render_do_not_count():
    evts = ([DEMANDE, appel(COUPE_AVEC_IDENTITE), resultat("")] + lit("logo.png", "b.png", "c.png")
            + [appel("python controle.py sorties/montage.mp4"), resultat(CONTROLE_BON)])
    v = mm.juger("La vidéo est prête.", evts)
    assert v.niveau == "refus" and any("image" in p for p in v.problemes)


def test_review_4_silencedetect_that_prints_nothing_is_a_measure_of_zero():
    evts = [DEMANDE, appel(COUPE_AVEC_IDENTITE), resultat(""),
            appel("ffmpeg -i sorties/montage.mp4 -af ebur128=peak=true,silencedetect=noise=-38dB:d=0.3 -f null -"),
            resultat(EBUR_MAUVAIS.replace("-27.2", "-14.0").replace("-9.0", "-1.5"))] + EXTRACTION + lit("a.png", "b.png", "c.png")
    assert mm.juger("La vidéo est prête.", evts).niveau == "avis"


def test_review_5_scene_py_is_a_still_visual_not_a_video():
    assert me.rendu_de("python D:/Montage-Videos/studio/scene.py affiche.vectorcraft")[0] == "image"


def test_review_remark_ffmpeg_by_full_path_is_a_render():
    for cmd in ('"C:\\ffmpeg\\bin\\ffmpeg.exe" -i a.mp4 b.mp4', "/usr/bin/ffmpeg -i a.mp4 b.mp4", "D:/tools/ffmpeg/bin/ffmpeg.exe -i a.mp4 b.mp4"):
        assert me.rendu_de(cmd) is not None, cmd
    assert me.rendu_de("cd /d/tools/ffmpeg/ && ls") is None


def test_review_remark_the_claim_is_judged_on_its_clause():
    for texte in ("La vidéo est prête, tu peux la publier quand tu veux.", "La vidéo est prête, je regarde encore une image.",
                  "On a fini : la vidéo est prête.", "Je lance le rendu final puis la vidéo est prête.", "La vidéo est terminee."):
        assert mm.affirme_pret(texte), texte
    for texte in ("Si la vidéo est bonne, elle est prête.", "Ce n'est pas prêt, je vérifie la vidéo."):
        assert not mm.affirme_pret(texte), texte


# --- deuxième relecture (2026-12-20) : on juge l'objet dont parle la phrase, pas « le dernier rendu » ------------------

MINIATURE = "magick fond.png -resize 1280x720 out/miniature.png"


def test_review2_1_a_thumbnail_made_after_the_video_does_not_hide_the_unmeasured_video():
    evts = ([DEMANDE, appel(COUPE_AVEC_IDENTITE), resultat(""), appel("python controle.py sorties/montage.mp4"),
             resultat(CONTROLE_MAUVAIS), appel(MINIATURE), resultat("")] + lit("miniature.png"))
    v = mm.juger("La vidéo est prête.", evts)
    assert v.niveau == "refus" and any("-27.2" in p for p in v.problemes)


def test_review2_1_a_measured_video_followed_by_its_thumbnail_is_not_refused():
    evts = montage_mesure() + [appel(MINIATURE), resultat("")] + lit("miniature.png")
    assert mm.juger(f"La vidéo est prête.\n{MARQUE_BONNE}", evts).niveau is None


def test_review2_2_images_of_another_folder_do_not_count_even_after_a_look_at_the_file():
    evts = [DEMANDE, appel(COUPE_AVEC_IDENTITE), resultat(""), appel("python controle.py sorties/montage.mp4"),
            resultat(CONTROLE_BON), appel("ls sorties/montage.mp4"), resultat("")] + [
        Event("call", name="Read", path=f"D:/ancien/{n}.png") for n in "abc"]
    v = mm.juger("La vidéo est prête.", evts)
    assert v.niveau == "refus" and any("image" in p for p in v.problemes)


def test_review2_3_parallel_results_are_matched_by_call_id():
    evts = [DEMANDE, appel(COUPE_AVEC_IDENTITE), resultat(""),
            Event("call", name="Bash", text="python controle.py sorties/montage.mp4", ident="a"),
            Event("call", name="Bash", text="ls D:/autre", ident="b"),
            Event("result", text="", ident="b"), Event("result", text=CONTROLE_BON, ident="a")] + lit("i0.png", "i1.png", "i2.png")
    evts.insert(3, appel("ffmpeg -i sorties/montage.mp4 -vf fps=1 D:/travail/revue/i%d.png"))
    evts.insert(4, resultat(""))
    assert mm.mesures_apres(evts, 1, ["sorties/montage.mp4"]).lufs == [-14.1]


def test_review2_4_a_measure_of_a_file_with_a_longer_name_does_not_count():
    evts = [DEMANDE, appel(COUPE_AVEC_IDENTITE), resultat(""), appel("python controle.py out/ancien-montage.mp4"),
            resultat(CONTROLE_BON)]
    assert mm.mesures_apres(evts, 1, ["sorties/montage.mp4"]).lufs == []


def test_review2_4_a_move_to_the_final_name_is_a_render():
    assert me.rendu_de("mv tmp.mp4 out/montage.mp4")[0] == "video"
    assert me.rendu_de('cp "a b.wav" out/voix.wav')[0] == "audio"
    assert me.rendu_de("mv a.txt b.txt") is None


# --- troisième relecture (2026-12-20) : l'unité jugée est le FICHIER rendu -------------------------------------------------


def test_review3_f1_video_and_thumbnail_named_together_with_one_mark_pass():
    evts = montage_mesure() + [appel(MINIATURE), resultat("")] + lit("miniature.png")
    v = mm.juger(f"Le montage et la miniature sont prêts.\n{MARQUE_BONNE}", evts)
    assert v.niveau is None, v.problemes


def test_review3_f2_the_word_sont_is_not_the_word_son_and_a_transcription_track_is_not_judged():
    evts = montage_mesure() + [appel("ffmpeg -i rush.mp4 -vn -ac 1 voix.wav"), resultat("")]
    assert mm.juger(f"Les vidéos sont prêtes.\n{MARQUE_BONNE}", evts).niveau is None


def test_review3_f3_a_move_after_the_measure_keeps_the_measure():
    for rangement in ("mv sorties/montage.mp4 livrables/", "cp sorties/montage.mp4 livrables/final.mp4"):
        evts = montage_mesure() + [appel(rangement), resultat("")]
        assert mm.juger(f"La vidéo est prête.\n{MARQUE_BONNE}", evts).niveau is None, rangement


def test_review3_f4_a_report_judges_every_video_file_of_the_session_not_only_the_last():
    evts = ([DEMANDE, appel("ffmpeg -y -i a.mp4 sorties/A.mp4"), resultat(""), Event("user", text="nouvelle demande")]
            + montage_mesure()[1:])
    v = mm.juger("Les deux vidéos sont prêtes.", evts, toute_la_seance=True)
    assert v.niveau == "refus"


def test_review3_a_relative_dot_folder_is_the_same_folder():
    evts = [DEMANDE, appel(COUPE_AVEC_IDENTITE), resultat(""), appel("python controle.py sorties/montage.mp4"),
            resultat(CONTROLE_BON), appel("ffmpeg -i sorties/montage.mp4 -vf fps=1 ./revue/i%03d.png"), resultat("")] + [
        Event("call", name="Read", path=f"D:/p/revue/i00{n}.png") for n in "123"]
    assert mm.mesures_apres(evts, 1, ["sorties/montage.mp4"]).images


# --- quatrième relecture (2026-12-20) : un fichier livré n'est pas un fichier intermédiaire --------------------------------


def test_review4_1_segments_then_concat_only_the_final_file_is_judged():
    evts = ([DEMANDE, appel("ffmpeg -i rush.mp4 -ss 0 -to 9 seg1.mp4"), resultat(""), appel("ffmpeg -i rush.mp4 -ss 20 -to 40 seg2.mp4"),
             resultat(""), appel("ffmpeg -i intro-1-pinceau.mp4 -i seg1.mp4 -i seg2.mp4 -filter_complex concat=n=3 sorties/montage.mp4"),
             resultat(""), appel("python controle.py sorties/montage.mp4"), resultat(CONTROLE_BON)] + EXTRACTION
            + lit("i0.png", "i1.png", "i2.png"))
    marque = MARQUE_BONNE.split("identite=")[0] + "identite=intro-1-pinceau"
    assert mm.juger(f"Le montage est prêt.\n{marque}", evts).niveau is None


def test_review4_1_a_safety_copy_of_an_original_is_not_a_deliverable():
    evts = montage_mesure() + [appel("cp rush.mp4 rush-original.mp4"), resultat("")]
    assert mm.juger(f"La vidéo est prête.\n{MARQUE_BONNE}", evts).niveau is None


def test_review4_2_images_of_the_first_version_do_not_cover_the_second_version():
    evts = (montage_mesure() + [appel("ffmpeg -i sorties/montage.mp4 -af volume=0.05 sorties/final.mp4"), resultat(""),
                                appel("python controle.py sorties/final.mp4"), resultat(CONTROLE_BON)])
    v = mm.juger("Le montage final est prêt.", evts)
    assert v.niveau == "refus" and any("image" in p for p in v.problemes)


# --- cinquième relecture (2026-12-20) : ranger un fichier ne le fait pas disparaître ----------------------------------------


def test_review5_an_unmeasured_video_moved_to_its_folder_is_still_refused():
    for rangement in ("mv sorties/montage.mp4 livrables/", "cp sorties/montage.mp4 livrables/final.mp4"):
        evts = [DEMANDE, appel(COUPE), resultat(""), appel(rangement), resultat("")]
        assert mm.juger("Le montage est prêt.", evts).niveau == "refus", rangement


def test_review5_a_replacement_by_move_is_judged_on_the_final_name():
    evts = [DEMANDE, appel("ffmpeg -i rush.mp4 montage.mp4"), resultat(""), appel("ffmpeg -i montage.mp4 -af loudnorm tmp.mp4"),
            resultat(""), appel("mv tmp.mp4 montage.mp4"), resultat("")]
    assert me.rendus_par_fichier(evts) and mm.juger("Le montage est prêt.", evts).niveau == "refus"


def test_review5_an_audio_track_taken_from_a_delivered_video_does_not_consume_it():
    evts = montage_mesure() + [appel("ffmpeg -i sorties/montage.mp4 -vn -ar 16000 voix.wav"), resultat("")]
    assert mm.juger(f"Le montage est prêt.\n{MARQUE_BONNE}", evts).niveau is None


def test_no_live_text_of_the_media_guard_promises_a_refusal_again():
    """Décision du 2026-12-20 : le garde AVERTIT. Deux relectures de suite ont trouvé des textes qui promettaient encore un refus :
    ce test garde les phrases fautives hors des textes vivants (les emplois historiques ou internes ne sont pas dans cette liste)."""
    import json as _json
    racine = Path(__file__).resolve().parents[3]
    interdit = ("REFUS réel", "blocage de l'écriture", "bloquer l'écriture", "code 2)", "refuse un « pret »", "refuse l'écriture",
                "qui refuse « prêt »", "refuser « prêt »", "un refus rare", "le garde refuse sur le **rapport**", "garde de fin de tour `quality/media-mesure-check")
    textes = {p: (racine / p).read_text(encoding="utf-8") for p in (
        ".claude/rules-ondemand/Video-Son-Mesure.md", ".claude/rules-ondemand/Identite-Et-Design.md", ".claude/rules-ondemand/annexes.json",
        ".claude/hooks/quality/media-mesure-check.py", ".claude/hooks/quality/media-mesure-rappel.py", ".claude/hooks/lib/media_mesure.py")}
    reglages = _json.loads((racine / ".claude/settings.json").read_text(encoding="utf-8"))
    textes["settings.json (media)"] = "\n".join(
        h.get("description", "") for groupe in reglages["hooks"].values() for bloc in groupe for h in bloc["hooks"] if "media-mesure" in h.get("command", ""))
    fautes = [(p, f) for p, t in textes.items() for f in interdit if f in t]
    assert not fautes, fautes
