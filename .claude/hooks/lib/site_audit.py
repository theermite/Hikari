"""Site audit check — called by guards/pre-deploy-audit-check.py on a deploy (no hook of its own: the guard ceiling).

Jay 2026-12-24: every site or platform holds at least 9 out of 10 on every axis, « critère d'exigence absolu ».
Thresholds lived in rule texts and no gate read them. This check asks for the artefact: the report written by the
Toolbox audit (`exploitation/audit-site`) for each site the project declares in `.claude/sites.json`.

  recent report, every axis holds          -> pass
  no report, old report, axis under 9,
  axis not proven (non-mesure, non-concluant) -> block, naming the axis and what blocks it

Three written exits, each said out loud at every deploy: an urgent fix (`# CORRECTIF-URGENT: <reason>`, security or
outage, always passes) · a dated exemption set by Jay in the declaration · a site that was online before the rule,
with a dated plan and no note below its reference. Until `calibrage_jusqu_au` a refusal is a warning.

Two callers: the guard, on a deploy the shared reading recognises; and the project's own deploy script, which runs
this file after its `cd` to the project and before it builds (`main`, through `hooks/controle-site.sh`). A command line is never read to guess whether a script runs.

Unreadable data is never a crash (exit 1 blocks nothing): the shape is checked on the way in, and ANYTHING unexpected
inside the check is a refusal (two reviews in a row found a new way to crash an enumerated list of exceptions).

Limits, written: the check does not measure (a report can be stale by up to `validite_jours`) · it does not see a site
the project never declared · the exemption is a file entry, so who wrote it is read in the commit history, not here.
"""

from __future__ import annotations

import json
import math
import os
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from common import block, warn  # lib/ is on the path of every guard

STANDARDS = Path(__file__).resolve().parents[2] / "rules-ondemand" / "standards-web.json"
DECLARATION = Path(".claude") / "sites.json"
REPORTS = Path("docs") / "Audits" / "Sites"
UNPROVEN = ("non-mesure", "non-concluant")
# The marker is the FIRST line of the command, alone: nothing can be open there (no quote, no heredoc), so a marker
# quoted in a commit message or a note is never read as a declaration (fourth review, 2026-12-24). The reason is three
# words or more, and not the template copied as it stands.
_URGENT = re.compile(r"\A[ \t]*#[ \t]*CORRECTIF-URGENT:[ \t]*(?!<)\S+(?:[ \t]+\S+){2,}[ \t]*(?:\r?\n|\Z)")
RECOVERY = ("RECOVERY: lance l'audit (Toolbox, exploitation/audit-site : node src/audit.mjs <adresse> --sortie "
            "docs/Audits/Sites/<hôte>), corrige ce qu'il nomme, puis relance. Panne ou faille : mets en PREMIÈRE ligne "
            "de la commande, seule, `# CORRECTIF-URGENT: ` suivi de la raison en trois mots ou plus.")
CALL = "hooks/controle-site.sh"
# The line a deploy script carries, written AFTER its own `cd` to the root of the project. It NAMES the site it protects:
# nothing guesses which project is meant (two reviews in a row, 2026-12-24: `$0` and git found another project — a
# script sent through standard input, a relative launch after a `cd` — and the check of that other project let the
# deploy through). Run anywhere else, the project found does not declare that site: a refusal that says so.
WIRING_LINE = 'sh .claude/hooks/controle-site.sh <hôte-du-site> || exit 1'
WIRING = ("mets cette ligne dans le script, après son `cd` vers la racine du projet et la récupération du code, avant la "
          f"construction : {WIRING_LINE}")
URGENT_ENV = "CORRECTIF_URGENT"


def is_urgent(command: str) -> bool:
    return bool(_URGENT.match(command or ""))


def without_marker(command: str) -> str:
    """The command after its urgent marker: what follows (a `cd` to the project) is read as if the marker was not there."""
    return _URGENT.sub("", command or "", count=1)


class Malformed(ValueError):
    """A declaration or a report that cannot be read as what it should be. Always a refusal that names the field."""


