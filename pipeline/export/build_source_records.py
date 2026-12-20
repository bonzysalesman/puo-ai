"""Phase 1: make provenance explicit data instead of an ID convention.

Writes two files and stamps one field:

* ``data/sources.json``        the registry: every dictionary, scripture text,
                               model conversation and unrecorded channel the
                               data came from, with what is known about it.
* ``data/source_records.json`` one record per lexicon entry (and one per entry
                               that was merged into it, and one more per extra
                               source of its senses), saying which source
                               evidences the entry, how that was established,
                               where in the source, and how it was read.
* ``source_id`` on every corpus row.

Attribution is never guessed past what the data says. Each record states how
its source was established:

    explicit             a gloss_source or derivation note names the source
    id_prefix            the dictionary prefix in the ID (st_CAS_, st_MAB_, ...)
    id_pattern_inferred  ID shape matches the Gemini conversation extractor
    none                 nothing identifies the source

Run after any change to lexicon.json or corpus.json. Safe to run repeatedly.
"""

import argparse
import json
import re
from typing import Dict, List, Optional, Tuple

SOURCES: List[Dict] = [
    {
        "source_id": "casalis_esv",
        "kind": "dictionary",
        "evidential": True,
        "author": "Casalis, A. (Alfred)",
        "title": "English-Sesuto Vocabulary",
        "publisher": "Morija, Basutoland",
        "year": None,
        "edition": None,
        "file": "sources/pdfs/englishsothovoca00casauoft.pdf",
        "url": "https://archive.org/details/englishsothovoca00casauoft",
        "notes": (
            "Year unconfirmed. The preface says Dieterlen's 1902 Sesuto-English "
            "vocabulary was 'published last year'. Repo staging docs say 1915. "
            "REHABILITATION_BRIDGE.json used to say 'Casalis 1841', which is "
            "Eugene Casalis, a different author and work (corrected in Phase 1)."
        ),
    },
    {
        "source_id": "mabille_sed",
        "kind": "dictionary",
        "evidential": True,
        "author": "Mabille, A.; Dieterlen, H.",
        "title": "Sesuto-English Dictionary",
        "publisher": "Morija Printing Office, Basutoland",
        "year": None,
        "edition": "4th (the introduction refers to the fourth edition)",
        "file": "sources/pdfs/Mabille_Adolphe_Sesuto_English_Dictionary.pdf",
        "url": None,
        "notes": (
            "Year unconfirmed. The introduction dates the 1st edition 1876 and "
            "the 2nd 1894. Elsewhere the repo labels it mabille_1900 and "
            "morija_1906."
        ),
    },
    {
        "source_id": "jacottet_1906",
        "kind": "grammar_with_vocabulary",
        "evidential": True,
        "author": "Jacottet, E.",
        "title": "A Practical Method to Learn Sesuto",
        "publisher": None,
        "year": 1906,
        "edition": None,
        "file": None,
        "url": None,
        "notes": "PDF referenced in docs/JAC_1906_WORKFLOW.md (sources/new_ingest/) is not in the repo.",
    },
    {
        "source_id": "paroz_1946",
        "kind": "grammar_with_vocabulary",
        "evidential": True,
        "author": "Paroz, R. A.",
        "title": "Elements of Southern Sotho",
        "publisher": None,
        "year": 1946,
        "edition": None,
        "file": None,
        "url": None,
        "notes": (
            "PDF referenced in docs/PAR_1946_WORKFLOW.md is not in the repo. "
            "Pages were transcribed by an LLM reading page images."
        ),
    },
    {
        "source_id": "gemini_conversation",
        "kind": "model_generated",
        "evidential": False,
        "author": None,
        "title": "Lexicon blocks from a Gemini conversation (data-ss-ls.md)",
        "publisher": None,
        "year": None,
        "edition": None,
        "file": None,
        "url": None,
        "notes": (
            "Extracted by pipeline/export/extract_from_conversation.py. Entries "
            "are model output, mostly Bible-themed vocabulary (st_G1_01 style "
            "IDs). Not evidence on their own: each needs a primary source."
        ),
    },
    {
        "source_id": "synthetic_examples",
        "kind": "model_generated",
        "evidential": False,
        "author": None,
        "title": "Synthetic example sentences (Dictionary Integration - Synthetic)",
        "publisher": None,
        "year": None,
        "edition": None,
        "file": None,
        "url": None,
        "notes": "Written by scripts/dev/integrate_dictionary_extract.py. Not attested usage.",
    },
    {
        "source_id": "jw_bible_st",
        "kind": "scripture",
        "evidential": True,
        "author": None,
        "title": "Sesotho Bible text labelled 'JW Bible'",
        "publisher": None,
        "year": None,
        "edition": None,
        "file": "sources/bible/",
        "url": None,
        "notes": "Translation and edition not recorded in the repo.",
    },
    {
        "source_id": "nkjv",
        "kind": "scripture",
        "evidential": True,
        "author": None,
        "title": "New King James Version",
        "publisher": None,
        "year": None,
        "edition": None,
        "file": "sources/bible/NEW KING JAMES VERSION.json",
        "url": None,
        "notes": "English only; pairs with Sesotho text of unrecorded origin.",
    },
    {
        "source_id": "bible_unlabelled",
        "kind": "scripture",
        "evidential": True,
        "author": None,
        "title": "Bible verses with no edition label (e.g. 'Genesis 29')",
        "publisher": None,
        "year": None,
        "edition": None,
        "file": None,
        "url": None,
        "notes": "Book and chapter are known; translation is not.",
    },
    {
        "source_id": "sesotho_reader",
        "kind": "reader",
        "evidential": True,
        "author": None,
        "title": "Decisions of a Sesotho reader",
        "publisher": None,
        "year": 2026,
        "edition": None,
        "file": "historical/reader/reader_decisions.tsv",
        "url": None,
        "notes": "Meanings and parts of speech given by a Sesotho reader, not read from a printed source.",
    },
    {
        "source_id": "manual_unrecorded",
        "kind": "manual",
        "evidential": True,
        "author": None,
        "title": "Manual entry, provenance not recorded",
        "publisher": None,
        "year": None,
        "edition": None,
        "file": None,
        "url": None,
        "notes": "Rows labelled 'Manual Entry' or 'Manual Integration'.",
    },
    {
        "source_id": "pipeline_unrecorded",
        "kind": "pipeline",
        "evidential": True,
        "author": None,
        "title": "Pipeline output with no upstream source recorded",
        "publisher": None,
        "year": None,
        "edition": None,
        "file": None,
        "url": None,
        "notes": "Rows labelled 'Historical Batch Enrichment'.",
    },
    {
        "source_id": "legacy_unattributed",
        "kind": "unknown",
        "evidential": True,
        "author": None,
        "title": "Legacy entries of unrecorded origin",
        "publisher": None,
        "year": None,
        "edition": None,
        "file": None,
        "url": None,
        "notes": (
            "entry_<hash> records predating the repo's history (Feb 2026). "
            "Some match data/legacy/batches/*.json, which do not name a source."
        ),
    },
]

