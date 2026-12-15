#!/usr/bin/env python3
"""Expand ``thesaurus.synonyms_st`` with corpus-attested Sesotho renderings.

For each English headword, the lexicon already contains several Sesotho terms
across its entries. This script adds a term as a synonym only when the parallel
corpus supports it:

* it appears in at least two verses whose English text contains the entry's
  English headword, or
* it appears in one such verse *and* at least two lexicon entries for that
  English headword list it.

The English side is matched with light suffix normalisation (``judging`` ->
``judge``), so inflected forms still count. Proper nouns, stopwords, very short
tokens, candidates equal to the English headword, and forms already present on
the entry are skipped.

Before expanding, ``synonyms_st`` values that merely repeat one of the entry's
own headwords or sense terms (differing only by a trailing period or tone mark)
are pruned.

Dry-run by default. Writes only with --write.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Set, Tuple

STOPWORDS = {
    'ho', 'ka', 'ea', 'e', 'le', 'la', 'a', 'ba', 'bo', 'ha', 'ke', 'mo', 'oa',
    'o', 're', 'sa', 'se', 'to', 'na', 'ne', 'ng', 'me', 'di', 'li', 'lo', 'ma',
    'wa', 'ya', 'tse', 'tsa', 'jo', 'jw', 'mme', 'leha', 'hle', 'kapa', 'empa',
    'hoba', 'hore', 'ena', 'eo', 'sena', 'seo', 'tseo', 'batho', 'motho',
    'tsohle', 'ntho',
}
# Quantifiers that are part of a phrase but are not standalone synonyms.
GENERIC = {'ohle', 'mong', 'mashome', 'mane', 'mang', 'feela'}
CAPITALISED = re.compile(r"\b[A-ZÀ-Ý][a-zà-ÿ’'\-]+\b")


def normalize_tokens(text: str) -> List[str]:
    text = (text or '').lower().replace('\u2019', "'").replace('\u2018', "'")
    text = re.sub(r"['\-]", '', text)
    text = re.sub(r'[^a-z\u00e0-\u00ff\u0100-\u024f\s]', ' ', text)
    return [token for token in re.split(r'\s+', text) if token]


def normalize_english(text: str) -> str:
    return re.sub(r'\s+', ' ', (text or '').strip().lower())


def english_tokens(text: str) -> Set[str]:
    words = re.findall(r'[a-z]+', (text or '').lower())
    return {english_lemma(word) for word in words if len(word) > 1}


def english_lemma(word: str) -> str:
    for suffix, replacement in (
        ('ies', 'y'), ('ing', ''), ('ing', 'e'), ('ed', ''), ('ed', 'e'),
        ('es', ''), ('s', ''),
    ):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[:-len(suffix)] + replacement
    return word


def is_bad(token: str, capitalised: Set[str]) -> bool:
    return (
        len(token) <= 3
        or token in STOPWORDS
        or token in GENERIC
        or token in capitalised
    )


def entry_term_set(entry: dict) -> Set[str]:
    terms: Set[str] = set()
    for headword in entry.get('headword_sesotho', []):
        terms.update(normalize_tokens(headword.get('orthographic', '')))
    for sense in entry.get('senses', []):
        for term in sense.get('sesotho_term', []):
            terms.update(normalize_tokens(term))
    return terms


def build_candidates(
    lexicon: List[dict], corpus: List[dict]
) -> Tuple[
    Dict[str, Set[str]],
    Dict[str, Counter],
    Counter,
    Set[str],
    List[Set[str]],
    List[Set[str]],
]:
    capitalised: Set[str] = set()
    corpus_sesotho: List[Set[str]] = []
    corpus_english: List[Set[str]] = []
    frequencies: Counter = Counter()

    for row in corpus:
        sesotho_tokens = set(normalize_tokens(row.get('sesotho_text', '')))
        corpus_sesotho.append(sesotho_tokens)
        corpus_english.append(english_tokens(row.get('english_text', '')))
        frequencies.update(sesotho_tokens)
        capitalised.update(
            match.lower() for match in CAPITALISED.findall(row.get('sesotho_text', ''))
        )

    en_to_terms: Dict[str, Set[str]] = defaultdict(set)
    en_to_term_counts: Dict[str, Counter] = defaultdict(Counter)
    for entry in lexicon:
        english = normalize_english(entry.get('headword_english'))
        if not english:
            continue
        terms = {
            term for term in entry_term_set(entry) if not is_bad(term, capitalised)
        }
        en_to_terms[english] |= terms
        for term in terms:
            en_to_term_counts[english][term] += 1

    return (
        en_to_terms,
        en_to_term_counts,
        frequencies,
        capitalised,
        corpus_sesotho,
        corpus_english,
    )


def parallel_support(
    english: str, term: str, corpus_sesotho: List[Set[str]], corpus_english: List[Set[str]]
) -> int:
    needed = english_tokens(english)
    if not needed:
        return 0
    return sum(
        1
        for sesotho, english_tokens_in_row in zip(corpus_sesotho, corpus_english)
        if term in sesotho and needed <= english_tokens_in_row
    )


def normalize_for_compare(text: str) -> str:
    """Compare headwords and synonyms ignoring case, punctuation and diacritics."""
    folded = unicodedata.normalize('NFD', (text or '').lower())
    folded = ''.join(c for c in folded if not unicodedata.combining(c))
    folded = re.sub(r'[^a-z\u00e0-\u00ff\s]', ' ', folded)
    return re.sub(r'\s+', ' ', folded).strip()


def prune_self_synonyms(lexicon: List[dict]) -> Tuple[int, int]:
    """Drop redundant ``synonyms_st`` values.

    Two kinds of redundancy are removed:

    * a value that merely repeats one of the entry's own headwords or sense
      terms, differing only by a trailing period or tone mark (an artefact of
      the original bootstrap);
    * a value that duplicates an earlier synonym once case, punctuation and
      tone marks are ignored.

    Returns ``(self_duplicates_removed, repeated_values_removed)``.
    """
    self_pruned = 0
    repeated = 0
    for entry in lexicon:
        thesaurus = entry.get('thesaurus')
        if not thesaurus:
            continue
        values = thesaurus.get('synonyms_st') or []
        if not values:
            continue
        own = {
            normalize_for_compare(headword.get('orthographic', ''))
            for headword in entry.get('headword_sesotho', [])
        }
        for sense in entry.get('senses', []):
            for term in sense.get('sesotho_term', []):
                own.add(normalize_for_compare(term))
        own.discard('')

        kept: List[str] = []
        seen = set()
        for value in values:
            normalized = normalize_for_compare(value)
            if normalized in own or normalized in seen:
                if normalized in own:
                    self_pruned += 1
                else:
                    repeated += 1
                continue
            seen.add(normalized)
            kept.append(value)

        if len(kept) != len(values):
            thesaurus['synonyms_st'] = kept
    return self_pruned, repeated


def expand(
    lexicon: List[dict],
    corpus: List[dict],
    max_per_entry: int = 3,
    min_support: int = 2,
    min_consensus: int = 2,
) -> Tuple[int, int, List[dict]]:
    """Add corpus-backed synonyms to ``thesaurus.synonyms_st``.

    A term qualifies when it is listed as a Sesotho form of the entry's English
    headword elsewhere in the lexicon *and* the parallel corpus supports it:
    either it appears in ``min_support`` verses translated with that headword,
    or it appears in at least one and at least ``min_consensus`` lexicon entries
    already gloss it that way.
    """
    (
        en_to_terms,
        en_to_counts,
        frequencies,
        capitalised,
        corpus_sesotho,
        corpus_english,
    ) = build_candidates(lexicon, corpus)

    changed = 0
    added = 0
    samples: List[dict] = []

    for entry in lexicon:
        english = normalize_english(entry.get('headword_english'))
        if not english:
            continue
        own = entry_term_set(entry)
        # Compare with the same folding used when pruning, so a tone mark or
        # trailing period cannot smuggle a duplicate back in.
        existing = {
            normalize_for_compare(value)
            for value in entry.get('thesaurus', {}).get('synonyms_st', [])
        }
        own_forms = {normalize_for_compare(term) for term in own}
        own_forms.discard('')

        candidates = []
        for term in en_to_terms.get(english, set()):
            if term in own or term == english:
                continue
            folded = normalize_for_compare(term)
            if folded in existing or folded in own_forms:
                continue
            if is_bad(term, capitalised) or frequencies.get(term, 0) == 0:
                continue
            support = parallel_support(english, term, corpus_sesotho, corpus_english)
            consensus = en_to_counts[english][term]
            if support >= min_support or (support >= 1 and consensus >= min_consensus):
                candidates.append((term, support, consensus))

        if not candidates:
            continue

        candidates.sort(key=lambda item: (-item[1], -item[2], len(item[0]), item[0]))
        seen_selected = set()
        selected: List[str] = []
        for term, _, _ in candidates:
            if len(selected) >= max_per_entry:
                break
            # Never add two forms that fold to the same value (e.g. libopuoa /
            # libōpuoa) in a single pass.
            if normalize_for_compare(term) in seen_selected:
                continue
            seen_selected.add(normalize_for_compare(term))
            selected.append(term)
        # Keep appended values ordered like build_sesotho_thesaurus.py does.
        selected.sort(key=lambda term: (len(term), term))

        thesaurus = entry.setdefault('thesaurus', {})
        thesaurus.setdefault('synonyms_st', [])
        thesaurus['synonyms_st'].extend(selected)
        changed += 1
        added += len(selected)

        if len(samples) < 10:
            samples.append({
                'entry_id': entry.get('entry_id'),
                'headword_english': entry.get('headword_english'),
                'synonyms_added': selected,
                'evidence': [
                    {'term': term, 'corpus_verses': support, 'lexicon_entries': consensus}
                    for term, support, consensus in candidates
                    if term in selected
                ],
            })

    return changed, added, samples


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lexicon', default='data/lexicon.json')
    parser.add_argument('--corpus', default='data/corpus.json')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--limit', type=int, default=10)
    parser.add_argument('--max-per-entry', type=int, default=3)
    parser.add_argument('--min-support', type=int, default=2)
    parser.add_argument('--min-consensus', type=int, default=2)
    args = parser.parse_args()

    lexicon_path = Path(args.lexicon)
    lexicon = json.loads(lexicon_path.read_text(encoding='utf-8'))
    corpus = json.loads(Path(args.corpus).read_text(encoding='utf-8'))

    pruned_self, pruned_repeated = prune_self_synonyms(lexicon)
    changed, added, samples = expand(
        lexicon,
        corpus,
        max_per_entry=args.max_per_entry,
        min_support=args.min_support,
        min_consensus=args.min_consensus,
    )

    print(f'entries_changed={changed}')
    print(f'synonyms_st_added={added}')
    print(f'self_duplicates_removed={pruned_self}')
    print(f'repeated_values_removed={pruned_repeated}')
    print('samples=')
    for sample in samples[:args.limit]:
        print(' -', json.dumps(sample, ensure_ascii=False))

    if args.write and (changed or pruned_self or pruned_repeated):
        lexicon_path.write_text(
            json.dumps(lexicon, ensure_ascii=False, indent=2), encoding='utf-8'
        )
        print(f'wrote {lexicon_path}')
    else:
        print('dry_run (no write)')


if __name__ == '__main__':
    main()
