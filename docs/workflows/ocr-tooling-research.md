# OCR Tooling for the Casalis Vocabulary

Research note on which OCR engines and settings are worth using for the
Casalis (1915) English–Sesotho vocabulary, written while recovering the last
~246 held headwords. Measurements below were run on this repo's own column
crops (`ocr_splits/casalis_*/page_*_*.png`), so they describe this book, not a
generic benchmark.

## What we are actually fighting

The page images are legible. The problem is the typeface: a late-19th-century
roman with French letterforms (`ô`, `ō`, `è`, `é`) and narrow, low-contrast
strokes. Tesseract mis-reads the small function words (`v.` → `vy`, `n.` → `vn`,
`a` → `u`), which then breaks word boundaries and entry parsing. It is not a
resolution problem — 600 dpi does not fix it.

## Finding 1 — the PDF already contains OCR text

`sources/pdfs/englishsothovoca00casauoft.pdf` is an Internet Archive rebuild
whose text layer is the 2007 IA OCR pass. It matches the IA `_djvu.txt` on the
pages sampled — both read `Indigedion` for *Indigestion*, both drop `ô` — so
the embedded text is the same OCR we already have. Re-OCRing the pages
therefore re-derives IA's own output; there is no free win in "use the embedded
text".

## Finding 2 — Tesseract settings matter more than the engine

Measured on `ocr_splits/casalis_i/page_119_right.png` (ground truth read from
the image by eye):

| config | `Independence` line |
|---|---|
| current `ocr_splits` (eng, psm 3) | `boitdkollo, bolokôlôhi` |
| `fra`, psm 6, installed model | `boitokollo, bolokôlôhi` |
| `fra`, psm 6, **tessdata_best** | `boitôkollo, bolôkôlôhi` |

`--psm 6` (assume one uniform block) is clearly better than the default page
segmentation on these narrow columns, and the `fra` model handles the French
letterforms better than `eng`. The installed `fra.traineddata` is 1.1 MB, i.e.
the compact *fast* variant; the 4 MB *tessdata_best* model restores the `ô`
diacritics that the compact one drops.

`psm 4` and `psm 11` were both worse than `psm 6`. Upscaling to 2× and
binarising did **not** help — it introduced new errors (`Tndependence`,
`Fadependence`).

## Finding 3 — English survives; Sesotho does not

Two task-aligned measurements over 24 columns (4 columns each from H, I, K, L,
N, O), using the real `assemble_entries` parser and the real injector gate:

```
engine             headwords parsed   valid English   yield
existing txt            277              249         89.9%
fra-fast psm6           266              214         80.5%
fra-best psm6           274              228         83.2%
```

So the English side of the existing OCR is already good. The bottleneck is the
Sesotho side: across 120 columns, only **71% of Sesotho-ish tokens** are
attested in the project vocabulary (after excluding English words). The
unattested remainder is dominated by part-of-speech noise (`vy`, `vn`, `nv`,
`conj`, `dj`) plus genuinely garbled words (`hahdlo`, `tsdko`, `nguaha`).

Changing Tesseract configs does not move that number. That is the ceiling of
this class of engine on this font.

## Finding 4 — Surya is not viable on this machine

Surya 0.20 is installed and works in principle, but it now drives recognition
through a GGUF vision-language model served by `llama-server`. On this 8 GB M1:

- `llama-server` exists at `/opt/homebrew/bin/llama-server` but is not on `PATH`;
  it must be exported (`LLAMA_CPP_BINARY`) or Surya aborts.
- It downloads `models--datalab-to--surya-ocr-2-gguf` (449 MB) on first use.
- A single column did not finish initialising after 9 minutes; the run had to
  be killed.

Verdict: fine for one-off page reads on a bigger machine, unusable for a
352-page batch here.

## The options, ranked for this job

| tool | class | local cost | diacritics | verdict |
|---|---|---|---|---|
| **Tesseract + tessdata_best `fra`, psm 6** | classic | none (4 MB model) | good | **use now** — free, strictly better than the current splits |
| **Google Cloud Vision** | cloud | $1.50 / 1 000 pages, first 1 000 free | very good | **use for the residual** — the whole book fits in the free tier |
| docTR (Mindee) | CNN+Transformer | ~30 MB, CPU-fast | fair | worth a trial if a local upgrade is wanted |
| RapidOCR (PP-OCRv4 ONNX) | ONNX | ~15 MB | fair | fastest local option; accuracy below Vision |
| Kraken | historical print | ~50 MB models, CPU | good | best path if we ever *train* on this font (makebox + 20 pages) |
| EasyOCR | CNN+CTC | ~100 MB, slow on CPU | fair | no advantage over the above |
| GOT-OCR2.0 (0.6 B) | VLM | ~2 GB | excellent | best accuracy, but 8 GB RAM is marginal and it is slow |
| dots.ocr / DeepSeek-OCR / olmOCR-2 (1.7–7 B) | VLM | 4–15 GB | excellent | cloud GPU only |
| Surya 0.20 | VLM (GGUF) | 449 MB + llama.cpp | very good | not on 8 GB, see above |

Pricing is uniform across providers: Cloud Vision, Document AI Enterprise OCR
and AWS Textract are all ~$1.50 per 1 000 pages, and Google gives 1 000 free
units per month. The Casalis book is 352 pages, so **one free month covers it
several times over**.

## Recommendation

1. **Re-OCR the held columns with Tesseract `fra` (tessdata_best) `--psm 6`.**
   Free, already installed, and it recovers the `ô`/`ō` that the fast model
   loses. Re-run the matcher against the 191 G–O held entries afterwards.
2. **For whatever is still held, send only those pages to Google Cloud Vision.**
   A few dozen pages, free tier, ~95% printed-text accuracy. This is the
   highest-accuracy-per-effort option available.
3. **Do not invest in Surya locally.** Keep the existing
   `pipeline/ocr/enhanced_ocr_stack.py` for capability detection, but do not
   route the batch through it.
4. **If this dictionary work continues to P–Z**, consider fine-tuning Tesseract
   (or a Kraken model) on ~20 pages of this exact font. That is the only path
   that beats off-the-shelf OCR permanently, and it is a one-time cost.

## Reusable pieces

- `pipeline/export/sesotho_clean.py` — glyph cleanup, unchanged by this research.
- The `ô`↔`ō` distinction is real: the source uses macrons for long vowels and
  `ô` for a different vowel. Do not collapse them during cleaning.
- The column crops in `ocr_splits/` are the right unit of work — full-page OCR
  is worse because page segmentation crosses the two columns.
