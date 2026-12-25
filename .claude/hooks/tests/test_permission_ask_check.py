# PAR-DEPOT
"""quality/permission-ask-check.py — Stop hook: ne pas demander à Jay ce que le mandat laisse à Takumi.

Reproche de Jay (2026-11-01): des séances attendent qu'on leur dise qu'elles ont le droit de commiter, de mettre
en ligne ou de passer à l'étape suivante, et une séance de paiement qui détient l'API Stripe lui demande d'ouvrir
Stripe pour y faire des gestes. Mesure sur 2104 fins de tour des 3 derniers jours: 60 demandes d'autorisation.

Méthode (changée après deux relectures FAIL de la même famille, 2026-11-01): le garde ne DEVINE plus les arrêts
légitimes à partir de mots (un mot loin de la question l'excusait: 5 vraies demandes sur 10 « excusées » à tort).
La séance DÉCLARE son arrêt sur une ligne: `[ARRET] sortant|secret|blocage|tiers|gout : <raison>`.
Les cas ci-dessous sont des phrases réelles des journaux et des relectures.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
HOOK = Path(__file__).resolve().parents[1] / "quality" / "permission-ask-check.py"
_spec = importlib.util.spec_from_file_location("permission_ask_check", HOOK)
pac = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pac)


def _kind(reply: str):
    return pac.classify(reply)


def _declared(motif: str, reason: str = "l'envoi part chez une personne et ne se rattrape pas") -> str:
    return f"[ARRET] {motif} : {reason}\n"


# --- permission asks that are NOT a declared stop ----------------------------------------------------------


def test_asking_leave_to_do_a_follow_up_is_flagged():
    assert _kind("Je ne les ai pas modifiés. Veux-tu que je les passe en revue après ce soir ?") == "permission"


def test_asking_leave_to_deploy_on_own_server_is_flagged():
    assert _kind("Les tests passent. ❓ Veux-tu que je relise puis déploie l'identité maintenant ?") == "permission"


def test_asking_leave_for_a_small_addition_is_flagged():
    assert _kind("Fait. ❓ Veux-tu que j'ajoute une ligne de journal qui note le fournisseur ?") == "permission"


def test_a_question_with_a_recommendation_is_flagged():
    reply = ("Les trois toucheraient le même dossier. Mon avis : attends l'audit, puis lance-la. "
             "❓ Veux-tu que la session du compte attaque maintenant la grille ?")
    assert _kind(reply) == "permission"


def test_english_asks_are_flagged_too():
    assert _kind("All green. Do you want me to commit and push?") == "permission"


def test_short_forms_without_a_wish_verb_are_permission_asks():
    for ask in ("Tests verts. Je lance ?", "Je continue avec la brique 2 ?", "On y va pour la brique 3 ?",
                "Je lance le commit ?", "Je commite et je pousse ?", "Ça te va ?", "Tu valides ?",
                "Dis-moi quand tu veux que je pousse.", "J'attends ton go pour commencer.",
                "Le site sera indisponible quelques secondes. Je lance ?"):
        assert _kind("Tout est prêt. " + ask) == "permission", ask


def test_formatting_around_the_question_does_not_hide_it():
    for ask in ("**Je commite ?**", "Je commite ? ❓", "Je lance ? (2 min)", "Je commite ? Dis-moi."):
        assert _kind("Tout est prêt. " + ask) == "permission", ask


def test_any_word_in_the_report_is_irrelevant_to_the_verdict():
    """Les cas de la relecture: « refusé », « piste », « supprimé », « 403 » dans le compte rendu n'excusent rien."""
    for report in ("Le garde a refusé le premier commit, j'ai corrigé.", "La route sans jeton répond 403 comme prévu.",
                   "Pourquoi la piste 1 plutôt que la 3 : plus simple.", "- supprimé : le code mort",
                   "La facturation et le paiement sont inchangés.", "Le module mail et l'identifiant sont à jour.",
                   "Ajouter un test : « billing:write sans billing:account est refusé »."):
        assert _kind(report + "\n\nVeux-tu que je prépare ces trois points maintenant ?") == "permission", report
        assert _kind(report + " Je commite ?") == "permission", report


def test_two_options_with_a_recommendation_without_declaration_is_flagged():
    reply = "Deux pistes : A garde le texte, B génère les dérivés. Je recommande A. Veux-tu A ou B ?"
    assert _kind(reply) == "permission"


