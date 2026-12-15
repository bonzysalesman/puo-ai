#!/usr/bin/env python3
"""Expand ``thesaurus.antonyms_st`` from the curated antonym seed.

Only 45 entries currently carry Sesotho antonyms, seeded from their English
``antonyms_en``. Two data-internal rules extend that without importing new
pairs:

1. **Pair mirroring.** When ``antonyms_en`` names another entry (``Arise`` ->
   ``Cease``), the two entries are opposites, so each side's Sesotho forms are
   added to the other side's ``antonyms_st``.
2. **Synonym inheritance.** Entries that share a whole Sesotho headword are
   renderings of the same word, so they inherit the seed entry's
   ``antonyms_st`` (``Arrest`` -> ``Catch``/``Capture`` both keep ``lokolla``,
   "release").

The seed is snapshotted before any change, so inherited antonyms never cascade
into a second generation. Candidates are skipped when they are the entry's own
headword, sense term or synonym, when they are English words leaking into a
Sesotho field, when they are stopwords or OCR debris, and when the entry
already has curated antonyms. At most three values are added per entry.

Dry-run by default. Writes only with --write.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Set, Tuple

STOPWORDS = {
    'ho', 'ka', 'ea', 'e', 'le', 'la', 'a', 'ba', 'bo', 'ha', 'ke', 'mo', 'oa',
    'o', 're', 'sa', 'se', 'to', 'na', 'ne', 'ng', 'me', 'di', 'li', 'lo', 'ma',
    'wa', 'ya', 'tse', 'tsa', 'jo', 'jw',
}

# Function words that mark a definition as English prose rather than a Sesotho
# gloss run; used to reject OCR-damaged source entries.
ENGLISH_FUNCTION_WORDS = {
    'the', 'a', 'an', 'to', 'of', 'is', 'are', 'was', 'were', 'be', 'been',
    'and', 'or', 'in', 'on', 'with', 'for', 'by', 'from', 'that', 'this',
    'which', 'who', 'he', 'she', 'it', 'they', 'his', 'her', 'their', 'not',
    'as', 'at', 'into', 'out', 'up', 'down', 'one', 'some', 'any', 'all', 'no',
    'if', 'when', 'than', 'then', 'there', 'its',
}

SESOTHO_CHARSET = re.compile(r"[A-Za-zÀ-ÿ'’\- ]+")


def fold(text: str) -> str:
    """Fold case, punctuation and tone marks for comparison."""
    folded = unicodedata.normalize('NFD', (text or '').lower())
    folded = ''.join(c for c in folded if not unicodedata.combining(c))
    folded = re.sub(r'[^a-z\u00e0-\u00ff\s]', ' ', folded)
    return re.sub(r'\s+', ' ', folded).strip()


def clean(text: str) -> str:
    return re.sub(r'\s+', ' ', (text or '')).strip(' .,;:')


def normalize_english(text: str) -> str:
    return re.sub(r'\s+', ' ', (text or '').strip().lower())


def english_lemma(word: str) -> str:
    for suffix, replacement in (('ies', 'y'), ('es', ''), ('s', '')):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[:-len(suffix)] + replacement
    return word


def entry_terms(entry: dict) -> Set[str]:
    terms: Set[str] = set()
    for headword in entry.get('headword_sesotho', []):
        value = clean(headword.get('orthographic', ''))
        if value:
            terms.add(value)
    for sense in entry.get('senses', []):
        for term in sense.get('sesotho_term', []):
            value = clean(term)
            if value:
                terms.add(value)
    return terms


def looks_english_definition(entry: dict) -> bool:
    words = re.findall(
        r'[a-z]+',
        ' '.join(sense.get('definition_en') or '' for sense in entry.get('senses', [])).lower(),
    )
    return len(words) >= 3 and sum(1 for word in words if word in ENGLISH_FUNCTION_WORDS) >= 2


def is_usable_value(
    value: str, english_words: Set[str], own: Set[str], attested: Set[str]
) -> bool:
    if len(value) < 3:
        return False
    lowered = value.lower()
    if lowered in STOPWORDS or lowered in english_words:
        return False
    if fold(value) in own:
        return False
    if not SESOTHO_CHARSET.fullmatch(value):
        return False
    if not re.search(r'[aeiou\u00e0-\u00ff]', lowered):
        return False
    # Reject OCR debris such as "ho buln": the content word must occur in the
    # corpus (tone marks folded away) or the form is not a Sesotho word we know.
    content = [
        token
        for token in re.findall(r"[a-z\u00e0-\u00ff']+", lowered)
        if token not in STOPWORDS and len(token) > 2
    ]
    if content and not any(fold(token) in attested for token in content):
        return False
    return True


def is_clean_entry(entry: dict) -> bool:
    """True when the entry's Sesotho headwords look like real words.

    Multi-headword records in this lexicon often mix unrelated senses (``Bar``
    carries ``mochini`` "machine" and ``bara`` "bar"), and OCR debris shows up
    as brackets or inner periods. Propagating terms from such records spreads
    the noise, so they are skipped as donors.
    """
    headwords = [
        clean(headword.get('orthographic', ''))
        for headword in entry.get('headword_sesotho', [])
    ]
    headwords = [headword for headword in headwords if headword]
    if not 1 <= len(headwords) <= 2:
        return False
    return all(
        SESOTHO_CHARSET.fullmatch(headword) and len(headword) > 2
        for headword in headwords
    )


def build_attested(corpus: List[dict]) -> Set[str]:
    """Folded content tokens that actually occur in the corpus."""
    attested: Set[str] = set()
    for row in corpus:
        for token in re.findall(r"[a-z\u00e0-\u00ff\u0100-\u024f']+", (row.get('sesotho_text') or '').lower()):
            if len(token) > 2:
                attested.add(fold(token))
    return attested


def build_indexes(lexicon: List[dict]):
    by_english: Dict[str, List[dict]] = defaultdict(list)
    by_headword: Dict[str, List[dict]] = defaultdict(list)
    english_words: Set[str] = set()

    for entry in lexicon:
        english = normalize_english(entry.get('headword_english'))
        if english:
            by_english[english].append(entry)
            english_words.add(english)
        for headword in entry.get('headword_sesotho', []):
            key = fold(clean(headword.get('orthographic', '')))
            if key and len(key) > 2:
                by_headword[key].append(entry)

    return by_english, by_headword, english_words


def expand_antonyms(
    lexicon: List[dict], corpus: List[dict], limit_report: int = 10
) -> Tuple[int, int, List[dict]]:
    by_english, by_headword, english_words = build_indexes(lexicon)
    attested = build_attested(corpus)

    # A donor is an entry with both a curated English antonym and a curated
    # Sesotho one. Requiring ``antonyms_en`` keeps the donor set identifiable
    # from the data alone, so derived values (which never carry English
    # antonyms) cannot become donors on a later run and the pass converges.
    seed: Dict[str, List[str]] = {}
    for entry in lexicon:
        thesaurus = entry.get('thesaurus') or {}
        values = thesaurus.get('antonyms_st') or []
        if values and thesaurus.get('antonyms_en'):
            seed[entry['entry_id']] = list(values)

    changed = 0
    added = 0
    samples: List[dict] = []

    def add(entry: dict, values: List[str], reason: str) -> None:
        nonlocal changed, added
        thesaurus = entry.setdefault('thesaurus', {})
        existing = {fold(value) for value in thesaurus.get('antonyms_st') or []}
        own = {fold(term) for term in entry_terms(entry)}
        own |= {fold(value) for value in thesaurus.get('synonyms_st') or []}
        own.discard('')

        selected: List[str] = []
        for value in values:
            key = fold(value)
            if key in existing or key in own or not is_usable_value(value, english_words, own, attested):
                continue
            existing.add(key)
            selected.append(value)
            if len(selected) >= 3:
                break

        if not selected:
            return
        thesaurus.setdefault('antonyms_st', [])
        thesaurus['antonyms_st'].extend(selected)
        changed += 1
        added += len(selected)
        if len(samples) < limit_report:
            samples.append({
                'entry_id': entry.get('entry_id'),
                'headword_english': entry.get('headword_english'),
                'sesotho': [
                    headword.get('orthographic')
                    for headword in entry.get('headword_sesotho', [])
                ],
                'reason': reason,
                'antonyms_added': selected,
            })

    # 1. Mirror curated pairs named by antonyms_en.
    for entry in lexicon:
        source_id = entry.get('entry_id')
        if source_id not in seed:
            continue
        english = normalize_english(entry.get('headword_english'))
        for target_name in (entry.get('thesaurus') or {}).get('antonyms_en') or []:
            key = normalize_english(target_name)
            targets = by_english.get(key) or by_english.get(english_lemma(key)) or []
            for target in targets:
                if target is entry or not looks_english_definition(target):
                    continue
                if is_clean_entry(target):
                    add(entry, entry_terms(target), f'pair:{target_name}')
                if is_clean_entry(entry):
                    add(target, entry_terms(entry), f'pair:{entry.get("headword_english")}')

    # 2. Share antonyms with entries that render the same Sesotho headword.
    for entry_id, values in seed.items():
        entry = next(item for item in lexicon if item['entry_id'] == entry_id)
        keys = {
            fold(clean(headword.get('orthographic', '')))
            for headword in entry.get('headword_sesotho', [])
        }
        keys.discard('')
        # Only a clean donor keeps the shared-headword claim trustworthy; a
        # record like ``Bar`` (mochini / bara / ho thiba) mixes unrelated
        # senses, and its antonyms would leak onto every homonym.
        if not is_clean_entry(entry):
            continue
        for key in keys:
            for sibling in by_headword.get(key, []):
                if sibling is entry:
                    continue
                if (sibling.get('thesaurus') or {}).get('antonyms_st'):
                    continue
                add(sibling, values, f'shared-headword:{key}')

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

    changed, added, samples = expand_antonyms(lexicon, corpus, args.limit)

    entries = sum(1 for entry in lexicon if (entry.get('thesaurus') or {}).get('antonyms_st'))
    values = sum(len((entry.get('thesaurus') or {}).get('antonyms_st') or []) for entry in lexicon)
    print(f'entries_changed={changed}')
    print(f'antonyms_st_added={added}')
    print(f'entries_with_antonyms={entries}')
    print(f'total_antonyms={values}')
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
