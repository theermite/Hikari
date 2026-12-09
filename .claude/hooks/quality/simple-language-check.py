#!/usr/bin/env python3
"""Simple Language check — Stop hook (WARN + state persistence for next-turn injection).

Enforces the 8 Simple Language constraints from rules/Honesty.md
on Takumi's most recent assistant response.

Scans the latest assistant text from the transcript (the response
Jay just read) and flags violations:

  1. Sentence > 25 words (constraint 5)
  2. Paragraph > 3 sentences (constraint 5)
  3. More than 1 acronym per paragraph (constraint 2)
  4. More than 1 acronym per sentence (constraint 6 — Jay 2026-05-31)
  5. Response > 3 prose paragraphs (constraint 8 — Jay 2026-06-07, short by default)
  6. Accumulation of file names in chat (Jay 2026-07-18) — 3+ distinct file
     names, even inside inline `code`. A lone file name passes; folder and repo
     names are always allowed. Only fenced ``` blocks stay exempt.
  7. Bare reference in chat (Jay 2026-08-10) — a brick / cause / decision /
     section / commit identifier Jay does not have in front of him. Name the
     thing, not its number; the number belongs in the commit or the report.

Code blocks (``` and `inline`) are stripped before analysis —
jargon inside code is allowed (variable names, error messages).
Exception: the file-name check (6) strips only fenced ``` blocks, so a file
name hidden in inline `code` is still counted (that is the exact leak).
Tables, lists, blockquotes are NOT counted as prose paragraphs.

Output: WARNING on stderr if violations detected (Jay sees it).
        Plus leaves a reminder through the shared reminder (lib/rappels.py,
        name "langage"), said in Takumi's NEXT context by rappel-inject.py
        (since 2026-12-08; before, its own state file and inject hook).
        Exit 0 always (never blocks the response that was already emitted).

Status: Functional BLOCKING via Option A (next-turn injection). Promoted
        from pure WARN 2026-06-01 after recurring drift despite written rule.

Source: rules/Honesty.md "Simple Language — Anti-Jargon Rule"
        + Jay frustrations #2/#3/#4 (2026-05-31, cadre Expert
        Monozukuri / collaborateur non-technique).
        + Jay 2026-06-01 — WARN alone insufficient, need observable cost.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HOOK_DIR = Path(__file__).resolve().parent
LIB_DIR = HOOK_DIR.parent / "lib"
sys.path.insert(0, str(LIB_DIR))

from common import pass_through, read_hook_input  # noqa: E402
from transcript_reader import iter_assistant_text  # noqa: E402


MAX_WORDS_PER_SENTENCE = 25
MAX_SENTENCES_PER_PARAGRAPH = 3
MAX_ACRONYMS_PER_PARAGRAPH = 1
MAX_ACRONYMS_PER_SENTENCE = 1
MAX_PROSE_PARAGRAPHS_PER_RESPONSE = 3

# Match fenced code blocks (```...```) and inline code (`...`)
_CODE_BLOCK_RE = re.compile(r"```.*?```", re.DOTALL)
_INLINE_CODE_RE = re.compile(r"`[^`]*`")

# --- File-name accumulation detection (Jay 2026-07-18) -----------------------
# The ACCUMULATION of file names in chat is what drains Jay — a lone file name
# passes, a pile of them buries the sense. Folder and repo names are OK (Jay
# needs them to open a file). So this check counts FILE NAMES only, and fires
# only at 3+. Fenced ``` blocks stay exempt (on-demand code, marker templates);
# inline `code` is scanned, because that is exactly where a leaked file name
# hides (e.g. `SkillLastHitTrainer.tsx` in a reformulation).

# The accumulation threshold — below this many file names, stay silent.
_FILE_NAME_LEAK_THRESHOLD = 3

# A filename carrying a dev extension (highest signal, lowest false positive).
_FILE_EXT_RE = re.compile(
    r"\b[\w-]+\.(?:py|pyc|ts|tsx|jsx|js|mjs|ex|exs|rs|go|rb|"
    r"json|toml|yaml|yml|md|sh|bash|css|scss|sql|cfg|ini|env)\b"
)

# Acronym = 2+ uppercase letters in a row (jargon proxy)
_ACRONYM_RE = re.compile(r"\b[A-Z]{2,}[A-Z0-9]*\b")

# Sentence splitter: ., !, ? followed by whitespace or EOL
_SENTENCE_SPLIT_RE = re.compile(r"[.!?]+(?:\s+|$)")

# Acronyms universal enough to skip flagging
_ACRONYM_ALLOWLIST = {
    "OK", "URL", "API", "CLI", "UI", "UX", "ID", "OS", "FAQ",
    "PDF", "HTML", "CSS", "JSON", "YAML", "TIME",
    # Fixed markers a session emits verbatim (Conventions.md: literal
    # artifacts stay in English). Not jargon to gloss — before this
    # allowlist, "TECHNICAL CHALLENGE" itself tripped the density check,
    # which is why the template got hidden inside a fence (Jay 2026-08-16).
    "TECHNICAL", "CHALLENGE", "VEILLE", "SKB", "ROBUSTNESS", "REVIEW", "CAUSE",
}

# Constraint 1 (BLUF) — staging openers that bury the conclusion.
# Matched at the very start of the response (markdown markers stripped).
_BLUF_FORBIDDEN_OPENERS = (
    "après analyse", "après vérification", "après une analyse",
    "après un examen", "après investigation", "après avoir",
    "suite à l'analyse", "suite à analyse", "suite à une analyse",
    "following",
)

# Constraint 10 — condescendance markers (Jay is HPI, never infantilize).
# Curated tight to avoid false positives ("la réponse est simple : oui").
_CONDESCENDANCE = (
    "pour faire simple", "pour simplifier", "en gros", "basiquement",
    "c'est très simple", "rien de compliqué", "ne t'inquiète pas",
    "pas besoin de comprendre", "comme tu le sais déjà",
)

# Constraint 6 extension — bare lowercase dev-jargon that should be
# translated or glossed in chat with Jay. Curated tight: unambiguous
# dev terms with a plain-French equivalent, that Jay would not use himself.
# Words Jay already knows (hook, commit, test, bug, script) are NOT here.
_JARGON_LOWER = {
    "payload", "endpoint", "middleware", "runtime", "boilerplate",
    "wrapper", "parsing", "deserialization", "idempotent", "nonce",
    "mutex", "throughput", "async",
}


def _strip_code(text: str) -> str:
    """Remove fenced and inline code blocks."""
    text = _CODE_BLOCK_RE.sub("", text)
    text = _INLINE_CODE_RE.sub("", text)
    return text


def _split_paragraphs(text: str) -> list[str]:
    """Split text into non-empty paragraphs (double newline)."""
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def _split_sentences(paragraph: str) -> list[str]:
    """Split a paragraph into non-empty sentences."""
    parts = _SENTENCE_SPLIT_RE.split(paragraph)
    return [s.strip() for s in parts if s.strip()]


def _count_words(sentence: str) -> int:
    """Count words by splitting on whitespace, ignoring markdown markers."""
    cleaned = re.sub(r"[*_#>|\-`]+", " ", sentence)
    return len([w for w in cleaned.split() if w])


def _count_acronyms(paragraph: str) -> int:
    """Count non-allowlisted acronyms in paragraph."""
    found = _ACRONYM_RE.findall(paragraph)
    return sum(1 for a in found if a not in _ACRONYM_ALLOWLIST)


def _is_structural(para: str) -> bool:
    """True if paragraph is mostly a table / list / blockquote (not prose)."""
    lines = para.split("\n")
    structural = sum(
        1 for line in lines
        if line.lstrip().startswith(("|", "-", "*", ">"))
        or re.match(r"^\s*\d+\.\s", line)
    )
    return structural >= max(1, len(lines) // 2)


def _check_bluf(text: str) -> list[str]:
    """Constraint 1 — flag a staging opener that buries the conclusion."""
    head = re.sub(r"^[*_#>\-\s]+", "", text).lower()[:80]
    for opener in _BLUF_FORBIDDEN_OPENERS:
        if head.startswith(opener):
            return [
                f"Conclusion noyee (BLUF, contrainte 1): la reponse ouvre par "
                f"\"{opener}...\" au lieu du resultat. Mettre la conclusion en 1re phrase."
            ]
    return []


def _check_condescendance(text: str) -> list[str]:
    """Constraint 10 — flag infantilizing markers (Jay is HPI, not a novice)."""
    low = text.lower()
    return [
        f"Marqueur de condescendance \"{p}\" (contrainte 10): Jay est HPI, "
        f"pas novice. Simplifier le vocabulaire, jamais le contenu."
        for p in _CONDESCENDANCE
        if p in low
    ]


def _collect_file_names(text: str) -> list[str]:
    """Return unique file names leaked in text (fenced blocks removed)."""
    scanned = _CODE_BLOCK_RE.sub("", text)  # only fenced blocks exempt
    found: list[str] = []
    seen: set[str] = set()
    for m in _FILE_EXT_RE.finditer(scanned):
        tok = m.group(0)
        if tok.lower() not in seen:
            seen.add(tok.lower())
            found.append(tok)
    return found


def _check_code_artifacts(text: str) -> list[str]:
    """Constraint (Jay 2026-07-18) — flag ACCUMULATED file names leaked in chat.

    Fires only at 3+ distinct file names: a lone file name passes, a pile of
    them buries the sense (Jay 2026-07-18). Folder and repo names are allowed
    (Jay needs them to open a file), so they are not counted. Fenced code blocks
    are exempt (on-demand code + marker templates); inline `code` is scanned,
    because a leaked file name hides there. WARN-level: the signal re-injects
    next turn and Takumi judges.
    """
    found = _collect_file_names(text)
    if len(found) < _FILE_NAME_LEAK_THRESHOLD:
        return []
    preview = ", ".join(found[:6])
    extra = f" (+{len(found) - 6})" if len(found) > 6 else ""
    return [
        f"Accumulation de noms de fichiers dans la conversation: {preview}"
        f"{extra} ({len(found)} au total, seuil {_FILE_NAME_LEAK_THRESHOLD} - "
        f"Jay 2026-07-18). Une pile de noms de fichiers noie le sens. Dossiers "
        f"et repos OK ; parler resultat, pas mecanique. Detail sur demande."
    ]


# Bare references (Jay 2026-08-10): an identifier Jay does not have in front of
# him — brick, cause, decision, section, commit. The rule existed since 2026-07-17
# and never bit, because the hook counted acronyms and never identifiers.
_NAMED_REF_RE = re.compile(
    r"\b(?:brique|bloc|cause|correctif|d[ée]cision|section|[ée]tape|phase|porte|gate|"
    r"ticket|issue|PR)\s*#?\s*[A-Z]{0,4}-?\d{1,4}(?:\.\d+)?\b",
    re.IGNORECASE,
)
# A commit hash: hex, 7+ chars, letters AND digits (so "facade" and "decade" are safe).
_HASH_RE = re.compile(
    r"\b(?=[0-9a-fA-F]*[a-fA-F])(?=[0-9a-fA-F]*[0-9])[0-9a-fA-F]{7,40}\b"
)
_SECTION_SIGN_RE = re.compile(r"§\s*\d+")
# A lone `B1` / `D24` is ambiguous: it is also a paper size, a race, a chess square.
# It only reads as one of OUR identifiers when the response talks about our work.
_LONE_ID_RE = re.compile(r"\b[A-F]-?\d{1,3}(?:\.\d+)?\b")
# "test" alone was too common — it fired on a race report ("un vrai test de
# vitesse") and flagged F1 (independent review, 2026-08-10).
_WORK_CONTEXT_RE = re.compile(
    r"\b(correctif|d[ée]cision|cause racine|commit|hook|garde-fou|propagation|"
    r"relecture|d[ée]ploiement|bug|r[ée]gression|erreur|probl[èe]me|"
    r"tests? (?:verts?|rouges?|unitaires?))\w*\b",
    re.IGNORECASE,
)


def _collect_bare_references(text: str) -> list[str]:
    """Identifiers leaked into chat. Fenced blocks exempt, inline `code` is not."""
    scanned = _CODE_BLOCK_RE.sub("", text)
    regexes = [_NAMED_REF_RE, _SECTION_SIGN_RE, _HASH_RE]
    # A lone identifier counts when the response is about our work, or when
    # several pile up — "B1 puis B2" is never a paper size.
    lone = {m.group(0).lower() for m in _LONE_ID_RE.finditer(scanned)}
    if _WORK_CONTEXT_RE.search(scanned) or len(lone) > 1:
        regexes.append(_LONE_ID_RE)

    found: list[str] = []
    seen: set[str] = set()
    for regex in regexes:
        for match in regex.finditer(scanned):
            token = match.group(0).strip()
            if token.lower() not in seen:
                seen.add(token.lower())
                found.append(token)
    return found


def _check_bare_references(text: str) -> list[str]:
    """Constraint (Jay 2026-08-10) — name the thing, never its number.

    Jay: "Takumi me parle de choses en faisant reference a leur numero
    d'identification. Je ne sais pas a quoi cela fait reference." The number
    belongs in the commit or the report, never in the conversation.
    """
    found = _collect_bare_references(text)
    if not found:
        return []
    preview = ", ".join(found[:6])
    extra = f" (+{len(found) - 6})" if len(found) > 6 else ""
    return [
        f"Reference nue dans la conversation: {preview}{extra}. Jay n'a pas ces "
        f"identifiants sous les yeux (Jay 2026-08-10). Nommer la chose "
        f"(\"le test rouge sur le hook memoire\"), pas son numero. Le numero va "
        f"dans le commit ou le rapport."
    ]


def _jargon_in(sentence: str) -> list[str]:
    """Return bare lowercase dev-jargon tokens present in the sentence."""
    tokens = set(re.findall(r"[a-zA-Z]+", sentence.lower()))
    return sorted(tokens & _JARGON_LOWER)


def _check_sentence(sent: str, i: int, j: int) -> list[str]:
    """Per-sentence checks: word count, acronym density, bare jargon."""
    out: list[str] = []
    preview = sent[:60].replace("\n", " ")
    n_words = _count_words(sent)
    if n_words > MAX_WORDS_PER_SENTENCE:
        out.append(
            f"Paragraphe {i} phrase {j}: {n_words} mots "
            f"(max {MAX_WORDS_PER_SENTENCE}) - \"{preview}...\""
        )
    n_acronyms = _count_acronyms(sent)
    if n_acronyms > MAX_ACRONYMS_PER_SENTENCE:
        out.append(
            f"Paragraphe {i} phrase {j}: {n_acronyms} acronymes dans la meme "
            f"phrase (max {MAX_ACRONYMS_PER_SENTENCE} - Honesty.md contrainte 6) "
            f"- \"{preview}...\""
        )
    jargon = _jargon_in(sent)
    if jargon:
        out.append(
            f"Paragraphe {i} phrase {j}: jargon non glose {jargon} (contrainte 6) "
            f"- traduire en francais ou gloser entre parentheses."
        )
    return out


def _check_paragraph(para: str, i: int) -> list[str]:
    """Per-paragraph checks: sentence count, then each sentence, then acronyms."""
    out: list[str] = []
    sentences = _split_sentences(para)
    if len(sentences) > MAX_SENTENCES_PER_PARAGRAPH:
        out.append(
            f"Paragraphe {i}: {len(sentences)} phrases "
            f"(max {MAX_SENTENCES_PER_PARAGRAPH})"
        )
    for j, sent in enumerate(sentences, 1):
        out.extend(_check_sentence(sent, i, j))
    n_acronyms = _count_acronyms(para)
    if n_acronyms > MAX_ACRONYMS_PER_PARAGRAPH:
        out.append(
            f"Paragraphe {i}: {n_acronyms} acronymes non gloses "
            f"(max {MAX_ACRONYMS_PER_PARAGRAPH} - cf. Honesty.md contrainte 2)"
        )
    return out


def _analyze(text: str) -> list[str]:
    """Return list of human-readable Simple Language violations."""
    clean = _strip_code(text)
    violations: list[str] = []
    violations.extend(_check_bluf(clean))
    violations.extend(_check_condescendance(clean))
    violations.extend(_check_code_artifacts(text))  # raw text: inline code kept
    violations.extend(_check_bare_references(text))  # same reason: inline code kept

    prose_count = 0
    for i, para in enumerate(_split_paragraphs(clean), 1):
        if _is_structural(para):  # tables/lists are not prose
            continue
        prose_count += 1
        violations.extend(_check_paragraph(para, i))

    if prose_count > MAX_PROSE_PARAGRAPHS_PER_RESPONSE:
        violations.append(
            f"Reponse: {prose_count} paragraphes de prose "
            f"(max {MAX_PROSE_PARAGRAPHS_PER_RESPONSE} - Honesty.md "
            f"contrainte 8). Couper sauf si Jay a demande un audit / brief."
        )

    return violations


def _emit_warning(violations: list[str]) -> None:
    """WARN on stderr (Jay's console) — the response is already emitted."""
    sys.stderr.write(
        "[SIMPLE LANGUAGE WARN] Honesty.md contrainte violee dans la "
        "derniere reponse Takumi:\n"
    )
    for v in violations[:8]:
        sys.stderr.write(f"  - {v}\n")
    if len(violations) > 8:
        sys.stderr.write(f"  (+{len(violations) - 8} autres)\n")
    sys.stderr.write(
        "Reformuler au prochain tour: conclusion d'abord, phrases courtes, "
        "jargon glose, zero condescendance, tableau si comparaison.\n"
    )
    sys.stderr.flush()


def _persist(violations: list[str], session_id: str) -> None:
    """Laisse un rappel pour le tour suivant, par le rappel commun (`lib/rappels.py`, dit par `rappel-inject.py`).

    Un garde de Stop ne peut pas réécrire une réponse déjà affichée. Jusqu'au 2026-12-08 il avait son propre fichier
    d'état et son propre crochet de relecture : une copie du rappel commun, retirée. Best-effort : ne casse jamais une séance.
    """
    if not session_id:
        return
    lignes = [f"Langage simple non tenu dans ta réponse précédente : {v}" for v in violations[:8]]
    if len(violations) > 8:
        lignes.append(f"(+{len(violations) - 8} autres)")
    lignes.append("Reformule dès ce tour : conclusion d'abord, phrase de 25 mots au plus, paragraphe de 3 phrases au plus, "
                  "jargon expliqué, tableau si comparaison, le pourquoi, zéro condescendance.")
    try:
        from rappels import garder
        garder("langage", "\n  ".join(lignes), session_id=session_id)
    except Exception:
        pass


def _latest_response(transcript_path: str) -> str | None:
    """Return Takumi's most recent assistant text, or None if unavailable."""
    try:
        chunks = list(iter_assistant_text(transcript_path, limit=1))
    except Exception:
        return None
    return chunks[0] if chunks else None


def main() -> None:
    _, data = read_hook_input()
    transcript_path = data.get("transcript_path") or ""
    session_id = data.get("session_id") or ""
    if not transcript_path:
        pass_through()

    text = _latest_response(transcript_path)
    if text is None:
        pass_through()

    violations = _analyze(text)
    if violations:
        _emit_warning(violations)
        _persist(violations, session_id)

    pass_through()


if __name__ == "__main__":
    main()
