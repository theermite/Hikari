"""Le verdict : « prêt » sur une image, un son ou une vidéo n'est pas dit sans les mesures de l'annexe Video-Son-Mesure.

Décision de Jay (2026-12-20, séance de pilotage) : un montage a été annoncé « prêt » à −27 LUFS (cible −14), sans identité,
sans qu'aucune leçon ait été lue. Cause : rien ne forçait la mesure avant de dire « prêt ». Même logique que
`compte-essai-check` : une MARQUE structurée à poser quand la mesure est faite, un avertissement fort rare, un avis le reste du temps.

    [MESURE-MEDIA] lufs=-14.1 pic=-1.4 silence=0.9 images=4 identite=intro-1-pinceau,fin-1-nuit,titre-bas
    [MESURE-MEDIA-SKIP] motif: <brouillon-annonce|pas-livre|sans-objet>

Ce que le code juge, en lisant le JOURNAL (jamais ce que le texte raconte) :
- une affirmation « prêt » dans la phrase d'un objet média (ou la phrase d'après), hors citation et hors négation ;
- un RENDU de la demande en cours (`media_events.dernier_rendu`) : sans rendu, rien n'est jugé ;
- après le DERNIER rendu : un chiffre de loudness, de crête, de silence dans la réponse d'un outil ; des images lues
  par l'œil (outil Read) ; un gabarit d'identité nommé dans une commande ;
- la marque : chaque chiffre annoncé doit se retrouver dans une réponse d'outil postérieure au rendu.

NIVEAU FORT (rappel au tour suivant, ou avertissement à l'écriture du rapport ; rien ne bloque) : une dimension requise n'a AUCUNE mesure après le rendu,
ou un chiffre mesuré est hors cible, ou un chiffre de la marque n'existe pas dans le journal.
AVIS : les mesures existent mais la marque manque ou ne les reprend pas.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field, replace
from pathlib import Path

import media_registre as mr
from media_events import (IMAGE_LUES, OUTILS_SHELL, Event, _jetons, _sorties_ffmpeg, debut_de_la_demande, kind_of_path,
                          rendu_de, rendus_par_fichier)

CIBLE_LUFS, TOLERANCE_LUFS, PIC_MAX, SILENCE_MAX, IMAGES_VIDEO = -14.0, 1.0, -1.0, 1.2, 3
MOTIFS = ("brouillon-annonce", "pas-livre", "sans-objet")
HORS_MARQUE = ("brouillon", "hors-marque")   # valeurs de `identite=` qui disent pourquoi il n'y a pas de gabarit
SANS_SON, SANS_IMAGE = "sans-son", "sans-image"

_PRET = re.compile(r"\b(?:pr[eê]t(?:e|s|es)?|fini(?:e|s|es)?|termin(?:é|ee)(?:e|s|es)?|livr(?:é|ee)(?:e|s|es)?|"
                   r"(?:est|sont|version)\s+(?:bien\s+)?final(?:e|es|s)?|c['’]est\s+bon|réussi(?:e|s|es)?|ready|done|finished|completed?)\b", re.I)
_OBJET_MOTS = (r"vid[eé]os?|montages?|clips?|extraits?|rushs?|sons?|audios?|mix(?:ages?)?|voix|musiques?|miniatures?|vignettes?|"
               r"affiches?|visuels?|banni[eè]res?|flyers?|logos?|intros?|g[eé]n[eé]riques?|sous-titres?|rendus?|exports?")
# Un livrable est NOMMÉ comme tel : après un déterminant, un possessif ou un nombre (« la vidéo », « tes deux miniatures »,
# « les neuf vidéos »), jamais comme un adjectif ou un complément (« les formulaires vidéo », « limite audio »).
_DETERMINANT = (r"(?:l['’]\s*|(?:le|la|les|ce|cet|cette|ces|ton|ta|tes|mon|ma|mes|notre|nos|votre|vos|son|sa|ses|leur|leurs|un|une|des|"
                r"deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize|vingt|trente|plusieurs|quelques|tous|toutes|\d+|the|this|that|my|your|our|a|an)\s+)")
_OBJET = re.compile(rf"\b{_DETERMINANT}(?:{_OBJET_MOTS})\b|\.(?:mp4|mov|mkv|webm|wav|mp3|png|jpe?g|svg|pdf)\b", re.I)
# Un titre de rapport n'a pas de déterminant : « Montage prêt », « - Vidéo livrée » (le mot ouvre la phrase).
_OBJET_TETE = re.compile(rf"^[\W_]*(?:{_OBJET_MOTS})\b", re.I)
# Une phrase qui ANNONCE un geste (« je vérifie les vidéos finies », « je termine le montage ») ne dit pas que c'est prêt.
_GESTE = re.compile(r"\b(?:je|on|j['’])\s*(?:vais\s+|v[eé]rifi|contr[oô]l|relis|lance|regarde|mesure|filme|termine|pr[eé]pare|compresse|"
                    r"transcri|extrais|monte)|\bv[eé]rification\b|\b[àa]\s+(?:[eê]tre\s+)?(?:mesur|v[eé]rifi|relu|contr[oô]l)", re.I)
_NEGATION = re.compile(r"\b(pas|jamais|ni|not|never|n't|aucun\w*|avant|quand|si|tant\s+que)\b|\?", re.I)
_CITE = re.compile(r"«[^»]*»|\"[^\"\n]*\"|“[^”]*”|`[^`\n]*`")
_FENCE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")
_MARQUE = re.compile(r"^[\s>*+#|-]*\[MESURE-MEDIA\](?!-)(.*)$", re.I)
_SKIP = re.compile(r"^[\s>*+#|-]*\[MESURE-MEDIA-SKIP\][\s*_`|]*motif\s*[:：][\s*_`<]*([\w-]+)", re.I)
_GABARITS = re.compile(r"\b(?:intro|fin|transition)-\d|titre-bas|titre-chapitre|31-identite|identite-(?:shinkofa|the-ermite)|06-videos")
_CHAMP = re.compile(r"([a-z]+)=([^\s;|]+)", re.I)
_NOMBRE = re.compile(r"-?\d+(?:[.,]\d+)?")

# Ce que les outils répondent (ffmpeg ebur128, loudnorm en JSON, `controle.py`, silencedetect).
_LUFS = (re.compile(r"\bI:\s*(-?\d+(?:\.\d+)?)\s*LUFS", re.I), re.compile(r"['\"]lufs['\"]\s*:\s*(-?\d+(?:\.\d+)?)", re.I),
         re.compile(r"\"?input_i\"?\s*:\s*\"?(-?\d+(?:\.\d+)?)", re.I))
_PIC = (re.compile(r"\bPeak:\s*(-?\d+(?:\.\d+)?)\s*dB", re.I), re.compile(r"['\"]peak['\"]\s*:\s*(-?\d+(?:\.\d+)?)", re.I),
        re.compile(r"\"?input_tp\"?\s*:\s*\"?(-?\d+(?:\.\d+)?)", re.I))
_SILENCE = (re.compile(r"silence_duration:\s*(\d+(?:\.\d+)?)", re.I), re.compile(r"['\"]silence['\"]\s*:\s*(\d+(?:\.\d+)?)", re.I))


@dataclass
class Verdict:
    niveau: str | None = None                      # None | "avis" | "refus"
    problemes: list[str] = field(default_factory=list)
    marque: dict[str, str] | None = None


def _sans_accents(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texte) if not unicodedata.combining(c))


def lignes_hors_code(texte: str) -> list[str]:
    sortie, cloture = [], None
    for ligne in (texte or "").splitlines():
        m = _FENCE.match(ligne)
        if cloture is None and m:
            cloture = m.group(1)[0]
            continue
        if cloture is not None:
            cloture = None if m and m.group(1)[0] == cloture else cloture
            continue
        sortie.append(ligne)
    return sortie


_CONDITION = re.compile(r"^\W*(?:si|quand|avant|tant\s+que|lorsque|if|when|before)\b", re.I)


def _propositions(phrase: str) -> list[tuple[int, str]]:
    """(début, texte) de chaque proposition : on coupe aux virgules, points-virgules, deux-points et tirets."""
    return [(m.start(), m.group()) for m in re.finditer(r"(?:(?!\s(?:puis|mais|then|but)\s)[^,;:—–])+", phrase)]


def phrase_pret(reponse: str) -> str | None:
    """La phrase qui dit « prêt » d'un objet média (dans la phrase, ou dans celle d'avant), sans négation ni condition ni question.
    La négation et l'annonce de geste se jugent sur la PROPOSITION qui porte le « prêt », pas sur la phrase entière."""
    propre = "\n".join(lignes_hors_code(reponse))
    phrases = [p for p in re.split(r"(?<=[.!?…])\s+|\n+", _CITE.sub(" ", propre)) if p.strip()]
    for i, p in enumerate(phrases):
        if "?" in p or _CONDITION.search(p):
            continue
        for debut, prop in _propositions(p):
            pret = _PRET.search(prop)
            if not pret or _NEGATION.search(prop) or _GESTE.search(prop):
                continue
            # l'objet précède le « prêt » dans la phrase (« la vidéo est prête »), ou vient de la phrase d'avant (« Voici le montage. C'est prêt. »)
            avant = (phrases[i - 1] if i else "") + " " + p[:debut + pret.start()]
            if _OBJET.search(avant) or _OBJET_TETE.search(p[:debut + pret.start()]):
                return p.strip()
    return None


