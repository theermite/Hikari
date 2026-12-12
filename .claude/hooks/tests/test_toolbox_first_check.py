"""guards/toolbox-first-check.py — « la boîte à outils d'abord » tenue par du code (Jay 2026-12-11).

Avant la première écriture d'un NOUVEAU fichier de code dans la source d'un dépôt consommateur, le marqueur
`[TOOLBOX] cherché: <mots> -> existe: <brique version> | rien` doit avoir été dit, avec une recherche réelle
dans l'index de la Toolbox. Ce test fixe : le refus avec le gabarit, ce qui ne déclenche rien (calibrage),
et les mensonges refusés (brique inconnue, version fausse, recherche jamais faite).
"""

from __future__ import annotations

import json
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / "guards" / "toolbox-first-check.py"

BRIQUES = """\
- id: ex-mcp-client
  nom: Client MCP
  langage: elixir
  chemin: elixir/packages/shinkofa_mcp_client
  version: 0.1.0
  etat: prototype
  description: "Client du protocole MCP."
  capacites: [appel d'outils]

- id: ex-creations
  nom: Création de documents et de présentations
  langage: elixir
  chemin: elixir/packages/shinkofa_creations
  version: 0.1.0
  etat: prototype
  description: "Fabrique des PDF et des présentations."
  capacites: [PDF, présentation]

- id: ts-ui
  nom: Bibliothèque d'interface
  langage: typescript
  chemin: typescript/packages/ui
  version: 0.58.0
  etat: stable
  description: "Composants d'interface."
  capacites: [boutons]
"""


@pytest.fixture()
def monde(tmp_path):
    """Un espace de travail : Toolbox (index), un consommateur (Kobo), Kata, avec leurs .git."""
    (tmp_path / "Toolbox" / "index").mkdir(parents=True)
    (tmp_path / "Toolbox" / "index" / "briques.yaml").write_text(BRIQUES, encoding="utf-8")
    (tmp_path / "Toolbox" / "INDEX.md").write_text("# Index\n", encoding="utf-8")
    (tmp_path / "Toolbox" / ".git").mkdir()
    for nom in ("Kobo", "Kata"):
        (tmp_path / nom / ".git").mkdir(parents=True)
    return tmp_path


def _dit(texte: str) -> dict:
    return {"role": "assistant", "content": [{"type": "text", "text": texte}]}


def _outil(nom: str, **entree) -> dict:
    return {"role": "assistant", "content": [{"type": "tool_use", "name": nom, "id": uuid.uuid4().hex[:8], "input": entree}]}


def _grep_index(monde: Path, motif: str = "mcp") -> dict:
    return _outil("Grep", pattern=motif, path=str(monde / "Toolbox" / "INDEX.md"))


def _transcript(tmp: Path, *entrees: dict) -> Path:
    chemin = tmp / f"t-{uuid.uuid4().hex[:6]}.jsonl"
    chemin.write_text("\n".join(json.dumps(e) for e in entrees) + "\n", encoding="utf-8")
    return chemin


def _run(monde: Path, fichier: str, transcript: Path | None, *, outil: str = "Write",
         toolbox: bool = True, contenu: str = "defmodule X do\nend\n", agent_id: str | None = None) -> subprocess.CompletedProcess:
    charge = {
        "tool_name": outil,
        "tool_input": {"file_path": str(monde / fichier), "content": contenu},
        "session_id": f"test-{uuid.uuid4().hex[:8]}",
    }
    if transcript is not None:
        charge["transcript_path"] = str(transcript)
    if agent_id:
        charge["agent_id"] = agent_id
    env = {"PATH": "/usr/bin:/bin", "SYSTEMROOT": "C:/Windows", "FRICTION_LOG_OFF": "1"}
    if toolbox:
        env["TOOLBOX_DIR"] = str(monde / "Toolbox")
    else:
        env["TOOLBOX_DIR"] = str(monde / "inexistante")
    return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(charge).encode(),
                          capture_output=True, timeout=15, env=env)


NOUVEAU = "Kobo/kobo_api/lib/kobo/documents/engine.ex"


