"""guards/chantier-check.py — préparation puis chantier (Jay 2026-12-22).

Hors chantier, deux gestes sont refusés : lancer une séance, écrire du code dans un dépôt. Le chantier s'ouvre par la commande
`/demarrer` que Jay lance lui-même ; aucune de ses phrases ne la remplace (l'ancien garde refusait « Lance les cinq » et acceptait
« Lance tout »). Le clic de Jay sur une carte reste un accord, écrit par l'application.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / "guards" / "chantier-check.py"
START = "mcp__ccd_session__start_session"
HAND = "mcp__ccd_session__hand_off_to_session"
APRES = "2099-01-01T10:00:00.000Z"
AVANT = "2026-12-01T10:00:00.000Z"
COMMANDE = "<command-message>demarrer</command-message>\n<command-name>/demarrer</command-name>"


def jay(texte, ts: str = APRES) -> dict:
    return {"type": "user", "timestamp": ts, "origin": {"kind": "human"}, "message": {"role": "user", "content": texte}}


def takumi(texte: str) -> dict:
    return {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": texte}]}}


def machine(texte: str) -> dict:
    return {"type": "user", "timestamp": APRES, "message": {"role": "user", "content": texte}}


def journal(tmp_path: Path, entrees: list[dict]) -> str:
    p = tmp_path / "t.jsonl"
    p.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in entrees) + "\n", encoding="utf-8")
    return str(p)


def run(outil: str, transcript: str | None, session: str | None = None, dossier: Path | None = None, **entree) -> subprocess.CompletedProcess:
    data = {"tool_name": outil, "tool_input": entree}
    if transcript is not None:
        data["transcript_path"] = transcript
    if session:
        data["session_id"] = session
    return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(data).encode(), capture_output=True, timeout=60, cwd=dossier,
                          env={"PATH": "/usr/bin:/bin", "SYSTEMROOT": "C:/Windows", "FRICTION_LOG_OFF": "1"})


def depot(tmp_path: Path) -> Path:
    racine = tmp_path / "depot"
    (racine / ".git").mkdir(parents=True)
    (racine / "src").mkdir()
    return racine


PREPARATION = [jay("Regarde la méthode et dis-moi")]
CHANTIER = [jay("Regarde"), takumi("Voici le plan."), jay(COMMANDE)]
DELEGUEE = [machine("Background (from the session that started this one): fais la brique")]


# --- lancer une séance ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("initiation", ["offer", "own_initiative"])
def test_une_carte_proposee_passe_toujours(tmp_path, initiation):
    assert run(START, journal(tmp_path, PREPARATION), initiation=initiation, title="X").returncode == 0


@pytest.mark.parametrize("phrase", ["Lance les cinq", "Lance tout", "vas-y", "oui, lance la séance", "Ok, démarre le premier chantier"])
def test_en_preparation_aucune_phrase_de_jay_ne_lance_une_seance(tmp_path, phrase):
    r = run(START, journal(tmp_path, [jay(phrase)]), initiation="user_asked", title="X", prompt=f'[ACCORD-JAY] "{phrase}"')
    assert r.returncode == 2
    assert "/demarrer" in r.stderr.decode("utf-8") and "offer" in r.stderr.decode("utf-8")


def test_chantier_ouvert_le_lancement_passe(tmp_path):
    t = journal(tmp_path, CHANTIER)
    assert run(START, t, initiation="user_asked", title="X", prompt="Mission.").returncode == 0
    assert run(HAND, t, title="X", remaining_plan="Fais X.").returncode == 0


def test_en_preparation_le_transfert_est_refuse(tmp_path):
    assert run(HAND, journal(tmp_path, PREPARATION), title="X", remaining_plan="Fais X.").returncode == 2


def test_un_message_de_jay_apres_la_commande_referme_le_chantier(tmp_path):
    t = journal(tmp_path, CHANTIER + [takumi("Fait."), jay("Lance aussi une séance pour le reste")])
    assert run(START, t, initiation="user_asked", title="X", prompt="Mission.").returncode == 2


def test_une_seance_deleguee_peut_lancer(tmp_path):
    assert run(START, journal(tmp_path, DELEGUEE), initiation="user_asked", title="X", prompt="Mission.").returncode == 0


@pytest.mark.parametrize("transcript", [None, "absent.jsonl"])
def test_sans_journal_le_lancement_est_refuse(transcript):
    assert run(START, transcript, initiation="user_asked", title="X", prompt="Mission.").returncode == 2


def test_une_seance_ancienne_ne_lance_pas_sans_la_commande(tmp_path):
    assert run(START, journal(tmp_path, [jay("Lance tout", AVANT)]), initiation="user_asked", title="X").returncode == 2


# --- le clic de Jay sur une carte (écrit par l'application) -----------------------------------------------------------

TASK = "task_3a2f895d"
CLIC = ('The user chose "New session" — the session is already opening for "Cadre de maîtrise" (task_id: ' + TASK + '). '
        'Write its brief now: call start_session once more with exactly proposal_id "' + TASK + '", prompt (...) — no other arguments.')


def carte(tid="toolu_offer", outil=START, texte=CLIC) -> list[dict]:
    appel = {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": tid, "name": outil, "input": {"initiation": "offer", "title": "Cadre"}}]}}
    retour = {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": tid, "content": [{"type": "text", "text": texte}]}]}}
    return [appel, retour]


def test_le_clic_sur_la_carte_vaut_accord_en_preparation(tmp_path):
    t = journal(tmp_path, PREPARATION + carte())
    assert run(START, t, proposal_id=TASK, prompt="Mission.", background="Contexte.").returncode == 0


def test_le_clic_d_une_autre_carte_ne_vaut_pas(tmp_path):
    assert run(START, journal(tmp_path, PREPARATION + carte()), proposal_id="task_autre", prompt="Mission.").returncode == 2


def test_une_carte_proposee_mais_pas_cliquee_ne_vaut_pas(tmp_path):
    propose = 'Proposed "Cadre" (task_id: ' + TASK + '). The user sees a card and nothing runs until they start it.'
    assert run(START, journal(tmp_path, PREPARATION + carte(texte=propose)), proposal_id=TASK, prompt="Mission.").returncode == 2


def test_la_phrase_du_clic_tapee_ou_rendue_par_un_autre_outil_ne_vaut_pas(tmp_path):
    assert run(START, journal(tmp_path, [jay(CLIC)]), proposal_id=TASK, prompt="Mission.").returncode == 2
    assert run(START, journal(tmp_path, PREPARATION + carte(outil="Bash")), proposal_id=TASK, prompt="Mission.").returncode == 2


@pytest.mark.parametrize("champs", [{"initiation": "user_asked"}, {"title": "Autre chose"}, {"cwd": "D:/autre"}, {"model": "x"}])
def test_le_clic_ne_couvre_que_la_suite_exacte_de_la_carte(tmp_path, champs):
    assert run(START, journal(tmp_path, PREPARATION + carte()), proposal_id=TASK, prompt="Mission.", **champs).returncode == 2


def test_le_clic_ne_couvre_pas_un_transfert(tmp_path):
    assert run(HAND, journal(tmp_path, PREPARATION + carte()), title="X", remaining_plan=f"proposal_id {TASK}").returncode == 2


def test_un_clic_n_est_plus_valable_apres_un_nouveau_message_de_jay(tmp_path):
    t = journal(tmp_path, PREPARATION + carte() + [jay("finalement non, pas maintenant")])
    assert run(START, t, proposal_id=TASK, prompt="Mission.").returncode == 2


def test_un_clic_est_annule_par_un_message_envoye_pendant_le_travail(tmp_path):
    en_file = {"type": "attachment", "attachment": {"type": "queued_command", "prompt": "finalement non", "origin": {"kind": "human"}}}
    t = journal(tmp_path, PREPARATION + carte() + [takumi("Je rédige le brief."), en_file])
    assert run(START, t, proposal_id=TASK, prompt="Mission.").returncode == 2


def test_un_clic_reste_valable_quand_seul_takumi_a_parle_depuis(tmp_path):
    t = journal(tmp_path, PREPARATION + carte() + [takumi("Je rédige le brief.")])
    assert run(START, t, proposal_id=TASK, prompt="Mission.").returncode == 0


# --- écrire du code ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("outil,nom", [("Write", "app.py"), ("Edit", "page.tsx"), ("MultiEdit", "lib.ex"), ("Write", "style.css"),
                                       ("Write", "maquette.html"), ("Edit", "APP.PY"), ("Write", "page.astro"), ("Write", "x.php"),
                                       ("Write", "lance.bat"), ("Edit", "mod.mts"), ("Write", "app.dart")])
def test_en_preparation_le_code_d_un_depot_est_refuse(tmp_path, outil, nom):
    r = run(outil, journal(tmp_path, PREPARATION), file_path=str(depot(tmp_path) / "src" / nom), content="x")
    assert r.returncode == 2
    assert "/demarrer" in r.stderr.decode("utf-8")


@pytest.mark.parametrize("chemin", ["docs/maquette.html", "docs/Maquettes/accueil.html", "Docs/maquette/style.css"])
def test_une_maquette_rangee_dans_les_documents_se_prepare(tmp_path, chemin):
    """La conception demande une maquette validée AVANT le plan : c'est de la préparation, pas le produit (relecture du 2026-12-22)."""
    assert run("Write", journal(tmp_path, PREPARATION), file_path=str(depot(tmp_path) / chemin), content="x").returncode == 0


