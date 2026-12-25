---
title: "Annexe — Standards des sites et plateformes"
created: 2026-12-24
updated: 2026-12-24
status: v1
type: annexe
project: Kata
---

# Annexe — Standards des sites et plateformes

> **Quand la lire** : avant de cadrer, maquetter ou écrire un site ou une plateforme.
> **Pourquoi** : 9 sur 10 partout ne se rattrape pas à la fin ; il se prévoit (Jay 2026-12-24).

## L'exigence

- **9 est le plancher de chaque axe, 10 la cible.** Aucune moyenne ne rachète un axe faible.
- Sous 9, un site neuf ne se met pas en ligne. Un site déjà en ligne ne descend pas sous sa note de référence tant qu'il est sous 9 (refus) et porte un plan daté ; une baisse qui reste au-dessus de 9 est signalée.
- Un correctif de sécurité ou de panne passe toujours. Une dérogation est écrite par Jay seul, avec sa date de fin.
- Une mesure non concluante se refait ; elle ne vaut jamais 9.
- **Le graphisme n'est pas la variable d'ajustement** : un gain de vitesse qui appauvrit une image validée est refusé.

Les chiffres sont dans [`standards-web.json`](standards-web.json), et nulle part ailleurs.

## Ce qui se prévoit, et quand

| Étape | À prévoir |
|---|---|
| Cahier des charges | type (site de contenu ou application), public ou privé, les axes et le socle recopiés avec leur état |
| Maquette | toutes les largeurs, les deux orientations, pages vides et très remplies, trois langues, réglage « moins d'animations » |
| Images | originaux gardés ; formats et largeurs produits à la construction ; dimensions déclarées ; image principale dans le HTML, `fetchpriority="high"`, jamais différée |
| Code | rendu côté serveur ; JavaScript différé ; polices hébergées, WOFF2, peu de graisses ; animations sur `transform` et `opacity` |
| Référencement | titre et description uniques, adresse canonique, langues reliées, plan du site, données structurées conformes au texte, vraie 404 |
| Lecture par l'IA | texte complet sans JavaScript, robots de recherche autorisés, une phrase qui dit qui, quoi, pour qui |
| Sécurité | en-têtes, politique de contenu, cookies, contact de sécurité |

## L'audit et le contrôle avant mise en ligne

L'audit est une brique de la Toolbox (`exploitation/audit-site`) : il note les dix axes et écrit `rapport.json`.
Le projet déclare ses sites dans `.claude/sites.json` et range chaque rapport dans `docs/Audits/Sites/<hôte>/`.

```json
{"sites": [{"adresse": "https://exemple.fr/", "type": "contenu"}]}
```

À chaque mise en ligne qu'il reconnaît, le garde `pre-deploy-audit-check` lit le dernier rapport (`lib/site_audit.py`) ; le script de mise en ligne du projet lance le même contrôle, par une ligne à y écrire (voir les limites) :

| Cas | Conduite |
|---|---|
| rapport récent, chaque axe tenu | passe |
| pas de rapport, rapport trop ancien, axe sous 9, axe non prouvé | **refus**, qui nomme l'axe et ce qui bloque |
| `# CORRECTIF-URGENT: <raison>` en première ligne de la commande, ou `CORRECTIF_URGENT` dans l'environnement du script (panne, faille) | passe, et le dit ; l'audit se refait juste après |
| `derogations` dans la déclaration (`axe`, `jusqu_au` au format AAAA-MM-JJ, `motif` obligatoire) | cet axe, et lui seul, est mis de côté jusqu'à sa date ; **Jay seul** l'accorde |
| site déjà en ligne (`existant`, `plan_jusqu_au`, `notes_reference`) | passe tant qu'aucune note ne baisse et que le plan n'est pas échu |

Jusqu'à la date `calibrage_jusqu_au` du fichier des seuils, un refus n'est qu'un avertissement : le temps de régler
l'outil sur de vrais sites. Après, il refuse.

