"""Tests for quality/compte-essai-check.py — pas de « éprouvé » sur une plateforme avec connexion sans compte d'essai.

Décision de Jay (2026-11-19, carte de la méthode : « Le compte d'essai ») : le pilote crée un compte d'essai par
plateforme, les séances testent avec lui. Jamais branché dans les règles (constat du 2026-12-19). Ce garde-fou
refuse qu'un rapport de séance AFFIRME la preuve « éprouvé » sur un projet qui a une connexion, quand aucun
compte d'essai n'est déclaré au registre et qu'aucune sortie écrite (`[COMPTE-ESSAI-SKIP] motif: ...`) n'est donnée.

Règle de mesure (Tests-Et-Mesures § « Measuring a thing, never a word about it ») : le garde juge une LIGNE QUI
S'OUVRE par l'étiquette de la preuve, hors bloc de code ; le mot « éprouvé » dans une phrase, une citation ou un
exemple ne compte pas. Le signal « le projet a une connexion » se lit dans les manifestes de dépendances
(champ parsé ou ligne de déclaration), jamais dans un texte qui en parle.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "quality" / "compte-essai-check.py"
_spec = importlib.util.spec_from_file_location("compte_essai_check", HOOK)
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

RAPPORT = "docs/Sessions/Session-2026-12-19-001.md"
EPROUVE = "## Preuves\n- Visible : capture jointe\n- Éprouvé : parcours de connexion joué en direct\n"
MARQUE = "[EPROUVE] fait par Takumi le 2026-12-19\n"
PREUVE = EPROUVE + MARQUE


def _averti(r) -> bool:
    """Depuis l'allègement du 2026-12-23 : ce garde avertit et laisse passer (code 0, message dit)."""
    return r.returncode == 0 and bool(r.stderr.strip())


def _projet(tmp_path: Path, nom: str = "Plateforme", *, manifeste: dict[str, str] | None = None) -> Path:
    racine = tmp_path / nom
    (racine / ".git").mkdir(parents=True)
    for fichier, texte in (manifeste or {}).items():
        cible = racine / fichier
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(texte, encoding="utf-8")
    return racine


def _registre(tmp_path: Path, projet: str, etat: str = "actif") -> Path:
    f = tmp_path / "comptes-essai.json"
    f.write_text(json.dumps({projet: {"projet": projet, "etat": etat, "environnement": "essai"}}), encoding="utf-8")
    return f


NEXT_AUTH = {"package.json": json.dumps({"dependencies": {"next": "16.0.0", "next-auth": "5.0.0"}})}


# --- où la porte s'applique -------------------------------------------------


def test_should_gate_only_session_reports():
    assert gate.is_session_report("docs/Sessions/Session-2026-12-19-001.md")
    assert gate.is_session_report(r"D:\x\docs\Sessions\Session-2026-12-19-001.md")
    assert not gate.is_session_report("docs/Briefs/Un-Brief.md")
    assert not gate.is_session_report("docs/Sessions/README.md")


# --- ce qui compte comme une affirmation « éprouvé » ------------------------


def test_should_read_a_line_that_opens_with_the_proof_label():
    for ligne in (
        "- Éprouvé : parcours joué",
        "- **Éprouvé** : parcours joué",
        "| Éprouvé | parcours joué |",
        "### Éprouvé",
        "Eprouvé: ok",
        "- Testé en conditions réelles : connexion et déconnexion",
        "* **Testé en conditions réelles** — joué en direct",
    ):
        assert gate.affirme_eprouve(ligne + "\n"), ligne


def test_should_not_read_the_word_inside_prose_a_quote_or_a_code_block():
    # Le mot qui PARLE de la preuve n'est pas la preuve (famille déjà vue trois fois).
    for texte in (
        "La preuve éprouvé reste à faire.\n",
        "Jay a demandé : « éprouvé : ok » mais rien n'a été joué.\n",
        "> Éprouvé : exemple cité d'un autre rapport\n",
        "```\n- Éprouvé : exemple dans un bloc de code\n```\n",
        "Aucune preuve n'a été testée en conditions réelles.\n",
    ):
        assert not gate.affirme_eprouve(texte), texte


# --- le signal « le projet a une connexion » --------------------------------


def test_should_detect_a_login_dependency_in_package_json(tmp_path):
    assert gate.a_une_connexion(_projet(tmp_path, manifeste=NEXT_AUTH))


