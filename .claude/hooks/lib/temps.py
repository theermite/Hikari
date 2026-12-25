"""Les deux temps d'une séance : préparation, puis chantier (Jay 2026-12-22).

Jay : « je n'avais même pas le temps de donner les instructions de manière complète, que Takumi lance le chantier ». Sa décision :
toute séance commence en PRÉPARATION (lire, analyser, questionner, proposer) ; le CHANTIER ne s'ouvre que par la commande
`/go`, qu'il lance « systématiquement, même pour les petites demandes » (un bouton dans Takumi App).

Le temps se lit dans des FAITS du journal, jamais dans les mots de Jay (l'ancien garde de lancement devinait ses phrases :
« Lance les cinq » refusé, « Lance tout » accepté) :
  - un message est de Jay quand l'application l'a marqué `origin.kind == "human"` (ni note de séance, ni retour d'outil, ni résumé) ;
  - ce message OUVRE le chantier s'il commence par la commande (forme posée par l'application, ou tapée/collée en tête) ;
  - sinon il ramène en préparation, sauf s'il répond à un arrêt déclaré : Takumi a écrit une ligne `[ARRET]` depuis le message
    précédent de Jay (seul Jay referme un arrêt : une notification qui fait reparler Takumi entre-temps ne l'efface pas) ;
  - un message que Jay envoie PENDANT le travail est écrit autrement par l'application (pièce jointe « en file ») : il compte pareil ;
  - une séance dont la première demande n'est pas de Jay (lancée par une autre, tâche programmée) est DÉLÉGUÉE : son chantier a été
    ouvert en amont, elle n'est pas tenue ;
  - une séance commencée avant `ACTIF_DEPUIS` est « ancienne » : son temps est calculé, mais l'écriture n'y est pas refusée.

LIMITES ÉCRITES : (1) un harnais qui ne pose pas `origin` (terminal, autre fournisseur) rend INCONNU : rien n'est tenu, on le dit ;
(2) un message de Jay en cours de chantier (« n'oublie pas X ») ramène en préparation : c'est sa règle, il relance la commande ;
(3) la réponse à une question posée sans ligne `[ARRET]` ramène aussi en préparation.
Pur, stdlib seule.
"""

from __future__ import annotations

import re
from typing import NamedTuple

import json

from transcript_reader import entry_message, is_copy_entry
from user_turns import _is_real_user_message

COMMANDE = "/go"  # chosen by Jay on 2026-12-23; the former name still opens (sessions and habits already under way)
_NOM = r"/(?:go|d[eé]marrer)"
PREPARATION, CHANTIER, DELEGUE, INCONNU = "preparation", "chantier", "delegue", "inconnu"
ACTIF_DEPUIS = "2026-12-23"  # date de la propagation : une séance commencée avant garde sa façon de travailler

_RAPPEL_EN_TETE = re.compile(r"^\s*<system-reminder>.*?</system-reminder>", re.DOTALL)
_COLLAGE_EN_TETE = re.compile(r"^\s*<pasted_content\b[^>]*>")
_TAPEE = re.compile(rf"^{_NOM}(?=$|[\s<]|[.,;:!?…]+(?:\s|$))", re.IGNORECASE)
_POSEE = re.compile(rf"^<command-message>[^<]*</command-message>\s*<command-name>\s*{_NOM}\s*</command-name>", re.IGNORECASE)
_POSEE_COURTE = re.compile(rf"^<command-name>\s*{_NOM}\s*</command-name>", re.IGNORECASE)
_ARRET = re.compile(r"^[ \t>*\-•\W]{0,12}\[ARR[EÊ]T\]")  # le MÊME début de ligne que quality/permission-ask-check.py (puce, gras, citation, emoji)
_ARRET_POSSIBLE = ("[ARRET]", "[ARR\u00caT]", "[ARR\\u00caT]")  # dans la ligne brute du journal, accent écrit ou échappé
# Les formes RÉELLES de la première demande d'une séance que Jay n'a pas ouverte lui-même (liste fermée, relevée sur 70 journaux le 2026-12-22).
_DEMANDE_DELEGUEE = ("Background (from the session that started this one)", "Task (from the session that started this one)", "<scheduled-task")
_MACHINE = ("<", "[SYSTEM NOTIFICATION", "Another Claude session sent a message", "Stop hook feedback", "Base directory for this skill")


class Etat(NamedTuple):
    nom: str
    ancienne: bool = False


def _texte(msg: dict) -> str:
    contenu = msg.get("content")
    if isinstance(contenu, str):
        return contenu
    return "\n".join(b.get("text", "") for b in (contenu or []) if isinstance(b, dict) and b.get("type") == "text")


def _sans_rappels(texte: str) -> str:
    """Le texte sans les rappels système que l'application colle devant ce que Jay a tapé."""
    while True:
        m = _RAPPEL_EN_TETE.match(texte)
        if not m:
            return texte.lstrip()
        texte = texte[m.end():]


