"""Re-attach Jacottet (1906) gloss continuations that were parsed as entries.

Root cause: in extract_jacottet_vocab.py, _NOUN_RE reads the headword greedily
and then requires one gloss character (`(.+)$`). A wrapped gloss line that
was not indented enough to be merged, e.g. "door", backtracks into headword
"doo" + gloss "r" and becomes its own entry. The source PDF is not in the
repo, so this rebuilds each line from jacottet_nouns_raw.json and re-segments:

  a line STARTS an entry if it has a noun class "(N)", is an adjective root
  ("—beli"), or is "word, adv./prep./conj./int./loc./adj."; every other line
  is a continuation of the previous entry's gloss.

Each re-segmented entry is matched back to its lexicon entry (same cleaned
headword and original gloss). The entry gets the full gloss; lexicon entries
that were only continuation lines are removed (kept in data/lexicon.removed.json).
Attested entries and anything not matched are left alone.

With --verify-with (the output of ocr_jacottet_columns.py), a group is applied
only if a fresh, indentation-aware OCR of the same entry shows the same
continuation text; everything else goes to the report as needs_review.

Usage:
  python pipeline/historical/repair_jacottet_fragments.py --dry-run [--report FILE]
  python pipeline/historical/repair_jacottet_fragments.py
"""
import argparse
import collections
import datetime
import difflib
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "export"))
from headword_check import DEFAULT_WORDLISTS, load_wordlist  # noqa: E402
from sesotho_clean import clean_sesotho  # noqa: E402

RAW = "historical/jacottet/jacottet_nouns_raw.json"
PREFIX = "st_JAC_"
_POS = r"(adv|prep|conj|couj|con\}|int|loc|adj|ady|udj|verb conj|verb part)\b"
_POS_LEAD = re.compile(r"^\s*[,;?]*\s*" + _POS, re.I)
_POS_AFTER_HEAD = re.compile(r"^[a-zšô'’][^,;()]{0,30}?[,?]\s*" + _POS, re.I)
# Dictionary abbreviations and markers allowed in an auto-applied continuation.
_ABBREV = {"adj", "adv", "prep", "conj", "int", "loc", "fem", "plur", "sing", "see", "for",
           "verb", "n", "v", "l", "pl", "cf", "etc", "lit", "dim", "pass", "perf"}
_CLASS_NEAR_START = re.compile(r"\(\s*[0-9]{1,2}\s*[%)]")


def line_of(rec):
    """Rebuild the OCR line the parser saw from one raw record."""
    h, e = (rec.get("headword") or "").strip(), (rec.get("english") or "").strip()
    if rec.get("class") is not None:
        return f"{h} ({rec['class']}) " + (f"{rec['plural']}, " if rec.get("plural") else "") + e
    if re.fullmatch(r"[a-z]{1,2}[.,;:)]?", e):           # "doo" + "r"
        return h + e
    if not e:
        return h
    return h + ("" if e[0] in ",;:.)" else " ") + e


def starts_entry(rec, line):
    h = (rec.get("headword") or "").strip()
    if rec.get("class") is not None:
        return True
    if h.startswith(("—", "-")) and len(h) > 2:
        return True
    rest = line[len(h):]
    if _POS_LEAD.match(rest) or _POS_AFTER_HEAD.match(line):
        return True
    if _CLASS_NEAR_START.search(line[:40]) and re.match(r"^[a-zšô'’]", h):
        return True
    return False


WORDS = set()


def join(gloss, piece):
    piece = piece.strip()
    if not gloss:
        return piece
    if gloss.endswith("-"):
        return gloss[:-1] + piece
    last = re.findall(r"[A-Za-z]+$", gloss)
    first = re.findall(r"^[A-Za-z]+", piece)
    # "hus" + "band": a word wrapped without its hyphen
    if WORDS and last and first and last[0].lower() not in WORDS \
            and (last[0] + first[0]).lower() in WORDS:
        return gloss + piece
    return gloss + ("" if piece[:1] in ",;:.)" else " ") + piece


def added_is_english(old, new):
    """True if every word the join added is English or a dictionary abbreviation."""
    old_words = re.findall(r"[A-Za-z]+", old)
    new_words = re.findall(r"[A-Za-z]+", new)
    # words that changed or were added (a hyphen join rewrites the last old word)
    keep = len(old_words) - 1 if old.rstrip().endswith("-") or (old_words and new_words[:len(old_words)] != old_words) else len(old_words)
    for w in new_words[max(keep, 0):]:
        lw = w.lower()
        if lw not in WORDS and lw not in _ABBREV:
            return False
    return True


def _norm(s):
    return re.sub(r"[^a-z]+", " ", s.lower()).strip()