def test_should_detect_it_one_level_down_in_a_monorepo(tmp_path):
    racine = _projet(tmp_path, manifeste={"api/mix.exs": '  defp deps do\n    [{:phoenix, "~> 1.8"}, {:ueberauth, "~> 0.10"}]\n'})
    assert gate.a_une_connexion(racine)


def test_should_detect_python_and_elixir_declarations(tmp_path):
    assert gate.a_une_connexion(_projet(tmp_path, "Py", manifeste={"requirements.txt": "fastapi==0.1\nAuthlib>=1.3\n"}))
    assert gate.a_une_connexion(_projet(tmp_path, "Ex", manifeste={"mix.exs": '    {:guardian, "~> 2.3"},\n'}))
    assert gate.a_une_connexion(_projet(tmp_path, "Pp", manifeste={"pyproject.toml": 'dependencies = [\n  "fastapi-users>=13",\n]\n'}))


def test_should_not_detect_a_project_that_only_talks_about_login(tmp_path):
    racine = _projet(tmp_path, manifeste={
        "package.json": json.dumps({"name": "x", "description": "utilise next-auth un jour", "dependencies": {"react": "19"}}),
        "mix.exs": '    # {:ueberauth, "~> 0.10"} desactive\n',
        "README.md": "next-auth, passport, ueberauth\n",
    })
    assert not gate.a_une_connexion(racine)


def test_should_ignore_installed_packages(tmp_path):
    racine = _projet(tmp_path, manifeste={"node_modules/leftpad/package.json": json.dumps({"dependencies": {"next-auth": "5"}})})
    assert not gate.a_une_connexion(racine)


def test_should_count_a_declared_trial_account_as_a_connection(tmp_path):
    racine = _projet(tmp_path, "SansManifeste")
    assert gate.a_une_connexion(racine, registre=_registre(tmp_path, "SansManifeste"))


# --- le compte d'essai déclaré ----------------------------------------------


def test_should_accept_an_active_account_and_refuse_a_retired_or_missing_one(tmp_path):
    assert gate.compte_declare("Plateforme", _registre(tmp_path, "Plateforme"))
    assert not gate.compte_declare("Plateforme", _registre(tmp_path, "Plateforme", etat="retiré"))
    assert not gate.compte_declare("Plateforme", _registre(tmp_path, "Autre"))
    assert not gate.compte_declare("Plateforme", tmp_path / "absent.json")


def test_should_not_crash_on_an_unreadable_registry(tmp_path):
    f = tmp_path / "casse.json"
    f.write_text("{pas du json", encoding="utf-8")
    assert not gate.compte_declare("Plateforme", f)


# --- la sortie écrite -------------------------------------------------------


def test_should_read_the_skip_marker_only_with_a_motif_of_the_closed_list():
    for motif in gate.MOTIFS:
        assert gate.sortie_ecrite(f"[COMPTE-ESSAI-SKIP] motif: {motif}\n") == motif
        assert gate.sortie_ecrite(f"- **[COMPTE-ESSAI-SKIP]** motif : `{motif}`\n") == motif
    assert gate.sortie_ecrite("[COMPTE-ESSAI-SKIP] motif: parce-que\n") is None
    assert gate.sortie_ecrite("rien du tout\n") is None


def test_should_not_read_a_skip_marker_quoted_in_prose_or_code():
    assert gate.sortie_ecrite("Le marqueur [COMPTE-ESSAI-SKIP] motif: pas-de-connexion existe.\n") is None
    assert gate.sortie_ecrite("```\n[COMPTE-ESSAI-SKIP] motif: pas-de-connexion\n```\n") is None


# --- le verdict -------------------------------------------------------------


def test_should_refuse_a_proof_claim_on_a_login_project_without_account_or_exit(tmp_path):
    racine = _projet(tmp_path, manifeste=NEXT_AUTH)
    msg = gate.verdict(str(racine / RAPPORT), PREUVE, registre=tmp_path / "vide.json")
    assert msg and "compte d'essai" in msg and "[COMPTE-ESSAI-SKIP]" in msg and "Comptes-D-Essai" in msg


def test_should_let_it_pass_with_a_declared_account(tmp_path):
    racine = _projet(tmp_path, manifeste=NEXT_AUTH)
    assert gate.verdict(str(racine / RAPPORT), PREUVE, registre=_registre(tmp_path, "Plateforme")) is None