SOURCE_IDS = {s["source_id"] for s in SOURCES}

# Which way each source's entries run when the entry itself gives no signal.
SOURCE_DIRECTION = {
    "casalis_esv": "en_to_st",
    "mabille_sed": "st_to_en",
    "jacottet_1906": "st_to_en",
    "paroz_1946": "st_to_en",
    "gemini_conversation": "en_to_st",
    "legacy_unattributed": "en_to_st",
}


def entry_direction(entry: Dict) -> str:
    """An entry with an English headword is organised from English to Sesotho."""
    return "en_to_st" if str(entry.get("headword_english", "")).strip() else "st_to_en"

_PREFIX_SOURCE = (
    ("st_CAS_", "casalis_esv"),
    ("st_MAB_", "mabille_sed"),
    ("st_JAC_", "jacottet_1906"),
    ("st_PAR_", "paroz_1946"),
    ("st_RDR_", "sesotho_reader"),
)

_NAMED = (
    (re.compile(r"\bcasalis\b", re.I), "casalis_esv"),
    (re.compile(r"\bmabille\b", re.I), "mabille_sed"),
    (re.compile(r"\bjacottet\b", re.I), "jacottet_1906"),
    (re.compile(r"\bparoz\b", re.I), "paroz_1946"),
    (re.compile(r"^sesotho reader\b", re.I), "sesotho_reader"),
)

