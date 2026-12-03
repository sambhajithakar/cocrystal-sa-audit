"""Compare the source re-verification sheet with the audit table as it stood before it was used.

The re-verification sheet (data/reverification/source_reverification_sheet.xlsx) was returned on the
blinded extraction template. Its provenance is NOT certified as an independent human extraction (the
sheet itself says so), so it is treated only as a source re-verification check: every disagreement
was re-checked against the publication, and the audit was corrected only where the publication
supports the correction. No agreement statistic is computed.

Usage: python3 code/source_reverification.py [BASELINE_CSV]
BASELINE_CSV defaults to the audit table at commit 34558b0 (before the check), read via git.
"""
import csv, io, json, re, subprocess, sys
from pathlib import Path
import openpyxl

ROOT = Path(__file__).resolve().parents[1]
QMAP = {"D1": "Q1", "D1x": "Q1", "D2": "Q1", "D4": "Q1", "D8": "Q1", "D3": "Q2", "D5": "Q3",
        "D5x": "Q3", "D6": "Q4", "D9": "Q5", "K1": "Q6", "K2": "Q6", "S1": "SR_drug"}

def baseline_rows(path=None):
    if path:
        txt = open(path, encoding="utf-8").read()
    else:
        txt = subprocess.run(["git", "show", "34558b0:data/sa_keu_audit.csv"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
    return {r["row_id"]: r for r in csv.DictReader(io.StringIO(txt))}

def sheet_rows():
    wb = openpyxl.load_workbook(ROOT / "data/reverification/source_reverification_sheet.xlsx")
    rows = list(wb["Extraction"].iter_rows(values_only=True))
    return {r[0]: dict(zip(rows[0], r)) for r in rows[1:] if r[0]}

def norm_value(v):
    s = str(v or "").lower()
    s = s.replace("±", "+/-").replace("–", "-").replace("times", "")
    s = re.sub(r"over ph.*$", "", s)
    return re.sub(r"\s+", "", s)

# Outcome of re-checking each disagreement against the publication (see extraction-log.md, Revision 1).
RESOLUTION = {
    "R028": "corrected: class D5 -> D1 (numerator and denominator both in water)",
    "R043": "corrected: class D5 -> D1 (numerator and denominator both in water)",
    "R063": "corrected: medium is buffer per Fig. 12 caption of the review; D8 vs D1x is a provenance difference within Q1 (primary source is ref 27)",
    "R064": "corrected: medium is buffer per Fig. 12 caption of the review; D8 vs D1x is a provenance difference within Q1 (primary source is ref 27)",
    "R065": "corrected: 150 mM Tween 80, pH 5.0 per Fig. 12 caption and Table 4 footnote a; D8 vs D1x is a provenance difference within Q1 (primary source is ref 27)",
    "R066": "corrected: 150 mM Tween 80, pH 5.0 per Fig. 12 caption and Table 4 footnote a; D8 vs D1x is a provenance difference within Q1 (primary source is ref 27)",
    "R059": "corrected: 25 C per Fig. 26 caption; value mapping differs only by the ordinal hint",
    "R060": "corrected: 25 C per Fig. 26 caption; value mapping differs only by the ordinal hint",
    "R056": "retained: same four printed numbers, assigned to rows in a different order (ordinal hint)",
    "R057": "retained: same four printed numbers, assigned to rows in a different order (ordinal hint)",
    "R002": "unresolved: K_eu 0.4 (audit) vs ratio 1 (sheet); publisher PDF not re-read; row flagged, used in no test",
    "R044": "retained: stoichiometry recorded as not stated because the quoted value carries none; the pair is 1:1 elsewhere in the source",
    "R012": "retained: D2 vs D1x is a provenance difference within the same quantity (Q1)",
    "R058": "retained: D8 vs D1x is a provenance difference within the same quantity (Q1)",
}

def main():
    base = baseline_rows(sys.argv[1] if len(sys.argv) > 1 else None)
    sheet = sheet_rows()
    assert set(base) == set(sheet), "row sets differ"
    val_dis = sorted(k for k in base if norm_value(base[k]["value_as_printed"]) != norm_value(sheet[k]["value_as_printed"]))
    cls_dis = sorted(k for k in base if base[k]["definition_class"] != sheet[k]["definition_class"])
    q_dis = sorted(k for k in base if QMAP.get(base[k]["definition_class"]) != QMAP.get(sheet[k]["definition_class"]))
    stoich_dis = sorted(k for k in base if base[k]["stoichiometry"].strip().lower() != str(sheet[k]["stoichiometry"]).strip().lower())
    out = {
        "status": "source re-verification check; not certified as an independent human extraction; no agreement statistic computed",
        "rows_compared": len(base),
        "value_disagreements_after_format_normalization": val_dis,
        "definition_class_disagreements": cls_dis,
        "quantity_level_disagreements": q_dis,
        "stoichiometry_disagreements": stoich_dis,
        "resolution": {k: RESOLUTION.get(k, "no substantive disagreement") for k in sorted(set(val_dis) | set(q_dis) | set(RESOLUTION))},
        "audit_rows_corrected": sorted(k for k, v in RESOLUTION.items() if v.startswith("corrected")),
        "audit_values_changed": [],
    }
    (ROOT / "data/reverification/source_reverification_results.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    main()
