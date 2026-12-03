"""Recover Casalis Sesotho headwords from the sense definition.

The A-F Casalis staging pass stored only the first token of the Sesotho
definition as ``headword_sesotho.orthographic`` (``Eighteen -> leshome``
instead of ``leshome le metso e robeli``).  The full phrase is still present
in ``senses[0].definition``, so it can be recovered without re-OCRing.

The recovery:

1. removes balanced parenthetical English glosses,
2. drops leading punctuation,
3. takes the first phrase (up to ``;`` or ``,``),
4. if that phrase is an English gloss (``to ...``, ``pinafore``), takes the
   next phrase instead.

A recovered headword is only written when it looks like Sesotho: letters,
spaces, apostrophes and hyphens, ending in a vowel or ``-ng``.  Entries that
fail the check are moved to a held file for a later source re-read rather
than injected as fragments.

Usage::

    # 1. correct the staged files and collect the unrecoverable entries
    python pipeline/historical/repair_casalis_headwords.py

    # 2. inject the corrected files, then sync the headwords of entries that
    #    were already injected before the repair
    python pipeline/historical/repair_casalis_headwords.py --lexicon data/lexicon.json
"""

import argparse
import json
import os
import re
import unicodedata

DEFAULT_STAGED = ",".join(
    f"historical/staged/staged_casalis_{letter}_final.json"
    for letter in "abcdef"
)
DEFAULT_HELD = "historical/staged/staged_casalis_af_held.json"

# English function words / glosses that must not start a Sesotho headword.
EN_FIRST = {
    "to", "of", "as", "an", "the", "and", "for", "with", "from", "by", "in",
    "on", "at", "is", "are", "was", "were", "be", "been", "being", "make",
    "made", "time", "wind", "city", "skin", "commit", "will", "shall", "have",
    "has", "had", "do", "does", "did", "not", "no", "so", "up", "out", "off",
    "over", "under", "into", "onto", "upon", "about", "after", "before",
    "again", "then", "than", "that", "this", "these", "those", "he", "she",
    "it", "they", "we", "you", "his", "her", "their", "our", "your", "my",
    "him", "them", "us", "who", "whom", "which", "what", "when", "where",
    "why", "how", "pinafore", "age", "air",
}

# Sesotho words that are also English words but are legitimate headwords.
ST_OK = {
    "e", "ea", "a", "ka", "ho", "se", "mong", "nako", "me", "le", "ke", "ha",
    "na", "ya", "wa", "sa", "ba", "di", "tse", "o", "u", "i",
}


def strip_parens(text):
    out = []
    depth = 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            if depth > 0:
                depth -= 1
        elif depth == 0:
            out.append(ch)
    return "".join(out)


def _deaccent(text):
    return "".join(
        c for c in unicodedata.normalize("NFD", text)
        if unicodedata.category(c) != "Mn"
    )


def _tokens(text):
    return re.findall(r"[^\W\d_]+", _deaccent(text.lower()), flags=re.UNICODE)


def recover_headword(definition):
    """Return the best Sesotho phrase from a Casalis definition."""
    text = strip_parens(definition or "").strip().lstrip(" .,;:")
    parts = [p.strip() for p in re.split(r"[;,]", text) if p.strip()]
    if not parts:
        return ""
    first = parts[0]
    tokens = _tokens(first)
    if tokens and tokens[0] in EN_FIRST and tokens[0] not in ST_OK:
        for part in parts[1:]:
            ptokens = _tokens(part)
            if (
                ptokens
                and not (ptokens[0] in EN_FIRST and ptokens[0] not in ST_OK)
                and len(part) >= 3
            ):
                first = part
                break
    return re.sub(r"\s+", " ", first).strip(" .,;:")


def _char_ok(ch):
    return unicodedata.category(ch)[0] == "L" or ch in " '-’‘"


def is_clean_headword(word):
    """True when *word* looks like a complete Sesotho phrase."""
    word = word.strip()
    if len(word) < 2:
        return False
    if word.endswith(("-", "'", "’")):
        return False
    if "." in word:
        return False
    if any(ch.isdigit() for ch in word):
        return False
    if not all(_char_ok(ch) for ch in word):
        return False
    tokens = _tokens(word)
    if not tokens:
        return False
    # Reject English glosses anywhere in the phrase (e.g. "sefahleho to be
    # face"); Sesotho concords in ST_OK are allowed.
    if any(token in EN_FIRST and token not in ST_OK for token in tokens):
        return False
    last = tokens[-1]
    return last[-1] in "aeiou" or last.endswith("ng")


