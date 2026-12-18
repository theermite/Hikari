"""Lancer une séance exige l'accord cité de Jay (Jay 2026-12-17).

Pur, stdlib seule. Trois questions, dans cet ordre :
  1. le lancement est-il concerné ?              -> lancement_a_controler
  2. le texte porte-t-il `[ACCORD-JAY] "<phrase>"` ? -> phrase_citee
  3. la phrase est-elle dite par Jay, récemment, et exprime-t-elle un lancement ? -> accord_verifie

Méthode (recul du 2026-12-17 après trois relectures FAIL de la famille « liste de mots sur du texte libre », reprise le 2026-12-18) :
le DERNIER message réel de Jay est lu LIGNE PAR LIGNE ; la ligne qui commence par la phrase citée doit, seule, être un ordre net :
réponse courte d'une liste fermée, ou verbe de lancement + « séance/session » en 10 mots au plus dont la suite est elle aussi fermée
(mots de liaison, puis un morceau continu du titre de la demande) ; jamais de question, de citation « > » ni de passé. Les autres lignes du
message n'ont pas d'effet, sauf une ligne courte juste après qui annule (« non », « attends »). Un message plus récent annule un accord plus
ancien. Le reste passe par `offer`.
LIMITE : le garde ne sait pas ce que « oui » répondait ; il vérifie que Jay a dit un mot d'accord récemment, pas qu'il visait CETTE séance.
"""

from __future__ import annotations

import re
import unicodedata

from transcript_reader import entry_message, is_copy_entry, iter_entries
from user_turns import _is_real_user_message, _user_text

OUTIL_START = "mcp__ccd_session__start_session"
OUTIL_HAND_OFF = "mcp__ccd_session__hand_off_to_session"
MESSAGES_RECENTS = 1  # le DERNIER message de Jay : un doute plus récent annule un « oui » plus ancien

_MARQUEUR = re.compile(r"\[ACCORD-JAY\]\s*(?:\"([^\"]+)\"|«\s*([^»]+?)\s*»|“([^”]+)”)")

# Mots d'accord (mots entiers, après normalisation) : la réponse de Jay doit s'ouvrir sur l'un d'eux et ne contenir ensuite que des mots de _SUITE.
_ACCORD = [
    "lance", "lancer", "lancez", "demarre", "demarrer", "demarrez", "vas y", "vasy", "fais le", "fais la",
    "fonce", "c est parti", "d accord", "oui", "ouais", "go", "ok", "yes", "banco", "feu vert", "c est bon",
]
# Jamais un accord : regarder, vérifier, demander un avis ; une attente annule l'accord où qu'elle soit dans la phrase.
_REGARDER = ["regarde", "regardes", "regarder", "verifie", "verifier", "dis moi", "dire", "qu est ce que", "que penses", "en penses"]
_ATTENTE = ["attends", "attend", "stop", "avant de", "jamais"]
# Mots d'appui qui précèdent l'accord sans en changer le sens (« Ok, lance »).
_APPUI = {"ok", "oui", "ouais", "alors", "bon", "allez", "donc", "et", "ben", "bah", "parfait", "super", "top", "nickel"}
# Après le mot d'accord, SEULS ces mots sont admis (méthode fermée, recul du 2026-12-17 après deux relectures FAIL de la famille
# « liste de mots sur du texte libre ») : toute autre suite (« lance les tests », « oui mais pas maintenant ») passe par la carte `offer`.
_SUITE = {"la", "le", "les", "y", "maintenant", "svp", "stp", "s", "il", "te", "plait", "tout", "de", "suite", "seance", "cette", "ca", "moi"}
_SUITE |= {mot for terme in _ACCORD for mot in terme.split()}
# Verbes de lancement : avec l'un d'eux en tête, un complément qui nomme une séance (« la séance de la démo ») est admis, en 10 mots au plus.
_VERBES = {"lance", "lancer", "lancez", "demarre", "demarrer", "demarrez"}
_NOM_SEANCE = {"seance", "seances", "session", "sessions"}
LIGNE_MAX_MOTS = 10
# Simples accusés de réception : ils ne valent accord que si le message ne contient rien d'autre (« ok / pas tout de suite » doit refuser).
_FAIBLES = {"oui", "ouais", "ok", "yes", "d accord", "c est bon"}
# Complément d'un verbe de lancement (liste FERMÉE, recul du 2026-12-18 après deux relectures FAIL) : déterminants et nombres avant le nom de
# séance ; après lui, des mots de liaison puis un morceau continu du TITRE de la demande (c'est lui qui nomme la séance), ou rien.
_DETERMINANTS = {"la", "le", "les", "l", "une", "un", "cette", "ce", "ces", "deux", "trois", "quatre", "toutes", "tous", "tout", "mes", "ma", "ton", "ta", "les"}
_LIAISON = {"de", "du", "des", "d", "la", "le", "les", "l", "the", "of", "pour", "sur", "s", "il", "te", "plait", "svp", "stp"}
_SYMBOLE = re.compile(r"_|[^\w\s'’.,!;:()\-«»\"“”]")
_PASSE = re.compile(r"\b(?:lancée?s?|démarrée?s?)\b", re.IGNORECASE)
_ANNULE_SUIVANTE = {"non", "pas", "attends", "attend", "stop", "nan", "nope", "finalement", "annule", "mais"}  # sur une ligne courte, sans « ? »


