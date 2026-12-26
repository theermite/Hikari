---
title: "Annexe — Le socle minimal d'un projet"
created: 2026-10-26
updated: 2026-12-25
status: v2
type: annexe
project: Kata
---

# Annexe — Le socle minimal d'un projet

> **Quand la lire** : au début de tout projet ou plateforme : cahier des charges, plan, maquette, échafaudage.
> **Pourquoi** : Une plateforme démarrée sans cette liste oublie le retour en haut de page, les thèmes, l'affichage adaptatif. Chaque ligne de la liste se PRINTE dans le cahier des charges (§ 3bis) avec un état.
> Le texte ci-dessous est repris **tel quel** des anciennes règles (aucune retraduction : un marqueur
> traduit cesse de correspondre à son garde-fou). Les noms de règles qu'il cite sont les anciens ;
> la correspondance est dans `docs/regles/Couverture.md`.

<!-- source: Quality.md#12 -->
## 5 Human Quality Gates (BLOCKING on public platforms)

Cognitive Load (≤5 decision points / task) · Sensory Comfort (prefers-reduced-motion
100%) · Error Resilience (auto-save forms >3 fields) · Adaptation (preferences persisted
between sessions) · Dignity (0 datum without UX impact + 0 dark pattern + 0 condescending
tone). Detail → `08-Ecriture.md` § 6 and annexe `Interface`.
*[Amendé 2026-12-22 : « Detail → Dignity.md » renvoyait à une règle qui n'existe plus ; le renvoi pointe sa destination actuelle.]*

<!-- source: Quality.md#37 -->
## Universal Project Checklist

Every project from day 1: dark/light/high-contrast themes · prefers-reduced-motion ·
mobile-first 375px+ responsive · trilingual FR/EN/ES · reveal password · back-to-top ·
error boundaries · loading skeletons · touch ≥44×44px · Feedback Widget · GlitchTip wired
· morphic (theme+motion+font) · adaptive onboarding (sensory choice BEFORE identity) · user guide (tutorial + contextual help).

*[Amendé 2026-12-25 : le mode d'emploi entre au socle. Décision de Jay (carte de la méthode, 2026-11-18) : « une
application sans mode d'emploi est une grave erreur », même pour une application faite pour lui.]*

<!-- source: ajout 2026-12-25 (carte de la méthode) -->
## Les droits du projet (carte de la méthode, Jay 2026-11-19)

À l'ouverture d'un projet, `.claude/droits.json` dit quels accès ses séances peuvent utiliser (serveur, paiement, courriel, diffusion,
domaines, Telegram, Twitch). Takumi écrit le brouillon, **Jay le valide**, le code refuse ensuite ce qui est fermé. Forme et limites :
`hooks/lib/droits.py`. Sans fichier, rien n'est refusé ; un brouillon non validé avertit seulement.
