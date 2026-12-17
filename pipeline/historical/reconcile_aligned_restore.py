#!/usr/bin/env python3
"""Reconcile the aligned-snapshot restore with the historical apply scripts.

The restore brought back an older aligned lexicon snapshot
(data/lexicon.json) alongside the current readers and apply scripts.  This
script replays the historical batch on top of that snapshot using the same
modules the tests exercise, so running it from the clean snapshot reproduces
the reconciled lexicon deterministically:

  1. clean OCR noise from Sesotho headwords and terms (the restore rolled
     back clean_sesotho_fields);
  2. normalize merged sense ids (Casalis host-scoped -> st_CAS_<id>.sense_1,
     Mabille qualified -> bare staged sense id), remapping attestations;
  3. inject the one recovered homograph (st_MAB_A_a1e566e6) missing from the
     snapshot and restore the two Paroz recoveries still at their raw OCR;
  4. revive missing Mabille rows and run every Mabille reader/apply pass;
  5. run the Paroz apply chain (dropping the grammar-label leftovers);
  6. run the Jacottet apply chain;
  7. run the Casalis G-O page reader and trim the held file;
  7b. restore branch-only entries and merged_from links from the joined
      dictionary, drop placeholder entries/examples, and keep listed removed
      or absorbed entries out of the lexicon;
  8. merge remaining duplicate English+Sesotho headword pairs.

Dry-run by default.  Writes only with --write.
"""
from __future__ import annotations

import argparse
import collections
import importlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "pipeline" / "export"))

import clean_sesotho_fields as clean_mod  # noqa: E402
import fix_casalis_go_pages as casalis  # noqa: E402
import revive_missing_entries as revive_mod  # noqa: E402

CASALIS_MERGED = {
    ("st_G8_003", "st_G8_003.sense_1"): "st_CAS_H_d8e4c44c.sense_1",
    ("st_G25_EX_03", "st_G25_EX_03.sense_1"): "st_CAS_H_44a209eb.sense_1",
    ("st_G10_005", "st_G10_005.sense_1_2"): "st_CAS_H_a64ef2cc.sense_1",
    ("st_G48_EX_02", "st_G48_EX_02.sense_1"): "st_CAS_I_a7267239.sense_1",
    ("st_M_0403", "st_M_0403.sense_1"): "st_CAS_K_ce901fb7.sense_1",
    ("st_G13_014", "st_G13_014.sense_1_2"): "st_CAS_L_bb167894.sense_1",
    ("st_G1_005", "st_G1_005.sense_1_2"): "st_CAS_P138_099531c8.sense_1",
}

