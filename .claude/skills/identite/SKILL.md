---
name: identite
description: Identité de marque complète, de la première question au dossier livrable. À charger DÈS qu'on parle d'identité de marque, charte graphique, logo, voix de marque, style visuel, dossier d'identité, kit de marque, mouvement ou son de marque, maquette de site pour une marque (The Ermite, Shinkofa, Kanee'n Beauty, projet, client). Commande /identite. Interview d'essence une question à la fois, 11 phases, trois preuves par phase, dossier vierge créé par un outil.
model: sonnet
---

# /identite — Créer l'identité complète d'une marque

> **Annexe à lire** (`.claude/rules-ondemand/`, un garde-fou bloque l'écriture sinon) : `Identite-Et-Design` (accessibilité, IA, lignes rouges, expert convoqué à chaque phase). Pour un visuel isolé : la compétence `creer-un-visuel`.
> **Éprouvé sur une seule marque** (Shinkofa), tenté sur une deuxième (The Ermite, lourde). Le dire à Jay, et corriger ce workflow après la prochaine marque.

Pour la marque de Jay, un projet ou un client. On répond à Jay en français, tutoiement, mots simples. **L'identité appartient au propriétaire de la marque : rien n'est validé, publié ni envoyé sans lui.** Jay ne tranche que le goût et les validations de phase.

## 0. Avant la première question (obligatoire, dans cet ordre)

0. **Annoncer les fichiers produits**, avec leurs chemins, avant l'entretien : le dossier `Identite-<Marque>/` (arborescence dans `phases.md` § Dossier), dont `01-Essence/ESSENCE.md`, `AVANCEMENT.md`, `DECISIONS.md`, `LIVRAISON.md`.
1. **Consigne permanente, pas une étape : traduction simple** (comme `/concevoir` 0bis) avant chaque arrêt technique (phases 5, 6, 8, 10) : « **En clair** : … » et « **Pourquoi ça compte pour toi** : … ». Jay valide seulement ce qu'il a compris.
2. **Reprise** : si un dossier `Identite-<Marque>/` existe déjà, ne rien recréer : `python D:/30-Dev-Projects/Toolbox/modeles/identite-de-marque/creer_marque.py --etat <dossier>`, lire `AVANCEMENT.md`, `DECISIONS.md`, `ESSENCE.md`, et reprendre à la prochaine phase.
3. **Lire** : `Shinzo/01-Vision/Charte-Graphique/Methode-Identite-De-Marque.md` (liste de contrôle, leçons Shinkofa, formation, The Ermite), `D:/Montage-Videos/Atelier/31-identite/DECISIONS.md` et le dossier modèle `Atelier/31-identite/Identite-Shinkofa/` (**modèle de forme, jamais de fond** : on y lit comment une décision se note et ce que contient un dossier, pas ses goûts : ni ses couleurs, ni ses peintures, ni ses vagues, ni sa voix ; numéros de dossiers différents du modèle neuf), `D:/Montage-Videos/studio/LISEZ-MOI.md`, `phases.md` (ce dossier) et `entretien.md` (ce dossier).
4. **Créer le dossier vierge** (une commande, refuse d'écraser) :

       python D:/30-Dev-Projects/Toolbox/modeles/identite-de-marque/creer_marque.py "<Nom de la marque>" [--dans <dossier>]

   Par défaut dans `D:/Montage-Videos/Atelier/31-identite/` (atelier hors git : le dire à Jay, une copie du dossier fini va dans un lieu sauvegardé de son choix).
5. **Écrire le plan complet** (les 11 phases, ce qui est fait, ce qui reste, la date visée par phase s'il y en a) dans `AVANCEMENT.md` et **le montrer à Jay avant tout dessin**. Sur The Ermite, Jay a dû le réclamer : « tu sembles perdu » vient du plan invisible.

## Phase 0 — l'entretien d'essence (le cœur)

Plus on interroge bien le projet et son créateur, mieux tout le reste est déterminé. Protocole complet : `entretien.md`. En bref :

- **Une question à la fois.** STOP après chacune, attendre la réponse écrite (un « ok » n'est pas une réponse), la recopier mot à mot dans `01-Essence/entretien.md`, accuser réception, passer à la suivante. Jamais en bloc, jamais de réponse devinée, jamais déduite du contexte.
- **Lire d'abord le profil du créateur** s'il existe (s'il existe un profil holistique dans `Shinzo/00-Jay/Profils-Holistiques/`) et **ne jamais reposer ce qu'il contient** : le citer et demander seulement ce qui manque.
- **Si le créateur ne sait pas** : proposer 3 options à choisir (🟢 recommandée, ⚪ les autres), jamais une réponse inventée. Pour un **client** : relances sur ce qu'il ne dit pas encore.
- **Question 0 d'abord** (`entretien.md`) : qui crée ? Puis les 24 autres. **Aboutir à `01-Essence/ESSENCE.md`**, que le propriétaire valide (« ok / go / validé » explicite) **avant le moindre dessin**. Ensuite chaque choix de logo, couleur, mouvement ou son **cite la couche et la ligne de l'essence qu'il sert** (E3.1, EV.2…) dans `DECISIONS.md`.

## Les 11 phases

Détail de chaque phase (entrée, geste, commande, contrôle, sortie, ce que le propriétaire tranche) : **`phases.md`**. Ordre fixe, on ne saute pas :

| Phase | Nom | Le propriétaire tranche |
|---|---|---|
| 0 | Ouverture : essence + plan | l'essence (validation) |
| 1 | Découverte : concurrents, public, contraintes, nom | « est-ce le bon problème ? » |
| 2 | Stratégie : plateforme de marque | validation avant tout dessin |
| 3 | Voix : nom, signature, ton, messages | le goût |
| 4 | Visuel : logos, couleurs, polices, éléments | une direction parmi trois |
| 5 | Système d'écran : variables, composants, états | un style |
| 6 | Mouvement et son | choix parmi plusieurs propositions |
| 7 | Supports et vidéos | retouches, variantes |
| 8 | Charte et dossier | corrections |
| 9 | Maquette du site (en dernier) | validation |
| 10 | Gouvernance : responsable, version, droits, audit | validation |

Le site est la phase 9 : une maquette de site avant la phase 8 validée est un essai, on le dit et on le range.

## À CHAQUE phase (BLOCKING — dans cet ordre)

1. **Écrire les trois preuves avant de produire** (règle 03 § 1) : *visible* (le rendu, regardé), *mesuré* (commande et sortie), *éprouvé* (Takumi l'essaie lui-même en vrai, Jay 2026-12-22 ; Jay garde le jugement du visible et le dernier mot sur le goût). Les noter dans `AVANCEMENT.md`.
2. **Produire**, en citant l'essence servie pour chaque choix.
3. **Une mesure automatique** (contraste, taille, poids, `scene.py`, `revue.py`, `controle.py`, voir `phases.md`). Un défaut vu à l'œil devient une mesure quand c'est possible.
4. **Une critique à contexte neuf chargée de RÉFUTER** (agent nommé par la phase, jamais ma propre conversation) : brief = périmètre, zones suspectes, l'ordre de réfuter, jamais de valider ; sans l'intention du rédacteur. Un « ça me semble bon » n'a pas eu lieu. Corriger, puis seulement montrer à Jay.
5. **Écrire `DECISIONS.md`** : date, retenu, écarté, preuve, essence servie. Revenir sur une décision demande une preuve nouvelle écrite.
6. **Mettre à jour `AVANCEMENT.md`** : état de la phase, prochaine action, points ouverts. Une séance neuve doit repartir sans rien réinterpréter.
7. **STOP** : présenter à Jay (traduction simple si technique), attendre sa validation.

> 🧭 **Agents convoqués** (nommés par étape, chacun critique AVANT que Jay voie le rendu) : **Deep Research Master** et **Veille Master** (phase 1 : concurrents, nom, versions d'outils, état de l'art daté) · **Brand Communication Master** (phases 2, 3, 7 : plateforme, voix, textes de supports) · **UX Design Master** (phases 4, 5, 6, 7, 9 : lisibilité, hiérarchie, charge cognitive, mouvement) · **Accessibility Master** (phases 4, 5, 6, 8, 9 : contrastes mesurés, réglage du mouvement, clavier) · **Compliance Auditor Master** (phase 10 : mentions, IA, droits) · **Cross Model Reviewer Master** (phase 10, en dernier : relecture indépendante du dossier entier avant livraison). Un agent n'a pas de pouvoir de valider : il réfute et Takumi corrige.

## Règles qui tiennent toute la séance

- **Outils de la formation d'abord** (ArtCraft, VectorCraft, scripts du studio) : `Toolbox/modeles/identite-de-marque/RECETTES-ARTCRAFT.md`. Du dessin fait à la main en code donne un « montage de débutant ».
- **Images génératives** : Jay les génère. Lui donner des **prompts complets, prêts à copier, un par bloc** (et un fichier dans `prompts/`), sans marqueur à remplacer ni document à ouvrir. Il revient avec ses préférées : relire ses mots avant de résumer.
- **Trois propositions réellement différentes** pour tout choix de goût, sur un vrai support, avant toute fabrication en série.
- **Mesurer avant d'envoyer** : contrastes recalculés sur le rendu (un contraste recopié d'une ancienne charte est faux jusqu'à preuve), tailles, poids ; regarder l'image ouverte, petite, floutée.
- **Distance avec la marque sœur** vérifiée avant de proposer un style ; jamais la photo de la formation pour représenter Jay ; un logo existant ne se redessine ni ne se décline à l'envie.
- **Livrer ce qui s'ouvre** : à distance, un seul fichier autonome ; l'aperçu de l'application montre le texte brut d'un `.html` : le dire.
- **Recherche de fond** (concurrents, nom) : règle 05 § 6, marqueur `[LANGUES]` honnête ; le serveur web d'abord.
- **Fin de séance** : `DECISIONS.md` à jour, la méthode (`Methode-Identite-De-Marque.md`) corrigée si une leçon est neuve, rapport de séance.

## Livrer

`LIVRAISON.md` se passe à la **phase 10** (elle couvre le site et la gouvernance) ; elle est complète quand chaque case « I » est cochée avec sa preuve, la critique neuve du dossier entier est passée, et Jay a ouvert et essayé le dossier. `creer_marque.py --etat <dossier>` donne les phases validées, la prochaine phase, les cases cochées et les marques `{{` restantes.
