"""Catch OCR-garbled English headwords before they enter the lexicon.

String similarity alone can't separate OCR errors from real neighbouring
words: "aflernoon"/"afternoon" scores 0.89 while "haven"/"heaven" scores 0.91.
So the test is whether every word of the headword is a real English word;
only words that fail are flagged, with fuzzy suggestions for a reviewer.
Nothing is corrected automatically.
"""
import collections
import difflib
import os
import re
from typing import Dict, Iterable, List, Optional, Set

DEFAULT_WORDLISTS = ["sources/nkjv_wordlist.txt", "/usr/share/dict/words"]
_SUFFIXES = ("s", "es", "ed", "d", "ing", "ly", "er", "est", "ness", "ment", "ful", "ity")
MIN_TOKEN_LEN = 3


def load_wordlist(paths: Iterable[str]) -> Set[str]:
    words: Set[str] = set()
    for path in paths:
        if os.path.exists(path):
            with open(path, encoding="utf-8", errors="ignore") as f:
                words.update(w.strip().lower() for w in f if w.strip())
    return words


def is_known(token: str, words: Set[str]) -> bool:
    if token in words:
        return True
    for suf in _SUFFIXES:
        stem = token[: -len(suf)]
        if token.endswith(suf) and len(stem) >= MIN_TOKEN_LEN and (
            stem in words or stem + "e" in words
        ):
            return True
    return False


def unknown_tokens(headword: str, words: Set[str]) -> List[str]:
    tokens = re.findall(r"[a-z]+", headword.lower())
    return [t for t in tokens if len(t) >= MIN_TOKEN_LEN and not is_known(t, words)]


class HeadwordChecker:
    def __init__(self, words: Set[str], lexicon_headwords: Iterable[str]):
        self.words = words
        self.lexicon = sorted({h for h in lexicon_headwords if h})
        # Bucket the large word list by first letter so suggestions stay fast.
        self._by_initial: Dict[str, List[str]] = collections.defaultdict(list)
        for w in words:
            self._by_initial[w[:1]].append(w)

    def add_headword(self, headword: str) -> None:
        if headword:
            self.lexicon.append(headword)

    def check(self, headword: str) -> Optional[Dict]:
        """Return None if the headword looks fine, else a review record."""
        bad = unknown_tokens(headword, self.words)
        if not bad:
            return None
        english = {}
        for t in bad:
            pool = [w for w in self._by_initial.get(t[:1], []) if abs(len(w) - len(t)) <= 2]
            english[t] = difflib.get_close_matches(t, pool, n=3, cutoff=0.75)
        return {
            "unknown_words": bad,
            "suggested_english": english,
            "similar_lexicon_headwords": difflib.get_close_matches(
                headword.lower(), self.lexicon, n=3, cutoff=0.8
            ),
        }