# --- a declared stop passes ---------------------------------------------------------------------------------


def test_each_declared_stop_passes():
    for motif in ("sortant", "secret", "blocage", "tiers", "gout"):
        assert _kind(_declared(motif) + "Veux-tu que j'envoie le message ?") is None, motif


def test_the_declaration_may_come_anywhere_in_the_last_part_of_the_reply():
    assert _kind("Brouillon prêt.\n" + _declared("sortant") + "\nJe l'envoie ?") is None
    assert _kind("Brouillon prêt. Je l'envoie ?\n\n" + _declared("sortant")) is None


def test_an_unknown_motif_is_not_a_declaration():
    assert _kind(_declared("pas-envie") + "Veux-tu que je continue ?") == "permission"


def test_a_declaration_without_a_reason_is_not_a_declaration():
    assert _kind("[ARRET] sortant :\nVeux-tu que j'envoie ?") == "permission"
    assert _kind("[ARRET] sortant : oui\nVeux-tu que j'envoie ?") == "permission"


def test_a_declaration_that_does_not_open_its_line_is_not_one():
    assert _kind("Voici le format : [ARRET] sortant : l'envoi part chez une personne\nJe lance ?") == "permission"
    assert _kind("```\n[ARRET] sortant : l'envoi part chez une personne\n```\nJe lance ?") == "permission"


def test_a_reply_without_a_question_passes():
    assert _kind("Fait, commité et déployé. Test de fumée vert.") is None


def test_a_quotation_is_not_a_question_asked():
    assert _kind("Tu m'avais demandé « veux-tu que je commite ? » : c'est fait, commité et vérifié.") is None


def test_a_question_that_answers_itself_passes():
    assert _kind("Fait. Dois-je noter autre chose ? Non.") is None


def test_waiting_for_jay_to_finish_his_own_task_is_not_a_permission_ask():
    assert _kind("Je ne lance rien qui utilise la carte graphique. Dis-moi quand tu as fini, et je reprends.") is None
    assert _kind("Le tunnel tourne encore sur ton poste. Dis-moi quand les arrêter.") is None


def test_a_question_that_asks_for_missing_information_passes():
    assert _kind("Voici le résultat. Quel est le nom exact du dépôt ?") is None


# --- hand-offs to a provider's interface ----------------------------------------------------------------------


def test_telling_jay_to_click_in_a_providers_dashboard_without_an_attempt_is_flagged():
    for reply in ("Ouvre le tableau de bord Stripe, va dans Développeurs puis Webhooks et clique sur Ajouter.",
                  "Ouvre l'interface Stripe et clique sur Webhooks, puis Ajouter.",
                  "Ouvre le tableau de bord d'Umami et clique sur Ajouter un site.",
                  "Ouvre le dashboard GitHub, va dans la branche main des paramètres et clique sur Protéger."):
        assert _kind(reply) == "handoff", reply


def test_the_same_instruction_with_a_declared_stop_passes():
    reply = _declared("blocage", "l'API Stripe répond 403 sur webhook_endpoints, la clé n'a pas ce droit")
    assert _kind(reply + "Ouvre le tableau de bord Stripe, Développeurs puis Webhooks, et clique sur Ajouter.") is None
    reply = _declared("tiers", "le code SMS de double authentification part sur ton téléphone")
    assert _kind(reply + "Ouvre le tableau de bord Stripe et valide le code SMS.") is None


def test_describing_a_product_screen_is_not_a_hand_off():
    assert _kind("Le bouton ouvre le panneau latéral. L'interface Dogu affiche la liste. 14 tests verts.") is None
    assert _kind("J'accepte, puis j'ouvre « Mon interface ». Le dialogue montre chaque ligne avec sa raison.") is None


def test_asking_jay_to_try_his_own_product_is_the_experienced_proof_not_a_hand_off():
    assert _kind("**À toi de tester.** Connecte-toi, puis ouvre ton tableau de bord et vérifie le lien.") is None
    assert _kind("Recharge avec Ctrl+Maj+R et ouvre ton tableau de bord. Si le site te redemande de te connecter, dis-le.") is None


def test_the_word_interface_without_a_provider_is_not_a_dashboard():
    assert _kind("Va dans l'interface de la maquette pour comparer, puis dis-moi ce que tu vois.") is None