def normaliser(texte: str) -> str:
    t = unicodedata.normalize("NFKD", texte or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).casefold()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def _contient(haystack: str, mots: list[str]) -> bool:
    h = f" {haystack} "
    return any(f" {m} " in h for m in mots)


def _commence_par_accord(norm: str) -> bool:
    return any(norm == m or norm.startswith(m + " ") for m in _ACCORD)


def _reponse_fermee(norm: str) -> bool:
    """Toute la phrase est un mot d'accord et, au plus, des mots de la liste fermée _SUITE."""
    mots = norm.split()
    return _commence_par_accord(norm) and all(m in _SUITE for m in mots)


def _sans_appui(norm: str) -> str:
    """Retire les mots d'appui de tête tant que le reste ouvre encore sur un accord (« ok, lance » -> « lance » ; « oui » seul reste)."""
    mots = norm.split()
    while len(mots) > 1 and mots[0] in _APPUI and _commence_par_accord(" ".join(mots[1:])):
        mots = mots[1:]
    return " ".join(mots)


def _annule(norm: str) -> bool:
    """Attente dans la phrase (« attends », « stop »). Une négation DU mot d'accord (« ne lance pas ») est déjà écartée :
    la phrase ne s'ouvre plus sur l'accord."""
    return _contient(norm, _ATTENTE)


def _tous_les_textes(entree: dict) -> str:
    return "\n".join(v for v in entree.values() if isinstance(v, str))


def lancement_a_controler(outil: str, entree: dict) -> str | None:
    """Le texte où chercher le marqueur, ou None quand le lancement n'est pas concerné (offer, own_initiative)."""
    if outil == OUTIL_HAND_OFF:
        return _tous_les_textes(entree)  # champs du transfert jamais observés : on lit tous les textes
    if outil != OUTIL_START:
        return None
    initiation = str(entree.get("initiation") or "")
    if initiation in ("offer", "own_initiative"):
        return None  # l'application demande elle-même à Jay
    return _tous_les_textes(entree)


def phrase_citee(texte: str) -> str:
    m = _MARQUEUR.search(texte or "")
    return next((g for g in (m.groups() if m else ()) if g), "").strip()


def _texte_de_jay(entry: dict, msg: dict) -> str:
    """Ce que Jay a tapé : ni les messages posés par l'application (isMeta, résumé de compactage, retour d'une autre séance),
    ni les blocs qui commencent par « < » (rappel système, fichier ouvert dans l'éditeur)."""
    if entry.get("isMeta") or entry.get("isCompactSummary"):
        return ""
    content = msg.get("content")
    blocs = [content] if isinstance(content, str) else [b.get("text", "") for b in (content or []) if isinstance(b, dict) and b.get("type") == "text"]
    gardes = [b for b in blocs if b.strip() and not b.lstrip().startswith("<")]
    texte = "\n".join(gardes)
    if texte.lstrip().startswith(("Another Claude session sent a message", "Stop hook feedback", "Base directory for this skill")):
        return ""
    return texte


def messages_recents_de_jay(transcript_path: str, n: int = MESSAGES_RECENTS) -> list[str]:
    """Les n derniers messages RÉELS de Jay, du plus récent au plus ancien."""
    sortie: list[str] = []
    for entry in iter_entries(transcript_path):
        if is_copy_entry(entry) or not isinstance(entry, dict):
            continue
        msg = entry_message(entry)
        if not msg or not _is_real_user_message(msg):
            continue
        texte = _texte_de_jay(entry, msg)
        if texte.strip():
            sortie.append(texte)
        if len(sortie) >= n:
            break
    return sortie


def _morceau_du_titre(nom: list[str], titre: str) -> bool:
    """Le nom de la séance cité par Jay est un morceau CONTINU du titre de la demande (recul du 2026-12-18, deux relectures FAIL :
    prendre les mots de toute la demande rouvrait la liste, une consigne contient presque toujours « pas »).
    Les mots de liaison (et, de, pour…) séparent des morceaux : chacun doit être, seul, un morceau continu du titre."""
    t = normaliser(titre).split()
    morceaux, courant = [], []
    for m in nom:
        if m in _LIAISON or m == "et":
            if courant:
                morceaux.append(courant)
            courant = []
        else:
            courant.append(m)
    if courant:
        morceaux.append(courant)
    return all(any(t[i:i + len(c)] == c for i in range(len(t) - len(c) + 1)) for c in morceaux)