MABILLE_READER_NAMES = list(revive_mod.MABILLE_READERS)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def dump(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def merge_removed(removed, newly):
    """Append records whose entry_id is not already in `removed`."""
    seen = {e["entry_id"] for e in removed}
    added = []
    for e in newly:
        eid = e["entry_id"]
        if eid in seen:
            continue
        removed.append(e)
        seen.add(eid)
        added.append(e)
    return added


def _norm(value):
    return " ".join(str(value or "").split()).casefold().strip(" .,;:")


def _without_usage_example(value):
    """Drop the legacy `usage_example` field the lexicon no longer carries."""
    if isinstance(value, dict):
        return {k: _without_usage_example(v) for k, v in value.items()
                if k != "usage_example"}
    if isinstance(value, list):
        return [_without_usage_example(v) for v in value]
    return value


def finish_lexicon(lexicon, removed):
    """Apply branch-quality cleanup and recover entries lost by the restore.

    1. Restore branch entries listed in dictionary.joined.json that the
       restored snapshot dropped and no later reader recreated.
    2. Copy merged_from links from joined.json (old Casalis duplicate merges
       the restore lost), then drop entries that are listed as removed or
       absorbed in another entry's merged_from.
    3. Remove placeholder entries (defined only as their English headword)
       into removed.json, and strip 'x: x' placeholder examples from the rest.
    """
    joined_list = load(ROOT / "data/dictionary.joined.json")
    joined_by = {e["entry_id"]: e for e in joined_list}
    present = {e["entry_id"] for e in lexicon}
    gone = {e["entry_id"] for e in removed}
    merged = {m for e in lexicon for m in e.get("merged_from") or []}

    restored = []
    for entry in joined_list:
        eid = entry["entry_id"]
        if eid in present or eid in gone or eid in merged:
            continue
        rec = _without_usage_example(json.loads(json.dumps(entry, ensure_ascii=False)))
        lexicon.append(rec)
        present.add(eid)
        restored.append(eid)

    linked = 0
    headwords = 0
    for entry in lexicon:
        base = joined_by.get(entry["entry_id"])
        if base is None:
            continue
        have = entry.get("merged_from") or []
        add = [m for m in base.get("merged_from") or [] if m not in have]
        if add:
            entry["merged_from"] = have + add
            linked += len(add)
        if (not str(entry.get("headword_english") or "").strip()
                and str(base.get("headword_english") or "").strip()):
            entry["headword_english"] = base["headword_english"]
            headwords += 1

    # A restored duplicate that was absorbed in the branch host loses its
    # standalone entry below; keep the sense the joined host expects under its
    # merged sense id (e.g. old Casalis K/L duplicates with a page read) by
    # moving it into the host first.
    host_for = {m: e for e in lexicon for m in e.get("merged_from") or []}
    moved = 0
    for entry in lexicon:
        host = host_for.get(entry["entry_id"])
        if host is None:
            continue
        base = joined_by.get(host["entry_id"]) or {}
        expected = {s["sense_id"] for s in base.get("senses") or []}
        have = {s["sense_id"] for s in host.get("senses") or []}
        for sense in entry.get("senses") or []:
            sid = sense["sense_id"]
            if sid in expected and sid not in have:
                host.setdefault("senses", []).append(
                    json.loads(json.dumps(sense, ensure_ascii=False)))
                have.add(sid)
                moved += 1

    placeholders = []
    kept = []
    for entry in lexicon:
        headword = _norm(entry.get("headword_english"))
        senses = entry.get("senses") or []
        if headword and all(_norm(s.get("definition_en")) == headword for s in senses):
            placeholders.append(entry)
        else:
            kept.append(entry)
    lexicon = kept
    added = merge_removed(removed, [dict(e, removed_reason="placeholder_entry")
                                    for e in placeholders])

    examples = 0
    for entry in lexicon:
        for sense in entry.get("senses") or []:
            left, _, right = str(sense.get("example") or "").partition(":")
            if _norm(left) and _norm(left) == _norm(right):
                sense.pop("example", None)
                examples += 1

    gone = {e["entry_id"] for e in removed}
    merged = {m for e in lexicon for m in e.get("merged_from") or []}
    before = len(lexicon)
    lexicon = [e for e in lexicon
               if e["entry_id"] not in gone and e["entry_id"] not in merged]
    dropped = before - len(lexicon)

    print(f"  {'finish_lexicon':28s} restored={len(restored):3d} "
          f"linked={linked:3d} headwords={headwords:2d} moved_senses={moved:2d} "
          f"placeholders={len(placeholders):5d} "
          f"added_removed={len(added):5d} stripped_examples={examples:3d} "
          f"dropped_overlap={dropped:3d}")
    return lexicon, removed


def rename_sense(sense_id_map, lexicon, attestations):
    """Rename sense ids in `sense_id_map` and remap attestations."""
    by_sense = {s["sense_id"]: s for e in lexicon for s in e["senses"]}
    renamed = 0
    for host, old, new in sense_id_map:
        s = by_sense.get(old)
        if s is None:
            if new in by_sense:
                continue  # already normalized
            raise KeyError(f"{host}: sense {old} not found")
        if new in by_sense:
            raise KeyError(f"{new}: target sense id already exists")
        s["sense_id"] = new
        by_sense[new] = s
        renamed += 1
    remap = {old: new for _host, old, new in sense_id_map}
    for a in attestations:
        sid = a.get("sense_id")
        if sid in remap:
            a["sense_id"] = remap[sid]
    return renamed


def reconcile(lexicon, removed, attestations):
    # 1. The restored snapshot predates clean_sesotho_fields, so the Jacottet
    #    reviewers (which match cleaned headwords) and headword checks need it.
    #    Entries that already carry a reviewer gloss_source are not re-cleaned:
    #    the later Jacottet/Paroz passes write accepted root spellings with a
    #    leading hyphen ("-ne", "-bē"), which clean_sesotho would strip.
    stats = collections.Counter()
    for entry in lexicon:
        senses = entry.get("senses") or []
        if senses and senses[0].get("gloss_source"):
            continue
        clean_mod.clean_entry(entry, stats)
    print(f"cleaned sesotho fields: {dict(stats)}")

    # 2. Normalize merged sense ids so the readers and split_homographs see the
    #    staged ids they expect.
    cas_map = [(host, old, new) for (host, old), new in CASALIS_MERGED.items()]
    n_cas = rename_sense(cas_map, lexicon, attestations)

    by_sense = {s["sense_id"]: e["entry_id"] for e in lexicon for s in e["senses"]}
    mab_map = []
    for name in MABILLE_READER_NAMES:
        mod = importlib.import_module(name)
        for row in mod.load_rows(ROOT / mod.DATA):
            eid = row["entry_id"]
            if not eid.endswith("_s1") or eid in by_sense:
                continue
            matches = [sid for sid in by_sense if sid.endswith("." + eid)]
            if not matches:
                continue
            if len(matches) != 1:
                raise ValueError(f"{eid}: ambiguous qualified sense ids {matches}")
            old = matches[0]
            mab_map.append((by_sense[old], old, eid))
    n_mab = rename_sense(mab_map, lexicon, attestations)
    print(f"renamed senses: casalis={n_cas} mabille={n_mab}")

    # 3. The one recovered homograph absent from the restored snapshot.
    present = {e["entry_id"] for e in lexicon}
    gone_ids = {e["entry_id"] for e in removed}
    joined = {e["entry_id"]: e for e in load(ROOT / "data/dictionary.joined.json")}
    injected = []
    for eid in ("st_MAB_A_a1e566e6",):
        if eid not in present and eid not in gone_ids:
            lexicon.append(json.loads(json.dumps(joined[eid], ensure_ascii=False)))
            present.add(eid)
            injected.append(eid)
    print(f"injected recovered homographs: {len(injected)}")

    # Restore the recovered homographs whose raw OCR correction never got a
    # later apply pass: st_PAR_d735f8f2 (mosi, not "most") and
    # st_PAR_a9dc82c1 (to repent, not "to tepent"). Only touch entries still
    # equal to the raw staged Paroz line, so later page-image re-reads win.
    recovered = load(ROOT / "historical/staged/staged_recovered_homographs.json")
    par_staged_by_id = {e["entry_id"]: e for e in load(ROOT / "pipeline/../historical/staged/staged_paroz_final.json")
                        if e.get("entry_id")}
    by_id = {e["entry_id"]: e for e in lexicon}
    rec_fixed = []
    for rec in recovered:
        eid = rec["entry_id"]
        if not eid.startswith("st_PAR_"):
            continue
        e = by_id.get(eid)
        base = par_staged_by_id.get(eid)
        if e is None or base is None:
            continue
        hs = e.get("headword_sesotho") or []
        cur_hw = hs[0].get("orthographic", "") if hs else ""
        cur_gl = e["senses"][0].get("definition_en", "")
        base_hw = base["headword_sesotho"][0]["orthographic"]
        base_gl = base["senses"][0].get("definition_en", "")
        if (cur_hw, cur_gl) != (base_hw, base_gl):
            continue
        new_hw = rec["headword_sesotho"][0]["orthographic"]
        new_gl = rec["senses"][0]["definition_en"]
        if (new_hw, new_gl) == (cur_hw, cur_gl):
            continue
        e["headword_sesotho"][0]["orthographic"] = new_hw
        if e.get("syllables") in ([cur_hw], []):
            e["syllables"] = [new_hw]
        if e.get("morphology", {}).get("root") in (cur_hw, ""):
            e["morphology"]["root"] = new_hw
        sense = e["senses"][0]
        rec_sid = rec["senses"][0]["sense_id"]
        if sense.get("sense_id") == f"{eid}.{rec_sid}":
            sense["sense_id"] = rec_sid
        sense["definition_en"] = new_gl
        sense["sesotho_term"] = [new_hw if t == cur_hw else t for t in sense.get("sesotho_term", [])]
        if rec.get("recovery_note"):
            sense["gloss_source"] = ("Paroz 1946; recovered 2026-11-30 (dropped by the old "
                                     "same-spelling inject rule); " + rec["recovery_note"])
        rec_fixed.append(eid)
    print(f"restored recovered-homograph OCR fixes: {rec_fixed}")

    # 3. Mabille revival + readers.
    repeat = revive_mod.revive(lexicon, removed, limit_report=0)
    lexicon = repeat[0]

    def run_mabille(name, staged=False):
        nonlocal lexicon, removed
        mod = importlib.import_module(name)
        rows = mod.load_rows(ROOT / mod.DATA)
        if staged:
            st = [s for path in mod.STAGED for s in load(ROOT / path)]
            lexicon, newly, changed = mod.apply(lexicon, removed, rows, st)
        else:
            result = mod.apply(lexicon, removed, rows)
            if len(result) == 2:
                lexicon, changed = result
                newly = []
            else:
                lexicon, newly, changed = result
        added = merge_removed(removed, newly)
        print(f"  {name:28s} changed={len(changed):4d} newly_removed={len(newly):3d} added={len(added):3d}")

    for name in ("fix_mabille_batch_3", "fix_mabille_batch_4", "fix_mabille_batch_5",
                 "fix_mabille_batch_6", "fix_mabille_batch_7"):
        run_mabille(name)
    run_mabille("fix_mabille_batches_8_9", staged=True)
    for name in ("fix_mabille_batch_10", "fix_mabille_batch_11", "fix_mabille_batch_12",
                 "add_mabille_p66", "add_mabille_pp77_81", "add_mabille_pp89_91"):
        run_mabille(name)

    import fix_mabille_labels as ml
    import fix_mabille_pos as mp
    lexicon, newly, changes = ml.apply(lexicon, removed, ml.staged_labels())
    merge_removed(removed, newly)
    print(f"  {'fix_mabille_labels':28s} changes={len(changes):4d} newly_removed={len(newly):3d}")
    print(f"  {'fix_mabille_pos':28s} changes={len(mp.apply(lexicon)):4d}")

    # 5. Paroz apply chain.
    import fix_paroz_leftovers as fl
    import fix_paroz_misread_headwords as fm
    import fix_paroz_noun_class as nc
    import fix_paroz_pos as fp
    import fix_paroz_split_lines as fs
    par_raw = load(ROOT / fp.RAW)
    par_staged_list = load(ROOT / fp.STAGED)
    par_staged = {e["entry_id"]: e for e in par_staged_list if e.get("entry_id")}
    line_of = {s["entry_id"]: r["_raw"] for s, r in zip(par_staged_list, par_raw) if s.get("entry_id")}

    # The restored snapshot also carries Paroz grammar labels ("augmentative",
    # "causative", ...) with no Sesotho headword or term. They are grammar
    # index noise, not dictionary entries.
    grammar = []
    for e in lexicon:
        hs = e.get("headword_sesotho") or []
        orth = (hs[0].get("orthographic") or "").strip() if hs else ""
        senses = e.get("senses") or []
        if (e["entry_id"].startswith("st_PAR_") and e["entry_id"] not in fs.NEW
                and not orth and e.get("headword_english") and len(senses) == 1
                and senses[0].get("definition_en") == e["headword_english"]
                and not senses[0].get("sesotho_term")):
            grammar.append(e)
    if grammar:
        gids = {e["entry_id"] for e in grammar}
        lexicon = [e for e in lexicon if e["entry_id"] not in gids]
        merge_removed(removed, [dict(e, removed_reason="paroz_grammar_index") for e in grammar])
    print(f"  {'drop paroz grammar labels':28s} dropped={len(grammar):3d}")

    lexicon, newly, notes = fs.apply(lexicon, removed, par_staged)
    merge_removed(removed, newly)
    print(f"  {'fix_paroz_split_lines':28s} newly_removed={len(newly):3d} notes={len(notes)}")
    lexicon, newly, notes = fl.apply(lexicon, line_of)
    merge_removed(removed, newly)
    print(f"  {'fix_paroz_leftovers':28s} newly_removed={len(newly):3d} notes={len(notes)}")
    print(f"  {'fix_paroz_misread_headwords':28s} changes={len(fm.apply(lexicon)):4d}")
    print(f"  {'fix_paroz_pos':28s} changes={len(fp.apply(lexicon, par_raw, par_staged_list)):4d}")
    print(f"  {'fix_paroz_noun_class':28s} changes={len(nc.apply(lexicon, par_raw, par_staged_list)):4d}")
    print(f"  {'paroz sync_roots':28s} changes={len(fm.sync_roots(lexicon)):4d}")

    # 6. Jacottet apply chain.
    import fix_jacottet_column_audit as ca
    import fix_jacottet_headwords as jh
    import fix_jacottet_lost_glosses as jl
    import fix_jacottet_misread_headwords as jm
    import fix_jacottet_pos as jp
    import fix_jacottet_split_lines as js
    import rebuild_jacottet_verbs as jv
    import review_jacottet_fragments as jr
    import repair_jacottet_fragments as rjf

    jac_raw = load(ROOT / jp.RAW)
    jac_staged_list = load(ROOT / jp.STAGED)
    jac_staged = {e["entry_id"]: e for e in jac_staged_list if e.get("entry_id")}

    kept, removed_entries, fixed, missing, notes = jr.apply_decisions(
        lexicon, attestations, load(ROOT / rjf.RAW))
    lexicon = kept
    merge_removed(removed, removed_entries)
    print(f"  {'review_jacottet_fragments':28s} fixed={len(fixed):3d} removed={len(removed_entries):3d}")

    # The restored snapshot never had the 14 real entries split off by the old
    # parse; the column audit rebuilds them from their removed fragment record.
    # Seed those records from staged so the audit can restore them.
    known_ids = {e["entry_id"] for e in lexicon} | {e["entry_id"] for e in removed}
    seeded = []
    for eid in ca.RESTORE:
        if eid in known_ids:
            continue
        rec = dict(jac_staged[eid], removed_reason="jacottet_fragment_never_injected")
        removed.append(rec)
        known_ids.add(eid)
        seeded.append(eid)
    if seeded:
        print(f"  {'seed jacottet restores':28s} seeded={len(seeded):3d}")

    lexicon, removed, newly, notes, n_restored, n_added = ca.apply(lexicon, removed, attestations)
    merge_removed(removed, newly)
    print(f"  {'fix_jacottet_column_audit':28s} restored={n_restored:2d} added={n_added:2d} dropped={len(newly):2d}")

    print(f"  {'fix_jacottet_misread_headwords':28s} changes={len(jm.apply(lexicon)):4d}")

    kept, removed_entries, fixed, notes = jl.apply_fixes(lexicon, attestations)
    lexicon = kept
    merge_removed(removed, removed_entries)
    print(f"  {'fix_jacottet_lost_glosses':28s} fixed={len(fixed):3d} removed={len(removed_entries):3d}")

    kept, removed_entries, fixed, notes = jh.apply_fixes(lexicon, attestations)
    lexicon = kept
    merge_removed(removed, removed_entries)
    print(f"  {'fix_jacottet_headwords':28s} fixed={len(fixed):3d} removed={len(removed_entries):3d}")

    lexicon, newly, notes = js.apply(lexicon, removed, jac_staged, attestations)
    merge_removed(removed, newly)
    print(f"  {'fix_jacottet_split_lines':28s} newly_removed={len(newly):3d} notes={len(notes)}")

    print(f"  {'fix_jacottet_pos':28s} changes={len(jp.apply(lexicon, jac_raw, jac_staged_list)):4d}")

    lexicon, removed, newly, counts = jv.apply(lexicon, removed, attestations)
    merge_removed(removed, newly)
    print(f"  {'rebuild_jacottet_verbs':28s} counts={counts}")

    # 7. Casalis G-O pages.
    read_rows = casalis.load_rows(ROOT / casalis.DATA)
    read_ids = {r["entry_id"] for r in read_rows}
    held_all = load(ROOT / casalis.HELD)
    held_pages = {x["entry_id"]: x["pdf_pages"] for x in held_all}
    dropped = [dict(e, removed_reason=casalis.REASON) for e in lexicon
               if e["entry_id"] in casalis.LEX_DUPLICATES]
    unread_held = {eid: pages for eid, pages in held_pages.items() if eid not in read_ids}
    lexicon, changed = casalis.apply(lexicon, read_rows, unread_held,
                                     casalis.load_modern(ROOT / casalis.MODERN))
    merge_removed(removed, dropped)
    print(f"  {'fix_casalis_go_pages':28s} changed={len(changed):4d} dropped_dups={len(dropped):2d}")

    # 7b. Restore branch-only entries and merged links lost by the restore,
    #     drop placeholder entries/examples, and enforce removed/merged exclusion.
    lexicon, removed = finish_lexicon(lexicon, removed)

    # 8. Merge remaining duplicate English+Sesotho headword pairs (the restored
    #    snapshot has Casalis F old OCR copies beside the staged F entries),
    #    relinking and de-duplicating attestations as the repo's merge tool does.
    import merge_duplicate_entries as md
    before_merge = {e["entry_id"]: e for e in lexicon}
    lexicon, attestations, _review, merge_stats = md.merge_duplicates(lexicon, attestations)
    kept_ids = {e["entry_id"] for e in lexicon}
    merged_away = [dict(e, removed_reason="duplicate_headword_merge")
                   for eid, e in before_merge.items() if eid not in kept_ids]
    merge_removed(removed, merged_away)
    print(f"  {'merge_duplicate_entries':28s} {dict(merge_stats)}")

    return lexicon, removed, attestations


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lexicon", default="data/lexicon.json")
    parser.add_argument("--removed", default="data/lexicon.removed.json")
    parser.add_argument("--attestations", default="data/attestations.json")
    parser.add_argument("--held", default=casalis.HELD)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()

    lexicon = load(args.lexicon)
    removed = load(args.removed)
    attestations = load(args.attestations)
    before = len(lexicon)

    lexicon, removed, attestations = reconcile(lexicon, removed, attestations)

    print(f"lexicon {before} -> {len(lexicon)}; removed {len(removed)}; attestations {len(attestations)}")

    read_ids = {r["entry_id"] for r in casalis.load_rows(ROOT / casalis.DATA)}
    held_all = load(args.held)
    held_kept = [x for x in held_all if x["entry_id"] not in read_ids]
    print(f"held {len(held_all)} -> {len(held_kept)}")

    if args.write:
        dump(args.lexicon, lexicon)
        dump(args.removed, removed)
        dump(args.attestations, attestations)
        dump(args.held, held_kept)
        print("wrote lexicon, removed, attestations and held")
    else:
        print("dry_run (no write)")


if __name__ == "__main__":
    main()
