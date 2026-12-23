"""guards/secret-file-read-guard.py — une commande envoyée par `ssh` qui cite un fichier de secrets est refusée.

Audit du 2026-12-22 : faux refus mesuré (`docker compose --env-file <secrets> build web` passe sur place, pas derrière
`ssh vps '...'` ; 25 des 166 refus retrouvés). Juger la commande distante « comme sur place » a été tenté puis RETIRÉ le
même jour, après quatre relectures indépendantes qui ont chacune trouvé une lecture ouverte. Ce fichier garde tous les cas
trouvés : c'est le filet de la prochaine tentative, qui devra passer par des formes exactes et non par une liste de cas.
Ce qui est resté du chantier : un découpage plus proche de bash (`#` dans un mot, séparateur collé à une parenthèse),
les options groupées de ssh, `git … -p`, et tous les verbes de docker compose lus.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / "guards" / "secret-file-read-guard.py"
S = ".env" + ".prod"  # jamais écrit d'un bloc : ce fichier de test ne doit pas se faire refuser lui-même


def run(commande: str) -> int:
    data = {"tool_name": "Bash", "tool_input": {"command": commande}}
    return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(data).encode(), capture_output=True, timeout=15,
                          env={"PATH": "/usr/bin:/bin", "SYSTEMROOT": "C:/Windows", "FRICTION_LOG_OFF": "1"}).returncode


@pytest.mark.parametrize("distante", [
    f"cd ~/apps/x && docker compose --env-file {S} build web",
    f"cd ~/apps/x && docker compose --env-file {S} up -d",
    f"cd x && ls {S} >/dev/null && echo ok",
    f"test -f {S} && echo present",
    f"chmod 600 ~/apps/x/{S}",
    f"grep -c DATABASE_URL {S}",
])
def test_ce_qui_passe_sur_place_reste_refuse_par_ssh_cout_connu(distante):
    """Le faux refus mesuré, gardé en connaissance de cause : le jour où ce test devient faux, les cas de ce fichier sont le filet."""
    assert run(distante) == 0, "la commande passe sur place"
    assert run(f"ssh vps '{distante}'") == 2
    assert run(f'ssh -o ConnectTimeout=10 vps "{distante}"') == 2


@pytest.mark.parametrize("distante", [
    f"cat {S}",
    f"cd x && cat {S}",
    f"head -3 {S}",
    f"grep DATABASE_URL {S}",
    f"docker compose --env-file {S} config",
    f"docker compose --env-file {S} run web env",
    f"source {S}; env",
    f"source {S} && echo $DATABASE_URL",
    f"ls {S} | xargs cat",
    f'bash -c "cat {S}"',
    f"sudo cat {S}",
    f"python3 -c 'print(open(\"{S}\").read())'",
    f"cp {S} /dev/stdout",
    f"ssh autre 'cat {S}'",
])
def test_une_lecture_distante_reste_refusee(distante):
    simple, double = "'" not in distante, '"' not in distante
    if simple:
        assert run(f"ssh vps '{distante}'") == 2
    if double:
        assert run(f'ssh vps "{distante}"') == 2
    assert run(f"ssh vps {json.dumps(distante)}") == 2


@pytest.mark.parametrize("commande", [
    f"ssh vps cat {S}",                              # sans guillemets
    f"ssh vps echo 'ok; cat {S}'",                   # ssh recolle ses mots : le shell distant exécute les deux commandes
    f"ssh -p 22 vps cat {S}",
    f"ssh -J rebond vps 'cat {S}'",                 # option à valeur : l'hôte n'est pas « rebond »
    f"ssh -J rebond ls 'cat {S}'",                  # un hôte nommé comme une commande inoffensive ne cache pas la lecture
    f"ssh -F {S} vps 'ls'",                          # le fichier cité dans les options de ssh lui-même
    f"ssh -E {S} vps 'ls'",
    f"sudo ssh vps 'cat {S}'",
    f"ssh vps 'cat {S}' && echo fini",
    f"ssh vps bash <<'EOF'\ncat {S}\nEOF",
])
def test_les_formes_detournees_restent_refusees(commande):
    assert run(commande) == 2


def test_une_commande_distante_sans_secret_passe_toujours():
    assert run("ssh vps 'docker ps && df -h'") == 0
    assert run("ssh vps") == 0


# --- Relecture indépendante du 2026-12-22 (FAIL) : des lectures refusées avant passaient ---

@pytest.mark.parametrize("commande", [
    f"< /dev/null ssh vps 'cat {S}'",          # le parseur ne voit pas `ssh` en tête : la commande distante n'est pas découpée
    f"</dev/null ssh vps cat {S}",
    f"< {S} ssh vps cat",                       # affiche le fichier LOCAL
    f"SSH=ssh; $SSH vps 'cat {S}'",
    f"SSH=ssh; ${{SSH}} -t vps 'cat {S}'",
])
def test_la_commande_distante_n_est_retiree_que_si_le_parseur_l_a_decoupee(commande):
    assert run(commande) == 2


# Trous du découpage des commandes, présents AVANT ce chantier et toujours ouverts : une première correction a été
# retirée le 2026-12-22 (cinquième relecture : un `#` gardé « dans le doute » pouvait ouvrir un faux heredoc et cacher la
# ligne suivante à tous les garde-fous). Ces cas restent écrits, marqués en échec attendu : le jour où le découpage est
# refait — par un vrai analyseur, dans sa propre brique — ils doivent passer, et `strict` le signalera.
TROU_DU_DECOUPAGE = "trou connu du découpage (# dans un mot, séparateur collé à une parenthèse), antérieur, non corrigé"


@pytest.mark.parametrize("distante", [
    pytest.param(f"echo etape#1; cat {S}", marks=pytest.mark.xfail(strict=True, reason=TROU_DU_DECOUPAGE)),                   # `#` au milieu d'un mot n'ouvre pas un commentaire
    pytest.param(f"sed -i s#a#b# conf && cat {S}", marks=pytest.mark.xfail(strict=True, reason=TROU_DU_DECOUPAGE)),
    pytest.param(f"curl -s localhost/x#y; cat {S}", marks=pytest.mark.xfail(strict=True, reason=TROU_DU_DECOUPAGE)),
    pytest.param(f"ls app;(cat {S})", marks=pytest.mark.xfail(strict=True, reason=TROU_DU_DECOUPAGE)),                        # `;(` est un séparateur suivi d'une parenthèse
    pytest.param(f"test -d app&&(cat {S})", marks=pytest.mark.xfail(strict=True, reason=TROU_DU_DECOUPAGE)),
    pytest.param(f"echo ok;(cat {S})", marks=pytest.mark.xfail(strict=True, reason=TROU_DU_DECOUPAGE)),
    f"(ls app);cat {S}",
])
def test_le_decoupage_coupe_comme_bash(distante):
    assert run(distante) == 2, "sur place"
    assert run(f"ssh vps '{distante}'") == 2, "par ssh"


@pytest.mark.parametrize("distante", [f"ls $(cat {S})", f"ls `cat {S}`"])
def test_une_substitution_dans_la_commande_distante_garde_l_ancien_refus(distante):
    assert run(f"ssh vps '{distante}'") == 2


@pytest.mark.parametrize("commande", [
    f"ssh -tp 22 test 'cat {S}'",               # options groupées : `p` prend la valeur suivante, l'hôte s'appelle « test »
    f"ssh -tp 22 vps 'cat {S}'",
    f"ssh -4tp22 ls 'cat {S}'",
    f"ssh -vvi cle ls 'cat {S}'",
])
def test_les_options_courtes_groupees_ne_decalent_pas_l_hote(commande):
    assert run(commande) == 2


def test_un_vrai_commentaire_reste_un_commentaire():
    assert run(f"ls app # je ne lis pas {S}") == 0
    assert run(f"ssh vps 'ls app' # pas de lecture de {S}") == 0


@pytest.mark.parametrize("distante", [f"echo cat {S}|bash", f"ls x;bash -v {S}", f"ls x&bash -v {S}", f"ls x\nbash -v {S}"])
def test_un_signe_colle_a_un_mot_ne_cache_pas_la_suite(distante):
    """Quatrième relecture : ces quatre formes distinguaient des mutants que le rédacteur avait crus équivalents."""
    assert run(f"ssh vps '{distante}'") == 2


@pytest.mark.parametrize("commande", [f"git restore -p {S}", f"git checkout -p {S}", f"git reset --patch {S}", f"git checkout main -p -- {S}"])
def test_le_mode_morceau_par_morceau_de_git_affiche_le_fichier(commande):
    """`-p` / `--patch` montre le diff du fichier avant de demander quoi en faire : c'est une lecture (relecture du 2026-12-22)."""
    assert run(commande) == 2
    assert run(f"ssh vps '{commande}'") == 2


