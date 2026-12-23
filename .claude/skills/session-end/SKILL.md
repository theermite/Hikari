---
name: session-end
description: End dev session. Full test suite, session report, Shinzo sync, docs update, scoring, save report.
model: sonnet
---

# /session-end — Close Dev Session

> **Annexes à lire** (`.claude/rules-ondemand/`, un garde-fou bloque l'écriture sinon) : `Notation`, `Reprise-Et-Contexte` et `Verite-Detail` (avant d'écrire le rapport — le garde-fou les exige).

Execute these steps IN ORDER. Gate 8 must pass.

## Steps

0. **PROJECT TYPE DETECTION**: Check for the presence of AT LEAST ONE of these files at the repo root: `package.json`, `pyproject.toml`, `mix.exs`, `pytest.ini`, `Cargo.toml`, `go.mod`, `Makefile`, `docker-compose.yml`, `pom.xml`, `build.gradle` (`mix.exs` and `pytest.ini` added 2026-12-22: Elixir projects and Kata itself were classed « non-code » and their tests skipped). If **NONE** found → activate **LITE_MODE**. LITE_MODE affects steps 1 and 6 (marked below).

1. **TESTS** *(SKIP in LITE_MODE — note "N/A — non-code project" in report)*: Run full test suite. Record pass/fail counts.
2. **REPORT**: Generate session report containing:
   - Work done (features completed, bugs fixed)
   - Tests: passed / failed / new tests written (or "N/A — non-code project" in LITE_MODE)
   - Errors encountered → **root cause (5 whys)** → correction applied
   - Decisions made
   - **Trace du conseil (BLOCKING, hook-enforced)** — `[CHALLENGE] <what was contradicted,
     and what came of it>` OR `[NO-CHALLENGE] motif: <aucune-decision-structurante |
     chemin-unique-impose | contradiction-portee-par-jay | session-de-correction-dirigee>`.
     The report cannot be written without one of the two. The reason is a signal to count,
     never an escape hatch. See `.claude/rules/04-Verite.md` — Active Technical Challenge.
   - **Reproches de livraison** — every complaint Jay made about the OUTPUT itself
     (unreadable, too dense, too technical, too much), his words verbatim + the cause found
     + what changed. −10 Value each. None this session → write « aucun ». See
     `.claude/rules-ondemand/Notation.md` — Scoring V2.
   - **Points de décision** — pour chaque décision structurante : retenu · écarté · preuve (doctrine § 2). Inverser une décision exige une preuve nouvelle, écrite.
   - **Règles posées** — toute règle, annexe, garde-fou ou compétence créé ou modifié, nommé, avec ce qu'il fait, pourquoi, et ce que Jay a décidé (`.claude/rules/01-Lecture.md` § 5). Aucune règle posée → « aucune ».
   - **Fils ouverts** — un `[EN-SUSPENS] <le fil>` par fil laissé ouvert, un `[RESOLU] <le fil>` par fil clos (`.claude/rules-ondemand/Reprise-Et-Contexte.md`).
   - **Leçon(s)** — the transferable lesson(s) from this session (复盘 grammar: Objectif → Processus → Résultat → Analyse 5-pourquoi → Leçon)
   - Pending items for next session
   - Context status: which gauge thresholds were crossed (price note 400 000, quality alert 600 000, warm resume 700 000 — `hooks/lifecycle/context-gauge.py`)? Was a handoff brief written? Note any context degradation detected.
   - Objective metrics: include unpushed commits, TODO/FIXME added, veille markers — read `.claude/state/last-session-metrics.md` (auto-written by `session-end-metrics.py` hook) or compute via `git log origin/main..HEAD` + `git diff origin/main..HEAD`.