def affirme_pret(reponse: str) -> bool:
    return phrase_pret(reponse) is not None


def lire_marque(reponse: str) -> dict[str, str] | None:
    """Les champs de la marque `[MESURE-MEDIA] clé=valeur …` posée sur une ligne à elle, hors bloc de code ; None sinon."""
    for ligne in lignes_hors_code(reponse):
        m = _MARQUE.match(ligne)
        if m:
            return {k.lower(): v.strip("`*_,.") for k, v in _CHAMP.findall(m.group(1))}
    return None


def lire_sortie(reponse: str) -> str | None:
    for ligne in lignes_hors_code(reponse):
        m = _SKIP.match(ligne)
        if m and _sans_accents(m.group(1)).lower() in MOTIFS and not re.search(r"<[^>]*\|", ligne):
            return _sans_accents(m.group(1)).lower()
    return None


def _nombres(motifs: tuple, textes: list[str]) -> list[float]:
    return [float(x) for t in textes for p in motifs for x in p.findall(t)]


@dataclass
class Mesures:
    """Ce que le journal montre après le dernier rendu."""
    lufs: list[float]
    pic: list[float]
    silence: list[float]
    images: set[str]
    commandes: str


def _nom(chemin: str) -> str:
    return chemin.strip("\"'`,;").replace("\\", "/").rsplit("/", 1)[-1].lower()