# Demande polie = ordre (Jay 2026-12-18) : cadres FERMÉS, suivis directement du verbe de lancement. « Est-ce qu'on devrait / faut-il / je lance ? »
# (Takumi qui demande) et le doute (« peut-être », « je ne sais pas si ») n'y figurent pas : ils restent refusés.
_CADRES_POLIS = [
    "est ce que tu pourrais", "est ce que vous pourriez", "est ce que tu peux", "est ce que vous pouvez",
    "tu pourrais", "vous pourriez", "pourrais tu", "pourriez vous", "peux tu", "pouvez vous", "tu peux", "vous pouvez",
]
_POLITESSE = [["s", "il", "te", "plait"], ["s", "il", "vous", "plait"], ["svp"], ["stp"]]


def _sans_politesse(mots: list[str]) -> list[str]:
    """Retire « s'il te plaît / svp / stp » en tête et en queue de ligne."""
    changement = True
    while changement:
        changement = False
        for f in _POLITESSE:
            if mots[:len(f)] == f:
                mots, changement = mots[len(f):], True
            if len(mots) >= len(f) and mots[-len(f):] == f:
                mots, changement = mots[:-len(f)], True
    return mots


def _apres_cadre_poli(mots: list[str]) -> list[str] | None:
    """Les mots qui suivent un cadre de demande polie (« peux-tu me »), ou None si la ligne n'en ouvre pas un."""
    for cadre in _CADRES_POLIS:
        c = cadre.split()
        if mots[:len(c)] == c:
            reste = mots[len(c):]
            if reste and reste[0] in ("me", "nous"):
                reste = reste[1:]
            return _sans_politesse(reste)
    return None


def ligne_est_un_ordre(ligne: str, titre: str = "") -> bool:
    """La ligne, À ELLE SEULE, est un ordre de lancement net (les autres lignes du message ne comptent pas)."""
    brute = ligne.rstrip()
    question = brute.endswith("?")  # un « ? » final ne vaut que pour une demande polie ; ailleurs dans la ligne, il refuse
    if question:
        brute = brute[:-1]
    if "?" in brute or _SYMBOLE.search(brute):  # un emoji ou un signe (❌, 🙅) disparaît à la normalisation : dans le doute, pas un ordre net
        return False
    if brute.lstrip().startswith(">") or _PASSE.search(brute):  # citation d'un texte, ou récit au passé (« lancé hier »)
        return False
    p = normaliser(brute)
    if not p or _contient(p, _REGARDER) or _contient(p, _ATTENTE):
        return False
    mots = _sans_politesse(_sans_appui(p).split())
    if not question and _reponse_fermee(" ".join(mots)):
        return True
    poli = _apres_cadre_poli(mots)
    if poli is not None:
        mots = poli
    elif question:
        return False
    if not mots or len(mots) > LIGNE_MAX_MOTS or mots[0] not in _VERBES:
        return False
    i = next((k for k, m in enumerate(mots) if m in _NOM_SEANCE), None)
    if i is None or not all(m in _DETERMINANTS for m in mots[1:i]):
        return False
    reste = mots[i + 1:]
    while reste and reste[0] in _LIAISON:
        reste = reste[1:]
    return not reste or _morceau_du_titre(reste, titre)


def phrase_exprime_un_lancement(phrase: str, titre: str = "") -> bool:
    return ligne_est_un_ordre(phrase, titre)


def _commence_par(norm_ligne: str, cible: str) -> bool:
    return norm_ligne == cible or norm_ligne.startswith(cible + " ")


def accord_verifie(phrase: str, messages: list[str], titre: str = "") -> tuple[bool, str]:
    """(ok, raison du refus). Dans le dernier message réel de Jay, une LIGNE doit commencer par la phrase citée ET être, seule,
    un ordre net. Les autres lignes (question, « vérifie », plainte) n'ont pas d'effet."""
    if not phrase:
        return False, "pas-de-marqueur"
    if not phrase_exprime_un_lancement(phrase, titre):
        return False, "pas-un-accord"
    cible = _sans_appui(normaliser(phrase))
    for message in messages:
        lignes = [ligne for ligne in message.splitlines() if ligne.strip()]
        if cible in _FAIBLES and len(lignes) > 1:
            return False, "pas-un-accord"
        trouvees = [ligne for ligne in lignes if _commence_par(_sans_appui(normaliser(ligne)), cible)]
        for k, ligne in enumerate(lignes):
            if ligne in trouvees and ligne_est_un_ordre(ligne, titre):
                brute = lignes[k + 1] if k + 1 < len(lignes) else ""
                suivante = normaliser(brute).split()
                if "?" not in brute and len(suivante) <= 4 and _ANNULE_SUIVANTE & set(suivante):
                    return False, "annule-par-jay"  # « lance » puis, juste après, « non » / « attends »
                return True, ""
        if trouvees:
            return False, "question" if any("?" in ligne for ligne in trouvees) else "pas-un-accord"
    return False, "phrase-introuvable"
