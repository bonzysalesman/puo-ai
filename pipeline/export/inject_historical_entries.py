import argparse
import json
import os

from delete_junk_entries import classify as classify_junk
from headword_check import DEFAULT_WORDLISTS, HeadwordChecker, load_wordlist
from integrity import make_unique_sense_id
from phase0_backfill import drop_empty_form_fields
from pos import canonicalize_pos
from split_datasets import split_datasets


def load_json_array(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def _headword_key(entry):
    en = str(entry.get("headword_english", "")).strip().lower()
    st_list = entry.get("headword_sesotho", [])
    st = ""
    if isinstance(st_list, list) and st_list:
        first = st_list[0]
        if isinstance(first, dict):
            st = str(first.get("orthographic", "")).strip().lower()
    return en, st


def inject_staged_entries_split(
    lexicon_file,
    corpus_file,
    attestations_file,
    staged_files,
    headword_check="off",
    wordlist=None,
    review_file=None,
    removed_file=None,
):
    """Inject staged entries into the split datasets.

    headword_check: "off", "warn" (report suspect English headwords but inject
    them) or "hold" (leave them out and write them to review_file). Suspect
    means a word of the headword is not in `wordlist` (likely an OCR error).
    """
    if headword_check not in ("off", "warn", "hold"):
        raise ValueError(f"headword_check must be off/warn/hold, not {headword_check!r}")
    if headword_check != "off" and not wordlist:
        raise ValueError("headword_check needs a non-empty wordlist")
    lexicon = load_json_array(lexicon_file)
    # Entry IDs injected before: in the lexicon, removed (removed_file), or
    # merged into another entry. Their staged copies are stale; later fixes
    # (gloss repairs, junk removal, merges, splits) must not be undone.
    known_ids = {e.get("entry_id") for e in lexicon if isinstance(e, dict)}
    if removed_file and os.path.exists(removed_file):
        known_ids |= {e.get("entry_id") for e in load_json_array(removed_file) if isinstance(e, dict)}
    for e in lexicon:
        if isinstance(e, dict):
            known_ids |= {m for m in e.get("merged_from") or [] if isinstance(m, str)}
    corpus = load_json_array(corpus_file)
    attestations = load_json_array(attestations_file)

    existing_headword_keys = {
        _headword_key(entry) for entry in lexicon if isinstance(entry, dict)
    }
    existing_entry_by_en = {}
    existing_entry_by_key = {}
    entries_by_st = {}
    for entry in lexicon:
        if not isinstance(entry, dict):
            continue
        en = str(entry.get("headword_english", "")).strip().lower()
        st = ""
        st_list = entry.get("headword_sesotho", [])
        if st_list and isinstance(st_list[0], dict):
            st = str(st_list[0].get("orthographic", "")).strip().lower()
            if st:
                entries_by_st.setdefault(st, []).append(entry)
        if en and en not in existing_entry_by_en:
            existing_entry_by_en[en] = entry
        # Exact (english, sesotho) target: two homographs share an English
        # headword but must not absorb each other's senses.
        existing_entry_by_key.setdefault((en, st), entry)
    existing_corpus_ids = {
        row.get("corpus_id")
        for row in corpus
        if isinstance(row, dict) and isinstance(row.get("corpus_id"), str)
    }
    existing_sense_ids = {
        sense.get("sense_id")
        for entry in lexicon
        if isinstance(entry, dict)
        for sense in entry.get("senses", [])
        if isinstance(sense, dict)
    }

    def claim_sense_id(entry_id, sense, remap):
        # Keep sense_ids globally unique; qualify collisions with the entry_id.
        sid = sense.get("sense_id")
        if not isinstance(sid, str) or not sid:
            return
        new = sid
        if sid in existing_sense_ids:
            new = make_unique_sense_id(entry_id, sid, existing_sense_ids)
            sense["sense_id"] = new
        else:
            existing_sense_ids.add(sid)
        remap.setdefault(sid, set()).add(new)

    existing_attestation_ids = {
        row.get("attestation_id")
        for row in attestations
        if isinstance(row, dict) and isinstance(row.get("attestation_id"), str)
    }

    checker = None
    if headword_check != "off":
        checker = HeadwordChecker(wordlist, existing_entry_by_en.keys())
    review = []

    junk_skipped = 0
    known_skipped = 0
    injected_entries = 0
    injected_corpus = 0
    injected_attestations = 0
    merged_senses = 0
    total_processed = 0

    for staged_path in staged_files:
        staged = load_json_array(staged_path)
        staged_lexicon, staged_corpus, staged_attestations = split_datasets(staged)

        accepted_entry_ids = set()
        sense_remap = {}
        for entry in staged_lexicon:
            total_processed += 1
            if entry.get("entry_id") in known_ids:
                known_skipped += 1
                continue
            if classify_junk(entry, wordlist or set())[0] == "junk":
                junk_skipped += 1
                continue
            key = _headword_key(entry)
            en_key = str(entry.get("headword_english", "")).strip().lower()
            if key in existing_headword_keys and not en_key:
                # Same Sesotho spelling and no English headword: maybe a homograph
                # (hoba "that" vs hoba "to smear"), so never merge on spelling alone.
                # Skip it only if its definitions are already in a same-spelling entry
                # (a re-inject); otherwise add it as an entry of its own.
                have = {
                    str(s.get("definition_en", "")).strip().lower()
                    for e in entries_by_st.get(key[1], [])
                    for s in e.get("senses", [])
                    if isinstance(s, dict)
                }
                defs = {
                    str(s.get("definition_en", "")).strip().lower()
                    for s in entry.get("senses", [])
                    if isinstance(s, dict)
                } - {""}
                if defs <= have:
                    continue
            elif key in existing_headword_keys:
                # Same English and Sesotho headword: merge new senses into it.
                target = existing_entry_by_key.get(key) or existing_entry_by_en.get(en_key)
                if target is not None:
                    target_senses = target.setdefault("senses", [])
                    existing_defs = {
                        str(s.get("definition_en", "")).strip().lower()
                        for s in target_senses
                        if isinstance(s, dict)
                    }
                    incoming_senses = entry.get("senses", [])
                    for sense in incoming_senses:
                        if not isinstance(sense, dict):
                            continue
                        d = str(sense.get("definition_en", "")).strip().lower()
                        if d and d not in existing_defs:
                            claim_sense_id(target.get("entry_id", ""), sense, {})
                            target_senses.append(sense)
                            existing_defs.add(d)
                            merged_senses += 1
                    # Merge POS tags where useful.
                    target["pos"] = canonicalize_pos(
                        list(target.get("pos", [])) + list(entry.get("pos", []))
                    )
                continue
            # Only new English headwords are checked; ones already in the
            # lexicon were accepted earlier.
            if checker is not None and en_key and en_key not in existing_entry_by_en:
                finding = checker.check(en_key)
                if finding is not None:
                    review.append(dict(
                        finding,
                        staged_file=staged_path,
                        headword_english=entry.get("headword_english", ""),
                        headword_sesotho=key[1],
                        action="held" if headword_check == "hold" else "injected",
                        entry=entry,
                    ))
                    if headword_check == "hold":
                        continue
            for sense in entry.get("senses", []):
                if isinstance(sense, dict):
                    claim_sense_id(entry["entry_id"], sense, sense_remap)
            lexicon.append(entry)
            accepted_entry_ids.add(entry["entry_id"])
            existing_headword_keys.add(key)
            existing_entry_by_key.setdefault(key, entry)
            if en_key:
                existing_entry_by_en.setdefault(en_key, entry)
                if checker is not None:
                    checker.add_headword(en_key)
            if key[1]:
                entries_by_st.setdefault(key[1], []).append(entry)
            injected_entries += 1

        accepted_sense_ids = {
            sense.get("sense_id")
            for entry in staged_lexicon
            if entry.get("entry_id") in accepted_entry_ids
            for sense in entry.get("senses", [])
            if isinstance(sense, dict) and isinstance(sense.get("sense_id"), str)
        }

        for row in staged_corpus:
            cid = row.get("corpus_id")
            if not isinstance(cid, str) or cid in existing_corpus_ids:
                continue
            corpus.append(row)
            existing_corpus_ids.add(cid)
            injected_corpus += 1

        for row in staged_attestations:
            aid = row.get("attestation_id")
            sid = row.get("sense_id")
            if not isinstance(aid, str) or aid in existing_attestation_ids:
                continue
            targets = sense_remap.get(sid)
            if not targets or len(targets) != 1:
                # Unknown, or ambiguous because the batch reused a local sense_id.
                continue
            new_sid = next(iter(targets))
            if new_sid not in accepted_sense_ids:
                continue
            if new_sid != sid:
                row = dict(row, sense_id=new_sid)
            attestations.append(row)
            existing_attestation_ids.add(aid)
            injected_attestations += 1

    # Blank tone/IPA values are absence, not data (schema requires non-empty when present).
    drop_empty_form_fields(lexicon)

    for obj, path in ((lexicon, lexicon_file), (corpus, corpus_file), (attestations, attestations_file)):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, ensure_ascii=False)
            f.write("\n")

    if review and review_file:
        with open(review_file, "w", encoding="utf-8") as f:
            json.dump(review, f, indent=2, ensure_ascii=False)

    print(f"Processed {total_processed} staged entries across files.")
    print(f"Injected entries: {injected_entries}")
    print(f"Skipped as junk (placeholders, no content): {junk_skipped}")
    print(f"Skipped as already injected (entry ID known): {known_skipped}")
    print(f"Merged senses into existing headwords: {merged_senses}")
    print(f"Injected corpus rows: {injected_corpus}")
    print(f"Injected attestations: {injected_attestations}")
    if checker is not None:
        verb = "Held back" if headword_check == "hold" else "Injected but flagged"
        where = f" (see '{review_file}')" if review and review_file else ""
        print(f"{verb} for suspect English headwords: {len(review)}{where}")
    print(
        f"Updated '{lexicon_file}', '{corpus_file}', and '{attestations_file}'."
    )


