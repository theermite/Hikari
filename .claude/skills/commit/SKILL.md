---
name: commit
description: Pre-commit review + CDC alignment + atomic check + stage + commit + push.
model: sonnet
---

# /commit — Commit Changes

> **Annexes à lire** (`.claude/rules-ondemand/`, un garde-fou bloque l'écriture sinon) : `Conventions-Et-Pile` (git, commits atomiques, Co-Authored-By).

Execute these steps IN ORDER. Gate 4 must pass.

## Steps

1. **NOTES CHECK**: Verify Shinzo `02-Projets/[project].md` is synced with current decisions.
2. **QUALITY**: Review the diff against the maintainability thresholds (`.claude/rules/03-Qualite.md` § 4). From six files up, the reminder names the independent reviewer.
   > 🧭 **Agents convoqués** : **Cross Model Reviewer Master** (gros commit, six fichiers ou plus) — il revele, il ne repare jamais en silence.
   - Apply 4-level Risk Classification: Critical (95%), Sensitive (90%), Standard (80%), Tooling (60%) — verify coverage meets the threshold for the module being committed.
   - Empty tests (zero assertions) = BLOCKING. Do not commit test files with empty test bodies.
   - If committing tests for critical paths: verify Anti-Circular Layer 1 applied (PBT or mutation testing, not just unit tests written by the same session).
3. **CDC ALIGN**: Verify changes match the CDC scope.
4. **ATOMIC CHECK**: Is this a single logical change? If not, split into multiple commits.
5. **STAGE**: Stage specific files (`git add file1 file2`). Never `git add .` blindly.
6. **COMMIT**: Conventional commit message with Co-Authored-By.
7. **PUSH**: Immediate. Commit = commit + push. Non-negotiable.

## Rules

- Gate 4: Quality check passed, lint zero, no secrets, atomic change.
- No secrets in staged files (hook-enforced).
- No console.log in production code (hook warns).
- Backup tag every 3-4 commits.

Voir `.claude/rules/02-Parcours.md` § 3 (portes qualité) et `.claude/rules/03-Qualite.md` § 6 (marqueur des correctifs).

## End of the brick — the three proofs (recette)

Never declare work finished on "tests pass". The three proofs are **written before coding** and
checked at the end:

| Proof | The question | Who judges |
|---|---|---|
| **Visible** | does it look like the mockup, on screen? | Jay |
| **Proven** | which command, and which output, prove it works? | the independent review |
| **Experienced** | does it hold live, end to end? | Takumi, who tries it himself (trial account, browser, edge cases) — Jay 2026-12-22 |

A brick without these three has a stop, not an end.
Source: `docs/Doctrine-2026-10-25.md` § 3.
