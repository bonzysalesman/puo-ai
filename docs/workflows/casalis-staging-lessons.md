# Casalis Staging Lessons

Lessons from repairing and injecting the Casalis (1915) English–Sesotho
vocabulary staged batches (`staged_casalis_a` … `staged_casalis_o`).

## 1. Entry IDs must be unique per row, not per spelling

The A–F batches were originally assigned IDs by hashing only the Sesotho
orthographic string. Entries that shared an orthographic (`""`, `unknown`,
common words) received the same ID; one ID was repeated 43 times. Injecting
that batch produced duplicate `entry_id`s and failed `test_entry_ids_unique`.

**Rule:** derive an ID from something unique per row — batch tag, row index,
English headword, Sesotho headword, and first definition:

```python
seed = "|".join([tag, str(idx), en, st, first_def])
digest = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:10]
entry_id = f"st_CAS_{tag}_{digest}"
```

Then verify globally against the lexicon *and* every staged file before
writing.

## 2. Merge on the exact (english, sesotho) key

`inject_historical_entries.py` used to merge an incoming entry into
`existing_entry_by_en[english]`. When two Sesotho lemmas share one English
headword (e.g. *bury* → `ho pata` vs `ho epela`), the new senses were attached
to the wrong lemma.

**Rule:** look up the merge target by the full `(english, sesotho)` key,
falling back to English only if that key is absent. The injector keeps
`existing_entry_by_key` for this.

## 3. A dictionary headword is the whole phrase, not its first token

The A–F extraction stored only the first term of the Sesotho headword:

| English | stored | definition (correct source) |
|---|---|---|
| Eighteen | `leshome` | `leshome le metso e robeli` |
| English | `sechaba` | `sechaba sa Engelane` |
| Easy | `e` | `e bobebe, e bonolo` |
| Admire | `to` | `(to wonder at) ho makala ke, …` |

`to`, `of`, `a`, `as` are English fragments pulled from a parenthetical gloss;
`e`, `ea`, `ka` are Sesotho concords cut off from the phrase they introduce.

**Rule:** before injecting, validate the Sesotho headword:

- reject single tokens that are English words or function words;
- reject single tokens shorter than ~4 characters unless verified;
- prefer multi-word headwords ending in a vowel or `-ng`;
- when the definition begins with a parenthetical `(to …)`, `(of …)`,
  `(a …)`, the headword is the text *after* the parenthesis.

Held entries go to `reports/casalis_sesotho_headword_review.json`; re-read the
source page before re-injecting.

## 4. Prefer the `_final` re-read over the draft batch

`staged_casalis_a.json` and `staged_casalis_a_final.json` cover the same
`Adjunction`→`Axe` range. `_final` is the corrected re-read (punctuation and
spelling fixes); the draft's 17 unique keys were junk fragments. Inject only
`_final` when both exist.

## Verification checklist

```bash
make test          # 222 tests, incl. ID/schema integrity
make validate-all  # normalization check
```

- [ ] no duplicate `entry_id` across all staged files and the lexicon
- [ ] no duplicate `(headword_english, headword_sesotho)` pair
- [ ] every `headword_sesotho[0].orthographic` is a full Sesotho phrase
- [ ] no English function words in the Sesotho slot
