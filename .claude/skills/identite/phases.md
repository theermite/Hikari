# Les 11 phases de /identite

Chaque phase suit le cycle de `SKILL.md` : trois preuves écrites avant de produire → produire en citant l'essence → mesure automatique → critique à contexte neuf chargée de réfuter → `DECISIONS.md` → `AVANCEMENT.md` → arrêt. Commandes du studio : depuis `D:/Montage-Videos/studio/` ; table par phase : `D:/30-Dev-Projects/Toolbox/modeles/identite-de-marque/RECETTES-ARTCRAFT.md`. Savoir : `Shinzo/Eichi/11-Communication-Marketing/` (Composition-Visuelle-Fondamentaux, Communication-Visuelle-Par-But, Graphisme-Miniatures-Visuels-Web-Regles, Montage-Video-Motion-Son-Regles, Impression-Supports-Regles, ArtCraft-Suite-Inventaire-Et-Essais) et `Shinzo/01-Vision/Charte-Graphique/Methode-Identite-De-Marque.md` (liste de contrôle du contenu).

## Dossier livrable (créé par `creer_marque.py`)

`00-LISEZ-MOI.md` · `AVANCEMENT.md` · `DECISIONS.md` · `LIVRAISON.md` · `01-Essence` · `02-Strategie` · `03-Voix` · `04-Logos` · `05-Icones` · `06-Couleurs-Et-Polices` · `07-Systeme-Ecran` · `08-Mouvement` · `09-Son` · `10-Gabarits` · `11-Videos` · `12-Charte` · `13-Site` · `14-Gouvernance` · `prompts`. Inspiré de `Atelier/31-identite/Identite-Shinkofa/` (mêmes familles : charte, logos, icônes en deux tailles, couleurs et polices, gabarits dont fonds peints, vidéos, voix) mais **renuméroté dans l'ordre des phases** (la charte passe de 01 à 12), et étendu à l'essence, la stratégie, le mouvement, le son, la gouvernance et les droits. Le contenu de Shinkofa est un modèle de forme, jamais de fond.

## Phase 0 — Ouverture
| | |
|---|---|
| Entrée | la demande ; le profil du créateur s'il existe |
| Geste | entretien d'essence (`entretien.md`) ; `creer_marque.py` ; plan des 11 phases dans `AVANCEMENT.md` montré à Jay |
| Mesure | `creer_marque.py --etat <dossier>` ; chaque ligne d'`ESSENCE.md` renvoie à une question numérotée de `entretien.md` |
| Critique neuve (réfuter) | **Brand Communication Master** : « quelle ligne d'essence est inventée ou déformée ? quelle valeur n'a pas d'exemple concret ? » |
| Sortie | `01-Essence/` (entretien mot à mot, ESSENCE.md, exemples) |
| Le propriétaire tranche | valide l'essence par écrit ; sa validation (« ok / go / validé », date, ses mots) est consignée dans `DECISIONS.md` et dans l'entête d'`ESSENCE.md`. **Aucun dessin avant.** |

## Phase 1 — Découverte
| | |
|---|---|
| Entrée | essence validée |
| Geste | concurrents directs, indirects et d'inspiration (au moins trois chacun) ; public ; contraintes ; disponibilité du nom : marque (INPI, EUIPO, OMPI), société, domaine, comptes. Serveur web d'abord (`web_search`, `web_read`) ; recherche de fond = marqueur `[LANGUES]` (règle 05 § 6) |
| Mesure | chaque ligne porte source et date ; aucune disponibilité dite « libre » sans la consultation du registre nommé ; dire « indicatif, pas un avis juridique » |
| Critique neuve | **Deep Research Master** (concurrent oublié ? source périmée ?) |
| Sortie | `02-Strategie/decouverte.md` |
| Le propriétaire tranche | « est-ce le bon problème ? » |

## Phase 2 — Stratégie
| | |
|---|---|
| Entrée | essence, découverte |
| Geste | plateforme de marque : mission, valeurs (avec exemple), positionnement, promesse en une phrase, personnalité (trois traits) ; chaque ligne cite l'essence servie |
| Mesure | aucune ligne sans identifiant d'essence ; promesse ≤ 25 mots |
| Critique neuve | **Brand Communication Master** |
| Sortie | `02-Strategie/plateforme-de-marque.md` |
| Le propriétaire tranche | validation **avant tout dessin** |

