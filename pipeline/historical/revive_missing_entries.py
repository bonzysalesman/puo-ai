#!/usr/bin/env python3
"""Re-create the Mabille entries that the aligned-snapshot restore dropped.

The batch readers under ``pipeline/historical/`` turn a page-image transcription
(``historical/mabille/*_read.tsv`` / ``*_reread.tsv``) into lexicon entries. Most
of those readers were later changed to refuse new rows (``prefix="\\0"``, "every
ID must already be an entry") because at the time every row had been injected.

The 2026-12 restore of the aligned 23k snapshot replaced that history with a
lexicon that is missing whole page ranges - batch 12 and pp. 77-81 are absent
entirely. This script re-creates exactly the rows that are neither in the
lexicon nor listed in ``data/lexicon.removed.json``, using each reader's own
``_new_entry`` / ``pos_items`` / ``_set_sense`` so the result is byte-identical
to what a first-time injection would have produced.

Rows whose ID ends in ``_s1`` describe a sense merged into another entry; they
are reported and skipped rather than invented as standalone entries.

Dry-run by default. Writes only with --write.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import add_mabille_pp89_91 as shared  # noqa: E402

# Readers whose rows are page-image transcriptions of Mabille, in page order.
MABILLE_READERS = [
    'fix_mabille_batch_3',
    'fix_mabille_batch_4',
    'fix_mabille_batch_5',
    'fix_mabille_batch_6',
    'fix_mabille_batch_7',
    'fix_mabille_batches_8_9',
    'fix_mabille_batch_10',
    'fix_mabille_batch_11',
    'fix_mabille_batch_12',
    'add_mabille_p66',
    'add_mabille_pp77_81',
    'add_mabille_pp89_91',
]


def module_source(module) -> str:
    return getattr(module, 'SOURCE', shared.SOURCE)


def module_derivation(module, row: dict) -> str:
    return getattr(module, 'DERIVATION', f"Historical Entry (Mabille p. {row['page']})")


def build_entry(module, row: dict) -> dict:
    """Create the entry the reader would have created for this row."""
    new_entry = getattr(module, '_new_entry', shared._new_entry)
    set_sense = getattr(module, '_set_sense', shared._set_sense)
    pos_items = getattr(module, 'pos_items', shared.pos_items)
    try:
        entry = new_entry(row, module_derivation(module, row))
    except TypeError:
        entry = new_entry(row)
    entry['pos'] = pos_items(row['pos'])
    try:
        set_sense(entry['senses'][0], row, module_source(module))
    except TypeError:
        set_sense(entry['senses'][0], row)
    return entry


def revive(
    lexicon: List[dict], removed: List[dict], limit_report: int = 10
) -> Tuple[List[dict], List[dict], int]:
    present = {entry['entry_id'] for entry in lexicon}
    sense_ids = {sense['sense_id'] for entry in lexicon for sense in entry.get('senses', [])}
    gone = {entry['entry_id'] for entry in removed}

    added: List[dict] = []
    samples: List[dict] = []
    skipped_senses = 0
    per_reader: Dict[str, int] = {}

    for name in MABILLE_READERS:
        module = __import__(name)
        rows = module.load_rows(ROOT / module.DATA)
        created = 0
        for row in rows:
            entry_id = row['entry_id']
            if entry_id.endswith('_s1'):
                if (entry_id not in present and entry_id not in sense_ids
                        and entry_id not in gone):
                    skipped_senses += 1
                continue
            if entry_id in present or entry_id in sense_ids or entry_id in gone:
                continue
            entry = build_entry(module, row)
            lexicon.append(entry)
            present.add(entry_id)
            added.append(entry)
            created += 1
            if len(samples) < limit_report:
                samples.append({
                    'reader': name,
                    'entry_id': entry_id,
                    'headword': row['headword'],
                    'page': row['page'],
                    'gloss': row['gloss'],
                })
        per_reader[name] = created

    for name, count in per_reader.items():
        print(f'  {name:28s} +{count}')
    print(f'  merged-sense rows skipped      {skipped_senses}')
    return lexicon, samples, skipped_senses


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lexicon', default='data/lexicon.json')
    parser.add_argument('--removed', default='data/lexicon.removed.json')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--limit', type=int, default=10)
    args = parser.parse_args()

    lexicon_path = Path(args.lexicon)
    lexicon = json.loads(lexicon_path.read_text(encoding='utf-8'))
    removed = json.loads(Path(args.removed).read_text(encoding='utf-8'))

    before = len(lexicon)
    lexicon, samples, skipped = revive(lexicon, removed, args.limit)

    print(f'entries={before} -> {len(lexicon)}')
    print(f'entries_created={len(lexicon) - before}')
    print(f'merged_sense_rows_skipped={skipped}')
    print('samples=')
    for sample in samples:
        print(' -', json.dumps(sample, ensure_ascii=False))

    if args.write and len(lexicon) > before:
        lexicon_path.write_text(
            json.dumps(lexicon, ensure_ascii=False, indent=2), encoding='utf-8'
        )
        print(f'wrote {lexicon_path}')
    else:
        print('dry_run (no write)')


if __name__ == '__main__':
    main()
