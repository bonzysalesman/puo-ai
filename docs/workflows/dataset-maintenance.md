# Dataset Maintenance

## Goal

Keep the normalized datasets internally consistent and regenerate compatibility
views when needed.

## Main Commands

Split legacy dictionary data:

```bash
make split-datasets
```

Rebuild joined compatibility view:

```bash
make join-view
```

Normalize lexicon:

```bash
make normalize-lexicon
```

Validate schemas and linkage assumptions:

```bash
make validate-all
```

Check for placeholder entries and unexplained losses (also part of `validate-all`):

```bash
make check-lexicon
```

After adding entries, record their IDs and commit the updated list with the data:

```bash
make record-lexicon-ids
```

## Modern Spellings

Historical sources are transcribed as printed. When a confirmed modern spelling
differs, keep the printed text and add the pair to the entry's optional
`modern_spellings` list:

```json
"modern_spellings": [{ "printed": "baRoa", "modern": "Baroa" }]
```

`printed` must be a whole word or phrase of the entry's Sesotho headword or
definition; `make check-lexicon` enforces this. Add only spellings a Sesotho
reader has confirmed.

## Maintenance Rules

- Do not edit `data/dictionary.joined.json` manually
- Prefer scripted transforms over manual reshaping
- Treat `data/legacy/` as migration input, not active truth
- Run validation after structural changes to lexical data
- Never drop an entry silently: list it in `data/lexicon.removed.json` or in the
  `merged_from` of the entry that absorbed it
- Do not edit `data/lexicon.known_ids.txt` to make a failing check pass
