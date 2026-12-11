#!/usr/bin/env python3
"""Bootstrap thesaurus.synonyms_st from shared English headword meanings.

For each English headword that maps to multiple clean Sesotho headword forms,
the other Sesotho forms are added as `thesaurus.synonyms_st` on entries that
share that English headword. Existing synonyms_st values are preserved.

Dry-run by default. Writes only with --write.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

STOP = {
    'ho','ka','ea','e','le','la','a','ba','bo','ha','ke','mo','oa','o','re','sa','se','to',
    'na','ne','ng','me','di','li','lo','ma','wa','ya','tse','tsa','jo','jw','mme','leha',
}
GENERIC_ST = {'ho etsa', 'ho ba', 'ho nna', 'ho ba le', 'ho ya', 'ho ea', 'ho tseba'}


def norm_en(s: str) -> str:
    return re.sub(r'\s+', ' ', (s or '').strip().lower())


def clean_st(s: str) -> str:
    s = (s or '').strip().strip("'\"""''`")
    return re.sub(r'\s+', ' ', s).strip()


def norm_st(s: str) -> str:
    return clean_st(s).lower()


def load_en_words() -> set[str]:
    for p in ('/usr/share/dict/words', '/usr/dict/words'):
        path = Path(p)
        if path.exists():
            return {w.strip().lower() for w in path.open() if w.strip()}
    return set()


EN_WORDS = load_en_words()


def is_english_like(token: str, en_words: set[str]) -> bool:
    t = token.lower()
    if t in en_words:
        return True
    if len(t) > 4:
        for suf, repls in [
            ('ied', 'y'), ('ed', ''), ('ed', 'e'), ('ing', ''), ('ing', 'e'),
            ('ly', ''), ('ies', 'y'), ('es', ''), ('s', ''),
        ]:
            if t.endswith(suf):
                base = t[:-len(suf)] + repls
                if base in en_words:
                    return True
    return False


def is_junk_candidate(st: str, en: str, all_en_headwords: set[str]) -> bool:
    if not st:
        return True
    n = norm_st(st)
    if not n or n == en or n in all_en_headwords or n in GENERIC_ST:
        return True
    if len(n) <= 2 or any(c.isdigit() for c in n):
        return True
    parts = n.split()
    if len(parts) == 1:
        if n in STOP or (len(n) <= 3 and n.isascii()):
            return True
        if is_english_like(n, EN_WORDS) and n.isascii():
            return True
    else:
        if en in parts:
            return True
        ascii_tokens = [p for p in parts if p.isascii() and p not in STOP]
        if ascii_tokens:
            eng = sum(1 for p in ascii_tokens if is_english_like(p, EN_WORDS))
            if eng >= 2 and eng == len(ascii_tokens):
                return True
    if n.endswith('-') or n.startswith('-'):
        return True
    return False


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--lexicon', default='data/lexicon.json')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--max-synonyms', type=int, default=8)
    ap.add_argument('--limit', type=int, default=25, help='sample rows to print')
    args = ap.parse_args()

    lex = json.load(open(args.lexicon, encoding='utf-8'))
    all_en = {norm_en(e.get('headword_english')) for e in lex}

    en_to_st: dict[str, set[str]] = defaultdict(set)
    for e in lex:
        en = norm_en(e.get('headword_english'))
        if not en:
            continue
        for hw in e.get('headword_sesotho', []):
            st = clean_st(hw.get('orthographic', ''))
            if st and not is_junk_candidate(st, en, all_en):
                en_to_st[en].add(st)

    en_to_st_dedup: dict[str, dict[str, str]] = {}
    for en, sts in en_to_st.items():
        by_norm: dict[str, str] = {}
        for st in sts:
            n = norm_st(st)
            if n not in by_norm or len(st) > len(by_norm[n]):
                by_norm[n] = st
        en_to_st_dedup[en] = by_norm

    clusters = {en: v for en, v in en_to_st_dedup.items() if len(v) > 1}
    print(f'entries={len(lex)}')
    print(f'english_headwords_with_gt1_clean_sesotho={len(clusters)}')

    changed_entries = 0
    added_total = 0
    samples = []
    for e in lex:
        en = norm_en(e.get('headword_english'))
        cluster = clusters.get(en)
        if not cluster:
            continue
        own: set[str] = set()
        clean_own = []
        for hw in e.get('headword_sesotho', []):
            st = clean_st(hw.get('orthographic', ''))
            n = norm_st(st)
            if n:
                own.add(n)
            if st and not is_junk_candidate(st, en, all_en):
                clean_own.append(n)
        if not clean_own:
            continue
        cands = [(n, disp) for n, disp in cluster.items() if n not in own]
        cands.sort(key=lambda x: (len(x[0]), x[0]))
        cands = cands[:args.max_synonyms]
        if not cands:
            continue
        th = e.setdefault('thesaurus', {})
        existing = th.get('synonyms_st') or []
        seen = {norm_st(x) for x in existing}
        merged = list(existing)
        for _, disp in cands:
            ns = norm_st(disp)
            if ns and ns not in seen and ns not in own:
                merged.append(disp)
                seen.add(ns)
        if merged != existing:
            if len(samples) < args.limit:
                samples.append({
                    'entry_id': e.get('entry_id'),
                    'english': e.get('headword_english'),
                    'sesotho': [hw.get('orthographic') for hw in e.get('headword_sesotho', [])],
                    'added': [s for s in merged if norm_st(s) not in {norm_st(x) for x in existing}],
                    'final': merged,
                })
            th['synonyms_st'] = merged
            changed_entries += 1
            added_total += len(merged) - len(existing)

    print(f'changed_entries={changed_entries}')
    print(f'added_synonym_values={added_total}')
    print('samples=')
    for s in samples:
        print(' -', json.dumps(s, ensure_ascii=False))

    if args.write:
        bak = Path(args.lexicon).with_suffix('.json.bak_synonyms_st')
        if not bak.exists():
            bak.write_text(Path(args.lexicon).read_text(encoding='utf-8'), encoding='utf-8')
            print(f'backup={bak}')
        with open(args.lexicon, 'w', encoding='utf-8') as f:
            json.dump(lex, f, ensure_ascii=False, indent=2)
        print('wrote', args.lexicon)
    else:
        print('dry_run (no write)')


if __name__ == '__main__':
    main()