def est_commande(texte: str) -> bool:
    """Le message COMMENCE par la commande : posée par l'application, ou tapée / collée en tête. Citée ailleurs, elle ne compte pas."""
    tete = _sans_rappels(texte or "")
    if _POSEE.match(tete) or _POSEE_COURTE.match(tete):
        return True
    m = _COLLAGE_EN_TETE.match(tete)
    return bool(_TAPEE.match(tete[m.end():].lstrip() if m else tete))


def arret_declare(texte: str) -> bool:
    """Une ligne `[ARRET]` ouvre une ligne du message, hors bloc de code."""
    dans_un_bloc = False
    for ligne in (texte or "").splitlines():
        if ligne.lstrip().startswith("```"):
            dans_un_bloc = not dans_un_bloc
        elif not dans_un_bloc and _ARRET.match(ligne):
            return True
    return False


def _de_jay(entry: dict) -> bool:
    origine = entry.get("origin")
    return isinstance(origine, dict) and origine.get("kind") == "human" and not entry.get("isMeta") and not entry.get("isCompactSummary")


def tape_par_jay(entry) -> str | None:
    """Le texte de l'entrée si Jay l'a tapée, None sinon. Deux formes réelles : le message ordinaire, et le message envoyé pendant
    que Takumi travaille, que l'application écrit en pièce jointe « en file » sans jamais le réécrire en message (71 cas sur 150
    journaux, relecture du 2026-12-22)."""
    if not isinstance(entry, dict) or is_copy_entry(entry) or entry.get("isSidechain"):
        return None
    piece = entry.get("attachment")
    if entry.get("type") == "attachment":
        if isinstance(piece, dict) and piece.get("type") == "queued_command" and _de_jay(piece):
            return _texte({"content": piece.get("prompt")})
        return None
    msg = entry_message(entry)
    if msg and msg.get("role") == "user" and _is_real_user_message(msg) and _de_jay(entry):
        return _texte(msg)
    return None


class _Lecture:
    """L'état, tenu message après message."""

    def __init__(self) -> None:
        self.nom = INCONNU
        self.ancienne = False
        self.delegue = False
        self.premiere_demande_vue = False
        self.takumi_a_parle = False  # depuis le dernier message de Jay
        self.arrets_bruts: list[str] = []  # les lignes du journal où Takumi a peut-être déclaré un arrêt depuis ; décodées au besoin
        self.dernier_texte_jay = ""

    def takumi_parle(self, brut: str) -> None:
        self.takumi_a_parle = True
        if any(m in brut for m in _ARRET_POSSIBLE):
            self.arrets_bruts.append(brut)

    def arret_ouvert(self) -> bool:
        """Takumi a déclaré un arrêt depuis le dernier message de Jay (ni un sous-agent, ni la copie d'un ancien message)."""
        for brut in self.arrets_bruts:
            try:
                entry = json.loads(brut)
            except ValueError:
                continue
            msg = entry_message(entry)
            if isinstance(entry, dict) and not is_copy_entry(entry) and not entry.get("isSidechain") \
                    and msg and msg.get("role") == "assistant" and arret_declare(_texte(msg)):
                return True
        return False

    def message_de_jay(self, texte: str, horodatage: str = "") -> None:
        if not self.premiere_demande_vue:
            self.premiere_demande_vue = True
            self.ancienne = bool(horodatage) and horodatage < ACTIF_DEPUIS
        if est_commande(texte):
            self.nom = CHANTIER
        elif not (self.nom == CHANTIER and self.arret_ouvert()):
            self.nom = PREPARATION
        self.takumi_a_parle = False
        self.arrets_bruts = []
        self.dernier_texte_jay = _sans_rappels(texte).strip()

    def autre_demande(self, texte: str) -> None:
        if not self.premiere_demande_vue and _sans_rappels(texte).startswith(_DEMANDE_DELEGUEE):
            self.premiere_demande_vue = True
            self.delegue = True

    def lire(self, entry: dict, brut: str = "") -> None:
        texte = tape_par_jay(entry)
        if texte is not None:
            self.message_de_jay(texte, str(entry.get("timestamp") or ""))
            return
        msg = entry_message(entry)
        if not msg or entry.get("isSidechain") or entry.get("type") == "attachment":
            return
        if msg.get("role") == "assistant":
            if _texte(msg).strip():
                self.takumi_parle(brut or json.dumps(entry))
        elif _is_real_user_message(msg) and not entry.get("isMeta") and not entry.get("isCompactSummary"):
            self.autre_demande(_texte(msg))

    def etat(self) -> Etat:
        return Etat(DELEGUE if self.delegue else self.nom, self.ancienne)