def _cible_de(texte: str, fichiers: list[str]) -> bool:
    """Cette commande parle-t-elle du fichier rendu ? Nom exact, jeton par jeton (« ancien-montage.mp4 » n'est pas « montage.mp4 »)."""
    noms = {_nom(f) for f in fichiers if kind_of_path(f)}
    return not noms or bool(noms & {_nom(t) for t in _jetons(texte)})


def _motif_image(sortie: str) -> re.Pattern:
    """Une image tirée du rendu (`i%d.png`, `f_*.png`) : le motif de son nom ; un dossier nommé doit être le même."""
    brut = re.sub(r"^(?:\./)+", "", sortie.strip("\"'`").replace("\\", "/"))
    nom = re.escape(_nom(brut)).replace("\\*", ".*")
    nom = re.sub(r"%\d*d", r"\\d+", nom.replace("\\%", "%"))
    dossier = brut.rsplit("/", 1)[0].lower() if "/" in brut else ""
    return re.compile(rf"{re.escape(dossier)}/{nom}$" if dossier else rf"(?:^|/){nom}$", re.I)


def mesures_apres(evts: list[Event], depuis: int, fichiers: list[str] | None = None) -> Mesures:
    """Ce que les outils ont dit DU FICHIER RENDU : un résultat compte s'il répond (par identifiant d'appel) à une commande qui nomme
    ce fichier ; une image compte si elle sort d'une extraction du fichier rendu (ou est le rendu lui-même)."""
    fichiers = fichiers or []
    apres = evts[depuis + 1:]
    appels = {e.ident: e.text for e in apres if e.kind == "call" and e.ident}
    resultats, silencedetect, motifs, revue, lues, derniere = [], False, [], False, set(), ""
    noms_rendus = {_nom(f) for f in fichiers}
    for i, e in enumerate(apres):
        if e.kind == "call":
            derniere = e.text
            visee = e.name in OUTILS_SHELL and _cible_de(e.text, fichiers)
            silencedetect = silencedetect or (visee and "silencedetect" in e.text.lower())
            if visee and rendu_de(e.text) is None:
                revue = revue or "revue.py" in e.text.lower()
                motifs += [_motif_image(s) for s in _sorties_ffmpeg(_jetons(e.text))[1] if kind_of_path(s) == "image"]
            chemin = e.path.replace("\\", "/")
            if e.name == "Read" and chemin.rsplit(".", 1)[-1].lower() in IMAGE_LUES and (
                    revue or _nom(chemin) in noms_rendus or any(m.search(chemin) for m in motifs)):
                lues.add(chemin.lower())
            if e.name.lower().endswith("screenshot"):
                lues.add(f"capture-{i}")   # une capture d'écran du navigateur est une image que l'œil a reçue
        elif e.kind == "result" and _cible_de(appels.get(e.ident, derniere) if e.ident else derniere, fichiers):
            resultats.append(e.text)
    silence = _nombres(_SILENCE, resultats) or ([0.0] if silencedetect else [])
    return Mesures(_nombres(_LUFS, resultats), _nombres(_PIC, resultats), silence, lues,
                   "\n".join(e.text for e in evts if e.kind == "call").lower())


