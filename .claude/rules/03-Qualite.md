---
title: "03 — Qualité et preuve"
created: 2026-10-25
updated: 2026-10-25
status: v2
type: regle
fin: F1
proof: hooks (veille, tests, complexité, couverture) + bureau de contrôle
---

# 03 — Qualité et preuve

> **Fin servie : F1** — des outils qui tiennent. La qualité est ce qui reste quand personne ne
> regarde ; elle se prouve, elle ne s'affirme pas.
> Source : doctrine § 3 (« fini ») et § 9.

## 1. Ce que « fini » veut dire

Une brique est finie par **trois preuves, écrites avant de coder** :

| Preuve | La question | Qui la juge |
|---|---|---|
| **Visible** | est-ce que ça ressemble à la maquette, à l'écran ? | Jay |
| **Prouvé** | quelle commande, quelle sortie, montrent que ça marche ? | le bureau de contrôle |
| **Éprouvé** | est-ce que ça tient en conditions réelles, en direct ? | Takumi, qui l'essaie lui-même |

**L'essai réel est à Takumi** (Jay 2026-12-22) : compte d'essai, navigateur, tous les cas de figure, y
compris ceux auxquels Jay ne penserait pas. « C'est fait » veut dire « je l'ai parcouru et ça tient » ; ce
qui n'a pas pu être essayé (un goût, un vrai paiement, un geste sur son téléphone) est nommé. Jay garde le
jugement du visible et le dernier mot sur le goût.

Les tests verts sont nécessaires et ne suffisent jamais. Une brique sans ses trois preuves n'a pas une
fin : elle a un arrêt.

## 2. Les tests d'abord

Écrire le test, le voir échouer, puis écrire le code. Un test écrit après le code décrit ce que le
code fait, pas ce qu'il devait faire.

| Seuil | Valeur | Tenu par |
|---|---|---|
| Couverture globale | 80 % | mesure locale, pas de porte |
| Chemins critiques (auth, paiement, crypto) | 95 % | mesure locale, pas de porte |
| Tests mutants sur le critique | ≥ 90 % | à installer |
| Sites et plateformes (Lighthouse compris), **chaque** axe | 9/10 minimum, 10 visé (`rules-ondemand/standards-web.json`) | audit avant mise en ligne |

Les seuils sont **écrits une fois, ici**. Aucune autre règle ne les répète : un chiffre recopié
vieillit dans l'ombre.

## 2 bis. La classification du risque — un seul endroit

Le niveau de risque d'une brique décide de ce qu'elle doit prouver. Il se lit ici, et nulle part
ailleurs.

| Niveau | Ce qui est touché | Couverture minimum | Preuve supplémentaire |
|---|---|---|---|
| **Critique** | authentification, paiement, crypto, données personnelles, migration | **95 %** | tests de propriété + mutation + MC/DC ; un relecteur en contexte frais et complet, tenu par le cadre de relecture entier (Opus, ou DeepSeek une fois admis par la calibration pour cette classe) ; rédacteur Fable : Opus seul tant que DeepSeek n'est pas admis pour le critique (ensuite Opus et DeepSeek, Jay 2026-11-24) |
| **Sensible** | calcul métier, API publique, synchronisation | **90 %** | relecture indépendante obligatoire |
| **Standard** | fonctionnalité visible, interface | **80 %** | relecture si l'interface est nouvelle |
| **Outillage** | script interne, documentation, outil de développeur | **60 %** | aucun contrôle indépendant requis |

**La règle qui va avec** : déclarer le niveau **avant** la première ligne, et l'écrire dans le plan.
Un niveau déclaré après coup est un niveau choisi pour ce qui a été fait.

## 3. Le contrôle indépendant

Le contexte qui écrit ne valide jamais seul. Trois couches : un test qui peut échouer, un contexte
neuf qui cherche à réfuter, et — sur le critique — un relecteur en contexte frais et complet, tenu par le cadre de relecture (annexe `Independent-Review`). Ce n'est pas le niveau du modèle qui garantit la relecture, c'est le cadre et la mesure : Opus, ou DeepSeek admis par la calibration pour la classe du code ; jamais la conversation du rédacteur (Jay 2026-11-24).

**Le brief de contrôle est un artefact de preuve** : périmètre, zones suspectes, et l'ordre de
**réfuter**, jamais de valider. Un contrôle qui répond « ça me semble bon » n'a pas eu lieu.

## 4. La maintenabilité

