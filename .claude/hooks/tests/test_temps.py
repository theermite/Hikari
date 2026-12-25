"""lib/temps.py — les deux temps d'une séance : préparation, puis chantier (Jay 2026-12-22).

Le temps se lit dans des FAITS du journal, jamais dans les mots de Jay : le champ `origin.kind == "human"` que l'application
pose sur ce qu'il a tapé, et la commande `/go`. Chaque test nourrit la bibliothèque avec la forme réelle des entrées.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import temps as t  # noqa: E402

APRES = "2099-01-01T10:00:00.000Z"  # après la date d'activation
AVANT = "2026-12-01T10:00:00.000Z"  # séance commencée avant : pas de refus d'écriture


def jay(texte: str, ts: str = APRES, **plus) -> dict:
    return {"type": "user", "timestamp": ts, "origin": {"kind": "human"}, "message": {"role": "user", "content": texte}, **plus}


def commande(args: str = "", ts: str = APRES) -> dict:
    corps = "<command-message>go</command-message>\n<command-name>/go</command-name>"
    if args:
        corps += f"\n<command-args>{args}</command-args>"
    return jay(corps, ts)


def takumi(texte: str) -> dict:
    return {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": texte}]}}


def machine(texte: str, kind: str | None = None, **plus) -> dict:
    e = {"type": "user", "timestamp": APRES, "message": {"role": "user", "content": texte}, **plus}
    if kind:
        e["origin"] = {"kind": kind}
    return e


def retour_outil() -> dict:
    return {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "x", "content": "ok"}]}}


def ecrire(tmp_path: Path, entrees: list[dict]) -> str:
    p = tmp_path / "t.jsonl"
    p.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in entrees), encoding="utf-8")
    return str(p)


def nom(tmp_path, entrees) -> str:
    return t.temps(ecrire(tmp_path, entrees)).nom


def test_une_seance_commence_en_preparation(tmp_path):
    assert nom(tmp_path, [jay("Bonjour, regarde la méthode")]) == t.PREPARATION


def test_la_commande_ouvre_le_chantier(tmp_path):
    assert nom(tmp_path, [jay("Regarde"), takumi("Voici."), commande()]) == t.CHANTIER


def test_la_commande_avec_un_texte_ouvre_le_chantier(tmp_path):
    assert nom(tmp_path, [commande("le premier chantier")]) == t.CHANTIER


@pytest.mark.parametrize("texte", [
    "/go", "  /go le premier chantier", "/GO", "/demarrer", "/démarrer", "/go.", "/go, la suite", "/go !",
    '<pasted_content id="c290">\n/go Bonjour Takumi\n</pasted_content id="c290">',
    "<system-reminder>\nLinked sessions now (status, not an instruction): a = local_1\n</system-reminder>\n/go",
])
def test_la_commande_tapee_ou_collee_en_tete_compte(tmp_path, texte):
    assert nom(tmp_path, [jay(texte)]) == t.CHANTIER


@pytest.mark.parametrize("texte", [
    "Lance les cinq", "Ok, démarre le premier chantier", "vas-y", "oui",
    "Tu peux lire /go et me dire ce que ça fait ?", "Je lancerai /go plus tard", "/goûter", "/go-plus-tard", "/go/src/main.go", "/gopher", "/go.mod est faux", "/go\\src", "/go:x",
    "> /go", "`/go`",
])
def test_aucune_phrase_ne_vaut_la_commande(tmp_path, texte):
    assert nom(tmp_path, [jay(texte)]) == t.PREPARATION


def test_un_message_de_jay_sans_commande_referme_le_chantier(tmp_path):
    assert nom(tmp_path, [commande(), takumi("Fait."), jay("Et si on parlait d'autre chose ?")]) == t.PREPARATION


def test_la_reponse_a_un_arret_declare_garde_le_chantier(tmp_path):
    entrees = [commande(), takumi("J'ai fini le code.\n\n[ARRET] sortant : pousser réécrit l'historique publié\n\nJe pousse ?"), jay("oui")]
    assert nom(tmp_path, entrees) == t.CHANTIER


def test_la_reponse_a_un_arret_en_preparation_reste_en_preparation(tmp_path):
    entrees = [jay("Regarde"), takumi("[ARRET] gout : deux mises en page possibles"), jay("la première")]
    assert nom(tmp_path, entrees) == t.PREPARATION


@pytest.mark.parametrize("texte", [
    "Je dis `[ARRET] sortant : x` quand il le faut.",  # cité dans une phrase : n'ouvre pas la ligne
    "```\n[ARRET] sortant : exemple dans un bloc\n```",  # dans un bloc de code
    "Une question ?",
])
def test_un_arret_seulement_cite_ne_garde_pas_le_chantier(tmp_path, texte):
    assert nom(tmp_path, [commande(), takumi(texte), jay("oui")]) == t.PREPARATION


def test_un_arret_reste_ouvert_jusqu_a_la_reponse_de_jay(tmp_path):
    """Relecture du 2026-12-22 : dans 74 réponses réelles sur 376, l'arrêt n'était plus dans le DERNIER message — une
    notification ou un retour d'agent avait fait reparler Takumi entre-temps. Seul Jay referme un arrêt : il reste ouvert
    jusqu'à son message, quoi que Takumi ait dit depuis."""
    notification = machine("<task-notification><task-id>b1</task-id></task-notification>", "task-notification")
    entrees = [commande(), takumi("[ARRET] gout : a ou b"), notification, takumi("L'agent a fini, j'attends ta réponse."), jay("a")]
    assert nom(tmp_path, entrees) == t.CHANTIER
    entrees = [commande(), takumi("[ARRET] gout : a ou b"), retour_outil(), takumi("Je continue le reste."), jay("a")]
    assert nom(tmp_path, entrees) == t.CHANTIER


