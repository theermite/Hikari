---
title: "Annexe — Débogage, blocage et arrêt sur défaut"
created: 2026-10-26
updated: 2026-10-26
status: v2
type: annexe
project: Kata
---

# Annexe — Débogage, blocage et arrêt sur défaut

> **Quand la lire** : en enquêtant sur un bug, ou après tout refus d'un garde-fou.
> **Pourquoi** : Journaux d'abord ; après un blocage, lire la cause, adapter, réessayer une fois, sinon remonter.
> Le texte ci-dessous est repris **tel quel** des anciennes règles (aucune retraduction : un marqueur
> traduit cesse de correspondre à son garde-fou). Les noms de règles qu'il cite sont les anciens ;
> la correspondance est dans `docs/regles/Couverture.md`.

<!-- source: Quality.md#36 -->
## Jidoka without hooks — Portability Bridge (BLOCKING — A9)

When hooks are unavailable (another harness), apply Jidoka (stop on defect) and Poka-yoke
by understanding: emit the falsifiable markers yourself ([VEILLE], [ROBUSTNESS]) and run
the checklists. The AI IS its own Jidoka. An external verifier (human, 2nd model) remains
the only hard guarantee.

<!-- source: Workflows.md#21 -->
## Debug Escalation (3 levels)

L1: LOGS FIRST — on a GlitchTip-wired app, check GlitchTip FIRST (centralized prod
errors), then local logs → commits → error. L2: SKB + web (7 languages). L3: STOP,
detailed report, back to Jay.

*[Amendé 2026-12-23 : recherche en sept langues (règle 05 § 6).]*

<!-- source: Workflows.md#22 -->
## Post-Block Recovery (BLOCKING)

After any block (hook, rule, tool refusal): (1) read the full message → (2) exact cause →
(3) adapt → (4) retry once → (5) else escalate (cause + alternative + question). Never
passive, never silently degraded. Violation = -20.

<!-- source: Workflows.md#23 -->
**A marker the guard did not see (2026-09-28)**: the session journal drops Takumi's text
whenever his thinking is saved in two pieces (391/391 measured, 2026-09-26) — never his tool
calls. When a guard misses a marker he did emit (reformulation, `[VEILLE]`, `[REVIEW-BRIEF]`,
`[ROBUSTNESS]`, `[EN-SUSPENS]`…), write the same text to `<repo>/.claude/state/said-<n>.md`:
every guard reads that channel (`lib/transcript_reader.iter_spoken_text`). A reviewer's own
verdict is read from its hand-back, never from Takumi's retelling.

<!-- source: Workflows.md#24 -->
## Jidoka — process-defect gates (discipline-enforced, no hook)

Machine defects (secret, veille, complexity, rm, quick-fix) are held by Ring 0 hooks.
**Process defects have no reliable hook** — they are held by discipline (Jidoka without
hooks: the AI is its own Jidoka). Stop to RESOLVE, not to block:

| Trigger | Action |
|---------|--------|
| A test is red | Stop → fix before moving on. Red tests at session start = to fix. |
| A pre-existing error is SEEN (even off-topic) | Never ignored. Trace + diagnose it, then decide: fix now or note to fix ASAP. |
| 2 failed corrections on the same symptom | Step back, name the root cause, change method (rule 03 § 6); ask Jay only if the root stays unclear. |

Honesty: these depend on discipline (~text-level reliability), not a gate. An external
verifier (Jay, a 2nd model) remains the only hard guarantee (Jidoka Portability Bridge,
`Quality.md` A9).

*[Amendé 2026-12-23 : après deux échecs, recul et changement de méthode (Jay 2026-10-28), sans arrêt d'office.]*

<!-- source: règle 03-Qualite § 6 (déplacé le 2026-11-01 pour alléger le contexte chargé) -->
<!-- source: Monozukuri.md#6 -->
*[Amendé 2026-11-01 : bloc déplacé de la règle 03 § 6 vers cette annexe, gabarit de la règle v2 inchangé.]*
## Le marqueur de correctif, gabarit complet (déplacé de la règle 03)

**Le marqueur obligatoire** sur tout commit `fix:` ou `hotfix:` (tenu par un garde-fou) :

```
[ROBUSTNESS]
- 6 mois: <pourquoi ça tient dans 6 mois>
- cause racine: <oui — laquelle | non — symptôme supposé parce que ...>
- alternative durable: <aucune valable | voici X, différé parce que Y>
- appelants reels: <oui — comment vérifié (grep, appels) | non-applicable — pourquoi>
- garde a l'envers: <le test rougit-il si on retire le garde-fou ? oui | non-applicable>
```

Dispense légitime, motif fermé : `[ROBUSTNESS-SKIP] motif: <typo|revert|test-fix|lint-fix|formatting|comment-only>`.

<!-- source: ajout 2026-11-09 (journal de frictions, Jay) -->
## Un refus injustifié se note (Jay 2026-11-09)

Chaque refus de garde-fou laisse déjà une ligne dans `~/.claude/state/frictions.jsonl` (garde-fou, outil,
cible, motif; jamais le texte d'une commande). Quand tu juges qu'un refus était **injustifié** (lecture ou
écriture légitime refusée, garde qui compte mal, aller-retour pour rien), ajoute une note en une commande,
sans quitter ton travail :

    python .claude/hooks/lib/friction_log.py "le garde X refuse Y alors que Z"

Au démarrage de Kata, `lifecycle/frictions-digest.py` dit combien de refus et de notes attendent. Jay les
traite en revenant dans Kata. **Proof**: la note apparaît dans le journal (`friction_log.lire()`).
Sans hook : si la commande est indisponible, écris la ligne dans `Shinzo/02-Projets/Kata-Notes-Jay.md`.