def test_should_let_it_pass_with_a_written_exit(tmp_path):
    racine = _projet(tmp_path, manifeste=NEXT_AUTH)
    texte = PREUVE + "[COMPTE-ESSAI-SKIP] motif: local-sans-compte\n"
    assert gate.verdict(str(racine / RAPPORT), texte, registre=tmp_path / "vide.json") is None


def test_should_refuse_an_exit_with_a_motif_outside_the_list(tmp_path):
    racine = _projet(tmp_path, manifeste=NEXT_AUTH)
    texte = PREUVE + "[COMPTE-ESSAI-SKIP] motif: pas-le-temps\n"
    assert gate.verdict(str(racine / RAPPORT), texte, registre=tmp_path / "vide.json")


def test_should_not_judge_a_project_without_login(tmp_path):
    racine = _projet(tmp_path, manifeste={"package.json": json.dumps({"dependencies": {"react": "19"}})})
    assert gate.verdict(str(racine / RAPPORT), PREUVE, registre=tmp_path / "vide.json") is None


def test_should_not_judge_a_report_that_claims_nothing(tmp_path):
    racine = _projet(tmp_path, manifeste=NEXT_AUTH)
    assert gate.verdict(str(racine / RAPPORT), "## Preuves\n- Visible : capture\n- Prouvé : 12 tests verts\n",
                        registre=tmp_path / "vide.json") is None


def test_should_not_judge_anything_but_a_session_report(tmp_path):
    racine = _projet(tmp_path, manifeste=NEXT_AUTH)
    assert gate.verdict(str(racine / "docs/Briefs/Un-Brief.md"), PREUVE, registre=tmp_path / "vide.json") is None


# --- l'application complète de l'Edit ---------------------------------------


def test_should_judge_the_whole_report_after_an_edit(tmp_path):
    rapport = tmp_path / "r.md"
    rapport.write_text("## Preuves\n- Éprouvé : joué\n\nUne faute de fraape.\n", encoding="utf-8")
    donnees = {"tool_name": "Edit", "tool_input": {"file_path": str(rapport), "old_string": "fraape", "new_string": "frappe"}}
    assert "- Éprouvé : joué" in gate.contenu_complet(donnees)


# --- de bout en bout : le vrai programme, le vrai code de sortie ------------


def _lancer(tmp_path: Path, racine: Path, contenu: str, registre: Path) -> subprocess.CompletedProcess:
    entree = {"hook_event_name": "PreToolUse", "tool_name": "Write",
              "tool_input": {"file_path": str(racine / RAPPORT), "content": contenu}}
    maison = tmp_path / "maison"  # le « dossier personnel » du programme lancé : jamais le vrai
    env = {"SHINKOFA_COMPTES_ESSAI": str(registre), "PATH": __import__("os").environ.get("PATH", ""),
           "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", ""),
           "USERPROFILE": str(maison), "HOME": str(maison), "FRICTION_LOG_OFF": "1"}
    return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(entree), capture_output=True, text=True,
                          encoding="utf-8", env=env, timeout=30)


def test_should_exit_2_on_a_refusal_and_0_on_a_pass(tmp_path):
    racine = _projet(tmp_path, manifeste=NEXT_AUTH)
    refus = _lancer(tmp_path, racine, PREUVE, tmp_path / "vide.json")
    assert _averti(refus) and "COMPTE-ESSAI-SKIP" in refus.stderr
    ok = _lancer(tmp_path, racine, PREUVE, _registre(tmp_path, "Plateforme"))
    assert ok.returncode == 0


def test_should_write_nothing_to_the_friction_journal_when_a_test_refuses(tmp_path):
    # Les tests provoquent de vrais refus : aucun ne doit atterrir dans le journal de frictions de Jay
    # (20 lignes y étaient arrivées le 2026-12-19, l'environnement réduit perdait l'arrêt de conftest.py).
    racine = _projet(tmp_path, manifeste=NEXT_AUTH)
    assert _averti(_lancer(tmp_path, racine, PREUVE, tmp_path / "vide.json"))
    assert not (tmp_path / "maison" / ".claude" / "state" / "frictions.jsonl").exists()


