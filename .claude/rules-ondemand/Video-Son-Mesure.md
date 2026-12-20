---
title: "Annexe — Vidéo, son et image : mesurer avant de dire « prêt »"
created: 2026-12-20
updated: 2026-12-20
status: v1, éprouvée sur un seul cas réel (2026-12-20) et rejouée sur les journaux de séance
type: annexe
project: Kata
---

# Annexe — Vidéo, son et image : mesurer avant de dire « prêt »

> **Quand la lire** : avant de fabriquer, couper, mixer, convertir ou retoucher un fichier vidéo, son ou image, par `ffmpeg`, un script, VectorCraft ou un autre logiciel, **où que la séance travaille** (un dossier de projet, un dossier de rushs, le studio).
> **Pourquoi** : le 2026-12-20, un montage a été annoncé « prêt » par des commandes `ffmpeg` écrites à la main : son à −27 LUFS (cible −14), intro et fin génériques sans identité, aucune leçon du studio lue. Jay : « le son est MAUVAIS, la vidéo n'a aucune identité ». La règle existait (`Identite-Et-Design`), mais elle ne se déclenchait que dans un dossier d'identité, sur un `.vectorcraft` ou sur un script du studio : un montage par commandes ne croisait rien. Jay n'a pas à rappeler ces règles.
> Texte neuf. Le détail (carte des capacités, registre des défauts, cas étalons) est dans le dépôt Kata, `docs/Maitrise-Design/` (il ne voyage pas chez les receveurs : l'annexe reste petite et se suffit).

## Le déclencheur (annexes.json, id `video-son-mesure`)
Une commande qui nomme `ffmpeg`, `sox`, `magick`, `inkscape`, `vectorcraft-cli` ou un script du studio ; un fichier `.ass`, `.srt` ou `.vectorcraft` ; tout chemin sous `Montage-Videos/`. **Option écartée** : étendre `Identite-Et-Design` (mélange la marque et la mesure, et reste muette hors dossier d'identité) ; précharger l'annexe à chaque séance (pèse sur toutes pour un travail rare). **Retenue** : un déclencheur sur le geste, plus le garde-fou de fin de tour, qui attrape le « prêt » même si l'annexe n'a pas été lue.

## Les quatre mesures, avant tout « prêt »
| Dimension | Seuil | Comment on le mesure | Outil |
|---|---|---|---|
| **Son** | −14 LUFS ±1 ; crête vraie ≤ −1 dB (le studio mixe à −1,5) ; voix au moins 18 dB au-dessus de la musique ; présence entre −26 et −16 dB | lire le chiffre, jamais l'écouter « à l'oreille » | `controle.py`, `son.py` (`separation`, `presence`), `ffmpeg -af ebur128=peak=true -f null -` |
| **Rythme** | aucun silence de plus de 1,2 s ; aucun flash plus de 3 fois par seconde ; coupes aux mots, pas au hasard | `silencedetect` (−38 dB, 0,3 s) ; `signalstats` | `controle.py`, `rythme.py` (grille de temps, coupes sur les temps) |
| **Image** | contraste du texte ≥ 4,5:1 (sous-titres ≥ 6:1) ; marges et zones sûres respectées ; rien ne déborde | **ouvrir** au moins 3 images du fichier FINAL (début, milieu, fin) avec l'outil Read ; 1 pour une image fixe | `ffmpeg -vf fps=1/3`, `revue.py` (planches), `scene.py` et `contraste.py` pour le vectoriel |
| **Identité** | intro, fin et titre bas du dossier d'identité de la marque, jamais un générique de remplacement | nommer les gabarits employés | `Identite-Shinkofa/06-Videos/` (modèles) et `regles-video.md` |

## Son — ce qui a été appris
- Cible −14 LUFS, crête ≤ −1 dB. Un mixage qui n'a pas été mesuré n'est pas livré.
- Voix traitée avant le mixage : filtre passe-haut 90 Hz, creux de 4 dB vers 220 Hz (boue), +2 dB vers 3,5 kHz (présence), excitateur, léger compresseur (`son.py`, `VOICE`). Voix vivante captée en direct : `afftdn=nr=8:nf=-45` pour le bruit de fond (`extraits.py`). Musique 14 dB sous la voix pendant qu'elle parle, remontée après (`son.py`, `BED_LIFT`).
- Fondus d'environ 25 ms à chaque coupe, pour éviter le claquement (le studio met 20 ms à l'entrée et 30 ms à la sortie, `extraits.py`).
- Un modèle d'identité est **sans son** par construction (`regles-video.md`) : `controle.py` le déclare en échec « no sound ». Un montage fini a un son mixé ; un gabarit seul n'est pas un livrable.

## Montage vidéo — ce qui a été appris
- Couper d'après la **transcription** (mot à mot, `transcrire.py`), garder 0,16 s d'air autour de la parole, couper les silences de plus de 0,45 s (`extraits.py`). Ne pas couper « à l'oreille ».
- Sous-titres : Inter 700, contraste 6:1 au moins sur leur fond, deux lignes au plus, toute parole sous-titrée.
- Zones sûres : horizontal, 5 % de marge ; vertical, rien d'important dans les 14 % du haut, les 20 % du bas ni les 8 % de droite (usage courant des plateformes, à ajuster au rendu).
- Début et fin : intro, fin et titre bas du dossier d'identité (`titre-bas` pour une phrase, titre de chapitre pour une partie ; jamais un mot entier en capitales).
- Contenu produit avec l'IA : mention visible et discrète dans l'image, marque lisible par machine à l'export (règle 05 § 4). Jamais de fausse urgence, de compte à rebours, ni de personne réelle placée où elle n'était pas.
- Regarder soi-même des images extraites du **fichier final** : celles des étapes de contrôle ne prouvent pas le rendu final.

## Visuel fixe
Texte et marges mesurés à la génération (`scene.py`), contraste (`contraste.py`), puis capture lue ; pour l'impression, fond perdu 3 mm et zone sûre (critique à froid du 2026-12-14). Un défaut vu à l'œil devient une mesure quand c'est possible.

## La marque, et ce qui la rend vraie
À poser sur une ligne à elle quand la mesure est faite :

    [MESURE-MEDIA] lufs=-14.1 pic=-1.4 silence=0.9 images=3 identite=intro-1-pinceau,fin-1-nuit,titre-bas

Les garde-fous `quality/media-mesure-check.py` (rapport de séance, avertit) et `quality/media-mesure-rappel.py` (fin de tour, rappelle) relisent le **journal** : chaque chiffre doit exister dans la réponse d'un outil lancée **après le dernier rendu** et portant **sur le fichier rendu** (une mesure d'un autre fichier, ou la passe de simulation `output_i` de `loudnorm`, ne compte pas), `images` ne peut dépasser le nombre d'images réellement ouvertes **après avoir extrait des images du fichier rendu**, chaque gabarit doit figurer dans une commande de la séance. Valeurs spéciales : `lufs=sans-son` (vidéo sans piste), `identite=hors-marque` ou `identite=brouillon` (Jay l'a dit). `cible=-16` change la cible du loudness (podcast). Sortie : `[MESURE-MEDIA-SKIP] motif: <brouillon-annonce | pas-livre | sans-objet>`.

