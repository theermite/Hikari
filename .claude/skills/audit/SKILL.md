---
name: audit
description: Project audit. Blueprint scoring (>=95%), veille, quality, security, performance, accessibility, visibility, docs, plan.
model: sonnet
---

# /audit — Audit a Project

> **Annexes à lire** (`.claude/rules-ondemand/`, un garde-fou bloque l'écriture sinon) : `Socle-Minimal` (l'écart du projet au socle) · `Tests-Et-Mesures` · `Interface` (accessibilité, performance, dignité) · `Conduite` (rattrapage QE V2 d'un projet existant).

Modes: `--audit` (diagnostic only), default (audit + plan), `--fix` (audit + auto-apply simple fixes), `--visibility` (magnetic visibility audit).

**Read `.claude/rules-ondemand/5S.md` in full before scoring.** It is a reading grid (Seiri/
Seiton/Seiso/Seiketsu/Shitsuke), not a 7th gate on top of the steps below — use it to frame
what the other steps already find, never to add a new blocking check.

## Steps

1. **BLUEPRINT SCORE**: Check items / applicable items from matching Blueprints. Minimum 95%.
2. **3-LAYER ALIGNMENT**: Does this project serve L3 (Shinkofa vision — individuality, adaptation, invisible quality)? Is L2 (presentation/visibility) addressed? Is L1 (next action) clear? Consult SKB MasterPlan for alignment.
3. **VEILLE**: State-of-art freshness (< 14 days). Verify dependency versions via npm/pypi/web. **CRITICAL**: Also verify that quality standards (WCAG, OWASP, CWV criteria), best practices, and architecture patterns referenced in this audit are current — training data is months stale.
4. **QUALITY**: All BLOCKING gates from `.claude/rules/03-Qualite.md` verified. Verify current testing framework recommendations via web. Audit Quality Pyramid V2 compliance: are L0-L2 (technical) gates met? For public platforms: are L3-L5 (human) gates addressed? Verify Anti-Circular Testing: on critical paths, is PBT used? Is mutation testing configured? Are there `__holdout__/` tests? Check Risk Classification: are modules classified (Critical/Sensitive/Standard/Tooling)? Is coverage aligned with classification? Check 5 Test Reliability Metrics: empty tests (0), trivial tests (<10%), mock:assert ratio (<3:1), type coverage (100% new code). **Enriched gates check**: verify FMEA exists for Critical modules (Gate 1), bidirectional traceability present (Gate 3), defensive assertions >= 2 per critical function (Gate 4). See `.claude/rules/03-Qualite.md`.

   > 🧭 **Agents convoqués** : **Test Auditor Master** — il cherche les trous, pas la couverture affichee
5. **SECURITY**: OWASP scan, dependencies, secrets, headers. CSP tested against features. Verify current OWASP Top 10 list via web (it changes). Security IS quality (D6) — verify security is treated as integral to quality, not a separate process. **PII detection** (Gate 7 enrichment): verify automated PII scanning is configured on API responses, logs, and error messages.

   > 🧭 **Agents convoqués** : **Security Master** — OWASP, secrets, en-tetes, chaine d approvisionnement
6. **PERFORMANCE**: Core Web Vitals targets. Verify current Google thresholds via web (they evolve).

   > 🧭 **Agents convoqués** : **Frontend Master** (performance reprise le 2026-12-09) — les seuils sont declares bloquants, quelqu un doit les tenir
7. **ACCESSIBILITY**: axe-core, WCAG compliance. Verify current WCAG version and criteria via web.

   > 🧭 **Agents convoqués** : **Accessibility Master** — WCAG est le plancher, pas le plafond
8. **HUMAN QUALITY** (public platforms only): Verify 5 Human Quality Gates: Cognitive Load (≤ 5 decision points per common task), Sensory Comfort (`prefers-reduced-motion` 100%), Error Resilience (auto-save on forms > 3 fields), Adaptation (preference persistence), Dignity (0 dark patterns / condescension / data without visible UX impact — see `.claude/rules/08-Ecriture.md`). Verify **Feedback Widget** is present, functional, 2 clicks max (D25 — BLOCKING on public platforms). Reference: `.claude/rules/08-Ecriture.md`.
9. **VISIBILITY**: SEO meta, structured data, GEO signals (if public-facing).
10. **DOCS CHECK**: Blueprint, CDC, PET match current reality. Verify **deviations** from Universal Project Checklist are documented with justification. **QE V2 retroactive** (per `.claude/rules/03-Qualite.md`): cross-check artefacts against QE V2 standards — signal gaps for pre-4.0.0 projects.

   > 🧭 **Agents convoqués** : **Compliance Auditor Master** — RGPD, echeances UE, inventaire des composants
11. **FRICTION DES GARDE-FOUS**: run `python .claude/hooks/lifecycle/hook-blocks-report.py` and quote its output. It reads the per-session journal and names which guard fires most, and which re-fires inside one session — the strongest journal-only signal of a false positive. **Why this step exists**: the journal was written for months and read by nobody; a meter no one opens measures nothing (mesuré 2026-09-07). A guard that fires constantly gets bypassed before it gets fixed. Honest limit, written in the tool itself: repetition is a proxy for friction, never proof.
12. **PLAN**: Generate structured execution plan for fixes with priorities.

## Visibility Audit Mode (`--visibility`)

When invoked with `--visibility`, run an extended visibility-specific audit:

| Check | What to verify |
|-------|---------------|
| **Big 5 Content** | Does the platform answer: pricing/costs, problems/downsides, comparisons, reviews, best-of? (They Ask You Answer method) |
| **SEO Foundation** | Meta tags, sitemap.xml, robots.txt, semantic HTML, internal linking, page speed |
| **GEO (AI Optimization)** | Structured data (Schema.org JSON-LD), E-E-A-T signals, citability formatting, entity clarity |
| **Email Capture** | Lead magnet present? Signup form on key pages? Automated nurture sequence? |
| **UX/Presentation** | Does the presentation sell the product? First impression, hero section, clear value proposition, CTA |
| **Projector Alignment** | Does the platform attract by invitation? No aggressive popups, no dark patterns, quality speaks for itself |
| **Content Freshness** | Last update date? Content < 3 months old? Active blog/articles? |
| **Cross-Platform** | Links to all active platforms? Solo.to linked? Social proof visible? |
| **Auto-Pipeline** | Is content auto-distributed to LinkedIn/Discord/Telegram/Dev.to/etc.? Video pipeline active? |
| **Mobile** | **Frontend Master** (mobile repris le 2026-12-09) |

Output: scored checklist + prioritized action plan for magnetic visibility improvements.

## Finding ID System

Every finding gets a **domain prefix + sequential number** for commit-level traceability:

| Prefix | Domain | Example |
|--------|--------|---------|
| S | Stability (threading, resource leaks, shutdown, error handling) | S1, S2... |
| X | Security (network, crypto, input validation, secrets) | X1, X2... |
| A | Architecture (modularity, God Objects, circular imports, coupling) | A1, A2... |
| T | Tests (coverage gaps, empty tests, mock quality, flaky tests) | T1, T2... |
| L | Low severity (cleanup, best practices, cosmetic) | L1, L2... |
| P | Performance (CWV, bundle size, DB queries, caching) | P1, P2... |
| V | Visibility (SEO, GEO, structured data, content gaps) | V1, V2... |

**Usage**:
- Audit output lists findings as `[S3] Race condition in WebSocket handler`
- Commits reference finding ID: `fix(ws): add connection lock (S3)`
- Remediation plan maps sprints to finding groups
- Searchable in git history: `git log --grep="S3"`

## Remediation Order

Findings are prioritized by **logical dependency + user impact**, not audit weights:

```
1. STABILITY first  — can't fix anything if the app crashes
2. SECURITY second  — can't trust results if data is compromised
3. ARCHITECTURE     — can't maintain code if structure is broken
4. TESTS            — can't verify fixes without reliable tests
5. PERFORMANCE      — optimize only what's stable and secure
6. QUALITY/LOW      — cleanup after foundations are solid
```

**Why this order?**
- Dependency chain: can't write reliable tests if threading is broken
- Risk mitigation: a crash destroys user trust faster than tech debt
- Psychology: fixing CRITICAL bugs builds confidence; fixing lint feels like busywork

## Rules

- Gate 7: Every finding verified via external source.
- Score < 95% → correction plan required. No audit accepted below 95%.
- Consult SKB BEFORE web research for patterns and known issues.
- Visibility audit: verify current SEO/GEO best practices via web before scoring.
- Every finding MUST have a Finding ID. No untracked findings.
- Remediation plan MUST follow the dependency order above. Justify any deviation.

Voir `.claude/rules/03-Qualite.md` (seuils, risques) et `.claude/rules/02-Parcours.md` § 3.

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