def test_should_see_a_claim_that_an_edit_adds(tmp_path):
    rapport = tmp_path / "r.md"
    rapport.write_text("## Preuves\n- Visible : capture\nA REMPLACER\n", encoding="utf-8")
    donnees = {"tool_name": "Edit", "tool_input": {"file_path": str(rapport), "old_string": "A REMPLACER",
                                                    "new_string": "- Éprouvé : joué en direct"}}
    complet = gate.contenu_complet(donnees)
    assert "A REMPLACER" not in complet and gate.affirme_eprouve(complet)


# --- le terrain réel (défauts de la relecture du 2026-12-19) -----------------


def test_should_read_the_real_forms_found_in_existing_reports():
    # Lignes relevées dans les rapports de Kanee-N-Beauty, Kobo et Kata : l'étiquette est suivie d'un qualificatif.
    for ligne in (
        "**Éprouvé en réel** (2026-12-08, vers 16 h) : l'essai a tout réussi",
        "- **Éprouvé par Jay le 2026-11-11** : le parcours complet",
        "- **Éprouvé (Jay)** : le test réel",
        "## Éprouvé par Jay (2026-11-19, 18 h 50, essai réel sur téléphone)",
        "- Éprouvé en direct : retour réel",
        "**Éprouvé en conditions réelles, pendant la séance** :",
        "1. Éprouvé : OK",
        "- [x] Éprouvé : OK",
        "✅ Éprouvé : OK",
        "    - Éprouvé : OK (sous-puce)",
        "Éprouvés : les trois parcours",
    ):
        assert gate.affirme_eprouve(ligne + "\n"), ligne


def test_should_not_refuse_an_honest_proof_not_done():
    # Le filtre ne doit pas frapper celui qui dit la vérité (lignes réelles de Kobo et Assistant-Koshin).
    for ligne in (
        "| Éprouvé | Non : jamais essayé connecté au compte de Jay |",
        "- **Éprouvé** : à faire par Jay après mise en ligne.",
        "- **Éprouvé** : non.",
        "- Éprouvé : pas encore",
    ):
        assert not gate.affirme_eprouve(ligne + "\n"), ligne
    assert gate.affirme_eprouve("- Éprouvé : non-régression jouée, tout passe\n")


def test_should_detect_the_dependencies_of_the_real_shinkofa_platforms(tmp_path):
    # Formes lues dans Kakusei/Kobo/Boken (jose), Dogu/Manabi (shinkofa_auth_*), Koshin (PyJWT), The-Ermite (npm).
    assert gate.a_une_connexion(_projet(tmp_path, "K1", manifeste={"api/mix.exs": '      {:jose, "~> 1.11"},\n'}))
    assert gate.a_une_connexion(_projet(tmp_path, "K2", manifeste={"mix.exs": '    {:shinkofa_auth_plugs, path: "../x"},\n'}))
    assert gate.a_une_connexion(_projet(tmp_path, "K3", manifeste={"requirements.txt": "PyJWT==2.8\n"}))
    assert gate.a_une_connexion(_projet(tmp_path, "K4", manifeste={"package.json": json.dumps({"dependencies": {"jose": "5"}})}))


def test_should_read_the_exit_in_the_forms_a_session_really_copies():
    assert gate.sortie_ecrite("  [COMPTE-ESSAI-SKIP] motif: pas-de-connexion\n") == "pas-de-connexion"
    assert gate.sortie_ecrite("    [COMPTE-ESSAI-SKIP] motif: pas-de-connexion\n") == "pas-de-connexion"
    assert gate.sortie_ecrite("> [COMPTE-ESSAI-SKIP] motif: non-éprouvé\n") == "non-eprouve"
    assert gate.sortie_ecrite("1. [COMPTE-ESSAI-SKIP] motif: <non-eprouve>\n") == "non-eprouve"


def test_should_match_the_registry_name_whatever_the_case(tmp_path):
    assert gate.compte_declare("Kakusei", _registre(tmp_path, "kakusei"))


def test_should_detect_a_handwritten_login_by_the_name_of_an_env_variable(tmp_path):
    assert gate.a_une_connexion(_projet(tmp_path, "E1", manifeste={".env.example": "VITE_AUTH_API_URL=http://localhost:8002\n"}))
    assert gate.a_une_connexion(_projet(tmp_path, "E2", manifeste={"api/.env.example": "export SHIZEN_SSO_ISSUER=\n"}))
    # le nom seul compte : un commentaire, un auteur ou un fichier réel ne font pas une connexion
    assert not gate.a_une_connexion(_projet(tmp_path, "E3", manifeste={".env.example": "# AUTH_URL=x\nAUTHOR=moi\nPORT=3000\n"}))
    assert not gate.a_une_connexion(_projet(tmp_path, "E4", manifeste={".env": "AUTH_URL=secret\n"}))