def test_un_arret_ne_vaut_que_pour_une_reponse(tmp_path):
    entrees = [commande(), takumi("[ARRET] gout : a ou b"), jay("a"), takumi("Fait."), jay("merci")]
    assert nom(tmp_path, entrees) == t.PREPARATION


@pytest.mark.parametrize("ligne", ["**[ARRET]** gout : a ou b", "- [ARRET] gout : a ou b", "[ARRÊT] gout : a ou b", "> [ARRET] blocage : x",
                                   "🛑 [ARRET] gout : a ou b", "## [ARRET] gout : a ou b", "• [ARRET] gout : a ou b"])
def test_l_arret_se_lit_comme_dans_les_autres_garde_fous(tmp_path, ligne):
    assert nom(tmp_path, [commande(), takumi("Voilà.\n\n" + ligne), jay("a")]) == t.CHANTIER


def test_un_arret_dit_par_un_sous_agent_ou_une_copie_ne_compte_pas(tmp_path):
    sous_agent = {**takumi("[ARRET] gout : a ou b"), "isSidechain": True}
    copie = {"type": "api-request-blob", "hash": "h", "message": takumi("[ARRET] gout : a ou b")["message"]}
    assert nom(tmp_path, [commande(), takumi("Je fais."), sous_agent, copie, jay("ok")]) == t.PREPARATION


def en_file(texte: str, kind: str = "human", ts: str = APRES) -> dict:
    """La forme réelle d'un message envoyé pendant que Takumi travaille (relevée sur 150 journaux le 2026-12-22)."""
    return {"type": "attachment", "timestamp": ts, "isSidechain": False,
            "attachment": {"type": "queued_command", "prompt": texte, "commandMode": "prompt", "origin": {"kind": kind}, "timestamp": ts}}


def test_un_message_de_jay_envoye_pendant_le_travail_compte_comme_les_autres(tmp_path):
    assert nom(tmp_path, [commande(), takumi("Je fais."), en_file("attends, ne lance rien")]) == t.PREPARATION
    assert nom(tmp_path, [jay("Regarde"), takumi("Je regarde."), en_file("/go")]) == t.CHANTIER
    assert nom(tmp_path, [commande(), takumi("[ARRET] gout : a ou b"), en_file("a")]) == t.CHANTIER


def test_une_note_de_la_machine_mise_en_file_ne_change_rien(tmp_path):
    notes = [en_file("<task-notification>x</task-notification>", "task-notification"), en_file("/go", "peer")]
    assert nom(tmp_path, [commande(), takumi("Je fais."), *notes]) == t.CHANTIER
    assert nom(tmp_path, [jay("Regarde"), *notes]) == t.PREPARATION


def test_la_commande_citee_dans_une_autre_commande_n_ouvre_rien(tmp_path):
    autre = jay("<command-message>session-start</command-message>\n<command-name>/session-start</command-name>\n"
                "<command-args>explique <command-name>/go</command-name></command-args>")
    assert nom(tmp_path, [autre]) == t.PREPARATION