def _hostname(address, what: str) -> str:
    """Host of an address, without « www. ». Python refuses some addresses outright (brackets, odd letters): named, not raised."""
    if not isinstance(address, str):
        raise Malformed(f"{what} : une adresse en texte attendue, lu {address!r}")
    try:
        host = urlsplit(address).hostname or ""
    except ValueError:
        raise Malformed(f"{what} : adresse illisible ({address!r})") from None
    if not host or host.startswith(".") or "/" in host or "\\" in host:
        raise Malformed(f"{what} : adresse sans hôte lisible ({address!r}), attendu https://hôte/")
    return host.removeprefix("www.")


def _number(value) -> float | None:
    """A note: a real number from 0 to 10. True, NaN, infinity, a text or 95 are not notes."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 10:
        return None
    return value


def _day(value, what: str) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise Malformed(f"{what} : date attendue au format AAAA-MM-JJ, lu {value!r}") from None


def _field(holder: dict, name: str, kind: type, default):
    """A field of the declaration with the shape it must have, or a refusal that names it."""
    value = holder.get(name, default)
    if not isinstance(value, kind):
        raise Malformed(f"{name} : {kind.__name__} attendu, lu {value!r}")
    return value


def read_report(root: Path, site) -> object | None:
    """Last report of the site; None when there is none. A report that is there and cannot be read is a broken file."""
    try:
        host = _hostname(site.get("adresse"), "adresse") if isinstance(site, dict) else ""
    except Malformed:
        return None  # the address is refused, by name, when the site is judged
    path = root / REPORTS / host / "rapport.json"
    if not path.exists():
        return None
    try:
        report = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError) as fault:
        raise Malformed(f"rapport d'audit illisible ({path.as_posix()}) : {type(fault).__name__}") from fault
    if not isinstance(report, dict):
        raise Malformed(f"rapport d'audit ({path.as_posix()}) : un objet attendu")
    return report


def _exempted(site: dict, axis: str, today: date) -> dict | None:
    """A live exemption for THIS axis. It needs an end date and a reason in words: Jay grants it, and says why."""
    for entry in _field(site, "derogations", list, []):
        if entry.get("axe") != axis:
            continue
        reason = entry.get("motif")
        if _day(entry.get("jusqu_au"), f"derogations ({axis}), jusqu_au") >= today and isinstance(reason, str) and reason.strip():
            return entry
    return None


def _failed(result: dict) -> list[str]:
    """Blocking checks of the axis that failed, by name."""
    checks = result.get("checks", [])
    if not isinstance(checks, list):
        raise Malformed(f"checks d'un axe du rapport : une liste attendue, lu {type(checks).__name__}")
    failed = [c for c in checks if isinstance(c, dict) and c.get("ok") is False and c.get("blocking")]
    return [f"{c.get('id', '?')} ({c['detail']})" if c.get("detail") else str(c.get("id", "?")) for c in failed]


def _blockers(result: dict) -> str:
    named = _failed(result)
    return f" — bloquant : {', '.join(named[:5])}" if named else ""


def _under_floor(site: dict, axis: str, result: dict, today: date) -> tuple[str, str]:
    """An axis under 9: tolerated only on a site already online, with a live plan and a note that did not drop."""
    note = _number(result.get("note"))
    reference = _number(_field(site, "notes_reference", dict, {}).get(axis))
    refusal = f"{axis} : {result.get('note')!r} sur 10, sous le plancher{_blockers(result)}"
    if site.get("existant") is not True or reference is None:
        return "block", refusal
    if note is None or note < reference:
        return "block", f"{axis} : {result.get('note')!r} sur 10, a baissé (référence {reference}){_blockers(result)}"
    if _day(site.get("plan_jusqu_au"), "plan_jusqu_au") < today:
        return "block", f"{refusal} ; le plan daté du site est échu"
    return "warn", f"{axis} : {note} sur 10, site déjà en ligne, plan jusqu'au {site['plan_jusqu_au']}"


def _dropped(site: dict, axis: str, result: dict) -> tuple[str, str] | None:
    """Held, but lower than the note the site had: said, not refused (it stays at the floor)."""
    reference = _number(_field(site, "notes_reference", dict, {}).get(axis))
    note = _number(result.get("note"))
    if site.get("existant") is True and reference is not None and note is not None and note < reference:
        return "warn", f"{axis} : {note} sur 10, a baissé (référence {reference}) tout en tenant le plancher"
    return None


def _held(site: dict, axis: str, result: dict, rules: dict) -> bool:
    """« ok » is believed only with a real note at the floor and no blocking check failed; « sans-objet » only on a
    site its project declares private, for the axes a private site has no use for."""
    if result.get("verdict") == "sans-objet":
        return axis in rules["sans_objet_admis"] and site.get("prive") is True
    note = _number(result.get("note"))
    return result.get("verdict") == "ok" and note is not None and note >= rules["plancher"] and not _failed(result)


def _axis_verdict(site: dict, axis: str, result, rules: dict, today: date) -> tuple[str, str] | None:
    if result is None:
        return "block", f"{axis} : absent du rapport — un axe non prouvé ne vaut jamais 9"
    if not isinstance(result, dict):
        raise Malformed(f"axe {axis} du rapport : un objet attendu, lu {result!r}")
    if _held(site, axis, result, rules):
        return _dropped(site, axis, result)
    exemption = _exempted(site, axis, today)
    if exemption:
        return "warn", f"{axis} : dérogation jusqu'au {exemption['jusqu_au']} ({exemption['motif'].strip()})"
    verdict = result.get("verdict")
    if verdict == "sans-objet":
        return "block", f"{axis} : « sans objet » n'est admis que sur un site déclaré privé (\"prive\": true), pour le référencement et la lecture par l'IA"
    if verdict in UNPROVEN:
        return "block", f"{axis} : pas prouvé ({verdict}) — un axe non prouvé ne vaut jamais 9"
    if verdict == "ok":
        return "block", f"{axis} : « tenu » non crédible (note {result.get('note')!r}){_blockers(result)}"
    if verdict != "sous":
        return "block", f"{axis} : verdict inconnu ({verdict!r})"
    return _under_floor(site, axis, result, today)


def _report_refusal(host: str, report, rules: dict, today: date) -> str | None:
    """Why this report cannot be judged at all: none, not this site's, from the future, too old."""
    if report is None:
        return f"{host} : aucun audit lisible dans {REPORTS.as_posix()}/{host}/"
    if not isinstance(report, dict):
        raise Malformed("rapport d'audit : un objet attendu")
    audited = _hostname(report.get("target"), "adresse auditée du rapport (target)")
    if audited != host:
        return f"{host} : le rapport porte sur une autre adresse ({audited})"
    age = (today - _day(report.get("date"), "date du rapport d'audit")).days
    if age < 0:
        return f"{host} : audit daté dans le futur ({report['date']})"
    if age > rules["validite_jours"]:
        return f"{host} : audit vieux de {age} jours (validité {rules['validite_jours']})"
    return None