def chiffres(texte: str) -> tuple[list[float], list[float], list[float]]:
    """(loudness, crête, silences) lus dans la réponse d'un outil : sert au hook qui inscrit l'empreinte."""
    return _nombres(_LUFS, [texte]), _nombres(_PIC, [texte]), _nombres(_SILENCE, [texte])


@dataclass
class Contexte:
    """Où trouver le registre des empreintes (racine du projet) et de quoi résoudre un chemin relatif (dossier courant)."""
    racine: str
    cwd: str


def _par_contenu(jugés: list, mesures: list, ctx: Contexte) -> tuple[list, list, list[str]]:
    """Remplace les chiffres du journal par ceux du registre pour l'EMPREINTE actuelle de chaque fichier ; un contenu jamais mesuré
    (ou modifié depuis) n'a aucun chiffre. Deux chemins de même contenu sont un seul livrable. Registre absent : le journal seul."""
    registre = mr.lire(ctx.racine)
    if registre is None:
        return jugés, mesures, []
    gardés, ms, notes, vus = [], [], [], set()
    for rendu, m in zip(jugés, mesures):
        chemin = next((p for p in (mr.resoudre(f, ctx.cwd) for f in rendu[2]) if p.is_file()), None)
        sha = mr.empreinte(chemin) if chemin else None
        if sha is None:
            gardés.append(rendu)
            ms.append(m)
        elif sha not in vus:
            vus.add(sha)
            r = registre.get(sha, {})
            gardés.append(rendu)
            ms.append(replace(m, lufs=r.get("lufs", []), pic=r.get("pic", []), silence=r.get("silence", [])))
            if sha not in registre:
                notes.append(f"empreinte : « {chemin.name} » n'a aucune mesure enregistrée pour son contenu actuel "
                             "(jamais mesuré, ou modifié depuis la mesure)")
    return gardés, ms, notes


def _nombre(valeur: str) -> float | None:
    m = _NOMBRE.fullmatch(valeur.strip())
    return float(m.group().replace(",", ".")) if m else None


def _retrouve(valeur: str, mesures: list[float]) -> bool:
    n = _nombre(valeur)
    return n is not None and any(abs(n - m) <= 0.06 for m in mesures)


def _exigences(genre: str) -> tuple[bool, bool, bool]:
    """(son, image, identité) requis pour ce genre de rendu."""
    return genre in ("video", "audio"), genre in ("video", "image"), genre in ("video", "image")