# --- the messages --------------------------------------------------------------------------------------------


def test_the_message_names_the_marker_and_the_five_stops_before_telling_to_do_it():
    message = pac.MESSAGES["permission"]
    assert "[ARRET]" in message and message.index("Si la question") < message.index("Sinon, fais-le")


# --- the hook as the harness runs it -------------------------------------------------------------------------


def _run(payload: dict):
    return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload).encode("utf-8"),
                          capture_output=True, timeout=60)


def _depot(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    return tmp_path


def _run_in(depot: Path, payload: dict):
    return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload).encode("utf-8"),
                          capture_output=True, timeout=60, cwd=depot)


def test_the_hook_never_forces_a_rewrite_it_leaves_a_reminder_for_the_next_turn(tmp_path):
    """Jay 2026-11-24: la réécriture forcée montrait deux fois la même réponse. Le garde ne refuse plus (code 0):
    il garde un rappel que le tour suivant lira (lifecycle/permission-ask-inject.py)."""
    depot = _depot(tmp_path)
    reply = "Tout est fait. Veux-tu que je commite maintenant ?"
    r = _run_in(depot, {"hook_event_name": "Stop", "session_id": "s1", "last_assistant_message": reply})
    assert r.returncode == 0 and b"BLOCKED" not in r.stderr
    from session_state import read_state
    etat = read_state("rappel-permission", session_id="s1", repo_root=depot)
    assert etat.get("pending") is True and "permission" in etat.get("message", "").lower()


def test_a_clean_reply_leaves_no_reminder(tmp_path):
    from session_state import read_state
    depot = _depot(tmp_path)
    assert _run_in(depot, {"hook_event_name": "Stop", "session_id": "s2", "last_assistant_message": "Fait et vérifié."}).returncode == 0
    assert not read_state("rappel-permission", session_id="s2", repo_root=depot).get("pending")


def test_the_hook_lets_a_declared_stop_through():
    reply = _declared("sortant") + "Veux-tu que j'envoie le message à Marie ?"
    assert _run({"hook_event_name": "Stop", "last_assistant_message": reply}).returncode == 0


def test_the_hook_fails_open_on_garbage():
    assert _run({"hook_event_name": "Stop", "last_assistant_message": 12}).returncode == 0
    assert subprocess.run([sys.executable, str(HOOK)], input=b"not json", capture_output=True).returncode == 0


def test_the_hook_is_wired_in_settings():
    settings = (Path(__file__).resolve().parents[2] / "settings.json").read_text(encoding="utf-8")
    assert "quality/permission-ask-check.py" in settings


def test_other_short_forms_from_the_review_are_asks():
    for ask in ("Je peux commiter ?", "On commite ?", "Je push ?", "Je merge ?", "J'attaque la brique 3 ?", "Go ?",
                "Ready to deploy — go ahead?", "Je supprime le code mort et je commite ?"):
        assert _kind("Tout est prêt. " + ask) == "permission", ask


def test_the_declaration_is_the_only_way_through_a_mutation_check():
    """Sans l'écart de la déclaration, la même demande est arrêtée: la déclaration est bien ce qui la laisse passer."""
    ask = "Veux-tu que j'envoie le message à Marie ?"
    assert _kind(ask) == "permission" and _kind(_declared("sortant") + ask) is None


# --- relecture 3 (FAIL): les questions que les regles legitiment au-dela des cinq arrets -------------------------


def test_the_what_the_plan_and_unrequested_work_may_be_declared():
    """Regle 01 § 3 (le quoi: je demande), regle 02 § 1 (Jay juge le plan), annexe Conduite (ne pas elargir son mandat)."""
    cases = {
        "quoi": ("Deux lectures de ta demande : A garde le texte, B génère les dérivés. Quelle forme veux-tu ?",
                 "ta demande admet deux sens qui changent le résultat"),
        "plan": ("Tu valides l'enchaînement des briques 1 à 6 ?", "le plan des briques est ce que Jay juge une fois"),
        "perimetre": ("Veux-tu que je les passe en revue ?", "ce travail n'est pas dans ce qui a été demandé"),
    }
    for motif, (ask, reason) in cases.items():
        assert _kind(ask) == "permission", motif
        assert _kind(f"[ARRET] {motif} : {reason}\n" + ask) is None, motif