def _ratio(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def fresh_verdict(fresh, headword, old_gloss, added):
    """Compare the text a join adds with the indented lines of the fresh OCR entry."""
    best, score = None, 0.0
    for g in fresh:
        words = g["text"].split()
        hs = _ratio(_norm(headword), _norm(words[0])) if words else 0
        if hs < 0.7:
            continue
        cont = " ".join(g["continuation_lines"])
        main = g["text"][: len(g["text"]) - len(cont)]
        gs = _ratio(_norm(old_gloss)[-25:], _norm(main)[-25:]) if _norm(old_gloss) else 0.5
        if hs + gs > score:
            best, score = g, hs + gs
    if best is None or score < 1.3:
        return "no_fresh_match", None
    a, b = _norm(added), _norm(" ".join(best["continuation_lines"]))
    if not b:
        return "fresh_has_no_continuation", best
    if _ratio(a, b) >= 0.75 and len(a.split()) <= len(b.split()) + 1:
        return "agrees", best
    if a.startswith(b) or _ratio(a[: len(b) + 3], b) >= 0.75:
        return "over_joined", best
    return "differs", best


def resegment(raw):
    """Yield (anchor_record, continuation_records, full_gloss)."""
    groups = []
    for rec in raw:
        line = line_of(rec)
        if starts_entry(rec, line) or not groups:
            groups.append([rec, [], (rec.get("english") or "").strip()])
        else:
            g = groups[-1]
            g[1].append(rec)
            g[2] = join(g[2], line)
    return groups


def tidy(gloss):
    return re.sub(r"\s{2,}", " ", gloss.strip().lstrip(",;: ").strip())


def plan(lexicon, attestations, raw, fresh=None):
    attested = {a.get("sense_id") for a in attestations}
    idx = collections.defaultdict(list)
    for e in lexicon:
        if e["entry_id"].startswith(PREFIX) and e.get("senses"):
            key = (e["headword_sesotho"][0]["orthographic"], e["senses"][0].get("definition_en", "").strip())
            idx[key].append(e)

    def find(rec):
        key = (clean_sesotho(rec.get("headword") or ""), (rec.get("english") or "").strip())
        hits = idx.get(key) or []
        return hits[0] if len(hits) == 1 else None

    updates, removals, review, unmatched = [], [], [], collections.Counter()
    for anchor, conts, gloss in resegment(raw):
        if not conts:
            continue
        a = find(anchor)
        if a is None:
            unmatched["anchor_not_in_lexicon"] += 1
            continue
        old = a["senses"][0].get("definition_en", "")
        lines = [line_of(c) for c in conts]
        if fresh is not None:
            verdict, g = fresh_verdict(fresh, anchor.get("headword") or "", old, " ".join(lines))
            ok = verdict == "agrees"
        else:
            verdict, g = ("english_only" if added_is_english(tidy(old), tidy(gloss)) else "not_english"), None
            ok = verdict == "english_only"
        evidence = {"verdict": verdict, "fresh_entry": g["text"] if g else None,
                    "fresh_page": g["book_page"] if g else None}
        if not ok:
            review.append((a, tidy(gloss), lines, evidence))
            unmatched[f"needs_review_{verdict}"] += 1
            continue
        frag_entries = []
        for c in conts:
            f = find(c)
            if f is None:
                unmatched["continuation_not_in_lexicon"] += 1
            elif any(s["sense_id"] in attested for s in f["senses"]):
                unmatched["continuation_attested_kept"] += 1
            else:
                frag_entries.append(f)
        updates.append((a, tidy(gloss), lines, evidence))
        removals.extend(f for f in frag_entries if all(f is not r for r in removals))
    return updates, removals, review, unmatched


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--attestations", default="data/attestations.json")
    p.add_argument("--removed", default="data/lexicon.removed.json")
    p.add_argument("--raw", default=RAW)
    p.add_argument("--report", default="reports/jacottet_fragment_repair.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--verify-with", help="column OCR from ocr_jacottet_columns.py")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    load = lambda path: json.load(open(path, encoding="utf-8"))  # noqa: E731
    lexicon, atts, raw = load(args.lexicon), load(args.attestations), load(args.raw)
    WORDS.update(load_wordlist(DEFAULT_WORDLISTS))
    if not WORDS:
        raise SystemExit("No English word list found.")
    fresh = load(args.verify_with) if args.verify_with else None
    updates, removals, review, unmatched = plan(lexicon, atts, raw, fresh)

    def rows(items, status):
        return [{"status": status, "entry_id": a["entry_id"],
                 "headword": a["headword_sesotho"][0]["orthographic"],
                 "old": a["senses"][0].get("definition_en", ""), "new": g, "joined_lines": lines, **ev}
                for a, g, lines, ev in items if g != a["senses"][0].get("definition_en", "")]
    report = rows(updates, "applied") + rows(review, "needs_review")
    os.makedirs(os.path.dirname(args.report) or ".", exist_ok=True)
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"Glosses extended: {sum(r['status'] == 'applied' for r in report)}; "
          f"fragment entries to remove: {len(removals)}; groups left for review: {len(review)}")
    for k, v in sorted(unmatched.items()):
        print(f"  {k}: {v}")
    print(f"  report: {args.report}")
    if args.dry_run:
        print("Dry run: nothing written.")
        return

    gone = {e["entry_id"] for e in removals}
    for a, g, lines, ev in updates:
        s = a["senses"][0]
        if g != s.get("definition_en", ""):
            s["definition_en"] = g
            src = "Jacottet 1906, continuation lines re-attached: " + " | ".join(lines)
            if ev.get("fresh_page"):
                src += f"; confirmed by column OCR, p.{ev['fresh_page']}"
            s.setdefault("gloss_source", src)
    kept = [e for e in lexicon if e["entry_id"] not in gone]
    removed = [dict(e, removed_reason="jacottet_gloss_fragment") for e in lexicon if e["entry_id"] in gone]
    bdir = os.path.join(args.backup_dir, datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    shutil.copy2(args.lexicon, bdir)
    prev = load(args.removed) if os.path.exists(args.removed) else []
    for obj, path in ((kept, args.lexicon), (prev + removed, args.removed)):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print(f"Backed up to {bdir}; wrote {args.lexicon} and {args.removed}.")


if __name__ == "__main__":
    main()