def _avertit(r) -> bool:
    """Le garde AVERTIT : il laisse passer (code 0) et le dit (« AVERTISSEMENT »), jamais « BLOCKED »."""
    return r.returncode == 0 and b"AVERTISSEMENT" in r.stderr and b"BLOCKED" not in r.stderr


def _calme(r) -> bool:
    """Rien ne s'est déclenché : code 0 et aucun mot, ni sur la sortie d'erreur ni sur la sortie standard."""
    return r.returncode == 0 and r.stderr == b"" and r.stdout == b""


def _refuse(r) -> bool:
    return r.returncode == 2 and b"BLOCKED" in r.stderr


# --- Le refus et son gabarit -------------------------------------------------------------------------------------


def test_nouveau_fichier_sans_marqueur_est_refuse_avec_le_gabarit(monde):
    r = _run(monde, NOUVEAU, _transcript(monde))
    assert _avertit(r), r.stderr
    assert b"[TOOLBOX] cherch" in r.stderr and b"existe:" in r.stderr and b"INDEX.md" in r.stderr


def test_sans_transcript_le_nouveau_fichier_est_refuse(monde):
    assert _avertit(_run(monde, NOUVEAU, None))


def test_marqueur_rien_avec_recherche_reelle_passe(monde):
    t = _transcript(monde, _grep_index(monde, "documents|pdf"), _dit("[TOOLBOX] cherché: documents pdf -> existe: rien"))
    assert _calme(_run(monde, NOUVEAU, t))


def test_marqueur_rien_sans_aucune_recherche_est_refuse(monde):
    t = _transcript(monde, _dit("[TOOLBOX] cherché: documents pdf -> existe: rien"))
    r = _run(monde, NOUVEAU, t)
    assert _avertit(r) and b"recherche" in r.stderr.lower()


def test_une_recherche_sans_rapport_avec_les_mots_ne_compte_pas(monde):
    t = _transcript(monde, _grep_index(monde, "zzz"), _dit("[TOOLBOX] cherché: documents pdf -> existe: rien"))
    assert _avertit(_run(monde, NOUVEAU, t))


def test_la_lecture_de_l_index_entier_compte(monde):
    t = _transcript(monde, _outil("Read", file_path=str(monde / "Toolbox" / "INDEX.md")),
                    _dit("[TOOLBOX] cherché: documents pdf -> existe: rien"))
    assert _calme(_run(monde, NOUVEAU, t))


def test_marqueur_existe_avec_brique_et_version_vraies_passe(monde):
    t = _transcript(monde, _grep_index(monde, "mcp"), _dit("[TOOLBOX] cherché: client mcp -> existe: ex-mcp-client 0.1.0"))
    assert _calme(_run(monde, "Kobo/kobo_api/lib/kobo/mcp/adapter.ex", t))


def test_brique_inconnue_est_refusee(monde):
    t = _transcript(monde, _grep_index(monde, "mcp"), _dit("[TOOLBOX] cherché: client mcp -> existe: ex-fantome 9.9.9"))
    r = _run(monde, NOUVEAU, t)
    assert _avertit(r) and b"inconnue" in r.stderr.lower()


def test_version_fausse_est_refusee(monde):
    t = _transcript(monde, _grep_index(monde, "mcp"), _dit("[TOOLBOX] cherché: client mcp -> existe: ex-mcp-client 7.7.7"))
    assert _avertit(_run(monde, NOUVEAU, t))


def test_le_gabarit_non_rempli_n_est_pas_un_marqueur(monde):
    t = _transcript(monde, _grep_index(monde, "mcp"),
                    _dit("[TOOLBOX] cherché: <mots> -> existe: <brique et version> | rien"))
    assert _avertit(_run(monde, NOUVEAU, t))


def test_un_marqueur_cite_dans_un_resultat_d_outil_n_est_pas_dit(monde):
    resultat = {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "x",
                "content": "[TOOLBOX] cherché: documents pdf -> existe: rien"}]}
    t = _transcript(monde, _grep_index(monde, "documents"), resultat)
    assert _avertit(_run(monde, NOUVEAU, t))