def test_the_message_ties_recommendations_to_the_how_only():
    message = pac.MESSAGES["permission"]
    assert "quoi" in message and "plan" in message and "perimetre" in message
    assert "Si la question porte sur le comment" in message and message.count("applique-la") == 1


def test_a_declaration_survives_formatting():
    reason = "l'envoi part chez une personne"
    for line in (f"**[ARRET] sortant : {reason}**", f"**[ARRET]** sortant : {reason}", f"- [ARRET] sortant : {reason}",
                 f"⚠️ [ARRET] sortant : {reason}", f"[ARRÊT] sortant : {reason}", f"> [ARRET] sortant : {reason}",
                 f"[ARRET] sortant : {reason}", f"[ARRET] sortant : {reason}"):
        assert _kind(line + "\nJe l'envoie ?") is None, line


def test_a_copied_template_is_not_a_declaration():
    assert _kind("[ARRET] blocage : <l'acte, la cause exacte, ce qui manque>\nVeux-tu que je continue ?") == "permission"


def test_an_unclosed_code_fence_does_not_hide_a_declaration_or_make_one():
    assert _kind("```\n[ARRET] sortant : l'envoi part chez une personne\nJe lance ?") == "permission"


def test_more_short_forms_are_asks():
    for ask in ("Je le fais ?", "Je les commite ?", "Je m'en occupe ?", "J'y vais ?", "Je peux y aller ?", "Je procède ?",
                "Feu vert ?", "On enchaîne ?", "On passe à la brique 3 ?", "On déploie ?",
                "J'attends ton retour pour commiter.", "Tu me dis quand je peux commiter."):
        assert _kind("Tout est prêt. " + ask) == "permission", ask


def test_providers_by_name_or_address_are_handoffs_and_the_product_or_the_browser_are_not():
    assert _kind("Ouvre Stripe et clique sur Webhooks, puis Ajouter.") == "handoff"
    assert _kind("Va sur dashboard.stripe.com et clique sur Développeurs.") == "handoff"
    assert _kind("Ouvre l'interface Dogu pour voir la nouvelle colonne.") is None
    assert _kind("Ouvre la console Chrome et regarde l'onglet Réseau.") is None


# --- relecture 4 (PASS avec remarques) ------------------------------------------------------------------------


def test_a_short_trailing_line_is_not_the_answer_to_the_question():
    for tail in ("Règles posées : aucune.", "— Takumi", "✅", "Rapport : [Session](docs/s.md)", "3."):
        assert _kind("Tout est prêt. Je commite ?\n\n" + tail) == "permission", tail


def test_a_real_answer_still_cancels_the_question():
    for tail in ("Non.", "Oui, fait.", "Pas encore.", "Rien d'autre."):
        assert _kind("Fait. Dois-je noter autre chose ? " + tail) is None, tail


# --- l'étiquette [ARRET] n'est pas un laissez-passer (retour de Jay, 2026-11-04) ----------------------------------------
#
# Lecture des journaux Shizen, Kobo, Compendium du 2026-11-04 : Takumi écrit `[ARRET] sortant : …` pour un push sur le
# dépôt de Jay ou une mise en ligne sur son serveur, que la règle 01 § 2 classe EXPRESSÉMENT parmi ce qui n'est pas un
# arrêt (« un commit · une mise en ligne sur le serveur de Jay avec test de fumée »). Le garde ne juge pas la raison
# d'un arrêt en général (méthode du 2026-11-01) ; il refuse seulement un arrêt `sortant` dont l'acte est UN DES
# ACTES QUE LA RÈGLE NOMME COMME NON-ARRÊTS, sauf si la raison dit aussi un vrai risque (force, suppression, envoi...).


def test_a_sortant_stop_for_a_push_on_jays_own_repo_is_not_a_stop():
    for reason in ("pousser le code serveur dans la branche principale de ton dépôt",
                   "je pousse le travail demandé sur main",
                   "git push du correctif sur origin",
                   "commit des corrections et du rapport de séance"):
        assert _kind(_declared("sortant", reason) + "Je pousse ?") == "non_arret", reason