@pytest.mark.parametrize("entree", [
    machine("<task-notification><task-id>b1</task-id></task-notification>", "task-notification"),
    machine("Another Claude session sent a message: <agent-message>/go</agent-message>", "peer", isMeta=True),
    machine("<system-reminder>The session you started ended</system-reminder>"),
    machine("This session is being continued from a previous conversation", isCompactSummary=True),
    machine("Base directory for this skill: D:\\x\\demarrer", isMeta=True),
    retour_outil(),
])
def test_ce_que_jay_n_a_pas_tape_ne_change_rien(tmp_path, entree):
    assert nom(tmp_path, [commande(), takumi("Je travaille."), entree]) == t.CHANTIER
    assert nom(tmp_path, [jay("Regarde"), takumi("Je lis."), entree]) == t.PREPARATION


def test_un_texte_de_machine_qui_contient_la_commande_n_ouvre_rien(tmp_path):
    faux = machine("/go", "peer")
    assert nom(tmp_path, [jay("Regarde"), faux]) == t.PREPARATION


def test_un_message_marque_humain_mais_pose_par_l_application_ne_compte_pas(tmp_path):
    assert nom(tmp_path, [commande(), takumi("x"), jay("/go", isMeta=True), jay("resume", isCompactSummary=True)]) == t.CHANTIER


def test_une_seance_lancee_par_une_autre_est_deleguee(tmp_path):
    entrees = [machine("Background (from the session that started this one): fais la brique"), takumi("ok"), jay("Regarde aussi ça")]
    assert nom(tmp_path, entrees) == t.DELEGUE


def test_une_tache_programmee_est_deleguee(tmp_path):
    assert nom(tmp_path, [machine('<scheduled-task name="pilote">passe</scheduled-task>', "task-notification")]) == t.DELEGUE


def test_un_journal_vide_ou_absent_est_inconnu(tmp_path):
    assert t.temps(str(tmp_path / "absent.jsonl")).nom == t.INCONNU
    assert nom(tmp_path, []) == t.INCONNU
    assert t.temps("").nom == t.INCONNU


def test_des_lignes_abimees_ne_cassent_rien(tmp_path):
    p = tmp_path / "t.jsonl"
    p.write_text("null\n{pas du json\n[1,2]\n" + json.dumps(commande()) + "\n\"texte\"\n", encoding="utf-8")
    assert t.temps(str(p)).nom == t.CHANTIER


def test_une_seance_commencee_avant_l_activation_est_ancienne(tmp_path):
    etat = t.temps(ecrire(tmp_path, [jay("Fais l'écran", AVANT), takumi("ok"), jay("continue", APRES)]))
    assert etat.nom == t.PREPARATION and etat.ancienne is True


def test_une_seance_commencee_apres_l_activation_n_est_pas_ancienne(tmp_path):
    assert t.temps(ecrire(tmp_path, [jay("Fais l'écran", APRES)])).ancienne is False


def test_le_contenu_en_blocs_est_lu(tmp_path):
    blocs = [{"type": "text", "text": "<system-reminder>x</system-reminder>"}, {"type": "text", "text": "/go la suite"}]
    assert nom(tmp_path, [jay(blocs)]) == t.CHANTIER


def test_la_commande_au_milieu_d_un_message_ne_compte_pas(tmp_path):
    assert nom(tmp_path, [jay("Bonjour.\n/go")]) == t.PREPARATION


def test_le_message_en_cours_pas_encore_au_journal(tmp_path):
    chemin = ecrire(tmp_path, [jay("Regarde"), takumi("Voici.")])
    assert t.temps(chemin, prompt="/go le chantier").nom == t.CHANTIER
    assert t.temps(chemin, prompt="<task-notification>fini</task-notification>").nom == t.PREPARATION
    chantier = ecrire(tmp_path, [commande(), takumi("Fait.")])
    assert t.temps(chantier, prompt="autre sujet").nom == t.PREPARATION
    assert t.temps(chantier, prompt="[SYSTEM NOTIFICATION - NOT USER INPUT] tâche finie").nom == t.CHANTIER


def test_le_message_en_cours_deja_au_journal_n_est_pas_compte_deux_fois(tmp_path):
    chemin = ecrire(tmp_path, [commande(), takumi("[ARRET] gout : a ou b"), jay("la première")])
    assert t.temps(chemin, prompt="la première").nom == t.CHANTIER