# --- les formes du terrain relevées par la seconde relecture (2026-12-19) ----


def test_should_not_let_a_success_through_because_it_starts_like_a_not_done():
    # Passage à tort : le pire cas. Le premier segment doit être EN ENTIER une forme « non fait ».
    for ligne in (
        "- **Éprouvé** : aucune erreur, Jay connecté en production.",
        "| Éprouvé | aucun souci : connecté en ligne |",
        "Éprouvé : non seulement en local, aussi en ligne",
        "Éprouvé : à faire par Jay → fait le 2026-12-10, ça marche",
    ):
        assert gate.affirme_eprouve(ligne + "\n"), ligne


def test_should_not_refuse_the_real_not_done_templates_with_a_symbol_or_a_nothing():
    for ligne in (
        "| Éprouvé | ⬜ pas encore : Jay écrit plus de 50 messages |",
        "| Éprouvé | ❌ non |",
        "| Éprouvé | ⬜ |",
        "- Éprouvé : rien en conditions réelles (rien en ligne).",
        "- **Éprouvé** : rien n'est en ligne, rien n'a été essayé par Jay.",
        "Éprouvé le 2026-12-08 à 16:30 : non fait",
    ):
        assert not gate.affirme_eprouve(ligne + "\n"), ligne


def test_should_not_read_the_tail_of_a_cut_sentence_or_a_quote():
    for ligne in (
        "« éprouvé » en production reste des appels signés",
        "éprouve le **câblage**, pas seulement le composant.",
        "éprouvée à l'écran dans la même session.",
    ):
        assert not gate.affirme_eprouve(ligne + "\n"), ligne


def test_should_not_take_the_copied_template_as_a_motif():
    gabarit = "[COMPTE-ESSAI-SKIP] motif: <pas-de-connexion | local-sans-compte | non-eprouve>\n"
    assert gate.sortie_ecrite(gabarit) is None


def test_should_see_the_login_of_an_android_app(tmp_path):
    assert gate.a_une_connexion(_projet(tmp_path, "A1", manifeste={
        "app/build.gradle.kts": 'manifestPlaceholders["appAuthRedirectScheme"] = "app"\n'}))
    assert not gate.a_une_connexion(_projet(tmp_path, "A2", manifeste={"app/build.gradle.kts": 'plugins { id("com.android.application") }\n'}))


def test_should_read_a_green_tick_alone_as_done():
    assert gate.affirme_eprouve("| Éprouvé | ✅ |\n")
    assert gate.affirme_eprouve("- Éprouvé : ✔️\n")


def test_should_read_an_unticked_box_as_a_plan_not_a_claim():
    assert not gate.affirme_eprouve("| Éprouvé | ⬜ Jay l'essaie sur téléphone, une journée |\n")
    assert gate.affirme_eprouve("| Éprouvé | ✅ Jay l'a essayé sur téléphone |\n")


def test_should_skip_an_empty_cell_before_the_state():
    assert not gate.affirme_eprouve("| Éprouvé | | non |\n")


def test_should_read_any_symbol_outside_the_closed_not_done_list_as_a_claim():
    for ligne in ("| Éprouvé | ✓ |", "- **Éprouvé** : 👍", "Éprouvé : 🟩", "Éprouvé : ✓✓", "Éprouvé : 🆗",
                  "1) Éprouvé : ✓", "Éprouvé : ❌ → ✅ corrigé, connecté en ligne",
                  "Éprouvé : ⏳ 3 s de chargement, connecté en ligne", "Éprouvé : ☐ → ☑ fait en ligne"):
        assert gate.affirme_eprouve(ligne + "\n"), ligne
    for ligne in ("| Éprouvé | ❌ |", "- Éprouvé : ⏳", "Éprouvé : ✗", "| Éprouvé | ❌ non |"):
        assert not gate.affirme_eprouve(ligne + "\n"), ligne


def test_should_read_a_label_behind_a_status_marker():
    assert gate.affirme_eprouve("- [RESOLU] Éprouvé F1 et F2 : Jay a fait le test\n")


