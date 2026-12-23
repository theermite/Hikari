---
name: creer-un-visuel
description: À charger AVANT de créer, composer, retoucher ou juger un visuel — affiche, flyer, carte de visite, brochure, miniature, visuel de réseau, bannière, emoji, icône, logo, présentation, mockup, moodboard, section de page animée, vidéo, montage photo, rendu 3D, fichier pour imprimeur. Pour Jay, ses marques ou un client. Donne la marche à suivre, les contrôles avant de montrer et les fiches à ouvrir.
---

# Créer un visuel

> **Identité de marque, charte, logo, voix, maquette de site pour une marque** : utiliser la commande `/identite` (11 phases, entretien d'essence, dossier livrable). Cette fiche-ci couvre un visuel isolé. **Annexe à lire** : `Identite-Et-Design` (accessibilité, IA, lignes rouges). **Dès qu'une vidéo, un son ou une image est fabriqué** (`ffmpeg`, script, logiciel), même hors de ce dossier : annexe `Video-Son-Mesure` (loudness, silence, images ouvertes, identité) ; sans elle, pas de « prêt ».

Un visuel sert **une personne, un but, un message, une action**. On répond à Jay en français, en mots simples.

## 0. La trousse (refusé sans elle)

Au premier geste de design, lire `.claude/rules-ondemand/Design-Trousse.md` : leçons de la formation, planche de références de la marque, comparaison avant de montrer. Le garde des annexes refuse le geste tant que ce n'est pas lu.

**Miniature The Ermite** : une fiche d'une page suffit (`Shinzo/01-Vision/Charte-Graphique/References-Gout/The-Ermite/Fiche-Miniature.md`), ne lis pas la suite.

## 1. Cadrer (avant tout dessin)

Déduire de la demande, ne demander que ce qui manque vraiment :

1. But : faire connaître · vendre · émouvoir · fédérer · réunir (un seul).
2. Qui regarde, où, sur quel écran ou quel support.
3. Message en 12 mots au plus ; texte et images réels.
4. Action attendue et ce qui se passe après.
5. Marque : charte (`D:/Montage-Videos/studio/chartes/`, `Shinzo/01-Vision/Charte-Graphique/`). The Ermite : capitales arrondies (Montserrat Alternates), c'est voulu.

## 2. Ouvrir la fiche du support (dans `D:/30-Dev-Projects/Shinzo/Eichi/11-Communication-Marketing/`)

| Travail | Fiche |
|---|---|
| Toujours | `Composition-Visuelle-Fondamentaux.md`, `Communication-Visuelle-Par-But.md` |
| Écran, miniature, réseaux | `Graphisme-Miniatures-Visuels-Web-Regles.md` |
| Papier, textile, grand format | `Impression-Supports-Regles.md` |
| Vidéo, animation | `Montage-Video-Motion-Son-Regles.md`, `Audiovisuel-Et-Formations-Visuelles.md` |
| Photo | `Retouche-Et-Photomontage.md` |
| Outils ArtCraft | `ArtCraft-Suite-Inventaire-Et-Essais.md` |

Interface d'application : règles d'interface de la méthode et `@theermite/morphic-adapter`.

## 3. Réutiliser avant de construire

Chercher dans la Toolbox (`modeles/identite-de-marque/RECETTES-ARTCRAFT.md` : commandes du studio par phase), puis dans `D:/Montage-Videos/studio/LISEZ-MOI.md` (commandes déjà prêtes) et `Atelier/LISEZ-MOI.md` (essais passés). Partir d'une recette existante.

## 4. Composer

Contenu réel → hiérarchie 1-2-3 → grille et espace en gris → typo (2 familles, 3 tailles) → couleurs par rôle → adaptation au format. Proposer 2 ou 3 variantes réellement différentes.

**Vectoriel (choix de Jay, 2026-12-15)** : passer par VectorCraft et livrer le fichier source `.vectorcraft` à côté du SVG et du PDF, texte laissé modifiable (la version « tracés » reste réservée à l'imprimeur).

**Mesure en cours jusqu'au 2026-12-29** : noter chaque livrable dans `D:/Montage-Videos/studio/MESURE-ArtCraft-vs-Scripts.md`.

**Garder la source** : la recette (script, SVG, fichier .blend) reste à côté du rendu, pour modifier sans repartir de zéro.

## 5. Contrôler avant de montrer

- [ ] Mesures : contraste, dimensions, poids ; impression : fond perdu, profil
- [ ] Image **ouverte et regardée** à la plus petite taille réelle, puis floutée et en gris
- [ ] Vidéo : `revue.py` (images, son relu) et `controle.py` sur le fichier FINAL, pas seulement les images de contrôle ; marque `[MESURE-MEDIA]` (annexe `Video-Son-Mesure`)
- [ ] Lecture à froid par un contexte neuf, sans l'intention, avec l'ordre de réfuter : quoi, pour qui, que faire ?
- [ ] Droits des images, polices, musiques notés (`bibliotheque/registre.csv`)

**Une seule commande pour fabriquer et prouver** : `python D:/Montage-Videos/studio/fabriquer.py <recette.py ou rendu> --marque <Marque>`. Elle sort les fautes mesurables et une planche : le rendu à côté des images validées et refusées, en taille téléphone, puis flouté. La planche se regarde avant de montrer.

## 6. Lignes rouges

- Aucune fausse urgence, faux avis, prix barré fictif, culpabilisation.
- Personne réelle : jamais placée où elle n'était pas de façon réaliste, ni visage ou corps modifié.
- Contenu produit par IA et publié : marque lisible par machine et mention visible ; publicité dite comme telle.
- Rien n'est publié, envoyé ou téléchargé sans l'accord de Jay.

## 7. Apprendre

Après le retour de Jay : noter ce qu'il a retenu et refusé (mémoire), corriger la fiche ou cette compétence. Un chiffre des fiches marqué « résumé » ou « métier » se vérifie avant d'être affirmé à un client.