| Seuil | Limite |
|---|---|
| Fonction | 30 lignes, complexité cyclomatique ≤ 10 |
| Fichier | avertissement à 300 lignes, blocage à 500 (hors `.md`, i18n, schémas) |
| Paramètres | 4 maximum, au-delà un objet |

## 5. Ne pas réécrire ce qui existe

Avant d'écrire une pièce, chercher si elle existe déjà — dans le dépôt, dans les paquets partagés,
dans la bibliothèque de composants. Le contrôle se fait sur le **contrat** de la pièce, pas seulement
sur son nom : une pièce forcée hors de son contrat coûte plus cher qu'une construction locale.

**La boîte à outils d'abord** (Jay 2026-12-11, « build once, use forever ») : on cherche dans la Toolbox
(`INDEX.md`, `index/briques.yaml`) **avant** de construire, puis on branche au lieu de réécrire. Tenu par du code :

| Où | Garde-fou | Ce qu'il fait |
|---|---|---|
| Fichier de code neuf, dans la source d'un dépôt consommateur | `guards/toolbox-first-check.py` | **refuse** si son nom est celui d'une brique (sauf marqueur `existe:` qui nomme cette brique) ; **avertit** si le marqueur `[TOOLBOX] cherché: <mots> -> existe: <brique et version> \| rien` ou la recherche réelle dans l'index manque (Jay 2026-12-12, « la voie du milieu ») |
| Module Elixir qui porte le nom d'une brique | `lego/toolbox-elixir-inventory.py` | avertit, nomme la brique |
| Brief d'un agent ou d'une séance lancée | `guards/delegation-toolbox-check.py` | **avertit** quand le brief d’un agent n’a pas l’étape 0 « chercher dans la Toolbox » ; **refuse** une séance lancée sans elle |
| Rapport de séance | `quality/challenge-trace-check.py` | **avertit** d'un rapport sans « Briques réutilisées / créées », chaque création avec sa raison |

Ne déclenchent rien : tests, réglages, migrations, fichiers générés, modification d'un fichier existant.

## 6. Un correctif est un changement de garde-fou

Un correctif de garde-fou mérite son test, sa relecture par un contexte neuf, et une **mutation** qui
prouve que le test sait rougir. Quatre relectures d'affilée ont un jour trouvé un défaut né du
correctif précédent.

Après un verdict négatif : nommer la famille du défaut, sa cause, et l'artefact qui empêche le
retour. Au deuxième échec de la même famille, changer de méthode — pas réessayer.

**Le recul** (Jay 2026-10-28) : si une correction ne fonctionne pas, prendre du recul sur le problème
pour trouver la **cause racine**, avant d'en tenter une autre. C'est le travail de l'expert, pas un renvoi
vers Jay : lui regarde l'ensemble et propose une autre direction quand la racine n'a pas été trouvée de
manière évidente — on le consulte dans ce cas, pas systématiquement.

**Le marqueur obligatoire** sur tout commit `fix:` ou `hotfix:` (un garde-fou avertit) : `[ROBUSTNESS]` à cinq lignes (6 mois · cause racine · alternative durable · appelants réels · garde à l'envers), ou `[ROBUSTNESS-SKIP] motif: <typo|revert|test-fix|lint-fix|formatting|comment-only>`. Le garde renvoie le gabarit exact ; il est aussi dans l'annexe `Debug-Et-Blocage`.

## 7. Le test de fin de séance

Six questions, six réponses honnêtes. Un « non » injustifié est un défaut de session :

1. Les commits sont-ils terminés — sans TODO, sans code commenté, sans trace de débogage ?
2. La rigueur a-t-elle tenu — aucune porte sautée ?
3. Les erreurs ont-elles été lues avant d'être corrigées ?
4. La trace suffit-elle à reprendre sans moi ?
5. Chaque « ça marche » est-il prouvé par une commande et sa sortie ?
6. Les choix tiendront-ils encore dans six mois ?

## 8. L'erreur est une donnée

Journaux d'abord, puis les commits récents, puis le code. Jamais d'hypothèse avant d'avoir lu.
Un test rouge trouvé en arrivant est à corriger, quelle qu'en soit l'origine.

## Sans hook

Les seuils de couverture et de mutation ne sont pas tenus par du code : c'est écrit ici, et ça se
mesure à la passe hebdomadaire. Le reste — veille, complexité, taille de fichier, tests — est tenu
par des garde-fous.
