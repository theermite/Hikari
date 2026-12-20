"""Ce que la séance a fabriqué en image, son et vidéo, lu dans son journal (jamais dans ce que le texte dit).

Sert `quality/media-mesure-check.py` : « prêt » sur un montage ou une image n'est pas dit sans les mesures
(annexe `Video-Son-Mesure`). Ce module range le journal en événements dans l'ordre, repère un RENDU (une commande qui
écrit un fichier image, son ou vidéo) et ce que les outils ont répondu après lui. Bibliothèque standard seule.

Limites écrites (les mêmes que l'annexe) :
- un rendu est reconnu à la FORME de la commande (ffmpeg, sox, magick, inkscape, vectorcraft-cli, un script du studio) ;
  un fichier écrit par un outil que la liste ne nomme pas n'est pas vu ;
- une extraction d'images d'une vidéo (ffmpeg qui sort des images à partir d'une vidéo) est une REVUE, pas un rendu ;
- un script du studio est rangé par son nom (tables ci-dessous), faute de savoir ce qu'il écrit.
"""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass
from pathlib import Path

from actes import textes
from transcript_reader import entry_message, is_copy_entry, iter_entries
from user_turns import _is_continuation_message, _is_real_user_message

VIDEO_EXT = {"mp4", "mov", "mkv", "webm", "avi", "m4v"}
AUDIO_EXT = {"wav", "mp3", "flac", "m4a", "ogg", "aac", "opus"}
IMAGE_EXT = {"png", "jpg", "jpeg", "webp", "svg", "pdf", "gif", "bmp"}
IMAGE_LUES = {"png", "jpg", "jpeg", "webp", "gif", "bmp"}   # ce que l'outil Read montre à l'œil (pas svg ni pdf)
OUTILS_SHELL = ("Bash", "PowerShell")

# Les scripts du studio de Jay (D:/Montage-Videos/studio, D:/Montage-Videos/Atelier/31-identite) rangés par ce qu'ils écrivent.
SCRIPTS_VIDEO = re.compile(r"video|montage|anim|extrait|narration|transition|generique|intro|studio")
SCRIPTS_AUDIO = re.compile(r"voix|^son$|audio|musique|mix")
SCRIPTS_MESURE = {"controle", "revue", "transcrire", "nuit_transcriptions", "rythme", "contraste"}   # mesurent ou lisent : pas des rendus
SCRIPTS_ENTREE = ("montage-videos", "/studio/", "\\studio\\", "31-identite")
AUTRES_OUTILS = ("sox", "magick", "inkscape", "rsvg-convert", "vectorcraft-cli", "blender")

_TOKEN = re.compile(r"\"[^\"]*\"|'[^']*'|\S+")
_FFMPEG = re.compile(r"(?<![\w.-])ffmpeg(?:\.exe)?(?![\w/\\-])", re.I)
_PYTHON = re.compile(r"(?<![\w-])(?:python[\d.]*(?:\.exe)?|py)\s+(?:-[\w-]+\s+)*[\"']?([^\s\"']+?)[\"']?(?:\s|$)", re.I)


@dataclass
class Event:
    kind: str            # "user" | "call" | "result"
    name: str = ""       # l'outil appelé
    text: str = ""       # la commande, ou le texte du résultat, ou l'entrée de l'outil
    path: str = ""       # le fichier visé (Read, Write, Edit)
    ident: str = ""      # l'identifiant de l'appel (un résultat porte celui de l'appel auquel il répond)


def kind_of_path(chemin: str) -> str | None:
    ext = chemin.strip("\"' ").rsplit(".", 1)[-1].lower() if "." in chemin else ""
    return "video" if ext in VIDEO_EXT else "audio" if ext in AUDIO_EXT else "image" if ext in IMAGE_EXT else None


def _jetons(commande: str) -> list[str]:
    return [t.strip("\"'") for t in _TOKEN.findall(commande)]


