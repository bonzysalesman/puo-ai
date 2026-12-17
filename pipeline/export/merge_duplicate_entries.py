"""Merge lexicon entries that share the same English AND Sesotho headword.

Groups with an empty English headword (Sesotho-only sources such as Jacottet
and Paroz) are NOT merged: same-spelled Sesotho entries are often distinct
words (homographs, e.g. Jacottet's "-holo" great vs "holo" grandfather).
They are listed in the review file instead.

For each merged group:
  * the keeper is the entry with the most attested senses (then most senses,
    then earliest in the file); its entry_id survives
  * other entries' senses are appended; a sense whose definition matches one
    already kept is folded into it (terms unioned, attestations relinked)
  * POS, Sesotho headword variants, thesaurus, related words are unioned;
    empty morphology fields and copy-of-headword syllables are filled in
  * absorbed entry_ids are recorded in "merged_from"

Usage:
  python pipeline/export/merge_duplicate_entries.py --dry-run
  python pipeline/export/merge_duplicate_entries.py
"""
import argparse
import collections
import datetime
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pos import canonicalize_pos  # noqa: E402


def headword_key(entry):
    en = str(entry.get("headword_english", "")).strip().lower()
    hs = entry.get("headword_sesotho") or []
    st = str(hs[0].get("orthographic", "")).strip().lower() if hs and isinstance(hs[0], dict) else ""
    return en, st


def _def_key(sense):
    return str(sense.get("definition_en", "")).strip().lower().rstrip(".").strip()


def _union(a, b):
    out = list(a or [])
    for x in b or []:
        if x not in out:
            out.append(x)
    return out


def merge_group(entries, attested):
    def score(item):
        i, e = item
        senses = e.get("senses", [])
        return (-sum(attested.get(s.get("sense_id"), 0) for s in senses), -len(senses), i)

    order = [e for _, e in sorted(enumerate(entries), key=score)]
    keeper, others = order[0], order[1:]
    remap = {}  # dropped sense_id -> kept sense_id
    by_def = {_def_key(s): s for s in keeper.get("senses", []) if _def_key(s)}
    orth0 = (keeper.get("headword_sesotho") or [{}])[0].get("orthographic", "")

    for other in others:
        for s in other.get("senses", []):
            k = _def_key(s)
            kept = by_def.get(k) if k else None
            if kept is None:
                keeper.setdefault("senses", []).append(s)
                if k:
                    by_def[k] = s
                continue
            kept["sesotho_term"] = _union(kept.get("sesotho_term"), s.get("sesotho_term"))
            for field in ("definition_st", "nuance_en"):
                if not kept.get(field) and s.get(field):
                    kept[field] = s[field]
            remap[s["sense_id"]] = kept["sense_id"]

        keeper["pos"] = canonicalize_pos(list(keeper.get("pos", [])) + list(other.get("pos", [])))

        heads = keeper.setdefault("headword_sesotho", [])
        for h in other.get("headword_sesotho", []):
            if not isinstance(h, dict):
                continue
            match = next((x for x in heads if x.get("orthographic", "").lower()
                          == h.get("orthographic", "").lower()), None)
            if match is None:
                heads.append(h)
            else:
                for f in ("tone_marked", "ipa", "tone_pattern"):
                    if not match.get(f) and h.get(f):
                        match[f] = h[f]

        if keeper.get("syllables") in ([], [orth0]) and other.get("syllables") not in (
            None, [], [orth0]
        ):
            keeper["syllables"] = other["syllables"]

        km, om = keeper.setdefault("morphology", {}), other.get("morphology") or {}
        for f, v in om.items():
            if v not in ("", None, []) and km.get(f) in ("", None, []):
                km[f] = v

        kt, ot = keeper.setdefault("thesaurus", {}), other.get("thesaurus") or {}
        for f, v in ot.items():
            if isinstance(v, list):
                kt[f] = _union(kt.get(f), v)

        if other.get("related_words"):
            keeper["related_words"] = _union(keeper.get("related_words"), other["related_words"])
        if other.get("modern_spellings"):
            keeper["modern_spellings"] = _union(
                keeper.get("modern_spellings"), other["modern_spellings"])
        if not keeper.get("source") and other.get("source"):
            keeper["source"] = other["source"]
        keeper["merged_from"] = _union(keeper.get("merged_from"),
                                       [other["entry_id"]] + list(other.get("merged_from", [])))
    return keeper, {id(o) for o in others}, remap


def merge_duplicates(lexicon, attestations):
    attested = collections.Counter(a.get("sense_id") for a in attestations)
    groups = collections.defaultdict(list)
    for e in lexicon:
        groups[headword_key(e)].append(e)

    dropped, remap, review = set(), {}, []
    stats = collections.Counter()
    for key, entries in groups.items():
        if len(entries) < 2:
            continue
        if not key[0]:
            review.append({"headword_sesotho": key[1],
                           "entries": [{"entry_id": e["entry_id"],
                                        "definitions": [s.get("definition_en", "") for s in e.get("senses", [])]}
                                       for e in entries]})
            stats["sesotho_only_groups_left_for_review"] += 1
            continue
        _, gone, r = merge_group(entries, attested)
        dropped |= gone
        remap.update(r)
        stats["groups_merged"] += 1
        stats["entries_absorbed"] += len(gone)
        stats["senses_folded"] += len(r)

    lexicon = [e for e in lexicon if id(e) not in dropped]
    out, pairs = [], set()
    for a in attestations:
        sid = remap.get(a.get("sense_id"), a.get("sense_id"))
        if (sid, a.get("corpus_id")) in pairs:
            stats["attestations_dropped_as_duplicate"] += 1
            continue
        pairs.add((sid, a.get("corpus_id")))
        if sid != a.get("sense_id"):
            a = dict(a, sense_id=sid, relinked_from=a.get("sense_id"))
            stats["attestations_relinked"] += 1
        out.append(a)
    return lexicon, out, review, stats


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--attestations", default="data/attestations.json")
    p.add_argument("--review-file", default="reports/duplicate_sesotho_headwords_review.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    with open(args.lexicon, encoding="utf-8") as f:
        lexicon = json.load(f)
    with open(args.attestations, encoding="utf-8") as f:
        attestations = json.load(f)
    n_lex, n_att = len(lexicon), len(attestations)
    lexicon, attestations, review, stats = merge_duplicates(lexicon, attestations)
    print(f"Entries: {n_lex} -> {len(lexicon)}; attestations: {n_att} -> {len(attestations)}")
    for k, v in sorted(stats.items()):
        print(f"  {k}: {v}")
    if args.dry_run:
        print("Dry run: nothing written.")
        return
    bdir = os.path.join(args.backup_dir, datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    shutil.copy2(args.lexicon, bdir)
    shutil.copy2(args.attestations, bdir)
    for obj, path in ((lexicon, args.lexicon), (attestations, args.attestations)):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, ensure_ascii=False)
            f.write("\n")
    os.makedirs(os.path.dirname(args.review_file) or ".", exist_ok=True)
    with open(args.review_file, "w", encoding="utf-8") as f:
        json.dump(review, f, indent=2, ensure_ascii=False)
    print(f"Backed up to {bdir}; wrote {args.lexicon}, {args.attestations}, {args.review_file}.")


if __name__ == "__main__":
    main()