# Shapes produced by extract_from_conversation.py (FORMAT A): st_G1_01,
# st_EX21_03, st_LEV07_03, st_A_02, st_C_0088, st_ENG_MED_01, def_enrich...
_CONVERSATION_ID = re.compile(r"^(st_(?!CAS_|MAB_|JAC_|PAR_|RDR_)[A-Z]+[A-Z0-9_]*|def_enri)")


MODEL_SOURCE = "gemini_conversation"


def model_record_id(entry_id: str) -> str:
    return f"rec_{entry_id}__{MODEL_SOURCE}"


def model_sense_ids(entry: Dict) -> List[str]:
    """Senses the Gemini conversation wrote, in an entry a dictionary also evidences.

    A dictionary sense merged into a conversation entry carries its citation;
    the entry's own senses carry none. They must not be credited to the
    dictionary. An entry whose derivation names the dictionary (st_A_001, hand-
    staged from Casalis) is dictionary text throughout, whatever its ID.
    """
    if not _CONVERSATION_ID.match(entry["entry_id"]):
        return []
    derivation = str(entry.get("morphology", {}).get("derivation", ""))
    if "historical entry" in derivation.lower() and _named_source(derivation):
        return []
    senses = entry.get("senses", [])
    if not any(_named_source(s.get("gloss_source", "")) for s in senses):
        return []  # the whole entry is already attributed to the conversation
    return [s["sense_id"] for s in senses if not s.get("gloss_source")]


def _named_source(text: str) -> Optional[str]:
    hits = {sid for rx, sid in _NAMED if rx.search(text or "")}
    return hits.pop() if len(hits) == 1 else None


def _prefix_source(entry_id: str) -> Optional[str]:
    for prefix, sid in _PREFIX_SOURCE:
        if entry_id.startswith(prefix):
            return sid
    return None


def read_method(citation: str) -> str:
    c = (citation or "").lower()
    if c.startswith("sesotho reader"):
        return "reader_judgement"
    if "page image" in c:
        return "page_image_reading"
    if "page scan" in c or "from the scan" in c or "scan " in c:
        return "page_scan_reading"
    if "column ocr" in c:
        return "ocr_reviewed"
    if "split ocr" in c or "split lines" in c:
        return "ocr_recovered"
    if "re-read" in c:
        return "page_image_reading"
    return "unrecorded"


def id_locator(entry_id: str) -> Dict:
    loc: Dict = {}
    m = re.match(r"^st_(?:CAS|MAB)_(?:OCR_)?([A-Z]+?)(\d+)?_", entry_id)
    if not m:
        return loc
    tag, num = m.group(1), m.group(2)
    if tag == "P" and num:
        loc["page"] = int(num)
    elif tag == "B" and num:
        loc["batch"] = int(num)
    elif tag == "DEMO":
        loc["batch"] = "demo"
    elif num is None and len(tag) <= 2:
        loc["section"] = tag  # letter section, e.g. st_CAS_M_, or AF
    return loc


def citation_locator(citation: str) -> Dict:
    loc: Dict = {}
    m = re.search(r"PDF p\.\s*(\d+)", citation or "")
    if m:
        loc["pdf_page"] = int(m.group(1))
    m = re.search(r"(?<!PDF )\bp\.\s*(\d+)", citation or "")
    if m:
        loc["page"] = int(m.group(1))
    return loc