def _sorties_ffmpeg(jetons: list[str]) -> tuple[list[str], list[str]]:
    """(entrées, sorties) d'une commande ffmpeg : l'entrée suit `-i`, une sortie est un fichier média qui n'en est pas une."""
    entrees = {jetons[i + 1] for i, t in enumerate(jetons[:-1]) if t == "-i"}
    sorties = [t for t in jetons if not t.startswith("-") and kind_of_path(t) and t not in entrees]
    return sorted(entrees), sorties


def _rendu_ffmpeg(commande: str) -> tuple[str, list[str]] | None:
    entrees, sorties = _sorties_ffmpeg(_jetons(commande))
    types = {kind_of_path(s) for s in sorties}
    if not types:
        return None
    if types == {"image"} and any(kind_of_path(e) in ("video", "audio") for e in entrees):
        return None   # des images tirées d'une vidéo : on la REGARDE, ce n'est pas la livrer
    return ("video" if "video" in types else "audio" if "audio" in types else "image"), sorties


def _rendu_script(commande: str, formes: str) -> tuple[str, list[str]] | None:
    m = _PYTHON.search(formes)
    if not m or not m.group(1).lower().endswith(".py"):
        return None
    brut = m.group(1).replace("\\", "/")
    nom = brut.rsplit("/", 1)[-1][:-3].lower()
    if nom in SCRIPTS_MESURE or nom.startswith("test_") or not any(
            s.replace("\\", "/") in (brut.lower() + commande.lower().replace("\\", "/")) for s in SCRIPTS_ENTREE):
        return None
    return ("video" if SCRIPTS_VIDEO.search(nom) else "audio" if SCRIPTS_AUDIO.search(nom) else "image"), [brut]


def _rendu_autre_outil(commande: str, formes: str) -> tuple[str, list[str]] | None:
    if not any(re.search(rf"(?<![\w./\\-]){re.escape(o)}(?:\.exe)?(?![\w-])", formes, re.I) for o in AUTRES_OUTILS):
        return None
    medias = [t for t in _jetons(commande) if not t.startswith("-") and kind_of_path(t)]
    return (kind_of_path(medias[-1]), [medias[-1]]) if medias else None


_DEPLACE = re.compile(r"^\s*(?:mv|cp|move|copy|move-item|copy-item)\b", re.I)


def _rendu_deplace(commande: str) -> tuple[str, list[str]] | None:
    """Un fichier média amené à son nom final (mv, cp) : le fichier livré change, les mesures d'avant ne le concernent plus."""
    medias = [t for t in _jetons(commande) if not t.startswith("-") and kind_of_path(t)]
    return (kind_of_path(medias[-1]), [medias[-1]]) if len(medias) >= 2 or (medias and len(_jetons(commande)) >= 3) else None


def rendu_de(commande: str) -> tuple[str, list[str]] | None:
    """(genre, fichiers) si la commande ÉCRIT un livrable image, son ou vidéo ; sinon None. Genre : video, audio ou image."""
    formes = "\n".join(textes(commande))   # ce que la commande LANCE : ni le corps d'un heredoc, ni le texte d'un message de commit
    if _FFMPEG.search(formes):
        return _rendu_ffmpeg(commande)
    if _DEPLACE.match(formes):
        return _rendu_deplace(commande)
    return _rendu_script(commande, formes) or _rendu_autre_outil(commande, formes)


def _texte_resultat(bloc: dict) -> str:
    contenu = bloc.get("content")
    if isinstance(contenu, str):
        return contenu
    if isinstance(contenu, list):
        return "\n".join(b.get("text", "") for b in contenu if isinstance(b, dict) and isinstance(b.get("text"), str))
    return ""


def _evenements_du_message(message: dict) -> list[Event]:
    if _is_real_user_message(message):
        return [Event("user", text="" if _is_continuation_message(message) else "nouvelle demande")]
    sortie = []
    contenu = message.get("content")
    for bloc in contenu if isinstance(contenu, list) else []:
        if not isinstance(bloc, dict):
            continue
        if bloc.get("type") == "tool_result":
            sortie.append(Event("result", text=_texte_resultat(bloc), ident=str(bloc.get("tool_use_id") or "")))
        elif bloc.get("type") == "tool_use":
            entree = bloc.get("input") if isinstance(bloc.get("input"), dict) else {}
            commande = entree.get("command") if isinstance(entree.get("command"), str) else ""
            chemin = entree.get("file_path") if isinstance(entree.get("file_path"), str) else ""
            sortie.append(Event("call", name=str(bloc.get("name") or ""), text=commande or str(entree), path=chemin, ident=str(bloc.get("id") or "")))
    return sortie


