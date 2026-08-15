#!/usr/bin/env python3
"""
Lexicon metadata audit.

Usage:
    python3 pipeline/historical/lexicon_auditor.py                # prints summary
    python3 pipeline/historical/lexicon_auditor.py --report       # writes reports/audit_report.md
    python3 pipeline/historical/lexicon_auditor.py --ids pos_empty # prints entry_ids for a category
"""

import json
import sys
import argparse
from pathlib import Path
from collections import defaultdict

LEXICON = Path(__file__).parent.parent.parent / "data" / "lexicon.json"
REPORTS = Path(__file__).parent.parent.parent / "reports"

CATEGORIES = {
    "pos_empty": "POS field is an empty list",
    "pos_string_format": "POS contains strings instead of {tag, full} dicts (bulk-injection format)",
    "syllables_empty": "syllables array is empty",
    "ipa_missing": "all headword_sesotho entries have empty ipa",
    "tone_missing": "all headword_sesotho entries have empty tone_marked",
    "noun_class_empty": "morphology.noun_class is absent, empty, or 'None'",
    "def_st_missing": "no sense has a definition_st value",
    "duplicate_sense_ids": "entry has duplicate sense_id values within its senses",
    "junk_senses": "a sense has sesotho_term with only stopwords/fragments (<= 3 chars each)",
}

STOPWORDS = {"to", "the", "a", "an", "of", "in", "is", "be", "ho"}


def is_junk_sesotho_term(terms):
    return terms and all(t.strip().lower() in STOPWORDS or len(t.strip()) <= 3 for t in terms)


def audit(entries):
    issues = defaultdict(list)

    for e in entries:
        eid = e.get("entry_id", "?")
        pos = e.get("pos", [])

        if not pos:
            issues["pos_empty"].append(eid)
        elif isinstance(pos[0], str):
            issues["pos_string_format"].append(eid)

        if not e.get("syllables"):
            issues["syllables_empty"].append(eid)

        hw_st = e.get("headword_sesotho", [])
        if all(not h.get("ipa", "").strip() for h in hw_st):
            issues["ipa_missing"].append(eid)
        if all(not h.get("tone_marked", "").strip() for h in hw_st):
            issues["tone_missing"].append(eid)

        morph = e.get("morphology", {})
        nc = morph.get("noun_class", "")
        if not nc or nc.strip().lower() in ("none", "unknown", ""):
            issues["noun_class_empty"].append(eid)

        senses = e.get("senses", [])
        if senses and all(not s.get("definition_st", "").strip() for s in senses):
            issues["def_st_missing"].append(eid)

        seen_ids = set()
        for s in senses:
            sid = s.get("sense_id", "")
            if sid in seen_ids:
                issues["duplicate_sense_ids"].append(eid)
                break
            seen_ids.add(sid)

        for s in senses:
            if is_junk_sesotho_term(s.get("sesotho_term", [])):
                issues["junk_senses"].append(eid)
                break

    return issues


def prefix_breakdown(entries, eids):
    counts = defaultdict(int)
    id_set = set(eids)
    for e in entries:
        eid = e.get("entry_id", "?")
        if eid in id_set:
            prefix = eid.split("_")[0] if "_" in eid else eid[:8]
            counts[prefix] += 1
    return dict(sorted(counts.items(), key=lambda x: -x[1]))


def summary_text(entries, issues):
    total = len(entries)
    lines = ["# Lexicon Metadata Audit\n"]
    lines.append(f"Total entries: **{total}**\n")
    lines.append("## Issue Summary\n")
    lines.append(f"| Category | Count | % of total | Description |")
    lines.append(f"|---|---|---|---|")
    for cat, desc in CATEGORIES.items():
        n = len(issues.get(cat, []))
        pct = f"{100*n/total:.1f}" if total else "0"
        lines.append(f"| `{cat}` | {n} | {pct}% | {desc} |")
    lines.append("")

    # Actionable vs systemic
    lines.append("## Prioritisation\n")
    lines.append("### Auto-fixable (scripts available)")
    lines.append(f"- **pos_string_format** ({len(issues.get('pos_string_format',[]))}): "
                 "run `migrate_pos_format.py` — converts `[\"noun\"]` → `[{{\"tag\":\"noun\",\"full\":\"Noun\"}}]`")
    lines.append(f"- **duplicate_sense_ids** ({len(issues.get('duplicate_sense_ids',[]))}): "
                 "run `migrate_pos_format.py --fix-dupes`")
    lines.append("")
    lines.append("### Requires review / AI enrichment")
    for cat in ["pos_empty", "syllables_empty", "noun_class_empty", "junk_senses"]:
        n = len(issues.get(cat, []))
        lines.append(f"- **{cat}** ({n})")
    lines.append("")
    lines.append("### Systemic gaps (nearly all entries — long-term backlog)")
    for cat in ["ipa_missing", "tone_missing", "def_st_missing"]:
        n = len(issues.get(cat, []))
        lines.append(f"- **{cat}** ({n})")
    lines.append("")

    # Prefix breakdown for key categories
    lines.append("## Source Breakdown\n")
    for cat in ["pos_empty", "pos_string_format", "syllables_empty", "junk_senses"]:
        eids = issues.get(cat, [])
        if not eids:
            continue
        breakdown = prefix_breakdown(entries, eids)
        lines.append(f"### `{cat}` ({len(eids)} entries)")
        lines.append("| Prefix | Count |")
        lines.append("|---|---|")
        for prefix, n in breakdown.items():
            lines.append(f"| `{prefix}` | {n} |")
        lines.append("")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", action="store_true", help="Write markdown report to reports/audit_report.md")
    parser.add_argument("--ids", metavar="CATEGORY", help="Print entry_ids for a given category")
    parser.add_argument("--lexicon", default=str(LEXICON), help="Path to lexicon.json")
    args = parser.parse_args()

    data = json.loads(Path(args.lexicon).read_text(encoding="utf-8"))
    entries = data if isinstance(data, list) else data.get("entries", [])

    issues = audit(entries)

    if args.ids:
        cat = args.ids
        if cat not in CATEGORIES:
            print(f"Unknown category '{cat}'. Valid: {', '.join(CATEGORIES)}", file=sys.stderr)
            sys.exit(1)
        for eid in issues.get(cat, []):
            print(eid)
        return

    report = summary_text(entries, issues)

    if args.report:
        REPORTS.mkdir(exist_ok=True)
        out = REPORTS / "audit_report.md"
        out.write_text(report, encoding="utf-8")
        print(f"Report written to {out}")
    else:
        print(report)


if __name__ == "__main__":
    main()