def _sans_mesure(genre: str, m: Mesures, marque: dict[str, str] | None, plusieurs: bool = False) -> list[str]:
    son, image, _ = _exigences(genre)
    manque = []
    if son and not (m.lufs and m.pic) and not (marque or {}).get("lufs") == SANS_SON:
        manque.append("son : aucun chiffre de loudness ni de crête dans les réponses des outils après le dernier rendu "
                      "(`python controle.py <fichier>` ou `ffmpeg -i <fichier> -af ebur128=peak=true -f null -`)")
    if genre == "video" and son and not m.silence and (marque or {}).get("lufs") != SANS_SON:
        manque.append("rythme : aucun silence mesuré (`controle.py` le rend ; sinon `-af silencedetect=noise=-38dB:d=0.3`)")
    besoin = 1 if plusieurs or genre != "video" else IMAGES_VIDEO   # plusieurs vidéos : une image chacune, trois en tout
    if image and len(m.images) < besoin:
        manque.append(f"image : {len(m.images)} image(s) lue(s) par l'œil après le dernier rendu, il en faut au moins {besoin} "
                      "(extraire des images, puis les OUVRIR avec l'outil Read : début, milieu, fin)")
    return manque


def _hors_cible(m: Mesures, marque: dict[str, str] | None) -> list[str]:
    cible = _nombre((marque or {}).get("cible", "")) if (marque or {}).get("cible") else CIBLE_LUFS
    cible = CIBLE_LUFS if cible is None else cible
    pb = []
    if m.lufs and abs(m.lufs[-1] - cible) > TOLERANCE_LUFS:
        pb.append(f"son : {m.lufs[-1]:g} LUFS mesuré, cible {cible:g} ±{TOLERANCE_LUFS:g} (`son.py`, `loudnorm`)")
    if m.pic and m.pic[-1] > PIC_MAX:
        pb.append(f"son : crête {m.pic[-1]:g} dB, plafond {PIC_MAX:g}")
    if m.silence and max(m.silence) > SILENCE_MAX:
        pb.append(f"rythme : un silence de {max(m.silence):g} s (plafond {SILENCE_MAX:g} s : la vidéo semble morte)")
    return pb


def _marque_incoherente(marque: dict[str, str], m: Mesures) -> list[str]:
    pb = []
    for cle, mesures in (("lufs", m.lufs), ("pic", m.pic), ("silence", m.silence)):
        v = marque.get(cle)
        if v and v != SANS_SON and not _retrouve(v, mesures):
            pb.append(f"la marque annonce {cle}={v}, chiffre introuvable dans les réponses des outils après le rendu")
    n = _nombre(marque.get("images", ""))
    if n is not None and n > len(m.images):
        pb.append(f"la marque annonce images={marque['images']}, le journal n'en montre que {len(m.images)} lue(s) après le rendu")
    return pb


def _identite(genre: str, m: Mesures, marque: dict[str, str] | None) -> str | None:
    """Un message si l'identité manque ; None sinon (gabarit nommé ET utilisé, ou sortie dite)."""
    if not _exigences(genre)[2]:
        return None
    dit = (marque or {}).get("identite", "")
    if dit in HORS_MARQUE or (marque is None and _GABARITS.search(m.commandes)):
        return None   # sans marque, un gabarit du dossier d'identité dans une commande suffit à ne pas refuser
    noms = [n for n in dit.lower().split(",") if n]
    utilises = [n for n in noms if n in m.commandes]
    if noms and len(utilises) == len(noms):
        return None
    cause = "gabarit nommé mais absent des commandes de la séance" if noms else "aucun gabarit d'identité nommé"
    return (f"identité : {cause} (intro, fin, titre bas du dossier d'identité : `identite=intro-1-pinceau,fin-1-nuit,titre-bas`, "
            "ou `identite=hors-marque` / `identite=brouillon` si Jay l'a dit)")


_GENRE_MOTS = {"video": re.compile(r"vid[eé]o|montage|clip|extrait|rush|rendu|export|intro|g[eé]n[eé]rique|sous-titre", re.I),
               "audio": re.compile(r"\b(?:son|audio|mix|mixage|voix|musique)s?\b", re.I),
               "image": re.compile(r"miniature|vignette|affiche|visuel|banni|flyer|logo|image", re.I)}
