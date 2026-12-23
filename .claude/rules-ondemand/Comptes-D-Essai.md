---
title: "Annexe — Comptes d'essai : tester une plateforme avec connexion sans Jay"
created: 2026-12-19
updated: 2026-12-19
status: v1
type: annexe
project: Kata
---

# Annexe — Comptes d'essai

> **Quand la lire** : avant de tester, de filmer, de capturer ou de prouver « éprouvé » sur une plateforme qui a une connexion ; avant d'écrire un rapport de séance qui porte la preuve « éprouvé » (garde-fou `quality/compte-essai-check.py`).
> **Pourquoi** : Jay a décidé le 2026-11-19 (carte de la méthode, « Le compte d'essai » et « Les personas ») que les séances testent elles-mêmes, avec un compte d'essai, sans qu'il se connecte. Le principe n'avait jamais été branché dans les règles (constat du 2026-12-19) : les séances l'ignoraient et redemandaient à Jay de se connecter.
> Texte neuf, écrit ici : il ne reprend pas une ancienne règle.

## 1. La décision

**Le pilote de projet crée un compte d'essai sur chaque plateforme, avec des droits qu'il peut changer. Les séances testent elles-mêmes avec lui, avec le web, sans que Jay se connecte.** (Jay, 2026-11-19.)

Ce que ça change : une preuve « éprouvé » sur une plateforme avec connexion se joue avec ce compte, pas avec le compte de Jay, et pas en lui demandant de saisir quoi que ce soit.

## 2. Qui fait quoi

| Qui | Fait | Ne fait jamais |
|---|---|---|
| **Le pilote de projet** | crée le compte sur la plateforme elle-même ; dépose son mot de passe au coffre ; l'inscrit au registre ; règle ses droits | demander à Jay de créer ou de saisir |
| **Takumi (la séance)** | lit la consigne (`compte_essai.py consigne <projet>`), lit le secret au coffre pour l'injecter au bon endroit, teste | toucher un mot de passe : le recopier, le taper à la main, l'écrire dans un fichier, un rapport ou le chat |
| **Jay** | décide l'accord d'intrusion en production (§ 5) ; le reste n'est pas à lui | se connecter, créer le compte |

Le script `scripts/compte_essai.py` tient le registre (hors dépôts : `~/.shinkofa/comptes-essai.json`, ou la variable `SHINKOFA_COMPTES_ESSAI`). Il ne garde qu'une **référence** au coffre (`vault:...`) : une valeur y est refusée. Il ne crée aucun compte sur une plateforme et ne touche aucun mot de passe.

```
python scripts/compte_essai.py declarer <projet> <essai|production> <identifiant> <vault:reference>
python scripts/compte_essai.py voir <projet>
python scripts/compte_essai.py consigne <projet>
python scripts/compte_essai.py droits <projet> <lecture|utilisateur|admin>
python scripts/compte_essai.py retirer <projet>
```

L'identifiant commence par `essai` ou `test` : jamais l'adresse d'une vraie personne. Droits : `lecture`, `utilisateur`, `admin` ; le pilote peut les changer.

## 3. Les limites du compte (tenues par le code, pas par la bonne volonté)

1. **Environnement d'essai d'abord** ; à défaut, la production avec **ce compte seul**.
2. Le compte ne voit et ne touche que **ses propres données**, jamais celles d'un autre utilisateur.
3. Il est **exclu des statistiques**.
4. Les gestes qui sortent (paiement réel, courriel, publication) passent par **le mode d'essai du fournisseur**, sinon ils ne sont pas testés.
5. Une **intrusion en production** (test qui peut casser quelque chose) demande l'accord de Jay : § 5.
6. Ce qui n'est pas prévu est refusé : `compte_essai.peut()` répond non à tout geste inconnu.

## 4. La recette locale (la plus courante : filmer et prouver sans la production)

> Reprise de la mémoire du 2026-12-19 (`comptes-d-essai-locaux-recette-pour-filmer-les-applications`), sans aucune valeur secrète. Elle vaut pour Kakusei, Boken, Shizen et le site shinkofa.com ; les valeurs exactes se lisent dans la mémoire et le coffre, jamais ici.

- **Serveur de comptes local** : le conteneur de développement du serveur de comptes, dans le Docker de la distribution Ubuntu de WSL (toujours borné par `timeout`), port 8002. La limite de connexion (5 par 15 minutes et par adresse, en mémoire) se remet à zéro par un redémarrage du conteneur. Garder un seul jeton en cache.
- **Créer le compte** par `/v1/account/register`, puis passer `email_verified` à vrai dans la base de développement du serveur de comptes.
- **Chaque application demande son client** dans la table `oauth_clients` (identifiant, secret haché en Argon2 pour un client confidentiel, adresses de retour, portées) : un client public pour Boken, l'identifiant lu dans l'URL d'autorisation pour Kakusei, des clients confidentiels pour Shizen et le site.
- **Émetteur (`iss`)** : les jetons locaux portent l'adresse de la production ; Boken et l'API Shizen la comparent à leur adresse locale et refusent (`invalid_issuer`). Réglage temporaire d'une ligne, à remettre à l'identique après.
- **Kakusei** : le dossier racine (pas la refonte), serveur de développement, base Prisma. **Shizen** : API Phoenix locale, avec l'émetteur SSO pointé sur le serveur de comptes local (sinon elle vise la production). **Site** : drapeau de compte v1 et variables du site.
- **Consentement et connexion** : finir le flux par l'API (`GET` puis `POST /v1/oauth/authorize` avec `approve` et `scopes`), pas en tapant dans la page de connexion.
- **Nettoyage** : les serveurs de développement écrivent des fichiers (`AGENTS.md`) et un badge « N » : nettoyer après, masquer à la capture.

Ce compte local n'a rien à faire dans le registre de production : il vit le temps de la séance. Il justifie `[COMPTE-ESSAI-SKIP] motif: local-sans-compte` quand on n'affirme rien sur la plateforme en ligne.

## 5. Quand on passe par l'arrêt « intrusion en production »

Tester en production avec le compte d'essai, **pour le parcours normal** (se connecter, naviguer, créer ses propres données), n'est pas un arrêt : le compte est fait pour ça.

C'est un arrêt (n° 2 du mandat, acte irréversible ou sortant) quand le test **peut casser quelque chose** : forcer une erreur, saturer, toucher à des droits d'administration, jouer un geste destructif. Dans ce cas : s'arrêter, nommer le geste et sa conséquence, attendre l'accord de Jay. Son accord se consigne (`compte_essai.py` retient « de qui, quand » dans `accord_intrusion`). Sans accord : motif `intrusion-production-non-accordee`.

## 6. Les personas

Un persona est un compte d'essai qui **joue un profil** : un utilisateur type de la plateforme, avec ses données de départ et ses droits. Un projet peut en avoir plusieurs (un par profil à couvrir : nouveau venu, utilisateur régulier, administrateur) ; chacun est un compte d'essai ordinaire au registre, sous son propre nom.

**Le persona de Jay sur une plateforme privée** : quand la plateforme est faite pour lui (Hibiki, Uneru, outils personnels), le persona reproduit son usage réel : son profil, ses gestes, sa façon de s'en servir, avec des **données d'essai** et jamais ses vraies données ni son compte.

**Limite honnête, à écrire telle quelle dans le rapport** : un persona qui joue le parcours prouve que le parcours **tient pour ce profil simulé**. « A passé la simulation » n'est pas « validé par des utilisateurs réels » : seul un usage réel par de vraies personnes (et, pour les plateformes de Jay, par Jay lui-même, étape 6 du parcours) fait exister l'outil. Ne jamais écrire « validé » sur la foi d'un persona.

## 7. Le garde-fou, et ses limites

**La marque.** Quand la preuve « éprouvé » est **faite** sur une plateforme avec connexion, la séance le dit avec la marque suivante, comme pour `[VEILLE]` et `[AUDIT]` (seule sur sa ligne, ou dans une cellule de tableau, après une case cochée ou une étiquette ; jamais en code en ligne ni en gabarit) :

```
[EPROUVE] fait par <qui> le <AAAA-MM-JJ>
```

`hooks/quality/compte-essai-check.py` (PreToolUse sur un rapport de séance) **avertit seulement sur cette marque** (refus avant le 2026-12-23), sur un projet **avec connexion**, tant qu'il n'y a ni (1) un compte d'essai actif au registre pour ce projet, ni (2) la sortie écrite sur une ligne à elle :

```
[COMPTE-ESSAI-SKIP] motif: <pas-de-connexion | local-sans-compte | non-eprouve | intrusion-production-non-accordee>
```

Liste fermée. `non-eprouve` : la preuve n'est pas faite, et le rapport le dit. Le plan d'une preuve (« Éprouvé : Jay l'essaie sur téléphone », écrit avant de coder, comme la méthode l'exige) n'est **jamais** bloqué.

**Pourquoi une marque et pas la lecture de la ligne « Éprouvé »** : le plan de la preuve et son résultat portent la même étiquette, et aucune lecture de l'étiquette ne les sépare. Cinq relectures indépendantes ont rendu FAIL, toutes sur cette famille (deviner la preuve dans du texte libre) : formes imaginées, préfixes de mots, symboles, tableaux, plans pris pour des résultats. La moitié des refus au rejeu sur les 5 864 rapports réels étaient faux. La méthode a donc changé (décision du 2026-12-19, accord du pilote) : la séance **pose** la marque quand elle affirme, et le code la lit sans rien deviner. Un test rejoue les 5 864 rapports réels : aucun ne porte la marque, donc l'avertissement n'en vise aucun.

**L'avertissement** (jamais un refus) : une ligne qui s'ouvre par l'étiquette « Éprouvé » (ou « Testé en conditions réelles »), sans la marque, sans compte déclaré et sans sortie écrite, sur un projet avec connexion, fait afficher le message qui nomme la marque exacte à poser, s'il s'agit bien de la preuve faite. Si c'est le plan, l'avis s'ignore. Cette lecture de l'étiquette est tolérante aux décors (puce, numéro, tableau, gras, emoji) et reconnaît quelques formes fermées de « non fait » ; elle peut se tromper dans les deux sens, c'est pour cela qu'elle n'agit plus que par avertissement.

**Comment il juge la connexion (Tests-Et-Mesures, « mesurer une chose, pas un mot »)** : une dépendance d'authentification **déclarée** dans un manifeste (`package.json`, `mix.exs`, `requirements*.txt`, `pyproject.toml`, `build.gradle`) ou le **nom** d'une variable d'authentification qui ouvre une ligne d'un `.env.example` (jamais sa valeur), à la racine ou jusqu'à deux niveaux plus bas ; ou un compte déjà inscrit au registre. Les noms viennent des vrais dépôts (`jose`, `joken`, `shinkofa_auth_*`, `PyJWT`, `argon2`, `bcryptjs`, `appauth`).

**Limites écrites** :
1. **Une séance qui affirme « éprouvé » en prose, sans la marque, n'est pas refusée : elle est avertie** (si la ligne est étiquetée) ou passe (si c'est une phrase). La marque est ce qui rend la preuve vérifiable ; `/dev`, `/deploy` et cette annexe demandent de la poser, la relecture indépendante vérifie qu'elle l'est.
2. Une connexion écrite à la main, sans bibliothèque ni variable d'authentification connues, n'est pas vue (Kanee-N-Beauty : accès par Telegram et jeton, au 2026-12-19) : la sortie `pas-de-connexion` reste la parole de la séance. Les projets Rust (`Cargo.toml`) ne sont pas lus. Les listes de noms viennent du terrain mesuré et se complètent quand un projet y échappe.
3. Le registre dit qu'un compte **existe**, pas qu'il **marche**. Absent ou illisible = « aucun compte déclaré », jamais un plantage ; le nom du projet s'y compare sans tenir compte de la casse.
4. Un commentaire en fin de ligne d'un `mix.exs` peut faire lire une dépendance qui n'en est pas une.
5. Un rapport écrit par `Bash` (redirection) n'est pas jugé : le garde-fou est branché sur Write, Edit et MultiEdit.
6. Un `> [COMPTE-ESSAI-SKIP]` cité, ou le gabarit à un seul choix recopié, est accepté comme sortie : il faut un geste volontaire.
7. Une marque **recopiée comme exemple avec une vraie date**, hors code en ligne et hors bloc de code (une phrase qui dit « n'écris pas [EPROUVE] fait par X le 2026-01-01 »), reçoit un avertissement à tort : la sortie `[COMPTE-ESSAI-SKIP]` ou un exemple en bloc de code la lève. Aucune lecture de la prose ne sépare un exemple d'une preuve, c'est la cause des cinq FAIL.
9. Deux défauts mineurs relevés par la 8e relecture (PASS), jamais vus dans les 5 864 rapports réels : la sortie entre accents graves est lue dans une cellule de tableau, pas en ligne seule ; une marque en exemple après un accent grave et une espace, ou dans un commentaire HTML, est lue comme une vraie. L'ordre « fait par … le … » est imposé : `[EPROUVE] le 2026-12-19 par Takumi` n'est pas lu. (Corrigés ensuite : le point ou la virgule final du motif, et une ligne d'accents graves en ligne prise pour un bloc.) Un motif entre parenthèses (`motif: (non-eprouve)`) est refusé : écris-le seul.
8. L'avis n'est donné qu'à la première écriture d'une ligne « Éprouvé » : tant que le rapport sur le disque la porte déjà, il ne revient pas. Un rapport réécrit en entier après avoir perdu la ligne le redonne.

## 8. Dans le parcours

- `/session-start` : dire si le projet a une connexion et si son compte d'essai est déclaré.
- `/dev` : avant de prouver, **vérifier ou créer** le compte d'essai du projet (voir `compte_essai.py voir`), le pilote le crée s'il manque.
- `/deploy` : le test de fumée et la preuve « éprouvé » après mise en ligne se jouent avec ce compte.

**Sans hook** : si le garde-fou n'est pas encore propagé dans un projet, la discipline reste la même : le rapport nomme le compte utilisé (son identifiant, jamais son secret) ou la sortie écrite.