3. **SHINZO SYNC**: Update only the files touched by this session — not all project files:
   - `[SHINZO]/02-Projets/[current-project].md` — always (merge decisions, bugs, next steps)
   - `[SHINZO]/02-Projets/_Cross-Project.md` — only if decisions impact multiple projects
   - `[SHINZO]/02-Projets/Contenu.md` — only if visibility candidates identified (step 8)
   - **`[SHINZO]`** = `D:/30-Dev-Projects/Shinzo` (local) · `~/Shinzo` (VPS).
   - **DO NOT read or write all project files.** Only touch files where you have changes to write.
   - **After writing**: stage **only the files this session wrote**, by explicit path (`git add -- <path> <path>`) — never `git add -A`, `git add .`, or a whole directory. Another session may be writing Shinzo at the same time; a broad stage carries its work away under your commit message (observed 2026-08-10). Then commit + push. **Proof**: `git show --name-only HEAD` lists only paths this session wrote. (Memory files under `05-Memoire/` need nothing — the memory hook commits each one on its own, scoped to its path.)
4. **TRIM CHECK**: Verify each updated `[SHINZO]/02-Projets/[project].md` stays under **~5 KB / ~150 lines** (mesure du 2026-11-03 : 37 fiches sur 78 dépassent, la plus lue à chaque départ, celle de Kata, fait 25 Ko ; la limite n'est tenue par aucun code). If over, apply the 4 trimming rules before saving:
   1. Session reports → max 1-liner in project file (`| date | scope | score |`). Full detail stays in `docs/Sessions/`.
   2. Superseded decisions → remove from file. Git history preserves them. Keep only ACTIVE decisions.
   3. Resolved bugs → remove or keep as 1-liner max (`- ~~Bug X~~ done date`).
   4. Out-of-scope sections → move to the correct project file.
5. **DOCS UPDATE**: Ensure CDC and PET reflect current state. Update if changed. (There is no per-project Blueprint document any more.)
6. **PENDING**: List remaining items explicitly.
7. **SCORING V2**: Score three dimensions independently, then compute weighted total:
   - **Value (40%)**: Did the session produce something deployable, publishable, or usable?
   - **Reliability (30%)**: How clean was execution? Rework count, regressions, corrections needed.
   - **Process (30%)**: Were methodology gates respected? (Shinzo sync, TDG, atomic commits, reformulation)
   - **Formula**: `Score = (Value × 0.4) + (Reliability × 0.3) + (Process × 0.3)`. Verify with arithmetic: e.g., V=85, R=80, P=90 → (85×0.4)+(80×0.3)+(90×0.3) = 34+24+27 = **85** (not an average).
   - In LITE_MODE, do NOT penalize absence of tests in Process dimension.
   - Human Quality Gates compliance: if public-facing features were built, note whether the 5 gates were verified (Cognitive Load, Sensory Comfort, Error Resilience, Adaptation, Dignity).
8. **VISIBILITY CHECK**: Evaluate if this session produced something shareable. For each candidate, append a ready-to-publish entry to `[SHINZO]/02-Projets/Contenu.md` under the "Idées / candidates" section (one bullet per idea with title + format + status). `Contenu.md` fait environ 450 Ko : n'en lis pas le contenu entier, ajoute la ligne avec un `Edit` ciblé ou une insertion. Options: mini-repo (reusable standalone solution), article (educational, common problem solved), PR/contribution (fix or improvement to an existing open-source project). If nothing qualifies, document "nothing shareable this session" in the report.
9. **SAVE**: Store report in `docs/Sessions/Session-YYYY-MM-DD-NNN.md`.

## Rules

- **Targeted writes, not bulk updates** — only write to project files where this session produced changes. No reading/updating files you didn't touch.
- Gate 8: Shinzo synced (+ committed/pushed), report written, docs updated, visibility check done.
- Session report serves as comparison point for next session.
- Next `/session-start` reads these reports.
- Never end a session with uncommitted work (atomic commit check).
- If a hook, tool, or system rule blocks any of these steps: apply the Post-Block Recovery Protocol (`.claude/rules/01-Lecture.md`). Never stay passive.

See `.claude/rules/02-Parcours.md` § 6 (a report is a trace, not a closure: only Jay decides a session is over) and `.claude/rules/03-Qualite.md` § 7 (the six end-of-session questions).
