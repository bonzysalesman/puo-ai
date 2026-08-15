#!/usr/bin/env python3
"""Seed noun_class_lexicon with high-frequency Sesotho words.
Usage: python3 pipeline/init/seed_lexicon_expanded.py [--db data/pems_core.db]
"""
import json
import sqlite3
import argparse
from pathlib import Path


def seed_lexicon_expanded(db_path, lexicon_json):
    """Load high-frequency word list and insert into noun_class_lexicon."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    with open(lexicon_json, 'r', encoding='utf-8') as f:
        entries = json.load(f)

    inserted = 0
    updated = 0
    for entry in entries:
        term = entry.get('term', '').lower()
        root = entry.get('root', term).lower()
        class_id = entry.get('class_id')
        freq_score = float(entry.get('frequency_score', 1.0))
        is_proper = int(entry.get('is_proper_noun', 0))

        if not term or not class_id:
            continue

        try:
            # Try insert first
            cursor.execute("""
                INSERT INTO noun_class_lexicon (term, root, class_id, is_proper_noun, frequency_score)
                VALUES (?, ?, ?, ?, ?)
            """, (term, root, class_id, is_proper, freq_score))
            inserted += 1
        except sqlite3.IntegrityError:
            # Term already exists, update frequency
            cursor.execute("""
                UPDATE noun_class_lexicon SET frequency_score = MAX(frequency_score, ?)
                WHERE term = ?
            """, (freq_score, term))
            updated += 1

    conn.commit()
    conn.close()
    print(f"Seeded {inserted} new entries, updated {updated} existing entries into {db_path}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--db', default='data/pems_core.db')
    parser.add_argument('--lexicon', default='data/pems_high_frequency_lexicon.json')
    args = parser.parse_args()

    lexicon_path = Path(args.lexicon)
    if not lexicon_path.exists():
        print(f"Lexicon file not found: {args.lexicon}")
        exit(1)

    seed_lexicon_expanded(args.db, args.lexicon)
