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

## Maintenance Rules

- Do not edit `data/dictionary.joined.json` manually
- Prefer scripted transforms over manual reshaping
- Treat `data/legacy/` as migration input, not active truth
- Run validation after structural changes to lexical data