def test_should_read_a_proof_column_and_a_label_in_the_middle_of_a_table_row():
    # Rapport réel de Shizen (2026-12-08) : « Éprouvé » est le titre d'une colonne.
    colonne = "| Sujet | Éprouvé |\n|---|---|\n| « Arrêter » garde la question | par Jay le 2026-12-07 |\n"
    assert gate.affirme_eprouve(colonne)
    assert gate.affirme_eprouve("| 3 | Éprouvé | ✅ |\n")
    assert not gate.affirme_eprouve("| Sujet | Éprouvé |\n|---|---|\n| Arrêter | ⬜ pas encore |\n| Quitter | non |\n")
    assert not gate.affirme_eprouve("| 3 | Éprouvé | ❌ |\n")


def test_should_read_a_success_written_further_in_the_line_as_a_claim():
    for ligne in ("- **Éprouvé** : à faire — ✅ fait en ligne le 19/12", "| Éprouvé | ⏳ | ✅ |",
                  "- Éprouvé : pas encore (mis à jour : ✅ fait 19/12)", "- Éprouvé : rien | ✅"):
        assert gate.affirme_eprouve(ligne + "\n"), ligne


def test_should_ignore_a_no_break_space_and_an_emoji_variant_selector():
    assert not gate.affirme_eprouve("- Éprouvé :\u00a0non\n")
    assert not gate.affirme_eprouve("- Éprouvé : ❌\ufe0f\n")


# --- 6e méthode (2026-12-19) : seule la MARQUE structurée bloque, la ligne étiquetée avertit ------------------
# Cause racine des cinq FAIL : la méthode impose d'écrire le plan « Éprouvé : <essai prévu> » avant de coder, avec la
# même étiquette que le résultat. Aucune lecture de l'étiquette ne sépare le plan du résultat : la séance pose donc
# une marque à elle quand la preuve est FAITE, comme [VEILLE] et [AUDIT].


def test_should_read_the_structured_mark_only_when_it_opens_a_line_with_who_and_when():
    for ligne in ("[EPROUVE] fait par Takumi le 2026-12-19", "- [EPROUVE] fait par Jay le 2026-12-19",
                  "1. **[EPROUVE]** fait par Takumi le 2026-12-19 : connexion jouée", "> [EPROUVE] fait par X le 2026-12-19"):
        assert gate.marque_eprouve(ligne + "\n"), ligne
    for texte in ("Le gabarit est [EPROUVE] fait par <qui> le <date>.\n", "[EPROUVE] fait par <qui> le <date>\n",
                  "`[EPROUVE] fait par Takumi le 2026-12-19`\n", "```\n[EPROUVE] fait par Takumi le 2026-12-19\n```\n",
                  "[EPROUVE] plan : Jay l'essaie\n", "Éprouvé : joué en direct\n"):
        assert not gate.marque_eprouve(texte), texte


def test_should_block_only_the_mark_and_never_a_labelled_line(tmp_path):
    racine = _projet(tmp_path, manifeste=NEXT_AUTH)
    vide = tmp_path / "vide.json"
    assert gate.verdict(str(racine / RAPPORT), EPROUVE, registre=vide) is None          # ligne étiquetée seule
    assert gate.verdict(str(racine / RAPPORT), "## Preuves\n| Sujet | Éprouvé |\n|---|---|\n| A | par Jay |\n", registre=vide) is None
    assert gate.verdict(str(racine / RAPPORT), PREUVE, registre=vide)                    # la marque


def test_should_warn_with_the_exact_mark_when_a_labelled_line_has_no_mark_nor_exit(tmp_path):
    racine = _projet(tmp_path, manifeste=NEXT_AUTH)
    vide = tmp_path / "vide.json"
    avis = gate.avertissement(str(racine / RAPPORT), EPROUVE, registre=vide)
    assert avis and "[EPROUVE] fait par <qui> le <date>" in avis and "[COMPTE-ESSAI-SKIP]" in avis
    assert gate.avertissement(str(racine / RAPPORT), PREUVE, registre=vide) is None
    assert gate.avertissement(str(racine / RAPPORT), EPROUVE, registre=_registre(tmp_path, "Plateforme")) is None
    assert gate.avertissement(str(racine / RAPPORT), EPROUVE + "[COMPTE-ESSAI-SKIP] motif: non-eprouve\n", registre=vide) is None
    assert gate.avertissement(str(racine / "docs/Briefs/X.md"), EPROUVE, registre=vide) is None
    sans = _projet(tmp_path, "SansConnexion")
    assert gate.avertissement(str(sans / RAPPORT), EPROUVE, registre=vide) is None


