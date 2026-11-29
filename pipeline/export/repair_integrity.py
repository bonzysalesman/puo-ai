"""One-off repair of referential integrity in the split datasets.

What it does:
  1. Drops entries that are exact copies of an earlier entry (same entry_id, same content).
  2. Makes every sense_id globally unique by qualifying colliding ids as
     "<entry_id>.<local_id>" (the convention used by split_datasets.ensure_sense_id).
  3. Relinks attestations that pointed at a colliding id to the one sense whose
     Sesotho terms match the attestation's match_terms / corpus text.
  4. Relinks dangling attestations where the target is unambiguous.
  5. Moves anything it cannot resolve to data/attestations.quarantine.json
     (nothing is deleted), and backs up the three files to backups/ first.

Usage:
  python pipeline/export/repair_integrity.py --dry-run
  python pipeline/export/repair_integrity.py
"""
import argparse
import collections
import datetime
import json
import os
import re
import shutil
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from integrity import check_integrity, make_unique_sense_id  # noqa: E402

MIN_TERM_LEN = 3  # ignore stop-word matches such as "a", "ho", "be"


def norm(text):
    text = unicodedata.normalize("NFD", str(text))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower().replace("’", "'").replace("‘", "'")
    text = re.sub(r"[.,;:!?\"()\[\]]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def sense_terms(entry, sense):
    raw = [h.get("orthographic", "") for h in entry.get("headword_sesotho", []) if isinstance(h, dict)]
    raw += [t for t in sense.get("sesotho_term", []) if isinstance(t, str)]
    out = set()
    for t in raw:
        t = norm(t)
        for v in (t, t[3:] if t.startswith("ho ") else t):
            if len(v) >= MIN_TERM_LEN:
                out.add(v)
    return out


def evidence_matches(terms, att, corpus_by_id):
    mts = {norm(t) for t in att.get("match_terms") or [] if t}
    mts = {t for t in mts if len(t) >= MIN_TERM_LEN}
    if mts:
        return bool(terms & mts)
    text = " " + norm(corpus_by_id.get(att.get("corpus_id"), {}).get("sesotho_text", "")) + " "
    return any(f" {t} " in text for t in terms)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def dump(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def repair(lexicon, corpus, attestations):
    stats = collections.Counter()
    corpus_by_id = {c["corpus_id"]: c for c in corpus}

    # 1. exact duplicate entries
    seen, kept = set(), []
    for e in lexicon:
        key = json.dumps(e, sort_keys=True, ensure_ascii=False)
        if key in seen:
            stats["exact_duplicate_entries_removed"] += 1
            continue
        seen.add(key)
        kept.append(e)
    lexicon = kept

    # 2. globally unique sense ids
    occ = collections.defaultdict(list)
    for e in lexicon:
        for s in e.get("senses", []):
            occ[s["sense_id"]].append((e, s))
    taken = {sid for sid, v in occ.items() if len(v) == 1}
    renamed = {}  # old sid -> [(entry, sense)] after rename
    for sid, group in occ.items():
        if len(group) == 1:
            continue
        owner = next((i for i, (e, _) in enumerate(group)
                      if "." in sid and sid.split(".", 1)[0] == e["entry_id"]), None)
        for i, (e, s) in enumerate(group):
            if i == owner:
                taken.add(sid)
                continue
            s["sense_id"] = make_unique_sense_id(e["entry_id"], sid, taken)
            stats["sense_ids_renamed"] += 1
        renamed[sid] = group

    sense_index = {s["sense_id"]: (e, s) for e in lexicon for s in e.get("senses", [])}
    entries_by_id = {e["entry_id"]: e for e in lexicon}
    term_index = collections.defaultdict(set)
    for sid, (e, s) in sense_index.items():
        for t in sense_terms(e, s):
            term_index[t].add(sid)

    def pick(candidates, att):
        hits = [(e, s) for e, s in candidates if evidence_matches(sense_terms(e, s), att, corpus_by_id)]
        if len(hits) == 1:
            return hits[0][1]["sense_id"]
        if len(hits) > 1:
            sigs = {(norm(e["headword_sesotho"][0]["orthographic"]) if e.get("headword_sesotho") else "",
                     norm(s.get("definition_en", ""))) for e, s in hits}
            if len(sigs) == 1:  # the hits are duplicates of the same sense
                return hits[0][1]["sense_id"]
        return None

    # 3-4. relink attestations
    out, quarantine, pairs = [], [], set()
    for a in attestations:
        sid = a.get("sense_id")
        reason = None
        if sid in renamed:
            new = pick(renamed[sid], a)
            if new:
                stats["ambiguous_relinked" if new != sid else "ambiguous_kept_owner"] += 1
            else:
                reason = "ambiguous_sense_id"
        elif sid in sense_index:
            new = sid
        else:
            new = None
            prefix = sid.split(".", 1)[0] if isinstance(sid, str) else None
            e = entries_by_id.get(prefix)
            if e and len(e.get("senses", [])) == 1:
                new = e["senses"][0]["sense_id"]
            else:
                mts = {norm(t) for t in a.get("match_terms") or []}
                cands = set().union(*(term_index.get(t, set()) for t in mts)) if mts else set()
                if len(cands) == 1:
                    new = cands.pop()
            if new:
                stats["dangling_relinked"] += 1
            else:
                reason = "dangling_sense_id"
        if new and (new, a.get("corpus_id")) in pairs:
            reason, new = "duplicate_after_relink", None
        if new:
            if new != sid:
                a = dict(a, sense_id=new, relinked_from=sid)
            pairs.add((new, a.get("corpus_id")))
            out.append(a)
        else:
            quarantine.append(dict(a, quarantine_reason=reason))
            stats[f"quarantined_{reason}"] += 1
    return lexicon, out, quarantine, stats


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--corpus", default="data/corpus.json")
    p.add_argument("--attestations", default="data/attestations.json")
    p.add_argument("--quarantine", default="data/attestations.quarantine.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    lexicon, corpus, atts = load(args.lexicon), load(args.corpus), load(args.attestations)
    before = {k: len(v) for k, v in check_integrity(lexicon, corpus, atts).items()}
    lexicon, atts_out, quarantine, stats = repair(lexicon, corpus, atts)
    after = {k: len(v) for k, v in check_integrity(lexicon, corpus, atts_out).items()}

    print("Before:", json.dumps(before))
    print("After: ", json.dumps(after))
    for k, v in sorted(stats.items()):
        print(f"  {k}: {v}")
    print(f"  attestations kept: {len(atts_out)} / {len(atts)}")

    if args.dry_run:
        print("Dry run: nothing written.")
        return

    stamp = datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S")
    bdir = os.path.join(args.backup_dir, stamp)
    os.makedirs(bdir, exist_ok=True)
    for path in (args.lexicon, args.corpus, args.attestations):
        shutil.copy2(path, bdir)
    existing_q = load(args.quarantine) if os.path.exists(args.quarantine) else []
    dump(lexicon, args.lexicon)
    dump(atts_out, args.attestations)
    dump(existing_q + quarantine, args.quarantine)
    print(f"Backed up to {bdir}; wrote {args.lexicon}, {args.attestations}, {args.quarantine}.")


if __name__ == "__main__":
    main()