def attribute(entry: Dict) -> Tuple[str, str, List[str]]:
    """Return (source_id, attribution, flags) for one entry."""
    eid = entry["entry_id"]
    flags: List[str] = []
    citations = [s.get("gloss_source") for s in entry.get("senses", []) if s.get("gloss_source")]
    derivation = str(entry.get("morphology", {}).get("derivation", ""))
    named = {_named_source(c) for c in citations} - {None}
    d = _named_source(derivation) if "historical entry" in derivation.lower() else None
    if d:
        named.add(d)
    by_prefix = _prefix_source(eid)

    if len(named) > 1:
        flags.append("conflicting_named_sources")
    if named and by_prefix and by_prefix not in named:
        flags.append("prefix_disagrees_with_citation")

    if len(named) == 1:
        return named.pop(), "explicit", flags
    if by_prefix:
        return by_prefix, "id_prefix", flags
    if eid.startswith("conv_flat_"):
        return "casalis_esv", "id_prefix", flags + ["transcribed_in_model_conversation"]
    if _CONVERSATION_ID.match(eid):
        return "gemini_conversation", "id_pattern_inferred", flags
    return "legacy_unattributed", "none", flags


def build_record(entry: Dict, record_entry_id: str, evidences: str, status: str) -> Dict:
    sid, how, flags = attribute(entry) if status == "current" else _attribute_merged(record_entry_id)
    citations = sorted({s["gloss_source"] for s in entry.get("senses", []) if s.get("gloss_source")}) if status == "current" else []
    locator = id_locator(record_entry_id)
    for c in citations:
        for k, v in citation_locator(c).items():
            locator.setdefault(k, v)
    methods = sorted({read_method(c) for c in citations}) or ["unrecorded"]
    if "transcribed_in_model_conversation" in flags:
        methods = ["model_transcription"]
    if status == "current":
        direction = entry_direction(entry)
        expected = SOURCE_DIRECTION.get(sid)
        if expected and expected != direction:
            flags = flags + ["direction_differs_from_source"]
    else:
        direction = SOURCE_DIRECTION.get(sid, "unknown")
    rec = {
        "record_id": f"rec_{record_entry_id}",
        "entry_id": evidences,
        "source_id": sid,
        "attribution": how,
        "status": status,
        "direction": direction,
        "locator": locator,
        "read_methods": methods,
    }
    if citations:
        rec["citations"] = citations
    if flags:
        rec["flags"] = flags
    return rec


def _attribute_merged(old_id: str) -> Tuple[str, str, List[str]]:
    sid = _prefix_source(old_id)
    if sid:
        return sid, "id_prefix", []
    if old_id.startswith("conv_flat_"):
        return "casalis_esv", "id_prefix", ["transcribed_in_model_conversation"]
    if _CONVERSATION_ID.match(old_id):
        return "gemini_conversation", "id_pattern_inferred", []
    return "legacy_unattributed", "none", []


def _extra_source_records(entry: Dict, primary: str) -> List[Dict]:
    """One extra record per additional dictionary cited by the entry's senses.

    Merged homographs can carry senses read from different dictionaries; each
    source is separate evidence for the same entry.
    """
    by_source: Dict[str, List[str]] = {}
    for sense in entry.get("senses", []):
        c = sense.get("gloss_source")
        sid = _named_source(c) if c else None
        if sid and sid != primary:
            by_source.setdefault(sid, []).append(c)
    out = []
    for sid, cites in sorted(by_source.items()):
        cites = sorted(set(cites))
        locator: Dict = {}
        for c in cites:
            for k, v in citation_locator(c).items():
                locator.setdefault(k, v)
        out.append({
            "record_id": f"rec_{entry['entry_id']}__{sid}",
            "entry_id": entry["entry_id"],
            "source_id": sid,
            "attribution": "explicit",
            "status": "current",
            "direction": SOURCE_DIRECTION.get(sid, "unknown"),
            "locator": locator,
            "read_methods": sorted({read_method(c) for c in cites}),
            "citations": cites,
        })
    return out


