#!/usr/bin/env python3
"""Morphological Architect: Applies phonological transformations to roots.
Transforms roots when they follow nasal classes (e.g., be -> mpe for Class 9 n-).

Nasal mutation rules sourced from:
  - DB morphological_rules table (original rules)
  - JACOTTET_NASAL_RULES below (Jacottet 1906, Lesson 3 §§1-4)

Digraph rules (e.g. hl→tlh, sh→ch) are checked before single-char rules so
that 'hlaba' is correctly mutated to 'ntlhaba' rather than 'nkhaba'.
"""
import sqlite3

# Nasal mutations from Jacottet 1906, Lesson 3 §§1-4.
# Keys are the initial consonant(s) of the verb stem; values are the
# replacement that follows the objective pronoun n.
# Ordered longest-first so digraph lookup takes priority.
# Source: book pp. 13-14, PDF pp. 30-31.
JACOTTET_NASAL_RULES = {
    # digraphs — prefix included
    "hl": "ntlh",
    "sh": "nch",
    "ny": "'ny",
    "ng": "'ng",
    # single consonants — prefix included; adjective-priority for conflict
    "l":  "nt",
    "r":  "th",     # Adjective raro -> tharo
    "b":  "mp",     # Adjective be -> mpe
    "f":  "kh",     # Adjective fubelu -> khubelu
    "h":  "kh",     # Adjective haufi -> khaufi
    "j":  "ntj",
    "s":  "tš",     # Adjective setle -> tšetle
    "m":  "'m",
}

# Strong/aspirate consonants that never mutate after n (Jacottet §4):
# k, t, p, ts, tš, pj, tl, q, kh, th, ph, ch, psh, tlh, qh
_NASAL_INVARIANT_INITIALS = frozenset([
    "k", "t", "p", "ts", "tš", "pj", "tl", "q",
    "kh", "th", "ph", "ch", "psh", "tlh", "qh",
])


class MorphologicalArchitect:
    """Surgical phonological transformation engine for PEMS."""

    def __init__(self, db_path='data/pems_core.db'):
        self.db_path = db_path
        self.rules = {}  # Cache: context -> {input_seq -> output_seq}
        self.load_rules()

    def load_rules(self):
        """Load morphological rules from DB, then overlay Jacottet rules."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT context, input_char, output_char FROM morphological_rules")
        rows = cursor.fetchall()
        conn.close()

        for context, input_char, output_char in rows:
            if context not in self.rules:
                self.rules[context] = {}
            self.rules[context][input_char] = output_char

        # Overlay Jacottet nasal rules (digraphs first, single chars second)
        nasal = self.rules.setdefault("nasal", {})
        for input_seq, output_seq in JACOTTET_NASAL_RULES.items():
            nasal[input_seq] = output_seq

    def mutate(self, root, context='nasal'):
        """Apply phonological mutation to the initial consonant(s) of root.

        Checks two-character prefixes before single characters so that digraph
        rules (hl→tlh, sh→ch, ny→'ny, ng→'ng) take priority.

        Initial-vowel insertion (ho araba → ba nkaraba) is handled here:
        if root starts with a vowel and context is 'nasal', k is prepended.

        Args:
            root: Verb stem or adjective root without the 'ho' infinitive prefix.
            context: Mutation context — 'nasal' for objective-pronoun n mutations.

        Returns:
            Mutated root string, or original if no rule matches.
        """
        if not root:
            return root

        ctx_rules = self.rules.get(context, {})

        # Initial vowel: insert k (ho araba → nkaraba)
        if context == "nasal" and root[0] in "aeiouAEIOU":
            return "nk" + root

        # Digraph check (first two chars)
        if len(root) >= 2:
            digraph = root[:2]
            if digraph in ctx_rules:
                return ctx_rules[digraph] + root[2:]

        # Single-char check
        first_char = root[0]
        if first_char in ctx_rules:
            return ctx_rules[first_char] + root[1:]

        # Invariant strong/aspirate consonants — return unchanged
        return root

    def mutate_for_class(self, root, class_id):
        """Apply mutation based on noun class.
        Only Class 9 (nasal_context=1) triggers nasal mutations.

        Args:
            root: Adjective root or verb stem.
            class_id: Noun class ID from the DB.

        Returns:
            Mutated root if class has nasal context, else original root.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT nasal_context FROM noun_class_concords WHERE class_id = ?", (class_id,))
        row = cursor.fetchone()
        conn.close()

        if not row:
            return root

        nasal_context = row[0]
        if nasal_context:
            return self.mutate(root, context='nasal')
        return root
