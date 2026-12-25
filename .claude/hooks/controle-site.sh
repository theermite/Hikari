#!/bin/sh
# Site check, run by a project's own deploy script (annex Standards-Sites). One line in that script, after its `cd`
# to the root of the project and after the code is fetched, before anything is built or shipped:
#   sh .claude/hooks/controle-site.sh <host-of-the-site> || exit 1
# The line names the site: run from another project, the check refuses instead of judging that other project.
# Exit 0: the site holds its audit, or the check only warns (urgent fix declared, calibration period, dated
# exemption, site already online with a plan). Anything else refuses.
# CDPATH emptied: with it set, `cd` prints the folder and the path below would hold two lines.
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd) || exit 1
py=""
for candidate in python3 python; do
  # On Windows `python3` can be a shop stub, on Ubuntu `python` does not exist: the one that really runs is taken.
  if "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
    py=$candidate
    break
  fi
done
if [ -z "$py" ]; then
  echo "BLOCKED: contrôle du site impossible — aucun Python 3.9 ou plus sur cette machine." >&2
  exit 2
fi
exec "$py" "$here/lib/site_audit.py" "$@"