def _orthographic(entry):
    head = entry.get("headword_sesotho")
    if isinstance(head, dict):
        return head.get("orthographic", "")
    if isinstance(head, list) and head and isinstance(head[0], dict):
        return head[0].get("orthographic", "")
    return ""


def _set_orthographic(entry, word):
    head = entry.get("headword_sesotho")
    if isinstance(head, dict):
        head["orthographic"] = word
        return
    if isinstance(head, list) and head and isinstance(head[0], dict):
        head[0]["orthographic"] = word
        return
    entry["headword_sesotho"] = [{
        "orthographic": word,
        "tone_marked": "",
        "ipa": "",
        "tone_pattern": "",
    }]


def _definition(entry):
    senses = entry.get("senses") or []
    if senses and isinstance(senses[0], dict):
        return senses[0].get("definition", "")
    return ""


def repair_staged_files(paths, held_path, dry_run=False):
    """Rewrite staged files with recovered headwords; return held entries."""
    held = []
    if os.path.exists(held_path):
        with open(held_path, encoding="utf-8") as f:
            held = json.load(f)
    held_ids = {e.get("entry_id") for e in held}

    totals = []
    for path in paths:
        with open(path, encoding="utf-8") as f:
            entries = json.load(f)
        kept = []
        for entry in entries:
            old = _orthographic(entry)
            new = recover_headword(_definition(entry))
            if not is_clean_headword(new):
                if entry.get("entry_id") not in held_ids:
                    record = dict(entry)
                    record["recovery"] = {
                        "old_headword_sesotho": old,
                        "recovered_headword_sesotho": new,
                        "reason": "headword_not_recoverable_from_definition",
                    }
                    held.append(record)
                    held_ids.add(entry.get("entry_id"))
                continue
            _set_orthographic(entry, new)
            kept.append(entry)
        totals.append((path, len(entries), len(kept), len(entries) - len(kept)))
        if not dry_run:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(kept, f, indent=2, ensure_ascii=False)
                f.write("\n")

    if not dry_run:
        with open(held_path, "w", encoding="utf-8") as f:
            json.dump(held, f, indent=2, ensure_ascii=False)
            f.write("\n")

    for path, total, kept, dropped in totals:
        print(f"{os.path.basename(path):<38} total={total:4d} kept={kept:4d} held={dropped:3d}")
    print(f"Held file: {held_path} ({len(held)} entries)")
    return held


def sync_lexicon(path, staged_paths, dry_run=False):
    """Copy recovered headwords onto lexicon entries with matching IDs."""
    recovered = {}
    for staged_path in staged_paths:
        with open(staged_path, encoding="utf-8") as f:
            for entry in json.load(f):
                entry_id = entry.get("entry_id")
                if entry_id:
                    recovered[entry_id] = _orthographic(entry)

    with open(path, encoding="utf-8") as f:
        lexicon = json.load(f)

    changed = 0
    for entry in lexicon:
        entry_id = entry.get("entry_id")
        new = recovered.get(entry_id)
        if not new:
            continue
        old = _orthographic(entry)
        if not old or old == new:
            continue
        _set_orthographic(entry, new)
        if entry.get("syllables") == [old]:
            entry["syllables"] = [new]
        for sense in entry.get("senses", []):
            if sense.get("sesotho_term") == [old]:
                sense["sesotho_term"] = [new]
        changed += 1

    if not dry_run and changed:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(lexicon, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print(f"Synced {changed} lexicon headword(s) in {path}")
    return changed


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--staged-files", default=DEFAULT_STAGED)
    parser.add_argument("--held-file", default=DEFAULT_HELD)
    parser.add_argument(
        "--lexicon",
        default=None,
        help="Also copy recovered headwords onto matching lexicon entries.",
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    paths = [p.strip() for p in args.staged_files.split(",") if p.strip()]
    repair_staged_files(paths, args.held_file, dry_run=args.dry_run)
    if args.lexicon:
        sync_lexicon(args.lexicon, paths, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