def test_should_refuse_nothing_on_the_5864_real_reports():
    """Zéro faux refus : aucun rapport existant ne porte la marque neuve, donc le blocage n'en touche aucun."""
    import glob
    fichiers = glob.glob("D:/30-Dev-Projects/*/docs/Sessions/**/Session-*.md", recursive=True)
    if len(fichiers) < 100:
        import pytest
        pytest.skip("corpus des rapports absent de cette machine")
    avec_marque = []
    for f in fichiers:
        try:
            texte = Path(f).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if gate.marque_eprouve(texte):
            avec_marque.append(f)
    assert avec_marque == []


def test_should_exit_0_with_the_exact_mark_on_stderr_for_a_labelled_line_without_mark(tmp_path):
    racine = _projet(tmp_path, manifeste=NEXT_AUTH)
    r = _lancer(tmp_path, racine, EPROUVE, tmp_path / "vide.json")
    assert r.returncode == 0 and "[EPROUVE] fait par <qui> le <date>" in r.stderr


# --- 6e relecture : la marque n'est pas toujours seule en tête de ligne -------------------------------------


def test_should_read_the_mark_wherever_a_real_report_puts_it():
    for ligne in ("| Éprouvé | [EPROUVE] fait par Takumi le 2026-12-19 |", "Éprouvé : [EPROUVE] fait par Takumi le 2026-12-19",
                  "- [x] [EPROUVE] fait par Takumi le 2026-12-19", "✅ [EPROUVE] fait par Takumi le 2026-12-19",
                  "[ÉPROUVÉ] fait par Takumi le 2026-12-19", "**[EPROUVE]** fait par Takumi le 2026-12-19"):
        assert gate.marque_eprouve(ligne + "\n"), ligne
    for texte in ("Le gabarit : `[EPROUVE] fait par Takumi le 2026-12-19`\n", "[EPROUVE] fait par <qui> le <date>\n",
                  "| Éprouvé | [EPROUVE] à faire par Jay |\n"):
        assert not gate.marque_eprouve(texte), texte


def test_should_accept_an_exit_followed_by_a_comment_but_not_the_copied_template():
    assert gate.sortie_ecrite("[COMPTE-ESSAI-SKIP] motif: local-sans-compte | testé sur ma tour\n") == "local-sans-compte"
    assert gate.sortie_ecrite("[COMPTE-ESSAI-SKIP] motif: <pas-de-connexion | local-sans-compte>\n") is None


def test_should_judge_a_report_kept_in_a_sub_folder():
    assert gate.is_session_report("docs/Sessions/2026/Session-2026-12-19-001.md")
    assert gate.is_session_report(r"D:\x\docs\Sessions\2026\Session-2026-12-19-001.md")


# --- restes de la 7e relecture (2026-12-19) ---------------------------------


def test_should_read_the_mark_with_a_dash_or_the_feminine_form():
    for ligne in (
        "[EPROUVE] — fait par Takumi le 2026-12-19",
        "[EPROUVE] - fait par Takumi le 2026-12-19",
        "[EPROUVE] – fait par Takumi le 2026-12-19",
        "[EPROUVE] faite par Takumi le 2026-12-19",
        "[EPROUVE] : fait par Takumi le 2026-12-19",
    ):
        assert gate.marque_eprouve(ligne + "\n"), ligne
    assert not gate.marque_eprouve("[EPROUVE] défait par Takumi le 2026-12-19\n")
    assert not gate.marque_eprouve("[EPROUVE] fait par Takumi le <date>\n")


def test_should_read_the_skip_exit_in_a_table_cell():
    assert gate.sortie_ecrite("| Preuve | [COMPTE-ESSAI-SKIP] motif: local-sans-compte |\n") == "local-sans-compte"
    assert gate.sortie_ecrite("| a | b |\n| x | [COMPTE-ESSAI-SKIP] motif: pas-de-connexion | y |\n") == "pas-de-connexion"
    assert gate.sortie_ecrite("| a | Je dis [COMPTE-ESSAI-SKIP] motif: pas-de-connexion en prose |\n") is None
    assert gate.sortie_ecrite("| [COMPTE-ESSAI-SKIP] motif: <" + " | ".join(gate.MOTIFS) + "> |\n") is None