| Niveau | Quand | Effet |
|---|---|---|
| **Avertissement fort** | une dimension requise n'a aucune mesure après le rendu, ou un chiffre est hors cible, ou un chiffre de la marque n'existe pas dans le journal | rappel au tour suivant (fin de tour) ; avertissement à l'écriture d'un rapport de séance (rien ne bloque) |
| **Avis** | les mesures existent mais la marque manque, ou l'identité d'une image fixe n'est pas dite | message, rien ne bloque |

## Limites écrites
- Un rendu est reconnu à la **forme** de la commande ; un fichier écrit par un outil que la liste ne nomme pas n'est pas vu (alors rien n'est jugé).
- La porte de l'annexe (avertissement avant l'écriture) ne voit que les outils Bash, Write, Edit : un `ffmpeg` lancé par PowerShell ne la déclenche pas ; le garde de fin de tour, lui, lit les deux shells.
- Un `silencedetect` lancé sur le fichier, qui n'affiche rien, vaut un silence de 0 s. Un rapport de séance est jugé sur toute la séance ; une réponse de fin de tour, sur la demande en cours seulement (« c'est prêt ? » posé plus tard n'est pas jugé).
**Décision du 2026-12-20 : le garde AVERTIT, il ne refuse plus.** Sept relectures indépendantes ont rendu FAIL, toutes sur « quel fichier est jugé » ; la septième (refonte par empreinte de contenu) a trouvé trois défauts propres au registre. Un refus automatique qui se trompe coûte plus qu'il ne rapporte : le garde dit la mesure manquante, il ne bloque rien. Limites connues du registre, non corrigées : (1) un rendu par un script du studio (chemin du `.py`) fait chercher l'empreinte du script, d'où un faux avertissement dès qu'un registre existe ; (2) le registre n'écarte pas une commande de rendu qui mesure aussi (`loudnorm` + `print_format=json` sur la sortie) : une entrée non mesurée peut passer ; (3) une mesure faite après un `cd` n'est pas enregistrée ; (4) un fichier supprimé retombe sur le jugement au journal seul ; (5) le chemin est résolu contre le dossier courant du « prêt ». Ce qui tient sur sondes : copie puis nouveau rendu sous l'ancien nom, deux dossiers de même nom, déplacement groupé, deux fichiers dans une commande, modification après mesure.
- **L'identité d'un fichier est son contenu** (décision du pilote, 2026-12-20, après six relectures FAIL sur « quel fichier est jugé »). Un petit programme, après chaque commande de mesure, inscrit dans `.claude/state/media-empreintes.jsonl` l'empreinte (sha256) du fichier mesuré et les chiffres lus. Au « prêt », le garde recalcule l'empreinte de chaque livrable : jamais mesuré = avertissement ; mesuré puis modifié = avertissement ; déplacé ou copié sans modification = accepté (le contenu n'a pas changé). Deux fichiers de même nom dans deux dossiers sont deux fichiers ; un déplacement groupé suit chaque source. Sans registre (dépôt neuf, mesure faite hors commande), le garde juge au journal seul, comme avant. Limite : la mesure doit nommer UN seul fichier média existant ; un fichier mesuré à la main hors de l'outil n'a pas d'empreinte.
- L'unité jugée est le **fichier rendu** : chaque vidéo (ou son, ou image) du genre dont parle la phrase doit avoir sa mesure ; un `mv` ou `cp` d'un fichier déjà rendu garde ses mesures ; une piste extraite pour la transcription n'est jugée que si la phrase parle d'un son. Plusieurs vidéos : une image au moins tirée de chacune, et trois en tout. Un fichier lu en entrée d'un rendu du même genre est un intermédiaire (segments d'un montage) ; une bande-annonce tirée d'une vidéo livrée la fait disparaître du jugement (non vu).
- Non vu : une boucle shell (`for f in …; do ffmpeg …`) ; un script du studio dont on ne connaît pas le fichier produit (toute mesure compte) ; après `revue.py`, toute image lue compte ; « j'ai terminé le montage » (objet après le verbe) ; un seul `[MESURE-MEDIA-SKIP]` dans un rapport coupe le jugement du rapport entier.
- « Prêt » est lu dans des tournures françaises et anglaises, dans une proposition (coupée aux virgules, deux-points, « puis », « mais ») d'un objet média ; « tu peux publier » passe.
- Le garde vérifie que les images ont été **ouvertes**, pas qu'elles ont été bien regardées ; et que le gabarit est **nommé et utilisé**, pas qu'il est le bon. C'est le travail de la relecture à contexte neuf (annexe `Independent-Review`), qui doit ouvrir elle-même des images du fichier final.
- Le son se juge sur des chiffres ; le goût (une voix qui plaît, une musique qui colle) reste à l'oreille de Jay : `[EPROUVE]` ne se pose pas dessus.
- Un fichier de Jay (vidéo, dossier d'identité) n'est jamais écrasé : sortie dans un autre nom, l'original reste.