def test_rien_alors_que_le_nom_du_fichier_est_celui_d_une_brique_est_refuse(monde):
    t = _transcript(monde, _grep_index(monde, "mcp"), _dit("[TOOLBOX] cherché: mcp -> existe: rien"))
    r = _run(monde, "Kobo/kobo_api/lib/kobo/mcp_client.ex", t)
    assert _refuse(r) and b"ex-mcp-client" in r.stderr


# --- Calibrage : ce qui ne déclenche rien ------------------------------------------------------------------------


@pytest.mark.parametrize("fichier", [
    "Kobo/kobo_api/test/kobo/documents_test.exs",
    "Kobo/kobo_api/test/test_helper.exs",
    "Kobo/web/src/Foo.test.tsx",
    "Kobo/web/src/__tests__/Foo.tsx",
    "Kobo/api/tests/test_foo.py",
    "Kobo/kobo_api/config/runtime.exs",
    "Kobo/kobo_api/priv/repo/migrations/20261201_add_x.exs",
    "Kobo/kobo_api/mix.exs",
    "Kobo/web/vite.config.ts",
    "Kobo/web/src/types.d.ts",
    "Kobo/docs/notes.md",
    "Kobo/scripts/outil.py",
    "Kobo/kobo_api/deps/lib/x.ex",
    "Kobo/web/node_modules/x/src/y.ts",
    "Kobo/web/dist/app.js",
    "Kobo/.claude/hooks/x.py",
    "Kobo/kobo_api/lib/kobo/schema.json",
    "Kobo/README.md",
    "Kata/src/neuf.py",
    "Toolbox/elixir/packages/shinkofa_x/lib/x.ex",
    "Kobo/kobo_api/priv/static/app.js",
    "Kobo/seed_demo.py",
    "Kobo/tools/convertir.py",
])
def test_ce_qui_ne_declenche_rien(monde, fichier):
    (monde / "Toolbox" / "elixir" / "packages" / "shinkofa_x" / "lib").mkdir(parents=True, exist_ok=True)
    assert _calme(_run(monde, fichier, _transcript(monde)))


def test_modifier_un_fichier_existant_ne_declenche_rien(monde):
    existant = monde / NOUVEAU
    existant.parent.mkdir(parents=True)
    existant.write_text("defmodule Kobo.Documents.Engine do\nend\n", encoding="utf-8")
    assert _calme(_run(monde, NOUVEAU, _transcript(monde)))


def test_edit_ne_declenche_rien(monde):
    assert _calme(_run(monde, NOUVEAU, _transcript(monde), outil="Edit"))


def test_autres_langages_de_la_source_declenchent(monde):
    assert _avertit(_run(monde, "Kobo/web/src/features/pdf.ts", _transcript(monde)))
    assert _avertit(_run(monde, "Kobo/server/mcp_server.py", _transcript(monde)))


def test_toolbox_absente_n_empeche_pas_le_travail_mais_le_dit(monde):
    r = _run(monde, NOUVEAU, _transcript(monde), toolbox=False)
    assert r.returncode == 0 and b"Toolbox" in r.stderr


def test_une_recherche_ailleurs_que_dans_l_index_ne_compte_pas(monde):
    ailleurs = _outil("Grep", pattern="documents|pdf", path=str(monde / "Kobo" / "kobo_api" / "lib"))
    t = _transcript(monde, ailleurs, _dit("[TOOLBOX] cherché: documents pdf -> existe: rien"))
    assert _avertit(_run(monde, NOUVEAU, t))


def test_un_gabarit_a_moitie_rempli_n_est_pas_un_marqueur(monde):
    t = _transcript(monde, _grep_index(monde, "mots"), _dit("[TOOLBOX] cherché: <mots> -> existe: rien"))
    assert _avertit(_run(monde, NOUVEAU, t))


# --- relecture indépendante du 2026-12-12 ---------------------------------------------------------------------------


def test_un_worktree_de_la_toolbox_n_est_pas_un_consommateur(monde):
    wt = monde / "Toolbox" / ".claude" / "worktrees" / "chat-assemblage"
    (monde / "Toolbox" / ".git" / "worktrees" / "chat-assemblage").mkdir(parents=True)
    (wt / "ui" / "src").mkdir(parents=True)
    (wt / ".git").write_text(f"gitdir: {monde / 'Toolbox' / '.git' / 'worktrees' / 'chat-assemblage'}\n", encoding="utf-8")
    assert _calme(_run(monde, "Toolbox/.claude/worktrees/chat-assemblage/ui/src/NewThing.tsx", _transcript(monde)))