def _shape(site: dict) -> None:
    """Every optional field is read on the way in, used or not: a broken declaration is said at once, not on the bad day."""
    for entry in _field(site, "derogations", list, []):
        if not isinstance(entry, dict):
            raise Malformed(f"derogations : un objet attendu, lu {entry!r}")
        _day(entry.get("jusqu_au"), f"derogations ({entry.get('axe')!r}), jusqu_au")
    for axis, note in _field(site, "notes_reference", dict, {}).items():
        if _number(note) is None:
            raise Malformed(f"notes_reference ({axis}) : un nombre de 0 à 10 attendu, lu {note!r}")
    if "plan_jusqu_au" in site:
        _day(site["plan_jusqu_au"], "plan_jusqu_au")


def _judge(site, report, rules: dict, today: date, urgent: bool) -> tuple[str, list[str]]:
    if not isinstance(site, dict):
        raise Malformed(f"site déclaré : un objet attendu, lu {site!r}")
    host = _hostname(site.get("adresse"), "adresse du site déclaré")
    _shape(site)
    if urgent:
        return "warn", [f"{host} : correctif urgent déclaré, l'audit est à refaire juste après"]
    refusal = _report_refusal(host, report, rules, today)
    if refusal:
        return _calibrated("block", [refusal], rules, today)
    axes = report.get("axes")
    if not isinstance(axes, dict):
        raise Malformed(f"axes du rapport d'audit : un objet attendu, lu {type(axes).__name__}")
    names = [*rules["axes_requis"], *(a for a in axes if a not in rules["axes_requis"])]
    found = [v for v in (_axis_verdict(site, a, axes.get(a), rules, today) for a in names) if v]
    if not found:
        return "pass", []
    level = "block" if any(kind == "block" for kind, _ in found) else "warn"
    return _calibrated(level, [f"{host} — {line}" for _, line in found], rules, today)