def temps(transcript_path: str, prompt: str | None = None, memo: dict | None = None) -> Etat:
    """Le temps de la séance. `prompt` : le message en cours (UserPromptSubmit), quand il n'est pas encore au journal.
    `memo` : un dictionnaire que l'appelant garde d'un appel à l'autre (par séance) ; la lecture reprend où elle s'était arrêtée,
    un journal de 268 Mo coûtant 2,6 s à relire en entier (mesuré le 2026-12-22). Il est mis à jour sur place."""
    lecture = _reprendre(transcript_path, memo)
    if prompt is not None:
        _message_en_cours(lecture, _sans_rappels(prompt).strip())
    return lecture.etat()


_CHAMPS = ("nom", "ancienne", "delegue", "premiere_demande_vue", "takumi_a_parle", "arrets_bruts", "dernier_texte_jay")


def _reprendre(transcript_path: str, memo: dict | None) -> _Lecture:
    lecture = _Lecture()
    try:
        with open(transcript_path, "rb") as journal:
            taille = journal.seek(0, 2)
            debut = _restaurer(lecture, memo, transcript_path, taille)
            journal.seek(debut)
            for brut in journal:
                if not brut.endswith(b"\n"):  # dernière ligne peut-être en cours d'écriture : lue, mais pas mémorisée
                    _memoriser(lecture, memo, transcript_path, debut)
                    memo = None
                debut += len(brut)
                _lire_ligne(lecture, brut.decode("utf-8", errors="replace"))
            _memoriser(lecture, memo, transcript_path, debut)
    except (OSError, ValueError):
        pass
    return lecture


def _restaurer(lecture: _Lecture, memo: dict | None, chemin: str, taille: int) -> int:
    """Reprend l'état mémorisé s'il vaut pour CE journal et que celui-ci n'a pas rétréci ; sinon repart du début."""
    etat = (memo or {}).get("etat")
    lu = (memo or {}).get("lu")
    if (memo or {}).get("journal") != str(chemin) or not isinstance(etat, dict) or not isinstance(lu, int) or not 0 <= lu <= taille:
        return 0
    for champ in _CHAMPS:
        if type(etat.get(champ)) is not type(getattr(lecture, champ)):
            return 0
    for champ in _CHAMPS:
        setattr(lecture, champ, etat[champ])
    return lu


def _memoriser(lecture: _Lecture, memo: dict | None, chemin: str, lu: int) -> None:
    if memo is not None:
        memo.clear()
        memo.update({"journal": str(chemin), "lu": lu, "etat": {champ: getattr(lecture, champ) for champ in _CHAMPS}})


_ROLE_TAKUMI = ('"role":"assistant"', '"role": "assistant"')
_ROLE_AUTRE = ('"role":"user"', '"role": "user"')
_BLOC_TEXTE = ('"type":"text"', '"type": "text"')
_RETOUR_D_OUTIL = ('"type":"tool_result"', '"type": "tool_result"')
_EN_FILE = ('"type":"queued_command"', '"type": "queued_command"')


def _lire_ligne(lecture: _Lecture, ligne: str) -> None:
    """Un journal pèse des centaines de Mo : on ne décode que les lignes utiles. Dans du JSON, un guillemet à l'intérieur d'une
    valeur est échappé : ces motifs ne se trouvent donc que là où ils sont des CLÉS réelles de la ligne, jamais dans un texte cité."""
    takumi = any(m in ligne for m in _ROLE_TAKUMI)
    autre = any(m in ligne for m in _ROLE_AUTRE)
    en_file = any(m in ligne for m in _EN_FILE)
    if takumi and not autre and not en_file:
        if any(m in ligne for m in _BLOC_TEXTE):
            lecture.takumi_parle(ligne)  # décodée plus tard, seulement si un message de Jay la suit et qu'elle peut porter un arrêt
        return
    if not en_file and (not autre or (not takumi and any(m in ligne for m in _RETOUR_D_OUTIL) and '"origin"' not in ligne)):
        return
    try:
        entry = json.loads(ligne)
    except ValueError:
        return
    if isinstance(entry, dict) and not is_copy_entry(entry):
        lecture.lire(entry, ligne)


def _message_en_cours(lecture: _Lecture, en_cours: str) -> None:
    """Compte le message en cours s'il est tapé par Jay (pas une note de la machine) et pas déjà lu dans le journal."""
    if not lecture.premiere_demande_vue:
        lecture.autre_demande(en_cours)  # la consigne d'une séance déléguée arrive ici avant d'être au journal
    if lecture.delegue:
        return
    tape = est_commande(en_cours) or not en_cours.startswith(_MACHINE) or bool(_COLLAGE_EN_TETE.match(en_cours))
    deja_au_journal = not lecture.takumi_a_parle and lecture.dernier_texte_jay == en_cours
    if en_cours and tape and not deja_au_journal:
        lecture.message_de_jay(en_cours)
