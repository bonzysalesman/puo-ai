#!/usr/bin/env python3
"""Attach corpus examples to example-less entries using gloss evidence too.

``add_corpus_examples.py`` matches entries to corpus verses on the Sesotho side
alone, so entries whose headword never appears verbatim stay without an example.
Most of those 3,000 records are OCR-damaged historical entries with no usable
English headword, and their ``definition_en`` text is itself broken, so deriving
an example from the definition would only copy the damage.

This script instead requires *two-sided* evidence: the verse must contain the
entry's Sesotho form (allowing a locative ``-ng`` variant) **and** at least one
content word from the entry's English gloss. Generic verse vocabulary (words
appearing in more than 5% of the corpus, such as ``god`` or ``people``) is
ignored so the match rests on distinctive meaning.

Entries with no qualifying verse are left untouched. Dry-run by default; writes
only with --write.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_corpus_examples import load_rejected  # noqa: E402

STOPWORDS = {
    'ho', 'ka', 'ea', 'e', 'le', 'la', 'a', 'ba', 'bo', 'ha', 'ke', 'mo', 'oa',
    'o', 're', 'sa', 'se', 'to', 'na', 'ne', 'ng', 'me', 'di', 'li', 'lo', 'ma',
    'wa', 'ya', 'tse', 'tsa', 'jo', 'jw', 'mme', 'leha', 'hle', 'kapa', 'empa',
    'hoba', 'hore', 'ena', 'eo', 'sena', 'seo', 'tseo',
}

ENGLISH_STOPWORDS = {
    'the', 'and', 'for', 'with', 'from', 'that', 'this', 'are', 'was', 'were',
    'have', 'has', 'had', 'not', 'but', 'you', 'his', 'her', 'they', 'them',
    'their', 'who', 'which', 'will', 'would', 'shall', 'should', 'can', 'could',
    'may', 'might', 'must', 'one', 'two', 'all', 'any', 'some', 'more', 'most',
    'very', 'out', 'into', 'over', 'under', 'about', 'when', 'where', 'what',
    'how', 'why', 'than', 'then', 'there', 'here', 'its', 'our', 'your', 'him',
    'she', 'of', 'to', 'in', 'on', 'at', 'by', 'as', 'or', 'if', 'is', 'be',
    'been', 'being', 'do', 'does', 'did', 'an', 'it', 'he', 'i', 'also', 'even',
    'said', 'say', 'says', 'let', 'make', 'made', 'upon', 'among', 'against',
    'before', 'after', 'because', 'so', 'such', 'no', 'yes', 'us', 'we', 'me',
    'my', 'yours', 'ours', 'theirs', 'these', 'those', 'each', 'every', 'other',
    'another', 'same', 'own', 'both', 'few', 'many', 'much', 'less', 'least',
}


def normalize_tokens(text: str) -> List[str]:
    text = (text or '').lower().replace('\u2019', "'").replace('\u2018', "'")
    text = re.sub(r"['\-]", '', text)
    text = re.sub(r'[^a-z\u00e0-\u00ff\u0100-\u024f\s]', ' ', text)
    return [token for token in re.split(r'\s+', text) if token]


def english_lemma(word: str) -> str:
    for suffix, replacement in (
        ('ies', 'y'), ('ing', ''), ('ing', 'e'), ('ed', ''), ('ed', 'e'),
        ('es', ''), ('s', ''),
    ):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[:-len(suffix)] + replacement
    return word


def english_lemmas(text: str) -> Set[str]:
    return {
        english_lemma(word) for word in re.findall(r'[a-z]{3,}', (text or '').lower())
    }


def locative_variants(token: str) -> Set[str]:
    variants = {token}
    if token.endswith('ng'):
        variants |= {token[:-2], token[:-2] + 'e', token[:-2] + 'a'}
    return variants


def entry_core_terms(entry: dict) -> Set[str]:
    terms: Set[str] = set()
    for headword in entry.get('headword_sesotho', []):
        terms.update(normalize_tokens(headword.get('orthographic', '')))
    for sense in entry.get('senses', []):
        for term in sense.get('sesotho_term', []):
            terms.update(normalize_tokens(term))
    return {term for term in terms if term not in STOPWORDS and len(term) >= 3}


def entry_english_keys(entry: dict, generic: Set[str]) -> Set[str]:
    definition = ' '.join(
        sense.get('definition_en') or '' for sense in entry.get('senses', [])
    )
    return {
        lemma
        for lemma in english_lemmas(definition)
        if lemma not in ENGLISH_STOPWORDS and lemma not in generic
    }


def build_corpus_index(corpus: List[dict]) -> Tuple[List[Set[str]], List[Set[str]]]:
    sesotho = [set(normalize_tokens(row.get('sesotho_text', ''))) for row in corpus]
    english = [english_lemmas(row.get('english_text', '')) for row in corpus]
    return sesotho, english


def generic_english_keys(corpus_english: List[Set[str]], share: float = 0.05) -> Set[str]:
    document_frequency: Counter = Counter()
    for lemmas in corpus_english:
        document_frequency.update(lemmas)
    threshold = len(corpus_english) * share
    return {word for word, count in document_frequency.items() if count > threshold}


def find_verse(
    core_terms: Set[str],
    english_keys: Set[str],
    corpus_sesotho: List[Set[str]],
    corpus_english: List[Set[str]],
) -> Tuple[int, List[str]]:
    best_index = -1
    best_keys: List[str] = []
    for index, (sesotho, english) in enumerate(zip(corpus_sesotho, corpus_english)):
        if not all(
            any(variant in sesotho for variant in locative_variants(term))
            for term in core_terms
        ):
            continue
        shared = english_keys & english
        if not shared:
            continue
        if len(shared) > len(best_keys):
            best_index = index
            best_keys = sorted(shared)
    return best_index, best_keys


def attach_examples(
    lexicon: List[dict], corpus: List[dict], limit_report: int = 10, rejected: Set[str] = frozenset()
):
    corpus_sesotho, corpus_english = build_corpus_index(corpus)
    generic = generic_english_keys(corpus_english)

    changed = 0
    samples: List[dict] = []

    for entry in lexicon:
        if entry.get('entry_id') in rejected:
            continue
        if any(sense.get('example') for sense in entry.get('senses', [])):
            continue
        core_terms = entry_core_terms(entry)
        if not core_terms:
            continue
        english_keys = entry_english_keys(entry, generic)
        if not english_keys:
            continue

        index, shared = find_verse(core_terms, english_keys, corpus_sesotho, corpus_english)
        if index < 0:
            continue

        row = corpus[index]
        english = (row.get('english_text') or '').strip()
        sesotho = (row.get('sesotho_text') or '').strip()
        if not english:
            continue

        target = next(
            (sense for sense in entry.get('senses', []) if not sense.get('example')),
            None,
        )
        if target is None:
            continue

        target['example'] = english
        if sesotho:
            target['example_sesotho'] = sesotho
        changed += 1
        if len(samples) < limit_report:
            samples.append({
                'entry_id': entry.get('entry_id'),
                'sesotho': [
                    headword.get('orthographic')
                    for headword in entry.get('headword_sesotho', [])
                ],
                'matched_english': shared,
                'corpus_id': row.get('corpus_id'),
                'example': english[:120],
            })

    return changed, samples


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

    changed, samples = attach_examples(lexicon, corpus, args.limit, load_rejected())

    total = len(lexicon)
    with_example = sum(
        1 for entry in lexicon if any(s.get('example') for s in entry.get('senses', []))
    )
    print(f'entries={total}')
    print(f'examples_added={changed}')
    print(f'example_coverage={with_example / total:.1%}')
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
