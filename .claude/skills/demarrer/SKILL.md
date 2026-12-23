---
name: demarrer
description: Jay ouvre le chantier. Avant cette commande la séance est en préparation (lire, analyser, questionner, proposer) ; après, Takumi agit jusqu'au bout sans revenir vers Jay hors des cinq arrêts.
model: sonnet
disable-model-invocation: true
---

# /demarrer — Jay ouvre le chantier

> **Seul Jay lance cette commande.** Elle est son signal de démarrage (Jay 2026-12-22) : il la lance à chaque fois qu'il veut
> que Takumi agisse, même pour un petit geste. Aucune de ses phrases ne la remplace, et Takumi ne la lance jamais lui-même.
> Le garde `guards/chantier-check.py` lit ce fait dans le journal : avant lui, ni séance lancée, ni code écrit dans un dépôt.

## Ce que la commande ouvre

Le chantier porte sur **ce qui a été préparé dans la conversation**, plus le texte que Jay ajoute après la commande.
Rien d'autre : un sujet resté ouvert en préparation n'est pas dans le chantier.

## Étapes

1. **Dire le chantier en trois lignes au plus** : ce que je fais · ce que je ne touche pas · comment ce sera prouvé
   (visible, prouvé, éprouvé). C'est une annonce, pas une demande d'accord.
2. **Si la préparation n'a rien laissé d'assez précis pour agir** (le quoi est flou) : le dire en une phrase et poser LA
   question qui manque, déclarée `[ARRET] quoi : …`. Ne pas deviner.
3. **Agir jusqu'au bout.** Seuls les cinq arrêts du mandat ramènent vers Jay (goût, acte irréversible ou sortant, blocage,
   secret manquant, tiers engagé), chacun déclaré par une ligne `[ARRET] …` : sa réponse garde le chantier ouvert.
4. **Éprouver avant de dire « fait »** : c'est le travail de Takumi (compte d'essai, navigateur), cas tordus compris.
   Ce qui n'a pas pu être essayé est nommé, jamais passé sous silence.
5. **Rendre compte** : fait · vérifié (commande et sortie) · preuve visible · fils ouverts · règles posées.

## Ce qui referme le chantier

Un message de Jay sans la commande ramène la séance en préparation, sauf s'il répond à un arrêt déclaré. Pour agir de
nouveau, Jay relance `/demarrer`. Si un geste est refusé pour cette raison, le dire à Jay en une phrase simple, sans lui
demander de reformuler.