def test_un_worktree_d_un_consommateur_reste_un_consommateur(monde):
    wt = monde / "Kobo-lot-u"
    (monde / "Kobo" / ".git" / "worktrees" / "lot-u").mkdir(parents=True)
    (wt / "kobo_api" / "lib").mkdir(parents=True)
    (wt / ".git").write_text(f"gitdir: {monde / 'Kobo' / '.git' / 'worktrees' / 'lot-u'}\n", encoding="utf-8")
    assert _avertit(_run(monde, "Kobo-lot-u/kobo_api/lib/neuf.ex", _transcript(monde)))


@pytest.mark.parametrize("prefixe", ["- ", "+ ", "1. ", "2) ", "**", "> ", "- **"])
def test_le_marqueur_en_liste_ou_en_gras_est_lu(monde, prefixe):
    fin = "**" if "**" in prefixe else ""
    t = _transcript(monde, _grep_index(monde, "documents"),
                    _dit(f"{prefixe}[TOOLBOX]{fin} cherché: documents pdf -> existe: rien"))
    assert _calme(_run(monde, NOUVEAU, t))


def test_une_recherche_hors_toolbox_sur_un_index_homonyme_ne_compte_pas(monde):
    ailleurs = _outil("Grep", pattern="pdf", path=str(monde / "Kobo" / "docs" / "index.md"))
    t = _transcript(monde, ailleurs, _dit("[TOOLBOX] cherché: pdf -> existe: rien"))
    assert _avertit(_run(monde, NOUVEAU, t))


# --- second FAIL du 2026-12-12 : un sous-agent écrit, le journal du harnais est celui de son PARENT ----------------


def _journal_du_sous_agent(parent: Path, agent: str, *entrees: dict) -> None:
    dossier = parent.with_suffix("") / "subagents"
    dossier.mkdir(parents=True)
    (dossier / f"agent-{agent}.jsonl").write_text("\n".join(json.dumps(e) for e in entrees) + "\n", encoding="utf-8")


def test_le_marqueur_dit_par_le_sous_agent_est_lu_dans_son_propre_journal(monde):
    parent = _transcript(monde)
    _journal_du_sous_agent(parent, "abc123", _grep_index(monde, "mcp"), _dit("[TOOLBOX] cherché: client mcp -> existe: rien"))
    assert _calme(_run(monde, NOUVEAU, parent, agent_id="abc123"))


def test_le_sous_agent_sans_marqueur_dans_son_journal_est_refuse(monde):
    parent = _transcript(monde, _grep_index(monde, "mcp"), _dit("[TOOLBOX] cherché: client mcp -> existe: rien"))
    _journal_du_sous_agent(parent, "abc123", _dit("rien"))
    assert _avertit(_run(monde, NOUVEAU, parent, agent_id="abc123"))


def test_journal_du_sous_agent_illisible_on_laisse_passer(monde):
    assert _calme(_run(monde, NOUVEAU, _transcript(monde), agent_id="abc123"))


def test_un_identifiant_d_agent_louche_n_ouvre_aucun_chemin(monde):
    assert _avertit(_run(monde, NOUVEAU, _transcript(monde), agent_id="../../x"))


def test_worktree_au_gitdir_relatif_est_lu_par_son_depot_d_origine(monde):
    wt = monde / "Toolbox" / ".claude" / "worktrees" / "rel"
    (monde / "Toolbox" / ".git" / "worktrees" / "rel").mkdir(parents=True)
    (wt / "ui" / "src").mkdir(parents=True)
    (wt / ".git").write_text("gitdir: ../../../.git/worktrees/rel\n", encoding="utf-8")
    assert _calme(_run(monde, "Toolbox/.claude/worktrees/rel/ui/src/Neuf.tsx", _transcript(monde)))


# --- la voie du milieu (Jay 2026-12-12) : refus du nom de brique, avertissement pour le reste ----------------------


