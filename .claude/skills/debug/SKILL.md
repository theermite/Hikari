---
name: debug
description: Bug investigation. LOGS FIRST. L1 local, L2 SKB+web 7 languages, L3 report to Jay.
model: sonnet
---

# /debug — Investigate and Fix a Bug

> **Annexes à lire** (`.claude/rules-ondemand/`, un garde-fou bloque l'écriture sinon) : `Debug-Et-Blocage` (journaux d'abord, escalade en trois niveaux, reprise après un refus d'un garde-fou).

LOGS FIRST. Always. No exceptions. No hypothesizing before reading logs.

## Level 1: Local

> 🧭 **Agents convoqués** : **Debug Investigator Master** — LOGS D ABORD, aucune hypothese avant la preuve.


1. Read logs / error output.
2. Check recent commits (`git log --oneline -10`).
3. Follow: error message → most likely location. No circular searching.
4. Isolate the cause. Check the module's **risk classification** (Critical/Sensitive/Standard/Tooling) — this determines fix rigor.
5. Fix, write test, verify. **The 8 automatic quality gates apply to the fix** (see `.claude/rules/02-Parcours.md`):
   - Critical path fix: defensive assertions (>= 2), PII detection on outputs, anti-circular Layer 1 (PBT if validation logic)
   - All fixes: test must cover the exact failure mode, zero lint errors, security scan if auth/data touched

## Level 2: Expanded (if L1 fails)

> 🧭 **Agents convoqués** : **Debug Investigator Master** — le journal d'abord, la base de savoir (Eichi, lue directement) avant le web.


1. Search SKB (Shinkofa Knowledge Base) for known patterns.
2. Web research in 7 languages (EN, FR, ZH, JA, KO, DE, RU).
3. Try fix, verify with tests.

## Level 3: Escalation to Jay (if L2 fails)

1. **STOP.** Do not keep trying.
2. Generate detailed report: what failed, what was tried, what was searched, what sources were consulted.
3. Present options to Jay for brainstorming.
4. Jay decides direction.

## Convocation par la matiere (BLOCKING)

Avant d ecrire dans un fichier, regarder ce qu il EST. La matiere designe son expert —
aucune commande ne peut le prevoir, seul le fichier touche le sait.

| Ce que tu touches | Expert convoque |
|---|---|
| `.ex` · `.exs` · `mix.exs` · routes et controleurs serveur, schemas d API | **Backend API Master** |
| `.tsx` · `.jsx` · composants d interface · ecrans mobiles, PWA · traductions · configuration de construction | **Frontend Master** |
| migrations, schemas, requetes SQL / Ecto | **Database Master** |
| Stripe, paiement · bloc `unsafe` Rust · authentification · manifestes de dependances (failles, licences) | **Security Master** |
| `Dockerfile` · `compose` · `nginx` · CI · bureau · video · RAG | Takumi lui-meme (parc reduit le 2026-12-09 : fiches archivees dans `.claude/agents-archive/`, a relire quand le sujet est central) |

**Convoquer n est pas obligatoire a chaque fichier** — une correction d une ligne dans un
fichier Elixir n appelle pas l expert Elixir. Le declencheur est la DECISION : nouvelle
structure, choix d architecture, code sur un chemin Critical, ou blocage de plus de deux
tentatives. Dans ces cas, ne pas convoquer est un defaut, pas une economie.

**Sans convocation** : ecrire pourquoi dans le rapport, une ligne. « Aucun expert convoque —
correction triviale » est une reponse valable. Le silence, non.
Tableau complet et raison d etre : `docs/Routage-Experts.md`.

## Rules

- After 2 failed corrections on the same issue: step back, name the root cause, change method (rule 03 § 6).
- Gate 7 applies: every diagnostic verified via external source, not assumption.
- Never present uncertainty as fact. If unsure, say so.

Voir `.claude/rules/03-Qualite.md` § 8 (l'erreur est une donnée) et l'annexe `.claude/rules-ondemand/Debug-Et-Blocage.md`.