def parse_args():
    parser = argparse.ArgumentParser(
        description="Inject staged historical entries into split datasets."
    )
    parser.add_argument("--lexicon", default="data/lexicon.json")
    parser.add_argument("--corpus", default="data/corpus.json")
    parser.add_argument("--attestations", default="data/attestations.json")
    parser.add_argument(
        "--staged-files",
        default="historical/staged/staged_casalis_a.json,historical/staged/staged_mabille_a.json,historical/staged/staged_jacottet_final.json,historical/staged/staged_jacottet_exercises.json,historical/staged/staged_paroz_final.json",
        help="Comma-separated staged JSON files to inject.",
    )
    parser.add_argument(
        "--headword-check",
        choices=["hold", "warn", "off"],
        default="hold",
        help="hold (default): don't inject entries whose English headword has "
        "a non-English word (likely OCR error) and list them in --review-file; "
        "warn: inject them but still list them; off: skip the check.",
    )
    parser.add_argument(
        "--wordlist",
        default=",".join(DEFAULT_WORDLISTS),
        help="Comma-separated English word lists; missing files are skipped.",
    )
    parser.add_argument("--review-file", default="reports/inject_headword_review.json")
    parser.add_argument("--removed", default="data/lexicon.removed.json",
                        help="entries removed earlier; their IDs are not re-injected")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    staged_files = [p.strip() for p in args.staged_files.split(",") if p.strip()]
    words = None
    if args.headword_check != "off":
        paths = [p.strip() for p in args.wordlist.split(",") if p.strip()]
        words = load_wordlist(paths)
        found = [p for p in paths if os.path.exists(p)]
        print(f"Headword check: {len(words)} words from {', '.join(found) or 'nothing'}")
        if not words:
            raise SystemExit("No word list found; pass --wordlist or --headword-check off.")
    inject_staged_entries_split(
        lexicon_file=args.lexicon,
        corpus_file=args.corpus,
        attestations_file=args.attestations,
        staged_files=staged_files,
        headword_check=args.headword_check,
        wordlist=words,
        review_file=args.review_file,
        removed_file=args.removed,
    )
