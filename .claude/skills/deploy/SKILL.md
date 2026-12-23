---
name: deploy
description: Production deployment. Zero-error tolerance. CDC check, veille, security, build, backup, deploy, health, smoke tests, log.
model: sonnet
---

# /deploy — Deploy to Production

> **Annexes à lire** (`.claude/rules-ondemand/`, un garde-fou bloque l'écriture sinon) : `Mise-En-Service` (test de fumée complet, retour arrière) · `Confidentialite-Detail` si la mise en ligne envoie vers l'extérieur.

Execute these steps IN ORDER. Zero-error tolerance. Every step must PASS with evidence before proceeding to the next. Fix = Deploy.

**Before step 1**: Read `.claude/rules-ondemand/Independent-Review.md` in full — a deploy is one of the trigger classes that rule gates (fresh-context review, THREE markers in order: `[REVIEW-BRIEF]` before launching the reviewer, then `[REVIEW] par <relecteur> le <YYYY-MM-DD> sur <empreinte> — verdict:` naming the commit read, or `[REVIEW-SKIP] motif: <enum> sur <empreinte>`). It is not auto-loaded at session start; this is where it applies.

## Pre-Flight (BLOCKING — before ANY step)

Before starting, verify:

```bash
# 1. Git is clean (no uncommitted changes)
git status --porcelain
# Must output NOTHING. If output → commit or stash first.

# 2. On correct branch (main or release branch)
git branch --show-current
# Must be main, release/*, or hotfix/*

# 3. All tests pass
# (project-specific: npm test, pytest, etc.)

# 4. Docker daemon is running
docker info > /dev/null 2>&1 && echo "OK" || echo "DOCKER NOT RUNNING"

# 5. Registry drift check (infra-affecting deploys: containers, ports, domains, nginx)
python ~/apps/Shinkofa-Infra/registry/scripts/check-drift.py
# Exit 0 = registry matches VPS. Exit 1 = drift → resolve (update registry/ YAML) BEFORE deploy.
# Skip ONLY for pure code deploys that touch no container/port/domain.
```

If ANY pre-flight fails → STOP. Do not proceed. Fix the issue first.

## Steps

1. **CDC CHECK**: Deployment matches CDC scope. Read `docs/CDC.md` and verify the feature/fix being deployed is within scope.

2. **VEILLE**: Verify no breaking changes in dependencies. **CRITICAL**: Before building, verify dependency versions are real and current via web. A phantom version in package.json = failed build = failed deploy. If deploying RAG-powered features: verify `/pre-rag-audit` result is < 30 days old (check `docs/Pre-RAG-Audit-*.md`). If absent or stale → run `/pre-rag-audit` first.

   > 🧭 **Agents convoqués** : **Veille Master** · **Security Master** (failles des dependances) — une version fantome casse la construction

3. **SECURITY**: Full scan. Verify CSP/headers don't break features. No critical/high CVEs.

   > 🧭 **Agents convoqués** : **Security Master** — zero faille critique avant mise en ligne
   ```bash
   # Python
   pip-audit || echo "FAIL"
   # Node
   npm audit --audit-level=high || echo "FAIL"
   ```

4. **BUILD** (BLOCKING — must succeed with zero errors):

   > Takumi prouve chaque etape lui-meme, jamais « ca devrait marcher »
   ```bash
   # Docker build with no cache after any fix
   docker compose build --no-cache <service>
   # Exit code MUST be 0. Any warning about deprecated features → document but proceed.
   # Any error → STOP.
   ```

5. **BACKUP** (BLOCKING — no backup = no deploy):
   ```bash
   # Database backup
   docker exec <pg-container> pg_dump -U postgres --no-owner --no-acl <db> | gzip > ~/backups/<project>-$(date +%Y%m%d-%H%M%S).sql.gz
   # Verify backup — a file that exists is not a backup that restores (audit 2026-12-22):
   B=$(ls -t ~/backups/<project>-*.sql.gz | head -1)
   gzip -t "$B" && echo "archive entiere"                       # the archive is complete (a cut dump fails here)
   gunzip -c "$B" | tail -5 | grep -q "PostgreSQL database dump complete" && echo "dump termine"   # pg_dump reached its end
   gunzip -c "$B" | grep -c "^COPY "                            # number of tables carried: must match the previous backup's order of size
   ```
   All three must hold. An empty database, a cut pipe or a wrong container name all leave a non-empty file.

6. **DEPLOY**:
   ```bash
   # Stop old container, start new one
   docker compose up -d <service>
   # Wait for container to be healthy
   docker compose ps <service>
   # Status must show "healthy" or "running"
   # Check logs for startup errors
   docker compose logs --tail=50 <service> | grep -i "error\|fatal\|exception"
   # Must output NOTHING critical
   ```

7. **HEALTH CHECK** (BLOCKING):
   ```bash
   # Verify endpoints respond
   curl -sf http://localhost:<port>/health && echo "OK" || echo "HEALTH FAIL"
   # For each critical endpoint:
   curl -sf -o /dev/null -w "%{http_code}" http://localhost:<port>/api/v1/<endpoint>
   # Must return 200/201/204
   ```

8. **SMOKE TESTS** (BLOCKING):

   > 🔑 **Compte d'essai** (platform with a login — annexe `Comptes-D-Essai`): verify or create the project's trial account BEFORE the smoke tests (`python scripts/compte_essai.py voir <projet>`), and play the login journey with it, never with Jay's account. Pushing a real test into production beyond the normal journey is an « intrusion » : Jay's agreement first. When the proof is done, write `[EPROUVE] fait par <qui> le <AAAA-MM-JJ>` on a line of its own in the report.

   > Takumi verifie que la supervision recoit vraiment
   - Critical user paths verified (login, core features, payment if applicable)
   - On public platforms: verify Human Quality Gates post-deploy (Cognitive Load, Sensory Comfort, Error Resilience, Adaptation, Dignity)
   - Feedback Widget visible and functional (D25)
   ```bash
   # Check for new errors in last 2 minutes of logs
   docker compose logs --since=2m <service> | grep -ci "error\|exception"
   # Must be 0 or only expected/handled errors
   ```

9. **DEPLOY LOG**: Record deployment in session report and `[SHINZO]/02-Projets/[project].md`. Commit + push Shinzo.

## Rollback Protocol

If ANY post-deploy check fails (steps 7-8):

```bash
# 1. Immediate rollback
docker compose stop <service>
# 2. Restore previous image
docker compose up -d <service>  # (previous image if tagged)
# 3. Verify rollback
curl -sf http://localhost:<port>/health && echo "ROLLBACK OK" || echo "ROLLBACK FAILED — ESCALATE"
```

**Rolling back the CODE is Takumi's act. Restoring the DATABASE is a stop of the mandate** (stop 2: irreversible —
audit 2026-12-22). Loading the backup over production erases everything users wrote since the backup, and nothing
brings it back. Never run it on your own. If the previous image cannot run on the current data (a migration already
applied), stop and tell Jay, on a line that opens with `[ARRET] sortant :`, what would be lost (since which hour),
and offer every way out: restore the backup · write the reverse migration · repair forward. He decides.

If rollback fails → **ESCALATE TO JAY IMMEDIATELY**.

## Rules

- Gate 5: Tests pass, security clean, Blueprint score >= 95%. Coverage must meet Risk Classification thresholds: Critical 95%, Sensitive 90%, Standard 80%, Tooling 60%.
- Gate 6: Health check passed, monitoring active, smoke tests green.
- Fix = Deploy: "done" means deployed AND verified. Non-negotiable.
- Always backup before deploy. No exceptions.
- **Zero silent failures**: every command must have its output checked. No `|| true`. No swallowed errors.
- **Evidence over assertion**: paste the actual command output as proof. Never say "it should work."

Voir `.claude/rules/02-Parcours.md` § 3 et § 4 (portes, mise en service) et l'annexe `.claude/rules-ondemand/Mise-En-Service.md`.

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