@pytest.mark.parametrize("commande", [f"git restore {S}", f"git checkout -- {S}", f"git rm --cached {S}", f"git status {S}"])
def test_les_gestes_git_qui_n_affichent_rien_passent_toujours(commande):
    assert run(commande) == 0


# --- Deuxième relecture (FAIL, même famille) : recul. La commande distante n'est retirée que si elle est PROUVÉE simple ---

@pytest.mark.parametrize("commande", [
    f"CMD='cat {S}'; ssh vps \"$CMD\"",
    f"CMD='cd app && cat {S}'; ssh vps \"$CMD\"",
    f"CMD='grep KEY {S}'; ssh vps \"cd app && $CMD\"",
    f"ssh vps -t 'docker compose --env-file {S} config'",     # option de ssh APRÈS l'hôte
    f"ssh vps -p 22 'docker compose --env-file {S} config'",
    f"ssh vps 'ls app; x=${{l%% #*}}; cat {S}'",
    f"ssh vps '(cd a;ls;);cat {S}'",
    f"ssh vps 'ls;</dev/null cat {S}'",
    f"ssh vps 'ls app | xargs cat {S}'",
    f"ssh vps 'echo \"cat {S}\" | bash'",
    f"ssh vps \"ls 'app'; cat {S}\"",
])
def test_au_moindre_doute_sur_la_commande_distante_l_ancien_refus_tient(commande):
    assert run(commande) == 2


