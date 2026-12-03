"""Compare an independent second extraction with the audit table.

Usage: python3 code/second_extraction_compare.py SHEET.xlsx [OUT.json] [--baseline=34558b0]

The second extractor filled the blinded template (data/reverification/second_extraction_design/).
Each filled row is compared with the first extraction as it stood when the template was made
(commit 34558b0) on every field. Values are compared after notation is normalized (spaces, +/-,
en dash, the word "times", "over pH ..."); text fields after case and whitespace normalization.
Agreement on the definition class is reported as Cohen's kappa, at class level and at the level of
the six distinct quantities (Q1-Q6). Disagreements are listed for resolution by re-reading.
"""
import csv, io, json, re, subprocess, sys
from collections import Counter
from pathlib import Path
import openpyxl

ROOT = Path(__file__).resolve().parents[1]
QMAP = {"D1": "Q1", "D1x": "Q1", "D2": "Q1", "D4": "Q1", "D8": "Q1", "D3": "Q2", "D5": "Q3",
        "D5x": "Q3", "D6": "Q4", "D9": "Q5", "K1": "Q6", "K2": "Q6", "S1": "SR_drug"}
FIELDS = ["stoichiometry", "value_as_printed", "definition_class", "denominator",
          "measured_or_derived", "medium_class", "surfactant", "surfactant_conc",
          "pH_as_printed", "temperature_as_printed"]
AUDIT_FIELD = {"value_as_printed": "value_as_printed"}

def norm(f, v):
    s = str(v if v is not None else "").strip().lower()
    s = s.replace("±", "+/-").replace("–", "-").replace("—", "-").replace("°", " ")
    if f == "value_as_printed":
        s = re.sub(r"over ph.*$", "", s.replace("times", ""))
    if f == "temperature_as_printed":
        s = s.replace("c", "")
    s = re.sub(r"\s+", "", s)
    return {"": "notstated", "n/a": "notapplicable", "notstatedatthisvalue": "notstated"}.get(s, s)

def kappa(pairs):
    n = len(pairs)
    if n == 0:
        return None
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / n / n
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    base_rev = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--baseline=")), "34558b0")
    sheet_path = Path(args[0])
    out_path = Path(args[1]) if len(args) > 1 else ROOT / "data/reverification/second_extraction_results.json"
    txt = subprocess.run(["git", "show", f"{base_rev}:data/sa_keu_audit.csv"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    audit = {r["row_id"]: r for r in csv.DictReader(io.StringIO(txt))}
    wb = openpyxl.load_workbook(sheet_path)
    rows = list(wb["Extraction"].iter_rows(values_only=True))
    hdr = rows[0]
    sheet = {r[0]: dict(zip(hdr, r)) for r in rows[1:] if r[0]}
    filled = [k for k, r in sheet.items() if r.get("value_as_printed") not in (None, "")]
    prio = [k for k, r in sheet.items() if str(r.get("priority_sample")).upper() == "YES"]
    per_field, dis = {}, {}
    for f in FIELDS:
        d = [k for k in filled if norm(f, audit[k][f]) != norm(f, sheet[k].get(f))]
        per_field[f] = {"compared": len(filled), "disagree": len(d)}
        dis[f] = {k: {"first": audit[k][f], "second": sheet[k].get(f)} for k in d}
    cls = [(audit[k]["definition_class"], str(sheet[k].get("definition_class") or "").strip()) for k in filled]
    q = [(QMAP.get(a, a), QMAP.get(b, b)) for a, b in cls]
    import zipfile
    with zipfile.ZipFile(sheet_path) as z:  # raw core.xml: openpyxl fills missing dates with "now"
        core = z.read("docProps/core.xml").decode("utf-8", "replace") if "docProps/core.xml" in z.namelist() else ""
        app = z.read("docProps/app.xml").decode("utf-8", "replace") if "docProps/app.xml" in z.namelist() else ""
        zip_times = sorted("%04d-%02d-%02d %02d:%02d" % i.date_time[:5] for i in z.infolist())
    tag = lambda x, s: (re.search(rf"<[^>]*{x}[^>]*>([^<]*)<", s) or [None, None])[1]
    out = {
        "sheet": sheet_path.name,
        "sheet_metadata": {"creator": tag("creator", core), "last_modified_by": tag("lastModifiedBy", core),
                           "created": tag("created", core), "modified": tag("modified", core),
                           "application": tag("Application", app),
                           "has_core_properties": bool(core),
                           "zip_entry_times": [zip_times[0], zip_times[-1]] if zip_times else None},
        "baseline_commit": base_rev,
        "rows_filled": len(filled), "priority_rows": len(prio),
        "priority_rows_filled": len(set(prio) & set(filled)),
        "per_field": per_field,
        "kappa_definition_class": kappa(cls),
        "kappa_quantity_level": kappa(q),
        "class_agreement": sum(a == b for a, b in cls), "quantity_agreement": sum(a == b for a, b in q),
        "disagreements": dis,
        "comments": {k: sheet[k].get("comment") for k in filled if sheet[k].get("comment")},
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2, default=str))
    print(json.dumps({k: v for k, v in out.items() if k not in ("disagreements", "comments")}, indent=2, default=str))

if __name__ == "__main__":
    main()