@pytest.mark.parametrize("chemin", ["docs/outil.py", "src/docs/page.html", "docs/app.tsx"])
def test_le_dossier_des_documents_n_ouvre_pas_le_code(tmp_path, chemin):
    assert run("Write", journal(tmp_path, PREPARATION), file_path=str(depot(tmp_path) / chemin), content="x").returncode == 2


def test_en_preparation_un_carnet_est_refuse(tmp_path):
    assert run("NotebookEdit", journal(tmp_path, PREPARATION), notebook_path=str(depot(tmp_path) / "essai.ipynb")).returncode == 2


@pytest.mark.parametrize("nom", ["Notes.md", "plan.json", "donnees.yaml", "memoire.txt", "sans_extension"])
def test_en_preparation_notes_et_documents_restent_libres(tmp_path, nom):
    assert run("Write", journal(tmp_path, PREPARATION), file_path=str(depot(tmp_path) / nom), content="x").returncode == 0


def test_en_preparation_un_script_d_essai_hors_depot_reste_libre(tmp_path):
    assert run("Write", journal(tmp_path, PREPARATION), file_path=str(tmp_path / "brouillon" / "mesure.py"), content="x").returncode == 0


@pytest.mark.parametrize("entrees", [
    CHANTIER,
    DELEGUEE,
    [jay("Fais l'écran", AVANT), takumi("ok"), jay("continue")],  # séance commencée avant l'activation
    [machine("<task-notification>x</task-notification>")],          # personne n'a encore parlé : inconnu
    CHANTIER + [takumi("[ARRET] sortant : réécrire l'historique publié"), jay("oui")],
])
def test_hors_preparation_le_code_passe(tmp_path, entrees):
    assert run("Write", journal(tmp_path, entrees), file_path=str(depot(tmp_path) / "src" / "app.py"), content="x").returncode == 0