def judge(site, report, rules: dict, today: date, urgent: bool) -> tuple[str, list[str]]:
    """('pass' | 'warn' | 'block', lines). Pure: the same report gives the same answer.

    Badly formed data is a refusal that names the field, during the calibration period too: it is a broken file, not a note.
    """
    try:
        return _judge(site, report, rules, today, urgent)
    except Malformed as fault:
        return "block", [str(fault)]


def _calibrated(level: str, lines: list[str], rules: dict, today: date) -> tuple[str, list[str]]:
    if level == "block" and today <= _day(rules["calibrage_jusqu_au"], "calibrage_jusqu_au"):
        return "warn", [*lines, f"Période de réglage de l'audit : simple avertissement jusqu'au {rules['calibrage_jusqu_au']}, refus ensuite."]
    return level, lines


def _today() -> date:
    forced = os.environ.get("SITE_AUDIT_TODAY")  # tests only: a gate about dates needs a fixed day
    return date.fromisoformat(forced) if forced else date.today()


def _load(root: Path) -> tuple[list, dict, dict]:
    """The declared sites, the rules of the check (required axes and floor come from the thresholds file), the declaration."""
    declared = json.loads((root / DECLARATION).read_text(encoding="utf-8-sig"))
    standards = json.loads(STANDARDS.read_text(encoding="utf-8"))
    if not isinstance(declared, dict) or not isinstance(declared.get("sites"), list):
        raise Malformed(f"{DECLARATION.as_posix()} : attendu {{\"sites\": [ … ]}}")
    rules = {**standards["controle"], "axes_requis": list(standards["axes"]), "plancher": _number(standards["note_plancher"])}
    if not rules["axes_requis"] or rules["plancher"] is None or not isinstance(rules.get("sans_objet_admis"), list):
        raise Malformed("standards-web.json : axes, note_plancher ou controle.sans_objet_admis illisible")
    return declared["sites"], rules, declared


def _unwired(root: Path, declared: dict) -> list[str]:
    """Deploy scripts the project declares (`"mise_en_ligne": ["scripts/x.sh"]`) that do not call this check themselves.

    Five reviews showed that reading a command line never tells whether a script runs (`timeout … ssh`, `(nohup bash …)`,
    `sudo -u`): the check sits where the act happens, as a line of the script. The declaration only lets every
    run of the check verify that the line is still WRITTEN there, outside a comment. It does not prove that the line
    runs, nor that it comes before the deploy: reading a script further is the guessing that was given up.
    """
    scripts = declared.get("mise_en_ligne", [])
    if not isinstance(scripts, list) or not all(isinstance(s, str) and s.strip() for s in scripts):
        raise Malformed(f"{DECLARATION.as_posix()} : mise_en_ligne attend une liste de chemins de scripts")
    missing = []
    for script in scripts:
        path = root / script
        if not path.is_file():
            missing.append(f"{script} : script de mise en ligne déclaré, introuvable")
        elif not any(CALL in line for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if not line.lstrip().startswith("#")):
            missing.append(f"{script} : script de mise en ligne déclaré qui n'appelle pas le contrôle du site — {WIRING}")
    return missing


def _verdicts(root: Path) -> list[tuple[str, list[str]]]:
    sites, rules, declared = _load(root)
    unwired = _unwired(root, declared)
    wiring = [_calibrated("block", unwired, rules, _today())] if unwired else []
    if not sites:
        return [*wiring, ("warn", [f"{DECLARATION.as_posix()} : aucun site déclaré, rien n'est contrôlé"])]
    return [*wiring, *(judge(site, read_report(root, site), rules, _today(), False) for site in sites)]