def test_should_ignore_a_mark_inside_a_nested_code_fence():
    exemple = "````md\n```\n[EPROUVE] fait par Takumi le 2026-12-19\n```\n[EPROUVE] fait par Takumi le 2026-12-19\n````\n"
    assert not gate.marque_eprouve(exemple)
    assert gate.marque_eprouve(exemple + MARQUE)
    assert not gate.marque_eprouve("~~~~\n~~~\n[EPROUVE] fait par Takumi le 2026-12-19\n~~~~\n")


def test_should_let_an_invalid_input_pass_instead_of_crashing(tmp_path):
    for entree in ({"tool_name": "Write", "tool_input": {"file_path": "x", "content": ["a", "b"]}},
                   {"tool_name": "Write", "tool_input": {"file_path": "x", "content": 42}}):
        assert gate.contenu_complet(entree) is None
    r = subprocess.run([sys.executable, str(HOOK)], capture_output=True, text=True, encoding="utf-8", timeout=30,
                       input=json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Write",
                                         "tool_input": {"file_path": str(tmp_path / RAPPORT), "content": ["a"]}}),
                       env={"PATH": __import__("os").environ.get("PATH", ""), "FRICTION_LOG_OFF": "1",
                            "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")})
    assert r.returncode == 0, r.stderr


def test_should_warn_once_per_report_not_at_each_write(tmp_path):
    racine = _projet(tmp_path, manifeste=NEXT_AUTH)
    rapport = racine / RAPPORT
    rapport.parent.mkdir(parents=True)
    vide = tmp_path / "vide.json"
    # 1re écriture : le rapport n'existe pas encore, l'avis est donné.
    assert _lancer(tmp_path, racine, EPROUVE, vide).stderr.strip()
    # Le rapport sur le disque porte déjà la ligne : la même ligne, réécrite ou complétée, ne redonne pas l'avis.
    rapport.write_text(EPROUVE, encoding="utf-8")
    assert not _lancer(tmp_path, racine, EPROUVE + "\nUne suite.\n", vide).stderr.strip()
    # Un autre rapport, sans ligne sur le disque : l'avis revient.
    rapport.write_text("## Preuves\n- Visible : capture\n", encoding="utf-8")
    assert _lancer(tmp_path, racine, EPROUVE, vide).stderr.strip()


def test_should_close_a_code_fence_only_with_the_same_sign_and_nothing_after_it():
    ligne = "[EPROUVE] fait par Takumi le 2026-12-19\n"
    # une clôture d'un autre signe, ou suivie d'un texte, ne ferme pas le bloc : la marque reste dans le code
    assert not gate.marque_eprouve("```\n~~~\n" + ligne + "```\n")
    assert not gate.marque_eprouve("```\n```js\n" + ligne + "```\n")
    # la ligne d'ouverture (avec son texte d'information) n'est pas une ligne du rapport
    assert not gate.marque_eprouve("```md " + ligne + "code\n```\n")
    assert gate.marque_eprouve("```\ncode\n```\n" + ligne)


# --- remarques mineures de la 8e relecture -----------------------------------


def test_should_read_the_exit_motif_followed_by_a_final_punctuation():
    for fin in (".", ",", ";", ":", ")", "!", "?"):
        assert gate.sortie_ecrite("[COMPTE-ESSAI-SKIP] motif: non-eprouve" + fin + "\n") == "non-eprouve", fin
    assert gate.sortie_ecrite("[COMPTE-ESSAI-SKIP] motif: inventé.\n") is None
    assert gate.sortie_ecrite("[COMPTE-ESSAI-SKIP] motif: non-eprouve-pas.\n") is None


def test_should_not_open_a_code_block_on_a_backtick_line_that_holds_other_backticks():
    ligne = "[EPROUVE] fait par Takumi le 2026-12-19\n"
    # « ```bash ls``` » est du code en ligne (CommonMark) : le reste du rapport reste lu
    assert gate.marque_eprouve("```bash ls```\n" + ligne)
    # une vraie ouverture avec son texte d'information, sans autre accent grave, ouvre bien le bloc
    assert not gate.marque_eprouve("```bash\n" + ligne + "```\n")
    # le tilde n'a pas cette règle : son texte d'information peut contenir un accent grave
    assert not gate.marque_eprouve("~~~ md `x`\n" + ligne + "~~~\n")