def evenements(chemin_journal: str | Path) -> list[Event]:
    """Le journal dans l'ordre : demandes de Jay, appels d'outils, résultats. Illisible : liste vide (la porte ne juge pas)."""
    sortie: list[Event] = []
    for entree in iter_entries(chemin_journal, reverse=False):
        message = entry_message(entree)
        if message is None or is_copy_entry(entree):
            continue
        sortie.extend(_evenements_du_message(message))
    return sortie


def debut_de_la_demande(evts: list[Event]) -> int:
    """L'indice de la dernière vraie demande de Jay (un « ok » ou un « continue » n'en est pas une)."""
    return max((i for i, e in enumerate(evts) if e.kind == "user" and e.text), default=0)


def dernier_rendu(evts: list[Event], depuis: int = 0) -> tuple[int, str, list[str]] | None:
    """(indice, genre, fichiers) du dernier rendu à partir de `depuis`, ou None."""
    for i in range(len(evts) - 1, depuis - 1, -1):
        e = evts[i]
        if e.kind == "call" and e.name in OUTILS_SHELL:
            rendu = rendu_de(e.text)
            if rendu:
                return i, rendu[0], rendu[1]
    return None


def _cle(chemin: str) -> str:
    """L'identité d'un fichier dans le journal : son chemin normalisé (le nom seul confond deux dossiers)."""
    return posixpath.normpath(chemin.strip("\"'`,;").replace("\\", "/")).lower()


def _entrees(commande: str) -> set[str]:
    """Les fichiers média qu'une commande LIT (entrées ffmpeg, sources d'un mv ou cp)."""
    if _DEPLACE.match(commande):
        return {_cle(t) for t in _jetons(commande)[1:-1] if kind_of_path(t)}
    return {_cle(t) for t in _sorties_ffmpeg(_jetons(commande))[0]}


def rendus_par_fichier(evts: list[Event], depuis: int = 0) -> list[tuple[int, str, list[str]]]:
    """Les fichiers LIVRÉS : le dernier rendu de chaque nom, moins ceux qu'un rendu suivant a lus en entrée (segments d'un montage).
    Un `mv` ou `cp` d'un fichier déjà rendu est un alias (il hérite des mesures d'origine) ; celui d'un fichier venu d'ailleurs
    (copie de sauvegarde d'un original) n'est pas un rendu."""
    sortie: dict[str, tuple[int, str, list[str]]] = {}
    for i in range(depuis, len(evts)):
        e = evts[i]
        rendu = rendu_de(e.text) if e.kind == "call" and e.name in OUTILS_SHELL else None
        if not rendu:
            continue
        genre, fichiers = rendu
        lus = _entrees(e.text)
        sources = [(t, sortie[_cle(t)]) for t in _jetons(e.text)[1:-1] if _cle(t) in sortie] if _DEPLACE.match(e.text) else []
        for cle in [k for k in sortie if k in lus and sortie[k][1] == genre]:
            del sortie[cle]   # lu par un rendu du même genre : un intermédiaire, pas un livrable (une piste son tirée d'une vidéo ne la consomme pas)
        if _DEPLACE.match(e.text):
            destination = _jetons(e.text)[-1].strip("\"'`,;")   # le DERNIER mot : un dossier ou un fichier, jamais la dernière source
            for nom, (indice, genre_source, fichiers_source) in sources:
                cible = destination if kind_of_path(destination) and not destination.endswith("/") and len(sources) == 1 else destination.rstrip("/") + "/" + nom.rsplit("/", 1)[-1]
                sortie[_cle(cible)] = (indice, genre_source, [cible] + fichiers_source)
            continue
        for f in fichiers:
            sortie[_cle(f)] = (i, genre, [f])
    return list({id(v): v for v in sortie.values()}.values())