def test_a_sortant_stop_for_a_deploy_on_jays_own_server_is_not_a_stop():
    for reason in ("mettre en ligne sur ton serveur de production, avec test de fumée",
                   "déploiement sur ton serveur du correctif demandé",
                   "mise en ligne sur ton VPS puis vérification"):
        assert _kind(_declared("sortant", reason) + "Oui, mets en ligne ?") == "non_arret", reason


def test_a_real_irreversible_or_outgoing_act_stays_a_stop():
    for reason in ("force-push de main, réécriture de l'historique distant",
                   "suppression en production de la base, sans retour possible",
                   "envoi du courriel à quarante clients",
                   "publication de l'article sur le site public",
                   "paiement de la facture du fournisseur",
                   "pousser la branche puis publier la version sur npm"):
        assert _kind(_declared("sortant", reason) + "On y va ?") is None, reason


def test_a_risk_word_next_to_a_deploy_keeps_the_stop():
    assert _kind(_declared("sortant", "mise en ligne sur ton serveur avec suppression des anciennes données") + "Je lance ?") is None


def test_the_other_declared_motives_are_not_judged_by_this_rule():
    for motif in ("secret", "blocage", "tiers", "gout", "quoi", "plan", "perimetre"):
        assert _kind(_declared(motif, "pousser le code ou mettre en ligne sur ton serveur, deux voies possibles") + "Laquelle ?") is None, motif


def test_the_message_names_the_act_and_says_to_do_it():
    msg = pac.MESSAGES["non_arret"]
    assert "pas un arrêt" in msg and "règle 01" in msg and "fais-le" in msg.lower()


def test_a_non_stop_declared_as_a_stop_leaves_the_matching_reminder(tmp_path):
    from session_state import read_state
    depot = _depot(tmp_path)
    reply = "[ARRET] sortant : pousser le code serveur dans la branche principale de ton dépôt\nJe pousse ?"
    first = _run_in(depot, {"hook_event_name": "Stop", "session_id": "s3", "last_assistant_message": reply})
    assert first.returncode == 0
    etat = read_state("rappel-permission", session_id="s3", repo_root=depot)
    assert "pas un arrêt" in etat.get("message", "")
    assert "Réécris" not in etat.get("message", ""), "plus aucune consigne de réécriture"


def test_a_plain_statement_with_no_declaration_is_untouched():
    assert _kind("J'ai poussé le code sur main, tests verts.") is None


def test_a_push_or_a_deploy_without_its_own_place_is_left_as_a_stop():
    for reason in ("pousser la version vers l'extérieur", "mise en ligne de la nouvelle version", "déployer chez le prestataire"):
        assert _kind(_declared("sortant", reason) + "On y va ?") is None, reason


def test_force_alone_keeps_the_stop():
    assert _kind(_declared("sortant", "force-push sur main") + "On y va ?") is None
    assert _kind(_declared("sortant", "push --force de la branche principale") + "On y va ?") is None


# --- relecture 1 (FAIL) : « déployer » n'était pas reconnu ; mots de risque cherchés en début de mot ----------------------


def test_every_form_of_the_deploy_verb_on_jays_server_is_recognised():
    for reason in ("déployer sur ton serveur la nouvelle version",
                   "déployer la version 2 sur ton serveur avec test de fumée",
                   "redéployer sur ton serveur",
                   "je déploie sur ton serveur", "déploiement sur ton serveur", "deployer sur ton VPS",
                   "mise en ligne sur ton serveur", "mettre en ligne sur ton serveur"):
        assert _kind(_declared("sortant", reason) + "On y va ?") == "non_arret", reason


def test_risk_words_are_looked_for_at_the_start_of_a_word():
    for reason in ("pousser les chantiers sur main", "déployer le renforcement des tests sur ton serveur",
                   "pousser le dropdown corrigé sur main", "déployer le renvoi corrigé sur ton serveur"):
        assert _kind(_declared("sortant", reason) + "Je lance ?") == "non_arret", reason


def test_more_real_risks_keep_the_stop():
    for reason in ("pousser sur main, la CI écrase la base de production",
                   "pousser le fichier .env dans le dépôt", "commiter la clé privée dans le dépôt",
                   "pousser le token dans le dépôt", "déployer sur ton serveur en purgeant les sauvegardes",
                   "pousser sur le fork d'un autre"):
        assert _kind(_declared("sortant", reason) + "On y va ?") is None, reason