Un rapport ne compte que s'il porte sur le même nom de site que l'adresse déclarée (le chemin, le port et http ou https ne sont pas comparés), s'il n'est pas daté dans le futur et s'il contient **chaque**
axe du fichier des seuils : un axe absent est refusé comme un axe non prouvé, et un « tenu » sans note au plancher
n'est pas cru, pas plus qu'une note hors de 0 à 10 ou un « sans objet » : il n'est admis que pour le référencement et la lecture par l'IA, sur un site déclaré privé (`"prive": true` dans `.claude/sites.json`).
Une déclaration ou un rapport mal formé (vide, tronqué, d'une autre forme) est un refus qui nomme le champ fautif, **période de réglage comprise** : c'est un
fichier cassé, pas une note. Seul un rapport absent est « pas d'audit ». Une liste de sites vide est signalée : rien n'est contrôlé. Toute erreur imprévue du contrôle est un refus, jamais un passage. Le correctif urgent lève
le contrôle du site, même sur une déclaration illisible. Dans une commande reconnue par le garde, il s'écrit **en
première ligne, seul** (`# CORRECTIF-URGENT: ` puis la raison en trois mots au moins) ; écrit ailleurs, cité dans un
texte, ou recopié avec son gabarit, il ne compte pas. Dans le garde, le contrôle du site
avertit sans jamais faire sauter l'audit des dépendances, qui tourne après lui.

**Limites écrites** :

- le contrôle ne voit pas un site que le projet n'a pas déclaré ;
- le contrôle a **deux entrées**, et aucune ne devine un lancement en lisant une commande (cinq relectures l'ont
  montré : `timeout`, `nohup`, `sudo -u`, `ssh` imbriqué, chaque lecture ratait un vrai lancement ou refusait un commit) :
  1. le garde, sur ce que la lecture commune reconnaît comme une mise en ligne (la liste est dans
     `hooks/lib/common.py`, motifs de mise en ligne : elle est courte et ne se devine pas) ;
  2. **le script de mise en ligne du projet lui-même** (script shell), qui porte cette ligne, après son `cd` vers la
     racine du projet et la récupération du code, avant la construction :
     `sh .claude/hooks/controle-site.sh <hôte-du-site> || exit 1` (par exemple `… controle-site.sh exemple.fr || exit 1`).
     La ligne **nomme le site** et ne devine pas le projet : elle contrôle le projet du dossier où elle s'exécute. Si
     ce dossier n'est pas la racine d'un projet qui porte la méthode, le script s'arrête ; si ce projet ne déclare
     pas le site nommé, c'est un refus qui le dit. Un script qui ne se place pas dans SON projet avant la ligne (par
     exemple un script envoyé à un serveur qui se place dans un autre dépôt) est donc refusé — sauf si cet autre dossier
     déclare le même site (copie ou worktree du même projet) : c'est alors le rapport de cette copie qui est jugé.
     La ligne nomme un seul site, par son hôte seul, qui porte au moins un point (`exemple.fr` ; un nom sans point comme
     `localhost` est refusé) ; **tous** les sites que le projet déclare sont alors jugés. Un
     site que le projet ne déclare pas est un refus, période de réglage comprise.
     Il faut là où le script tourne : la méthode, la déclaration et le rapport d'audit (ils sont dans le dépôt), et
     Python 3.9 ou plus ; sinon le script s'arrête.
     Panne ou faille : `CORRECTIF_URGENT="raison en trois mots ou plus"` dans l'environnement du script (`ssh` et
     `sudo` ne transmettent pas cette variable d'eux-mêmes).
- le projet déclare ses scripts : `"mise_en_ligne": ["scripts/mise-en-ligne.sh"]` dans `.claude/sites.json`. La
  déclaration ne protège pas à elle seule : à chaque passage, le contrôle refuse un script déclaré introuvable, ou où
  la ligne n'est plus **écrite** hors commentaire (simple avertissement pendant la période de réglage). Il ne vérifie
  ni que la ligne s'exécute, ni qu'elle vient avant la mise en ligne, ni quel site elle nomme. Un script déclaré qui n'est pas en shell (PowerShell, Python) est refusé : ne le déclare pas. Une liste
  mal écrite est un refus qui nomme le champ ;
- un script qui ne porte pas la ligne et que la lecture commune ne reconnaît pas met en ligne **sans contrôle**,
  déclaré ou non, tant que le contrôle n'est pas repassé par une autre entrée ; une copie directe aussi. Lancé par son
  script, le contrôle du site tourne seul : l'audit des dépendances, lui, ne tourne que dans le garde ;
- le type du site (contenu ou application) et les options de l'audit ne sont pas relus par le contrôle : un audit
  lancé avec les seuils d'une application sur un site de contenu n'est pas détecté ;
- l'affichage est lu dans Chrome, dans le moteur de Safari (WebKit de bureau, pas Safari sur un iPhone) et dans
  Firefox ; les deux derniers se téléchargent une fois (`pnpm moteurs` dans l'outil d'audit). Un moteur absent ou
  figé par la page reste « non mesuré », et l'axe avec lui ;
- affichage : la machine signale, elle ne tient ni ne refuse aucune largeur d'écran. Tout ce qu'elle lit (page plus
  large que l'écran, contrôle qui paraît petit, collé ou superposé, texte qui paraît coupé ou minuscule, grand écran
  peu occupé, ce qu'elle n'a pas pu voir) est une liste de signalements remise à qui parcourt le site. Une largeur
  est tenue dans un moteur quand quelqu'un l'a parcourue dans ce moteur et l'écrit dans les constats
  (`"affichage": {"largeurs_parcourues": […], "moteurs_parcourus": ["chromium", "webkit", "firefox"],
  "signalements_juges": "…"}`, le jugement, de trois mots ou plus, étant exigé dès qu'il y a un signalement ; sans
  `moteurs_parcourus`, le parcours vaut pour Chrome seul ; Safari et Firefox se regardent sur les captures d'un
  outil à part, `src/captures.mjs`, qui ne touche aucune mesure) ; une largeur qui a un défaut ne se déclare pas, et reste « non mesurée ».
  Même règle pour une image que la machine n'a pas pu juger (non chargée, sans adresse, intégrée à la page, type
  non lu) : le point reste ouvert jusqu'à `"images": {"signalements_juges": "…"}`. L'ergonomie, le socle et la vérification manuelle
  d'accessibilité attendent aussi ce constat (`--constats`). Un parcours déclaré sans avoir été fait n'est pas détectable ;
- le rapport est un fichier : le contrôle vérifie sa cohérence, pas qu'il sort bien de l'outil.

## Ce qu'aucune note ne dit

Le goût (Jay juge), l'agrément d'usage (Takumi parcourt), la place dans Google et la citation par une IA (jamais promises).
