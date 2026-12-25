---
title: "Annexe — Mise en service : test de fumée complet"
created: 2026-10-26
updated: 2026-12-25
status: v2
type: annexe
project: Kata
---

# Annexe — Mise en service : test de fumée complet

> **Quand la lire** : avant et après toute mise en ligne.
> **Pourquoi** : Un contrôle de santé qui répond 200 ne prouve rien sur les dépendances : on sonde le parcours critique de bout en bout.
> Le texte ci-dessous est repris **tel quel** des anciennes règles (aucune retraduction : un marqueur
> traduit cesse de correspondre à son garde-fou). Les noms de règles qu'il cite sont les anciens ;
> la correspondance est dans `docs/regles/Couverture.md`.

<!-- source: Workflows.md#25 -->
## Post-Deploy Smoke Test (BLOCKING on live apps)

Within 5 min: auth (protected endpoint without token → 401/403, with → 200) · API
connections (health-check each downstream) · GlitchTip (test error surfaces + zero
post-deploy spike) · critical paths · reverse proxy (no 502/504) · stale storage
regression · session-lifetime regression (cookie Max-Age / refresh TTL) · end-to-end
inter-service connectivity. Anti-pattern: a `/health` returning 200 proves nothing about
downstreams — probe the critical path end-to-end (N/N reachable). Failure → immediate
rollback/hotfix. **Fix = Deploy**: a fix is done only when deployed AND verified.

**Live check before saying « online » (Jay 2026-10-30)**: after a deploy, and before telling Jay a site is
online, run `web_check` (shinkofa-web) on the public URL and one critical path, and quote the output. Without
shinkofa-web loaded: `curl -fsS -o /dev/null -w "%{http_code}"` on the URL and on that path. « Online » means
reachable AND working: a page that answers but errors on its critical path is not online. *Held by code since 2026-11-02: `deploy/smoke-test-required.py` counts a `web_check` / headless-browser call as the check
(not only `curl`), and `quality/online-claim-check.py` (Stop) refuses once per turn the sentence « it is online » while a
deploy of the session has had no check since.*
*[Amendé 2026-10-30 : contrôle en ligne avant de dire « en ligne » ajouté (décision de Jay). Amendé 2026-11-02 : le garde existe (la phrase « tenu par discipline » est remplacée).]*

<!-- source: ajout 2026-12-25 (carte de la méthode, rouages 4 et 6) -->
## Avant de mettre en ligne (Jay 2026-11-19)

- **CI du serveur rouge = pas de mise en ligne**, quand le dépôt en a une. Sans elle, les tests locaux et le test de fumée
  tiennent lieu de preuve, et le compte rendu le dit. Preuve : la conclusion lue du dernier passage, sur le commit livré.
- **Une migration qui change des données réelles est un arrêt** (acte irréversible), sauf si une sauvegarde restaurée sur
  une copie et un retour arrière joué prouvent qu'elle se défait. Lister le contenu d'une sauvegarde ne suffit pas.
- **Le retour arrière est prévu, jamais présenté** : aucune commande de retour n'est montrée à Jay. Si le test de fumée
  échoue, on revient seul à la version vérifiée et on le lui dit en langage simple.
- **Le registre des ports et de l'infrastructure** est écrit par le pilote de Shinkofa-Infra ; les autres le lui demandent,
  dans le même geste que la mise en ligne.
