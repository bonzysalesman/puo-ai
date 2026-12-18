#!/usr/bin/env python3
"""Attach corpus example sentences to lexicon senses that lack one.

For every lexicon entry without any ``senses[].example``, find the corpus row
whose Sesotho text contains the entry's Sesotho headword or sense term (as a
contiguous token phrase) and attach that row's English text as ``example`` and
its Sesotho text as ``example_sesotho`` on the first sense.

Matching is deliberately conservative: single-token matches must be at least
five characters and multi-token matches must have at least five meaningful
characters. This keeps precision high; entries with no corpus occurrence are
left untouched.

Dry-run by default. Writes only with --write.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Dict, List, Set, Tuple

STOPWORDS = {
    'ho', 'ka', 'ea', 'e', 'le', 'la', 'a', 'ba', 'bo', 'ha', 'ke', 'mo', 'oa',
    'o', 're', 'sa', 'se', 'to', 'na', 'ne', 'ng', 'me', 'di', 'li', 'lo', 'ma',
    'wa', 'ya', 'tse', 'tsa', 'jo', 'jw', 'mme', 'leha', 'hle', 'kapa', 'empa',
    'hoba', 'hore', 'ena', 'eo', 'sena', 'seo', 'tseo', 'batho', 'motho',
}

REJECTED = Path(__file__).with_name('rejected_corpus_examples.tsv')


def load_rejected(path: Path = REJECTED) -> Set[str]:
    """IDs of entries a reviewer ruled out; their corpus matches show another meaning."""
    lines = Path(path).read_text(encoding='utf-8').splitlines()
    return {line.split('\t')[0] for line in lines if line and not line.startswith('#')}


def normalize_tokens(text: str) -> List[str]:
    text = (text or '').lower().replace('\u2019', "'").replace('\u2018', "'")
    text = re.sub(r"['\-]", '', text)
    text = re.sub(r'[^a-z\u00e0-\u00ff\u0100-\u024f\s]', ' ', text)
    return [token for token in re.split(r'\s+', text) if token]


def contains_phrase(sequence: List[str], phrase: Tuple[str, ...]) -> bool:
    if not phrase:
        return False
    if len(phrase) == 1:
        return phrase[0] in sequence
    size = len(phrase)
    return any(
        tuple(sequence[i:i + size]) == phrase
        for i in range(len(sequence) - size + 1)
    )


def entry_phrases(entry: dict) -> Set[Tuple[str, ...]]:
    phrases: Set[Tuple[str, ...]] = set()
    for value in clean_headwords(entry):
        tokens = normalize_tokens(value)
        if tokens:
            phrases.add(tuple(tokens))
    for sense in entry.get('senses', []):
        for term in sense.get('sesotho_term', []):
            tokens = normalize_tokens(term)
            if tokens:
                phrases.add(tuple(tokens))
    return phrases


def is_meaningful(phrase: Tuple[str, ...]) -> bool:
    core = [token for token in phrase if token not in STOPWORDS]
    if not core:
        return False
    if len(phrase) == 1:
        return len(phrase[0]) >= 5
    return sum(len(token) for token in core) >= 5


def has_example(entry: dict) -> bool:
    return any(sense.get('example') for sense in entry.get('senses', []))


def looks_like_sentence(english: str) -> bool:
    """True for a real sentence, not a glossary term such as ``Fiber-optics``."""
    words = re.findall(r"[A-Za-z\u00c0-\u024f']+", english or '')
    return len(words) >= 3


def clean_headwords(entry: dict) -> List[str]:
    """Headwords that are plain Sesotho words, free of OCR debris."""
    values = []
    for headword in entry.get('headword_sesotho', []):
        value = re.sub(r'\s+', ' ', (headword.get('orthographic') or '')).strip()
        if len(value) > 2 and re.fullmatch(r"[A-Za-z\u00c0-\u024f'\- ]+", value):
            values.append(value)
    return values


def build_corpus_index(corpus: List[dict]) -> List[List[str]]:
    return [normalize_tokens(row.get('sesotho_text', '')) for row in corpus]


def find_best_corpus_row(
    phrases: Set[Tuple[str, ...]], corpus_sequences: List[List[str]]
) -> Tuple[int, int]:
    best_index = -1
    best_score = 0
    for index, sequence in enumerate(corpus_sequences):
        score = 0
        for phrase in phrases:
            if contains_phrase(sequence, phrase):
                score += sum(len(token) for token in phrase)
        if score > best_score:
            best_score = score
            best_index = index
    return best_index, best_score


def attach_examples(
    lexicon: List[dict], corpus: List[dict], min_score: int = 5, rejected: Set[str] = frozenset()
):
    sequences = build_corpus_index(corpus)
    changed = 0
    added = 0
    samples = []

    for entry in lexicon:
        if has_example(entry) or entry.get('entry_id') in rejected:
            continue
        if entry.get('headword_sesotho') and not clean_headwords(entry):
            # Every headword carries OCR debris, so no phrase is trustworthy.
            continue
        phrases = {phrase for phrase in entry_phrases(entry) if is_meaningful(phrase)}
        if not phrases:
            continue

        index, score = find_best_corpus_row(phrases, sequences)
        if index < 0 or score < min_score:
            continue

        row = corpus[index]
        english = (row.get('english_text') or '').strip()
        sesotho = (row.get('sesotho_text') or '').strip()
        if not english or not looks_like_sentence(english):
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
        added += 1
        if len(samples) < 10:
            samples.append({
                'entry_id': entry.get('entry_id'),
                'headword_english': entry.get('headword_english'),
                'sesotho': [hw.get('orthographic') for hw in entry.get('headword_sesotho', [])],
                'score': score,
                'corpus_id': row.get('corpus_id'),
                'example': english,
            })

    return changed, added, samples


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lexicon', default='data/lexicon.json')
    parser.add_argument('--corpus', default='data/corpus.json')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--min-score', type=int, default=5)
    parser.add_argument('--limit', type=int, default=10)
    args = parser.parse_args()

    lexicon_path = Path(args.lexicon)
    lexicon = json.loads(lexicon_path.read_text(encoding='utf-8'))
    corpus = json.loads(Path(args.corpus).read_text(encoding='utf-8'))

    changed, added, samples = attach_examples(
        lexicon, corpus, args.min_score, load_rejected())
    print(f'entries={len(lexicon)}')
    print(f'entries_changed={changed}')
    print(f'examples_added={added}')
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