def test_un_nom_de_brique_sans_aucun_marqueur_est_refuse(monde):
    assert _refuse(_run(monde, "Kobo/kobo_api/lib/kobo/mcp_client.ex", _transcript(monde)))


def test_un_nom_de_brique_avec_le_marqueur_qui_nomme_cette_brique_passe(monde):
    t = _transcript(monde, _grep_index(monde, "mcp"), _dit("[TOOLBOX] cherché: client mcp -> existe: ex-mcp-client 0.1.0"))
    assert _calme(_run(monde, "Kobo/kobo_api/lib/kobo/mcp_client.ex", t))


def test_un_nom_de_brique_avec_le_marqueur_d_une_autre_brique_est_refuse(monde):
    t = _transcript(monde, _grep_index(monde, "pdf"), _dit("[TOOLBOX] cherché: pdf -> existe: ex-creations 0.1.0"))
    assert _refuse(_run(monde, "Kobo/kobo_api/lib/kobo/mcp_client.ex", t))


def test_un_nom_de_brique_est_refuse_meme_si_le_journal_du_sous_agent_est_illisible(monde):
    assert _refuse(_run(monde, "Kobo/kobo_api/lib/kobo/mcp_client.ex", _transcript(monde), agent_id="abc123"))


def test_un_fichier_sans_rapport_avec_une_brique_n_est_jamais_refuse(monde):
    for t in (_transcript(monde), _transcript(monde, _dit("[TOOLBOX] cherché: x -> existe: ex-fantome 9.9.9"))):
        assert not _refuse(_run(monde, NOUVEAU, t))


# --- brique_homonyme sur des briques façon index réel (relecture 2026-12-12) ---
def _b(id_, chemin, langage):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
    from toolbox_index import Brique
    return Brique(id_, id_, langage, chemin, "1.0.0")


_REELLES = [
    _b("mcp-shared", "typescript/mcp-shared", "typescript"),
    _b("mcp-stripe", "typescript/mcp-stripe", "typescript"),
    _b("ts-mail-engine", "typescript/shinkofa-mail-engine", "typescript"),
    _b("ts-ui-mail", "typescript/shinkofa-ui-mail", "typescript"),
    _b("ts-mail-gateway", "typescript/shinkofa-mail-gateway", "typescript"),
    _b("ts-ui-chat", "typescript/shinkofa-ui-chat", "typescript"),
    _b("ts-ui-chat-settings", "typescript/shinkofa-ui-chat-settings", "typescript"),
    _b("ex-mcp-client", "elixir/shinkofa_mcp_client", "elixir"),
    _b("ex-creations", "elixir/shinkofa_creations", "elixir"),
    _b("ex-auth-verify", "elixir/shinkofa_auth_verify", "elixir"),
    _b("ex-auth-a", "elixir/shinkofa_auth_a", "elixir"),
]


def _h(nom):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
    from toolbox_index import brique_homonyme
    r = brique_homonyme(nom, _REELLES)
    return r.id if r else None


def test_homonyme_prend_la_brique_la_plus_precise():
    assert _h("mcp_stripe.ts") == "mcp-stripe"
    assert _h("gateway_mail.ts") == "ts-mail-gateway"
    assert _h("chat_settings.ts") == "ts-ui-chat-settings"


def test_homonyme_ignore_le_pluriel_et_refuse_l_ambigu():
    assert _h("creation.ex") == "ex-creations"
    assert _h("auth.ex") is None
    assert _h("mail.ts") is None


def test_homonyme_cle_d_un_mot_exige_son_mot_generique():
    assert _h("mcp_client.ex") == "ex-mcp-client"
    assert _h("mcp_tools.ex") is None
    assert _h("mcp_server.ex") is None


def test_homonyme_precision_et_egalite():
    from toolbox_index import brique_homonyme
    courte = _b("ts-foo", "typescript/foo", "typescript")
    longue = _b("ts-foo-bar", "typescript/foo-bar", "typescript")
    jumelle = _b("ts-ui-foo-bar", "typescript/ui-foo-bar", "typescript")
    assert brique_homonyme("foo_bar.ts", [courte, longue]).id == "ts-foo-bar"
    assert brique_homonyme("foo_bar.ts", [courte, longue, jumelle]) is None