def _model_record(entry: Dict) -> Dict:
    return {
        "record_id": model_record_id(entry["entry_id"]),
        "entry_id": entry["entry_id"],
        "source_id": MODEL_SOURCE,
        "attribution": "id_pattern_inferred",
        "status": "current",
        "direction": entry_direction(entry),
        "locator": {},
        "read_methods": ["unrecorded"],
    }


def build_records(lexicon: List[Dict]) -> List[Dict]:
    records, seen = [], set()
    for e in lexicon:
        eid = e["entry_id"]
        primary = build_record(e, eid, eid, "current")
        if "conflicting_named_sources" in primary.get("flags", []):
            # Not a conflict: the entry has evidence from several sources.
            primary["flags"].remove("conflicting_named_sources")
            if not primary["flags"]:
                del primary["flags"]
            own = [c for c in primary.get("citations", []) if _named_source(c) == primary["source_id"]]
            if own:
                primary["citations"] = own
                primary["read_methods"] = sorted({read_method(c) for c in own})
            primary["attribution"] = "explicit"
            records.append(primary)
            records.extend(_extra_source_records(e, primary["source_id"]))
        else:
            records.append(primary)
        if model_sense_ids(e):
            records.append(_model_record(e))
        seen.add(eid)
        for old in e.get("merged_from", []) or []:
            if old in seen or old == eid:
                continue
            records.append(build_record(e, old, eid, "merged"))
            seen.add(old)
    return records


def corpus_source_id(source: str) -> str:
    s = (source or "").strip()
    low = s.lower()
    if not s:
        return "legacy_unattributed"
    if low.startswith("jw bible"):
        return "jw_bible_st"
    if low.startswith("nkjv"):
        return "nkjv"
    if low.startswith("casalis"):
        return "casalis_esv"
    if "synthetic" in low:
        return "synthetic_examples"
    if low.startswith("manual"):
        return "manual_unrecorded"
    if low.startswith("historical batch enrichment"):
        return "pipeline_unrecorded"
    if re.match(r"^(gen(esis)?|ps(alm)?s?|exodus|lev|num|rom(ans)?)\s*\d", low):
        return "bible_unlabelled"
    return "legacy_unattributed"


def stamp_corpus(corpus: List[Dict]) -> int:
    changed = 0
    for row in corpus:
        sid = corpus_source_id(row.get("source", ""))
        if row.get("source_id") != sid:
            row["source_id"] = sid
            changed += 1
    return changed


def _dump(obj, path: str):
    try:
        with open(path, "rb") as f:
            f.seek(-1, 2)
            trailing = f.read(1) == b"\n"
    except (FileNotFoundError, OSError):
        trailing = True
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        if trailing:
            f.write("\n")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--data-dir", default="data")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    d = a.data_dir
    with open(f"{d}/lexicon.json", encoding="utf-8") as f:
        lexicon = json.load(f)
    with open(f"{d}/corpus.json", encoding="utf-8") as f:
        corpus = json.load(f)

    records = build_records(lexicon)
    stamped = stamp_corpus(corpus)

    from collections import Counter
    print(f"Sources: {len(SOURCES)}")
    print(f"Source records: {len(records)} "
          f"({sum(r['status'] == 'merged' for r in records)} for merged entries)")
    for (sid, how), n in sorted(Counter((r['source_id'], r['attribution']) for r in records).items()):
        print(f"  {sid:22} {how:20} {n}")
    flagged = Counter(f for r in records for f in r.get("flags", []))
    for flag, n in flagged.most_common():
        print(f"  flag {flag}: {n}")
    print(f"Corpus rows stamped with source_id: {stamped}")
    if a.dry_run:
        print("Dry run: nothing written.")
        return
    _dump(SOURCES, f"{d}/sources.json")
    _dump(records, f"{d}/source_records.json")
    _dump(corpus, f"{d}/corpus.json")


if __name__ == "__main__":
    main()