URGENT_LINE = "correctif urgent déclaré, le contrôle du site est levé ; l'audit est à refaire juste après."


def outcome(root: Path, urgent: bool) -> tuple[str, str]:
    """('pass' | 'warn' | 'block', message) for the project at `root`. Anything unexpected is a refusal, never a crash."""
    try:
        if not (root / DECLARATION).exists():
            return "pass", ""
        if urgent:
            return "warn", f"AVERTISSEMENT (audit du site) : {URGENT_LINE}"
        verdicts = _verdicts(root)
    except Exception as error:  # noqa: BLE001 — a check that crashes blocks nothing: every fault is a refusal
        return "block", (f"BLOCKED: contrôle du site impossible — {type(error).__name__}: {error}. "
                         f"RECOVERY: corrige {DECLARATION.as_posix()} ou refais l'audit, puis relance.")
    lines = [line for _, found in verdicts for line in found]
    if any(level == "block" for level, _ in verdicts):
        return "block", ("BLOCKED: mise en ligne d'un site sous l'exigence (9 sur 10 sur chaque axe), ou contrôle impossible.\n- "
                         + "\n- ".join(lines) + f"\n{RECOVERY}")
    return ("warn", "AVERTISSEMENT (audit du site) :\n- " + "\n- ".join(lines)) if lines else ("pass", "")


def check(command: str, root: Path) -> None:
    """Called by the guard on a deploy it recognises: block (exit 2), or warn and RETURN.

    It never exits 0 itself: the dependency audit of the same guard runs after it (review 2026-12-24: a warning that
    exited hid the next check).
    """
    level, message = outcome(root, is_urgent(command))
    if level == "block":
        block(message)
    if level == "warn":
        warn(message)


def _named(root: Path, names: list[str]) -> str | None:
    """Why the project at `root` is not the one that declares the site the line names; None when it does."""
    if len(names) != 1 or not names[0].strip():
        return f"la ligne du script nomme un site, et un seul : {WIRING_LINE}"
    wanted = names[0].strip().lower().removeprefix("www.")
    if not re.fullmatch(r"[^\s/:]+\.[^\s/:.]+", wanted):
        return f"la ligne du script attend l'hôte seul (exemple.fr), sans https://, sans port, sans point final ; lu {names[0]!r}"
    hosts = set()
    if (root / DECLARATION).exists():
        sites, _rules, _declared = _load(root)
        hosts = {_hostname(site.get("adresse"), "adresse du site déclaré") for site in sites if isinstance(site, dict)}
    if wanted in hosts:
        return None
    return (f"le projet où tourne le contrôle ({root.as_posix()}) ne déclare pas le site {wanted} dans {DECLARATION.as_posix()} : "
            "le script doit se placer à la racine de SON projet avant la ligne du contrôle")


def main(argv: list[str]) -> int:
    """Called by a deploy script through `hooks/controle-site.sh <host>` (the line is WIRING_LINE).

    The project is the one this file lives in; it must declare the site the line names, or the deploy is refused.
    Exit 2 refuses, 0 lets through. An outage or a breach: CORRECTIF_URGENT="<reason, three words or more>" in the
    environment of the script.
    """
    import sys
    root = Path(__file__).resolve().parents[3]
    reason = os.environ.get(URGENT_ENV, "")
    urgent = len(reason.split()) >= 3 and not reason.lstrip().startswith("<")
    try:
        stranger = None if urgent else _named(root, list(argv))
    except Exception as error:  # noqa: BLE001 — every fault is a refusal
        stranger = f"contrôle du site impossible — {type(error).__name__}: {error}"
    level, message = ("block", f"BLOCKED: {stranger}.") if stranger else outcome(root, urgent)
    if message:
        print(message + (f"\nPanne ou faille, dans un script : la variable {URGENT_ENV}=\"<raison en trois mots ou plus>\" dans l'environnement du script (ssh et sudo ne la transmettent pas d'eux-mêmes)." if level == "block" else ""), file=sys.stderr)
    return 2 if level == "block" else 0


if __name__ == "__main__":
    import sys as _sys
    raise SystemExit(main(_sys.argv[1:]))
