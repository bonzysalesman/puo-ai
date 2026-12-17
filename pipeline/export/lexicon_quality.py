"""Content checks for data/lexicon.json: placeholder entries and lost entries.

Schema and ID checks pass on entries that say nothing ("lekeke" defined as
"lekeke") and on a lexicon that has silently lost entries. These checks don't.

Every entry ID the lexicon has ever held is listed in data/lexicon.known_ids.txt.
Each must still be in the lexicon, in lexicon.removed.json, or in another entry's
`merged_from`. After adding entries, record their IDs with --record; it only ever
adds IDs, and refuses while any check fails.

  python3 pipeline/export/lexicon_quality.py            # check, writes nothing
  python3 pipeline/export/lexicon_quality.py --record   # check, then add new IDs
"""
import argparse
import json
import os
import re
import sys
from typing import Dict, Iterable, List, Set

KNOWN_IDS = "data/lexicon.known_ids.txt"


def _norm(value) -> str:
    return " ".join(str(value or "").split()).casefold().strip(" .,;:")


def empty_sesotho_headwords(lexicon: Iterable[Dict]) -> List[str]:
    return [
        e["entry_id"] for e in lexicon
        if not any(_norm(h.get("orthographic")) for h in e.get("headword_sesotho") or [])
    ]


def self_defined_entries(lexicon: Iterable[Dict]) -> List[str]:
    """Entries with no sense that says more than the English headword.

    One repeated sense is fine when another sense carries a real definition.
    """
    bad = []
    for e in lexicon:
        headword = _norm(e.get("headword_english"))
        senses = e.get("senses") or []
        if headword and all(_norm(s.get("definition_en")) == headword for s in senses):
            bad.append(e["entry_id"])
    return bad


def placeholder_examples(lexicon: Iterable[Dict]) -> List[str]:
    """Sense IDs whose example is only "x: x"."""
    bad = []
    for e in lexicon:
        for s in e.get("senses") or []:
            left, _, right = str(s.get("example") or "").partition(":")
            if _norm(left) and _norm(left) == _norm(right):
                bad.append(s.get("sense_id"))
    return bad


def bad_modern_spellings(lexicon: Iterable[Dict]) -> List[str]:
    """Entries whose `modern_spellings` respell a word the entry doesn't contain.

    `printed` must be a whole word or phrase of a Sesotho headword or a definition,
    so the source's own spelling is never lost, and `modern` must differ from it.
    """
    bad = []
    for e in lexicon:
        texts = [h.get("orthographic") for h in e.get("headword_sesotho") or []]
        texts += [s.get("definition_en") for s in e.get("senses") or []]
        for m in e.get("modern_spellings") or []:
            printed, modern = m.get("printed"), m.get("modern")
            if not printed or not modern or printed == modern or not any(
                re.search(rf"(?<!\w){re.escape(printed)}(?!\w)", t or "") for t in texts
            ):
                bad.append(e["entry_id"])
                break
    return bad


def check_content(lexicon: Iterable[Dict]) -> Dict[str, List[str]]:
    lexicon = list(lexicon)
    return {
        "empty_sesotho_headwords": empty_sesotho_headwords(lexicon),
        "self_defined_entries": self_defined_entries(lexicon),
        "placeholder_examples": placeholder_examples(lexicon),
        "bad_modern_spellings": bad_modern_spellings(lexicon),
    }


def check_accounting(
    lexicon: Iterable[Dict], removed: Iterable[Dict], known_ids: Set[str]
) -> Dict[str, List[str]]:
    lexicon = list(lexicon)
    present = {e["entry_id"] for e in lexicon}
    gone = {e["entry_id"] for e in removed}
    merged = {m for e in lexicon for m in e.get("merged_from") or []}
    return {
        "unexplained_losses": sorted(known_ids - present - gone - merged),
        "removed_but_present": sorted(present & gone),
        "merged_but_present": sorted(present & merged),
    }


def unrecorded_ids(
    lexicon: Iterable[Dict], removed: Iterable[Dict], known_ids: Set[str]
) -> List[str]:
    lexicon = list(lexicon)
    ids = {e["entry_id"] for e in lexicon} | {e["entry_id"] for e in removed}
    ids |= {m for e in lexicon for m in e.get("merged_from") or []}
    return sorted(ids - known_ids)


def load_known_ids(path: str = KNOWN_IDS) -> Set[str]:
    with open(path, encoding="utf-8") as f:
        return {line.strip() for line in f if line.strip()}


def _write_ids(path: str, ids: Set[str]) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.writelines(i + "\n" for i in sorted(ids))
    os.replace(tmp, path)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--removed", default="data/lexicon.removed.json")
    p.add_argument("--known-ids", default=KNOWN_IDS)
    p.add_argument("--record", action="store_true", help="add new entry IDs to --known-ids")
    args = p.parse_args(argv)

    with open(args.lexicon, encoding="utf-8") as f:
        lexicon = json.load(f)
    with open(args.removed, encoding="utf-8") as f:
        removed = json.load(f)
    known = load_known_ids(args.known_ids)

    problems = {**check_content(lexicon), **check_accounting(lexicon, removed, known)}
    new = unrecorded_ids(lexicon, removed, known)
    print(f"entries: {len(lexicon)}, known IDs: {len(known)}")
    for kind, ids in problems.items():
        print(f"{kind}: {len(ids)}" + (f", e.g. {ids[:5]}" if ids else ""))
    print(f"unrecorded_ids: {len(new)}" + (f", e.g. {new[:5]}" if new else ""))

    if any(problems.values()):
        if args.record:
            print("Nothing recorded: fix the problems above first.")
        return 1
    if new and args.record:
        _write_ids(args.known_ids, known | set(new))
        print(f"Recorded {len(new)} new IDs in {args.known_ids}")
        return 0
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main())