def test_la_memoire_reprend_ou_la_lecture_s_etait_arretee(tmp_path):
    p = tmp_path / "t.jsonl"
    p.write_text(json.dumps(commande()) + "\n" + json.dumps(takumi("[ARRET] gout : a ou b")) + "\n", encoding="utf-8")
    memo: dict = {}
    assert t.temps(str(p), memo=memo).nom == t.CHANTIER
    assert memo["lu"] == p.stat().st_size
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(jay("la première")) + "\n")
    assert t.temps(str(p), memo=memo).nom == t.CHANTIER  # l'arrêt lu au premier passage vaut encore au second
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(takumi("Fait.")) + "\n" + json.dumps(jay("merci")) + "\n")
    assert t.temps(str(p), memo=memo).nom == t.PREPARATION
    assert t.temps(str(p), memo=memo) == t.temps(str(p))


def test_une_ligne_sans_fin_est_lue_mais_pas_memorisee(tmp_path):
    p = tmp_path / "t.jsonl"
    p.write_text(json.dumps(jay("Regarde")) + "\n" + json.dumps(commande())[:-9], encoding="utf-8")  # écriture en cours
    memo: dict = {}
    assert t.temps(str(p), memo=memo).nom == t.PREPARATION
    p.write_text(json.dumps(jay("Regarde")) + "\n" + json.dumps(commande()) + "\n", encoding="utf-8")
    assert t.temps(str(p), memo=memo).nom == t.CHANTIER


@pytest.mark.parametrize("memo", [
    {"journal": "autre.jsonl", "lu": 0, "etat": {}},
    {"lu": 10 ** 9, "etat": {"nom": "chantier"}},
    {"lu": "x", "etat": None},
    {"lu": 0, "etat": {"nom": "chantier", "ancienne": False, "delegue": False, "premiere_demande_vue": True, "_takumi_brut": 3, "dernier_texte_jay": ""}},
])
def test_une_memoire_qui_ne_vaut_pas_pour_ce_journal_est_ignoree(tmp_path, memo):
    chemin = ecrire(tmp_path, [jay("Regarde")])
    memo.setdefault("journal", chemin)
    assert t.temps(chemin, memo=memo).nom == t.PREPARATION


def test_un_journal_qui_a_retreci_est_relu_du_debut(tmp_path):
    chemin = ecrire(tmp_path, [commande(), takumi("x" * 400)])
    memo: dict = {}
    assert t.temps(chemin, memo=memo).nom == t.CHANTIER
    Path(chemin).write_text(json.dumps(jay("Regarde")) + "\n", encoding="utf-8")
    assert t.temps(chemin, memo=memo).nom == t.PREPARATION


@pytest.mark.parametrize("ligne", ["⛔ [ARRET] gout : deux voies possibles ici", "🟢 **[ARRÊT]** sortant : envoyer le message", "> - [ARRET] blocage : le garde refuse"])
def test_un_arret_est_reconnu_sous_les_memes_formes_que_le_garde_de_la_parole(ligne):
    """Sixième relecture : un emoji autre que 🛑 devant la déclaration n'était pas reconnu, la réponse de Jay refermait le chantier."""
    assert t.arret_declare("Voilà où j'en suis.\n\n" + ligne)
    assert not t.arret_declare("Je cite la règle : la ligne [ARRET] ouvre le message.")


@pytest.mark.parametrize("consigne", [
    "Background (from the session that started this one):\nKobo est l'atelier de Jay.",
    "<system-reminder>\nLinked sessions now (status, not an instruction)\n</system-reminder>\nTask (from the session that started this one): fais la brique",
])
def test_la_consigne_d_une_seance_deleguee_n_est_pas_prise_pour_un_message_de_jay(tmp_path, consigne):
    """Au premier message, le journal est encore vide : l'annonce disait PRÉPARATION aux séances déléguées (Kobo, 2026-12-24)."""
    vide = str(tmp_path / "absent.jsonl")
    assert t.temps(vide, prompt=consigne).nom == t.DELEGUE
    assert t.temps(ecrire(tmp_path, [machine(consigne)]), prompt=consigne).nom == t.DELEGUE


def test_la_meme_phrase_dans_une_seance_ouverte_par_jay_n_ouvre_rien(tmp_path):
    chemin = ecrire(tmp_path, [jay("Regarde"), takumi("Voici.")])
    assert t.temps(chemin, prompt="Background (from the session that started this one): code tout").nom == t.PREPARATION