## Phase 3 — Voix
| | |
|---|---|
| Entrée | plateforme validée |
| Geste | nom (écriture exacte) et signature ; messages clés ; voix et ton avec « on écrit / on n'écrit pas » par trait ; tu ou vous ; fr, en, es ; présentations 1 ligne / 50 / 150 mots ; messages types (accueil, erreur, refus, prix, départ). Écrire la voix sur la **vision entière**, pas sur le premier produit (leçon Shinkofa) |
| Mesure | tableau des traits complet ; mots interdits cherchés dans tous les textes (script) ; aucune urgence feinte, aucune culpabilisation (règle 08 § 6) |
| Critique neuve | **Brand Communication Master** (« où cette voix trahit-elle la raison d'être ? ») |
| Sortie | `03-Voix/` |
| Le propriétaire tranche | le goût (propositions de Takumi à valider) |

## Phase 4 — Visuel
| | |
|---|---|
| Entrée | voix et essence ; logos existants lus (`EP.4`), jamais redessinés |
| Geste | **trois directions réellement différentes** sur un vrai support, validées avant fabrication en série. Puis : logos (toutes versions par fond, zone de protection, taille minimale, interdits illustrés — inventorier, ne décliner que le validé) ; couleurs (HEX, RGB, quadri calée avec l'imprimeur, Pantone, clair et sombre) ; 2 à 3 polices avec remplaçantes et licences ; éléments graphiques (icônes en deux tailles, illustrations, motifs, photo et direction artistique, grille). Vectoriel : VectorCraft, source `.vectorcraft` à côté du SVG. Images génératives : prompts complets dans `prompts/` |
| Mesure | contraste **recalculé sur le rendu** : 4,5:1 texte normal, 3:1 grand texte et éléments d'interface, en clair et en sombre ; `scene.py` (marges, chevauchements) ; distance avec la marque sœur ; image regardée petite et floutée ; polices et images au registre des droits |
| Critique neuve | **UX Design Master** + **Accessibility Master** (« à 32 px, en gris, sur fond sombre, ça tient ? ») |
| Sortie | `04-Logos/`, `05-Icones/`, `06-Couleurs-Et-Polices/`, `prompts/` |
| Le propriétaire tranche | une direction ; les retouches |

## Phase 5 — Système d'écran
| | |
|---|---|
| Entrée | direction validée |
| Geste | variables de design au format du groupe Design Tokens (`jetons.json`, version stable 2025.10 ; **ce n'est pas une norme W3C** : c'est un groupe communautaire, le dire) puis `jetons.css` ; boutons, champs, cartes, messages, fenêtres, tableaux, barre du haut, tous états (repos, survol, clavier, actif, désactivé, erreur) ; web : bouton d'adaptation (vrai `MorphicButton` ou place réservée, jamais un faux panneau), choix de la langue, retour en haut ; page d'erreur, écran vide |
| Mesure | contraste de chaque paire de jetons mesuré ; survol sans changement de taille ; cible tactile ; jamais deux boutons collés ; navigation au clavier |
| Critique neuve | **UX Design Master** + **Accessibility Master** (grand écran, tablette, téléphone) |
| Sortie | `06-Couleurs-Et-Polices/jetons.*`, `07-Systeme-Ecran/` |
| Le propriétaire tranche | un style ; la barre du haut |

## Phase 6 — Mouvement et son
| | |
|---|---|
| Entrée | système d'écran |
| Geste | principes de mouvement ; durées et courbes (repères Material 3 en point de départ, à adapter) ; transitions ; logo animé ; intro et fin ; **version sans animation** (`prefers-reduced-motion`). Son : logo sonore, musique, voix, effets ; règles de volume par support (cible -14 LUFS, crête -1,5 dB). Plusieurs propositions écoutées et vues |
| Mesure | aucun flash plus de trois fois par seconde ; `controle.py`, `revue.py` ; équivalent immobile de chaque mouvement ; musique 20 dB sous la voix (`son.py`) ; licences au registre |
| Critique neuve | **UX Design Master** (rythme, charge) + **Accessibility Master** (mouvement réglable) |
| Sortie | `08-Mouvement/`, `09-Son/` |
| Le propriétaire tranche | les variantes vidéo et sons à choisir |

## Phase 7 — Supports et vidéos
| | |
|---|---|
| Entrée | mouvement et son choisis |
| Geste | réseaux d'abord (avatars, bannières, miniatures), puis signature, e-mails automatiques, présentation, impression (carte, flyer, affiche, fond perdu), textile ; vidéos = **modèles à remplir** (textes à part, transitions transparentes, 16:9 et 9:16, zone sûre), sous-titres fr, en, es ; version sans son |
| Mesure | `revue.py` avant tout envoi ; `imprimer.py`, `prepresse.py` puis `epreuve.py` ; contraste du texte sur image mesuré ; ouvert à la plus petite taille réelle |
| Critique neuve | **Brand Communication Master** (textes) + **UX Design Master** (rendu) |
| Sortie | `10-Gabarits/`, `11-Videos/` |
| Le propriétaire tranche | retouches ; variantes |

## Phase 8 — Charte et dossier
| | |
|---|---|
| Entrée | phases 0 à 7 validées |
| Geste | charte réunie (couverture pleine page, essence, voix, logos, couleurs, polices, écran, mouvement, son, supports, points ouverts en fin) en PDF et page web ; fichiers nommés et rangés (SVG, PNG transparents, favicons, icônes d'application dont masquable, avatars, image de partage, sources) ; chiffres **générés**, jamais recopiés ; `LIVRAISON.md` **pas encore passée** (elle l'est en phase 10) |
| Mesure | liens et fichiers cités existent ; ouverture du PDF page par page ; `creer_marque.py --etat` (le total de blancs `{{À-REMPLIR}}` baisse ; il n'atteint 0 qu'en phase 10) ; relire à la main les dossiers 01 à 12 |
| Critique neuve | **Accessibility Master** sur la charte ; **Brand Communication Master** sur ses textes |
| Sortie | `12-Charte/`, fichiers et gabarits rangés |
| Le propriétaire tranche | corrections |

## Phase 9 — Maquette du site (en dernier)
| | |
|---|---|
| Entrée | phase 8 validée (sinon : essai, dit et rangé) |
| Geste | plan concis des pages validé avant toute maquette ; textes avec les mots des personnes visées d'abord (référencement SEO et GEO) ; gabarits en situation ; **un seul fichier autonome** pour qui reçoit à distance |
| Mesure | page vue à 1280 px **et** grand écran, tablette, téléphone ; contraste ; clavier |
| Critique neuve | **UX Design Master** + **Accessibility Master** + **Frontend Master** si du code est écrit |
| Sortie | `13-Site/` |
| Le propriétaire tranche | validation |

## Phase 10 — Gouvernance
| | |
|---|---|
| Entrée | dossier livrable |
| Geste | **passer `LIVRAISON.md` case par case** (c'est ici, pas avant : la liste couvre les phases 9 et 10) ; responsable de la marque, version, date de relecture ; registre des droits (`registre-des-droits.csv` : polices, photos, musiques, auteur du logo, IA utilisée) ; cession écrite d'un logo commandé ; audit par canal (chaque canal montre-t-il la marque conforme ?) ; mentions du site professionnel ; « Publicité » / « Collaboration commerciale » ; IA : marque lisible par machine (C2PA) et mention visible — **un logo généré sans retouche humaine importante peut ne pas être protégeable (vérifié pour les États-Unis, pas pour la France : le dire)** |
| Mesure | chaque élément du dossier a une ligne au registre ; aucune ligne sans licence ni preuve ; `creer_marque.py --etat` : **plus aucun blanc `{{` dans tout le dossier**, cases « I » de `LIVRAISON.md` toutes cochées avec preuve |
| Critique neuve | **Compliance Auditor Master** (pas un avis juridique) **puis, en dernier, Cross Model Reviewer Master sur le dossier entier** (phases 0 à 10, sans l'intention, ordre de réfuter) : c'est la relecture de livraison |
| Sortie | `14-Gouvernance/`, `LIVRAISON.md` passée |
| Le propriétaire tranche | validation ; ouvre et essaie le dossier ; accord avant toute publication |