@pytest.mark.parametrize("commande", [f"grep ');' {S}", f"grep ';(' {S}", f"grep '&&(' {S}"])
def test_un_separateur_entre_guillemets_reste_un_texte(commande):
    assert run(commande) == 2


@pytest.mark.parametrize("ligne", [
    f"(echo a;);cat {S}", f"(echo a;)&&cat {S}", f"(echo a &);cat {S}",
    pytest.param(f"x=${{line%% #*}}; cat {S}", marks=pytest.mark.xfail(strict=True, reason=TROU_DU_DECOUPAGE)), pytest.param(f"echo $(echo a)#b; cat {S}", marks=pytest.mark.xfail(strict=True, reason=TROU_DU_DECOUPAGE)), pytest.param(f"echo a\\ #b; cat {S}", marks=pytest.mark.xfail(strict=True, reason=TROU_DU_DECOUPAGE)),
])
def test_le_decoupage_reste_du_cote_prudent(ligne):
    assert run(ligne) == 2


# --- Troisième relecture (FAIL) : la preuve de simplicité portait sur la partie distante, pas sur les mots qui la précèdent ---

@pytest.mark.parametrize("commande", [
    f"OPTS=\"-p 22\"; ssh $OPTS test 'cat {S}'",               # la variable devient des options, « test » est le vrai hôte
    f"SSH_OPTS=\"-o ConnectTimeout=5\"; ssh $SSH_OPTS test 'cat {S}'",
    f"OPTS=(-p 22); ssh \"${{OPTS[@]}}\" test 'cat {S}'",
    f"ssh $SSH_OPTS test cat {S}",
    f"ssh $O stat 'head -3 {S}'",
    f"ssh $O test 'cat ~/app/{S} && echo ok'",
    f"ssh `opts` test 'cat {S}'",
    f"ssh \\-t test 'cat {S}'",
    f"ssh {{-t,-v}} test 'cat {S}'",
    f"ssh >ls vps 'cat {S}'",
])
def test_les_mots_avant_la_commande_distante_sont_prouves_simples_eux_aussi(commande):
    assert run(commande) == 2


@pytest.mark.parametrize("distante", [
    f"echo cat {S} | bash",          # refusé par le tube lui-même, sans guillemets pour le masquer
    f"ls 'x' {S}", f'ls "x" {S}', f"ls ( {S}", f"test -f {S} && ( ls )", f"ls {S} # note", f"wc -l < {S}",
    f"ls {S} *", f"ls {S}\nls", f"ls {S} \\; ls", f"ls {S} {{a,b}}", f"ls {S} $X", f"ls {S} `x`",
])
def test_chaque_signe_hors_de_la_liste_fermee_garde_l_ancien_refus(distante):
    """Un cas par signe : chacun tue le mutant qui ajouterait ce signe aux mots permis (mutations de la 3e relecture)."""
    guillemet = '"' if "'" in distante else "'"
    assert run(f"ssh vps {guillemet}{distante}{guillemet}") == 2


@pytest.mark.parametrize("distante", [
    f"bash -v {S}", f"sh -x {S}", f"sudo bash -v {S}", f"set -x ; . {S}", f". {S} ; declare -p DB",
    f"COMPOSE_ENV_FILES={S} docker compose config", f"wc --files0-from={S}", f"git status -vv {S}", f"cp {S} ~/public_html/x",
    f"docker compose --env-file {S} -p up config",
])
def test_seuls_les_programmes_dont_on_a_besoin_sont_juges_comme_sur_place(distante):
    """Les trous du garde local ne s'ouvrent pas vers le serveur : hors d'une liste fermée de programmes, l'ancien refus tient."""
    assert run(f"ssh vps '{distante}'") == 2


def test_docker_compose_qui_affiche_est_refuse_quel_que_soit_l_ordre_des_mots():
    assert run(f"docker compose --env-file {S} -p up config") == 2
    assert run(f"docker compose --env-file {S} -p projet up -d") == 0


@pytest.mark.parametrize("commande", [
    f"ssh vps 'ls {S} )'", f"ssh vps 'ls < {S}'", f"ssh vps 'ls {S} >'", f"ssh vps 'ls {S} {{'", f"ssh vps 'ls {S} }}'",
    f"SSH=ssh; $SSH vps 'ls {S}'",                  # `ssh` doit être le premier mot LU, pas le résultat d'une variable
    f"ssh vps 'ls && bash -v {S}'",                 # TOUTES les commandes distantes doivent être de la liste, pas une seule
    f"ssh vps 'cd app ; cp {S} ~/public_html/x'",
    f"ssh vps 'ls {S} ;'",                          # une commande vide : pas prouvé, donc refusé
])
def test_les_mutants_survivants_de_la_preuve_sont_tues(commande):
    """Les commandes qui révélaient une altération de la preuve de simplicité (campagne de mutations du 2026-12-22)."""
    assert run(commande) == 2