_LOURD = ("video", "audio", "image")


def genres_vises(reponse: str, presents: list[str]) -> list[str]:
    """Les genres dont parle le « prêt » (la phrase nomme une vidéo, un son, une image) ; sans objet nommé : le plus lourd présent."""
    phrase = phrase_pret(reponse) or ""
    nommes = [g for g in _LOURD if g in presents and _GENRE_MOTS[g].search(phrase)]
    return nommes or [g for g in _LOURD if g in presents][:1]


def _fusion(mesures: list[Mesures]) -> Mesures:
    """Les mesures de plusieurs fichiers ensemble : sert à lire la marque, qui parle de l'ensemble livré."""
    return Mesures([x for m in mesures for x in m.lufs], [x for m in mesures for x in m.pic], [x for m in mesures for x in m.silence],
                   set().union(*(m.images for m in mesures)), mesures[0].commandes)


def juger(reponse: str, evts: list[Event], toute_la_seance: bool = False, ctx: Contexte | None = None) -> Verdict:
    """Le verdict sur une réponse (ou un rapport) qui dit « prêt », au vu du journal `evts` qui la précède.
    L'unité jugée est le FICHIER rendu : chaque fichier du genre dont parle la phrase doit avoir sa mesure."""
    # un rapport s'écrit souvent sur une demande à part (« fais le rapport ») : il regarde alors toute la séance
    rendus = rendus_par_fichier(evts, 0 if toute_la_seance else debut_de_la_demande(evts))
    if not rendus or lire_sortie(reponse):
        return Verdict()
    marque = lire_marque(reponse)
    if marque is None and not affirme_pret(reponse):
        return Verdict()
    genres = genres_vises(reponse, sorted({r[1] for r in rendus}))
    jugés = list({(r[0], r[1]): r for r in rendus if r[1] in genres}.values())   # un `cp` et sa source sont un seul livrable
    mesures = [mesures_apres(evts, r[0], r[2]) for r in jugés]
    notes: list[str] = []
    if ctx:
        jugés, mesures, notes = _par_contenu(jugés, mesures, ctx)
    ensemble = _fusion(mesures)
    videos = sum(1 for r in jugés if r[1] == "video")
    refus: list[str] = []
    for (_, genre, _), m in zip(jugés, mesures):
        refus += _sans_mesure(genre, m, marque, videos > 1) + _hors_cible(m, marque)
    if videos > 1 and len(ensemble.images) < IMAGES_VIDEO:
        refus.append(f"image : {videos} vidéos rendues, {len(ensemble.images)} image(s) lue(s) en tout, il en faut au moins {IMAGES_VIDEO}")
    refus = list(dict.fromkeys(refus + notes))
    if marque:
        refus += _marque_incoherente(marque, ensemble)
    genre_lourd = genres[0]
    identite = _identite(genre_lourd, ensemble, marque)
    avis = [] if marque else ["la marque `[MESURE-MEDIA] lufs=… pic=… silence=… images=… identite=…` manque : elle rend la mesure vérifiable"]
    if identite:
        (refus if genre_lourd == "video" else avis).append(identite)
    return Verdict("refus" if refus else "avis" if avis else None, refus + avis, marque)


def message(v: Verdict) -> str:
    tete = "tu annonces un livrable image, son ou vidéo « prêt » sans la mesure qui le prouve" if v.niveau == "refus" \
        else "le livrable est annoncé « prêt », la mesure est là mais la marque ne la reprend pas"
    return (f"Contrôle du livrable ({'avertissement' if v.niveau == 'refus' else 'avis'}) : {tete} :\n  - " + "\n  - ".join(v.problemes)
            + "\nPose, sur une ligne à elle, `[MESURE-MEDIA] lufs=<n> pic=<n> silence=<s> images=<n> identite=<gabarits>` avec les "
              "chiffres lus, ou `[MESURE-MEDIA-SKIP] motif: <" + " | ".join(MOTIFS) + ">` si le livrable est un brouillon dit tel, "
              "pas encore donné à Jay, ou sans objet. Annexe : .claude/rules-ondemand/Video-Son-Mesure.md")
