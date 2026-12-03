"""Export the 66-row audit table as records conforming to
schema/cocrystal_performance_record.schema.json, and validate every record.

Numeric fields are filled only where the printed text is a plain number; otherwise the text is
kept in 'as_printed' and the numeric field is null. Nothing is inferred.
Run from the repository root:  python3 code/export_schema_records.py
"""
import csv, json, pathlib, re
import jsonschema

ROOT = pathlib.Path(__file__).resolve().parent.parent
schema = json.load(open(ROOT / "schema" / "cocrystal_performance_record.schema.json"))
rows = list(csv.DictReader(open(ROOT / "data" / "sa_keu_audit.csv")))
IK = {r["name_in_audit"].strip().lower(): r["inchikey_chembl"].strip() or None
      for r in csv.DictReader(open(ROOT / "data" / "smiles.csv"))}


def comp(name):
    return {"name": name, "inchikey": IK.get(name.strip().lower())}

KIND = {"D1": "SA_same_medium", "D1x": "SA_same_medium", "D2": "SA_same_medium",
        "D4": "SA_same_medium", "D8": "SA_same_medium", "D3": "SA_model_denominator",
        "D5": "ratio_mixed_media", "D5x": "ratio_mixed_media", "D6": "SR_cocrystal",
        "D9": "peak_supersaturation", "K1": "K_eu", "K2": "K_eu", "S1": "SR_drug"}
DEN = {"SA_same_medium": ("drug", True), "SA_model_denominator": ("drug_model_computed", True),
       "ratio_mixed_media": ("drug", False), "SR_cocrystal": ("cocrystal_same_in_reference_medium", False),
       "SR_drug": ("drug_in_reference_medium", False), "peak_supersaturation": ("drug", True),
       "K_eu": ("drug_at_eutectic", True)}
NUM = re.compile(r"^\s*([0-9]*\.?[0-9]+)\s*$")
ABSENT = ("", "not stated", "not printed", "none stated")


def plain(s):
    m = NUM.match(s or "")
    return float(m.group(1)) if m else None


def value(r):
    s = r["value_as_printed"]
    if r["is_range"].strip().upper() == "TRUE":
        return {"type": "range", "as_printed": s, "min": float(r["value_min"]),
                "max": float(r["value_max"]), "varies_with": "pH",
                "varies_over": s.split("over", 1)[1].strip() if "over" in s else ""}
    core = s.replace("times", "").strip()
    pt, u = (core.split("+/-") + [None])[:2]
    dec = len(pt.strip().split(".")[1]) if "." in pt else 0
    return {"type": "point", "as_printed": s, "point": float(pt), "printed_decimals": dec,
            "uncertainty": float(u) if u else None,
            "uncertainty_kind": "unstated" if u else None}


recs = []
for r in rows:
    kind = KIND[r["definition_class"]]
    sp, same = DEN[kind]
    st = r["stoichiometry"].strip()
    conc = r["surfactant_conc"].strip()
    agents = []
    if r["medium_class"] in ("surfactant-micellar", "biorelevant-micellar"):
        m = re.match(r"^([0-9.]+)\s*(mM|% w/v)", conc)
        agents = [{"identity": r["surfactant"] or r["medium"],
                   "concentration": float(m.group(1)) if m else None,
                   "unit": m.group(2) if m else "not stated"}]
    md = r["measured_or_derived"]
    prov = ("model_derived" if md.startswith("MODEL") else
            "third_party_quoted" if md.startswith("third-party") else "measured")
    ph, t = r["pH_as_printed"], r["temperature_as_printed"]
    ph_ok = ph.strip().lower() not in ABSENT and "not" not in ph.lower()
    t_ok = t.strip().lower() not in ABSENT and "not" not in t.lower()
    rec = {"record_id": r["row_id"],
           "system": {"drug": comp(r["drug"]),
                      "coformer": None if kind == "SR_drug" else comp(r["coformer"]),
                      "stoichiometry": st if re.match(r"^[0-9]+:[0-9]+$", st) else None},
           "quantity": {"kind": kind, "defining_equation": r["definition_as_stated"],
                        "label_in_source": r["quantity"]},
           "value": value(r),
           "denominator": {"species": sp, "medium_same_as_numerator": same,
                           "description": r["denominator"]},
           "medium": {"name": r["medium"] or "not stated", "class": r["medium_class"],
                      "solubilizing_agents": agents},
           "pH": {"status": "stated" if ph_ok else "not_stated_at_value", "as_printed": ph,
                  "nominal": plain(ph) if ph_ok else None, "equilibrium": None},
           "temperature": {"status": "stated" if t_ok else "not_stated_at_value", "as_printed": t,
                           "celsius": None},
           "provenance": {"status": prov},
           "SR_drug": None,
           "source": {"doi": r["source_doi"], "locator": r["location_in_source"],
                      "version_read": r["source_version"]}}
    jsonschema.validate(rec, schema)
    recs.append(rec)

(ROOT / "data" / "sa_keu_audit.records.json").write_text(json.dumps(recs, indent=1) + "\n")
print(f"{len(recs)} records written and validated against the schema")
