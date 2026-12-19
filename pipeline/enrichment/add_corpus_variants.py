#!/usr/bin/env python3
"""Add corpus orthographic/morphological variants to existing senses.

Corpus text contains forms that do not appear in the lexicon headwords: tone
and diacritic variants (``rōna`` / ``rona``), locatives (``lefatšeng`` /
``lefatse``), plurals (``limela`` / ``semela``), subjunctive/causative final
vowels (``hlahise`` / ``hlahisa``) and possessives (``ntatae`` / ``ntata``).

For each missing corpus token this script finds a single existing lexicon term
it is a conservative variant of, then appends the variant to the sense that
already holds that term. Headwords are never changed, so no new duplicate
headword pairs can be created.

Filters: skip proper nouns (capitalised in the corpus), stopwords, tokens of
two characters or fewer, any form already present in the entry, and the forms
a reviewer ruled out for an entry (rejected_corpus_variants.tsv).

Dry-run by default. Writes only with --write.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set

STOPWORDS = {
    'ho', 'ka', 'ea', 'e', 'le', 'la', 'a', 'ba', 'bo', 'ha', 'ke', 'mo', 'oa',
    'o', 're', 'sa', 'se', 'to', 'na', 'ne', 'ng', 'me', 'di', 'li', 'lo', 'ma',
    'wa', 'ya', 'tse', 'tsa', 'jo', 'jw', 'mme', 'leha', 'hle', 'kapa', 'empa',
    'hoba', 'hore', 'ena', 'eo', 'sena', 'seo', 'tseo', 'batho', 'motho',
    'tsohle', 'ntho',
}

REJECTED = Path(__file__).with_name('rejected_corpus_variants.tsv')

CAPITALISED = re.compile(r"\b[A-ZÀ-Ý][a-zà-ÿ’'\-]+\b")


def normalize_tokens(text: str) -> List[str]:
    text = (text or '').lower().replace('\u2019', "'").replace('\u2018', "'")
    text = re.sub(r"['\-]", '', text)
    text = re.sub(r'[^a-z\u00e0-\u00ff\u0100-\u024f\s]', ' ', text)
    return [token for token in re.split(r'\s+', text) if token]


def strip_diacritics(token: str) -> str:
    decomposed = unicodedata.normalize('NFD', token)
    stripped = ''.join(c for c in decomposed if not unicodedata.combining(c))
    return stripped.replace('š', 'sh')


def plural_bases(token: str, terms: Set[str]) -> Set[str]:
    """Return conservative singular candidates for a plural token."""
    bases: Set[str] = set()
    if token.startswith(('li', 'di')) and len(token) - 2 >= 4:
        rest = token[2:]
        for prefix in ('se', 'n', ''):
            if prefix + rest in terms:
                bases.add(prefix + rest)
    if token.startswith('me') and len(token) - 2 >= 4:
        rest = token[2:]
        if 'mo' + rest in terms:
            bases.add('mo' + rest)
    return bases


def collect_terms(lexicon: Iterable[dict]) -> Set[str]:
    terms: Set[str] = set()
    for entry in lexicon:
        for headword in entry.get('headword_sesotho', []):
            terms.update(normalize_tokens(headword.get('orthographic', '')))
        for sense in entry.get('senses', []):
            for term in sense.get('sesotho_term', []):
                terms.update(normalize_tokens(term))
    return terms


def build_variant_map(
    lexicon: List[dict], corpus: List[dict]
) -> Dict[str, str]:
    terms = collect_terms(lexicon)
    by_normalized: Dict[str, Set[str]] = defaultdict(set)
    for term in terms:
        by_normalized[strip_diacritics(term)].add(term)

    frequencies: Counter = Counter()
    capitalised: Set[str] = set()
    for row in corpus:
        text = row.get('sesotho_text', '')
        frequencies.update(set(normalize_tokens(text)))
        capitalised.update(match.lower() for match in CAPITALISED.findall(text))

    missing = {
        token: count
        for token, count in frequencies.items()
        if token not in terms
        and token not in capitalised
        and len(token) > 2
        and token not in STOPWORDS
    }

    mapping: Dict[str, str] = {}
    for token in missing:
        normalized = strip_diacritics(token)
        candidates: Set[str] = set()

        # 1. Tone/diacritic-only variant.
        if normalized in by_normalized and token not in by_normalized[normalized]:
            candidates |= {term for term in by_normalized[normalized] if term != token}

        # 2. Locative -ng form.
        if not candidates and token.endswith('ng'):
            for base in {token[:-2], token[:-2] + 'e', token[:-2] + 'a'}:
                if strip_diacritics(base) in by_normalized:
                    candidates |= by_normalized[strip_diacritics(base)]

        # 3. Plural form.
        if not candidates:
            candidates = plural_bases(token, terms)

        # 4. Subjunctive/causative final -e for -a.
        if not candidates and token.endswith('e') and len(token) > 4:
            if strip_diacritics(token[:-1] + 'a') in by_normalized:
                candidates |= by_normalized[strip_diacritics(token[:-1] + 'a')]

        # 5. Possessive -e on a vowel-final noun.
        if not candidates and token.endswith('e') and len(token) > 5:
            base = token[:-1]
            if base[-1] in 'aeiou' and base in terms:
                candidates.add(base)

        candidates = {
            candidate
            for candidate in candidates
            if candidate not in STOPWORDS and len(candidate) > 2
        }
        if candidates:
            # Prefer the longest, most specific base form.
            mapping[token] = max(sorted(candidates), key=len)

    return mapping


def load_rejected(path: Path = REJECTED) -> Dict[str, Set[str]]:
    """Entry ID -> the variants a reviewer ruled out for that entry."""
    rejected: Dict[str, Set[str]] = defaultdict(set)
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if line and not line.startswith('#'):
            entry_id, _english, variant = line.split('\t')
            rejected[entry_id].add(variant)
    return rejected


def apply_variants(
    lexicon: List[dict], mapping: Dict[str, str], rejected: Optional[Dict[str, Set[str]]] = None,
) -> tuple[int, int, List[dict]]:
    reverse: Dict[str, Set[str]] = defaultdict(set)
    for variant, base in mapping.items():
        reverse[base].add(variant)

    changed = 0
    added = 0
    samples: List[dict] = []

    for entry in lexicon:
        present: Set[str] = set((rejected or {}).get(entry.get('entry_id'), ()))
        for headword in entry.get('headword_sesotho', []):
            present.update(normalize_tokens(headword.get('orthographic', '')))
        for sense in entry.get('senses', []):
            for term in sense.get('sesotho_term', []):
                present.update(normalize_tokens(term))

        # Map each sense to the variants of the terms it contains.
        sense_additions: Dict[int, List[str]] = defaultdict(list)
        for index, sense in enumerate(entry.get('senses', [])):
            for term in sense.get('sesotho_term', []):
                for token in normalize_tokens(term):
                    for variant in reverse.get(token, set()):
                        if variant not in present:
                            sense_additions[index].append(variant)

        # If a base only appears as a headword, attach to the first sense.
        if not sense_additions:
            for headword in entry.get('headword_sesotho', []):
                for token in normalize_tokens(headword.get('orthographic', '')):
                    for variant in reverse.get(token, set()):
                        if variant not in present:
                            sense_additions[0].append(variant)

        entry_added: List[str] = []
        for index, variants in sense_additions.items():
            unique = sorted({v for v in variants if v not in present})
            if not unique:
                continue
            unique = unique[:5]
            entry['senses'][index].setdefault('sesotho_term', []).extend(unique)
            present.update(unique)
            entry_added.extend(unique)

        if entry_added:
            changed += 1
            added += len(entry_added)
            if len(samples) < 10:
                samples.append({
                    'entry_id': entry.get('entry_id'),
                    'headword_english': entry.get('headword_english'),
                    'sesotho': [
                        headword.get('orthographic')
                        for headword in entry.get('headword_sesotho', [])
                    ],
                    'added': entry_added,
                })

    return changed, added, samples


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lexicon', default='data/lexicon.json')
    parser.add_argument('--corpus', default='data/corpus.json')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--limit', type=int, default=10)
    args = parser.parse_args()

    lexicon_path = Path(args.lexicon)
    lexicon = json.loads(lexicon_path.read_text(encoding='utf-8'))
    corpus = json.loads(Path(args.corpus).read_text(encoding='utf-8'))

    mapping = build_variant_map(lexicon, corpus)
    changed, added, samples = apply_variants(lexicon, mapping, load_rejected())

    print(f'variant_forms_found={len(mapping)}')
    print(f'entries_changed={changed}')
    print(f'variants_added={added}')
    print('samples=')
    for sample in samples[:args.limit]:
        print(' -', json.dumps(sample, ensure_ascii=False))

    if args.write and changed:
        lexicon_path.write_text(
            json.dumps(lexicon, ensure_ascii=False, indent=2), encoding='utf-8'
        )
        print(f'wrote {lexicon_path}')
    else:
        print('dry_run (no write)')


if __name__ == '__main__':
    main()