@pytest.mark.parametrize("transcript", [None, "absent.jsonl"])
def test_sans_journal_le_code_passe(tmp_path, transcript):
    assert run("Write", transcript, file_path=str(depot(tmp_path) / "src" / "app.py"), content="x").returncode == 0


def test_un_appel_sans_chemin_ou_d_un_autre_outil_passe(tmp_path):
    t = journal(tmp_path, PREPARATION)
    assert run("Write", t, content="x").returncode == 0
    assert run("Read", t, file_path=str(depot(tmp_path) / "src" / "app.py")).returncode == 0


def test_la_memoire_de_seance_ne_change_pas_le_verdict(tmp_path):
    """Deux appels de la même séance : le second reprend la lecture du premier et voit la commande arrivée entre-temps."""
    racine = depot(tmp_path)
    p = tmp_path / "t.jsonl"
    p.write_text(json.dumps(jay("Regarde")) + "\n", encoding="utf-8")
    cible = str(racine / "src" / "app.py")
    assert run("Write", str(p), session="s-memo-1", dossier=racine, file_path=cible, content="x").returncode == 2
    assert list(racine.rglob("temps*")), "la mémoire de séance doit être rangée dans le dépôt de la séance"
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(takumi("Plan prêt.")) + "\n" + json.dumps(jay(COMMANDE)) + "\n")
    assert run("Write", str(p), session="s-memo-1", dossier=racine, file_path=cible, content="x").returncode == 0
