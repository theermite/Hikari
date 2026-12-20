---
title: "Annexe — Identité de marque et design"
created: 2026-12-17
updated: 2026-12-17
status: v1, éprouvée sur Shinkofa seulement
type: annexe
project: Kata
---

# Annexe — Identité de marque et design

> **Quand la lire** : avant d'écrire ou de modifier un fichier d'un dossier d'identité de marque (`Identite-*`, `31-identite`, `Charte-Graphique`), un fichier vectoriel `.vectorcraft`, ou un script du studio de rendu (`Montage-Videos/studio/`).
> **Pourquoi** : sur Shinkofa l'identité a été fluide, sur The Ermite lourde (plan invisible, site avant le style, formation oubliée, prompts à remplir). Ce qui les distingue tient en quelques gestes, listés ici. La marche complète est la commande `/identite`, pas cette annexe.
> Texte neuf (pas repris d'anciennes règles). Ce n'est pas une règle de plus : l'annexe rassemble des gestes déjà imposés ailleurs (règles 03, 07, 08).

## Où est quoi
| Quoi | Où | Pourquoi là |
|---|---|---|
| La marche (11 phases, entretien, contrôles) | `.claude/skills/identite/` (`SKILL.md`, `entretien.md`, `phases.md`) | c'est une méthode : propagée à tous les projets avec les compétences |
| Visuel isolé | `.claude/skills/creer-un-visuel/` | même raison ; renvoie à `/identite` pour une marque |
| Dossier vierge, outil `creer_marque.py`, recettes du studio par phase | `Toolbox/modeles/identite-de-marque/` | réutilisable, versionné, testé ; construire une fois |
| Savoir : liste de contrôle du contenu, leçons de chaque marque | `Shinzo/01-Vision/Charte-Graphique/Methode-Identite-De-Marque.md`, `Shinzo/Eichi/11-Communication-Marketing/` | savoir, pas méthode |
| Essais, studio, marques en cours | `D:/Montage-Videos/Atelier/31-identite/`, `D:/Montage-Videos/studio/` | hors git : à sauvegarder, pas à citer comme source unique |

## Les gestes qui tiennent
1. **L'essence avant tout dessin** : entretien une question à la fois, `ESSENCE.md` validé par le propriétaire ; chaque choix cite l'identifiant d'essence qu'il sert.
2. **Plan des 11 phases écrit et montré avant le premier dessin** ; le site est la phase 9, en dernier.
3. **Trois directions réellement différentes** pour un choix de goût ; une proposition se valide avant la fabrication en série.
4. **Mesurer, puis critiquer à contexte neuf chargé de réfuter, puis seulement montrer** (voir ci-dessous) ; un défaut vu à l'œil devient une mesure quand c'est possible.
5. **Outils de la formation d'abord** (ArtCraft, VectorCraft, studio) ; prompts d'images complets, prêts à copier, sans marqueur à remplir.

## Accessibilité (mesurée sur le rendu, jamais recopiée)
Contraste 4,5:1 pour le texte normal, 3:1 pour le grand texte et les éléments d'interface, en clair **et** en sombre ; mouvement réglable et version sans animation (`prefers-reduced-motion`) ; aucun flash plus de trois fois par seconde ; options réglables par la personne (libre arbitre, règle 08 § 6). Langues : français, anglais, espagnol prévus dès le départ pour les textes et les vidéos.

## IA, droits, vérité
- Contenu produit par IA et publié : marque lisible par machine (C2PA) **et** mention visible (règle 05 § 4).
- Un logo généré par IA sans retouche humaine importante peut ne pas être protégeable : vérifié pour les États-Unis (rapport du Copyright Office, partie 2), **pas pour la France** : le dire, ne pas conclure. Pas un avis juridique.
- Variables de design : le format du groupe Design Tokens (version stable 2025.10, vérifié le 2026-12-17) n'est **pas** une norme W3C, c'est un groupe communautaire.
- Registre des droits par marque (polices, photos, musiques, auteur du logo, IA utilisée) ; cession écrite d'un logo commandé.

## Lignes rouges
Aucune fausse urgence, faux avis, prix barré fictif ou culpabilisation · personne réelle jamais placée où elle n'était pas, visage ou corps jamais modifiés · jamais la photo de la formation de Jay pour le représenter · logos officiels ni redessinés ni recolorés · rien publié, envoyé ni téléchargé sans l'accord du propriétaire · l'identité d'une marque n'est jamais validée par Takumi.

## Experts nommés par phase (critiquent AVANT que le propriétaire voie le rendu)
Phase 1 : Deep Research Master, Veille Master · phases 0, 2, 3, 7, 8 : Brand Communication Master · phases 4 à 7, 9 : UX Design Master · phases 4, 5, 6, 8, 9 : Accessibility Master · phase 10 : Compliance Auditor Master puis Cross Model Reviewer Master (dossier entier). Détail et brief de réfutation : `.claude/skills/identite/SKILL.md`.

## Cadre de maîtrise du design (posé le 2026-12-20)

Cinq pièces, validées par Jay : (1) la carte honnête des capacités d'ArtCraft et du studio, (2) le protocole de vérification avant tout « prêt » (image, son, rythme, identité), (3) le garde-fou qui avertit quand « prêt » est dit sans la mesure, (4) le registre des défauts constatés, (5) les cas étalons. Le protocole et le garde-fou sont dans l'annexe `Video-Son-Mesure` et `quality/media-mesure-check.py` ; la carte, le registre et les cas étalons sont dans Kata, `docs/Maitrise-Design/`. L'annexe `Video-Son-Mesure` se déclenche sur le **geste** (une commande `ffmpeg`, un script du studio), pas sur le dossier : c'est ce qui manquait ici.

## Limite écrite
Le workflow n'a été éprouvé que sur Shinkofa (fluide) et partiellement sur The Ermite (lourd, non terminé). On le corrige après la deuxième marque menée jusqu'au bout.
