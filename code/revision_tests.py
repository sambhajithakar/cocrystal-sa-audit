"""Analyses added in response to peer review (revision 1).

Every number this script reports is computed from data/sa_keu_audit.csv (the 66-row audit,
unchanged) or from data/validation_lipert2015_molpharm.csv (nine values printed in a primary
source read during revision, each with its locator). Nothing is fitted to make a result come out;
every pass criterion is stated in the code before it is applied.

  P  complete partition of the 66 values
  G  concentration of the corpus by source and by research group
  Q  definition classes recounted against an explicit incompatibility criterion
  R  the SA = 25 / K_eu = 642 pair re-examined for rounding
  T  cross-medium harmonization (Table 3) with the printed precision propagated
  E  the coformer-solubilization factor epsilon estimated in FeSSIF
  V  the danazol / Tween 80 inverse inference checked against the primary source
  C  reporting completeness over all eleven items of the standard

Run from the repository root:  python3 code/revision_tests.py
Output: data/revision_results.json
"""
import csv, json, math, pathlib, statistics

ROOT = pathlib.Path(__file__).resolve().parent.parent
rows = list(csv.DictReader(open(ROOT / "data" / "sa_keu_audit.csv")))
byid = {r["row_id"]: r for r in rows}
V = {r["vid"]: r for r in csv.DictReader(open(ROOT / "data" / "validation_lipert2015_molpharm.csv"))}
out = {}


def num(s):
    return float(s.split("+/-")[0].replace("times", "").strip())


def unc(s):
    return float(s.split("+/-")[1]) if "+/-" in s else None


def interval_ratio(a, b, half_a, half_b):
    """Interval of a/b when a and b are known only to +/- half_a, +/- half_b."""
    return (a - half_a) / (b + half_b), (a + half_a) / (b - half_b)


def overlap(i, j):
    return not (i[1] < j[0] or j[1] < i[0])


def disc_interval(obs, pred):
    """Smallest and largest |pred - obs| / obs over the two intervals (percent)."""
    corners = [abs(p - o) / o for o in obs for p in pred]
    lo = 0.0 if overlap(obs, pred) else min(abs(pred[0] - obs[1]) / obs[1],
                                            abs(obs[0] - pred[1]) / obs[0])
    return round(100 * lo, 1), round(100 * max(corners), 1)


# --------------------------------------------------------------------------- P
part = {}
for r in rows:
    q = r["quantity"]
    if q in ("SA", "solubility_ratio"):
        md = r["measured_or_derived"]
        cat = ("SA-like, model-derived" if md.startswith("MODEL") else
               "SA-like, third-party (secondary provenance)" if md.startswith("third-party") else
               "SA-like, measured and drug-referenced")
    elif q == "SR_cocrystal_NOT_SA":
        cat = "cocrystal solubilization ratio (not drug-referenced)"
    elif q == "peak_supersaturation_NOT_SA":
        cat = "peak supersaturation during dissolution (not an equilibrium ratio)"
    elif q == "K_eu":
        cat = "eutectic constant"
    elif q == "SR_drug":
        cat = "drug solubilization ratio (drug only)"
    else:
        cat = "UNCLASSIFIED"
    part.setdefault(cat, []).append(r["row_id"])
out["P_partition"] = {"categories": {k: {"n": len(v), "rows": v} for k, v in part.items()},
                      "total": sum(len(v) for v in part.values()),
                      "ingested_as_SA_by_a_naive_collection": sum(
                          len(part[k]) for k in part if k.startswith("SA-like")
                          or k.startswith("cocrystal solubilization"))}
assert out["P_partition"]["total"] == 66 and "UNCLASSIFIED" not in part

# --------------------------------------------------------------------------- G
# Group membership is read from each source's author list (references 1, 13-17 of the paper).
RH = "co-authored by N. Rodriguez-Hornedo (University of Michigan)"
GROUP = {"Kuminek 2016 Adv Drug Deliv Rev 101:143-166": RH,
         "Kuminek 2016 Chem Commun 52(34):5832-5835": RH,
         "Huang 2019 Mol Pharm 16(9):3887-3895": RH,
         "Cao 2018 J Pharm Sci 107(1):380-389": RH,
         "Lipert 2015 J Pharm Sci 104(12):4153-4163": RH,
         "Li 2013 Pharmaceutics 5(4):508-524": "independent (Li, Qiao, Wang)"}
per_src = {}
for r in rows:
    per_src[r["source_short"]] = per_src.get(r["source_short"], 0) + 1
per_grp = {}
for s, n in per_src.items():
    g = per_grp.setdefault(GROUP[s], {"sources": 0, "values": 0})
    g["sources"] += 1
    g["values"] += n
cls_by_grp = {}
for r in rows:
    cls_by_grp.setdefault(GROUP[r["source_short"]], set()).add(r["definition_class"])
out["G_concentration"] = {
    "values_per_source": dict(sorted(per_src.items(), key=lambda kv: -kv[1])),
    "per_group": per_grp,
    "definition_classes_per_group": {k: sorted(v) for k, v in cls_by_grp.items()},
    "classes_only_in_independent_source": sorted(cls_by_grp["independent (Li, Qiao, Wang)"]
                                                 - cls_by_grp[RH])}

# --------------------------------------------------------------------------- Q
# Criterion: two classes are counted as INCOMPATIBLE only if they differ in the defining
# equation of the quantity or in its denominator. Classes differing only in provenance (the
# 'x' suffix) or in descriptive detail of the same equation are merged.
QUANTITY = {
    "D1": "Q1 S_cc/S_drug, both in the same medium (equilibrium)",
    "D1x": "Q1 S_cc/S_drug, both in the same medium (equilibrium)",
    "D2": "Q1 S_cc/S_drug, both in the same medium (equilibrium)",
    "D4": "Q1 S_cc/S_drug, both in the same medium (equilibrium)",
    "D8": "Q1 S_cc/S_drug, both in the same medium (equilibrium)",
    "D3": "Q2 S_cc/S_R with S_R computed from a solubilization model",
    "D5": "Q3 S_cc in a micellar medium / S_drug in water (mixed-medium ratio)",
    "D5x": "Q3 S_cc in a micellar medium / S_drug in water (mixed-medium ratio)",
    "D6": "Q4 SR_cocrystal (same cocrystal, two media)",
    "D9": "Q5 peak supersaturation during dissolution",
    "K1": "Q6 K_eu = [coformer]/[drug] at the eutectic",
    "K2": "Q6 K_eu = [coformer]/[drug] at the eutectic",
    "S1": "drug-only supporting quantity (SR_drug)"}
present_cls = sorted({r["definition_class"] for r in rows})
q_of = {c: QUANTITY[c] for c in present_cls}
qs = sorted({v for v in q_of.values() if v.startswith("Q")})
out["Q_definition_recount"] = {
    "criterion": "incompatible = different defining equation or different denominator; "
                 "provenance suffixes and descriptive variants of one equation are merged",
    "classes_recorded_for_cocrystal_quantities": len([c for c in present_cls if c != "S1"]),
    "class_to_quantity": q_of,
    "incompatible_quantities": qs,
    "n_incompatible_quantities": len(qs),
    "n_appearing_under_an_SA_label_in_the_sources": len([q for q in qs if q[:2] in
                                                         ("Q1", "Q2", "Q3")]),
    "note": "K1 and K2 share one definition but map to SA by different powers (SA^2 for 1:1, "
            "0.5 SA^3 for 2:1); they are one quantity on two non-poolable SA scales"}

# --------------------------------------------------------------------------- R
k = num(byid["R001"]["value_as_printed"])
sa = num(byid["R012"]["value_as_printed"])
sa_lo, sa_hi = sa - 0.5, sa + 0.5
out["R_rounding_check"] = {
    "rows": ["R001", "R012"], "K_eu_printed": k, "SA_printed": sa,
    "sqrt_K_eu": round(math.sqrt(k), 3),
    "K_eu_range_implied_by_SA_to_nearest_unit": [sa_lo ** 2, sa_hi ** 2],
    "consistent": sa_lo ** 2 <= k <= sa_hi ** 2,
    "conclusion": "SA = 25 printed to two significant figures admits K_eu from 600.25 to "
                  "650.25; 642 lies inside, so the two printed values are mutually consistent "
                  "and the earlier 'discrepancy' flag is withdrawn"}

# --------------------------------------------------------------------------- T
# Pass criterion, stated before application: a cross-medium pair is CONSISTENT with the relation
# if the interval of the observed reduction (every printed SA read to the nearest unit) overlaps
# the interval of the predicted reduction (the printed SR +/- its printed uncertainty).
T = []
spec = [("CBZ-SLC", "R024", "R025", "R061", "printed SR_drug", "independent test"),
        ("DNZ-VAN", "R026", "R027", "R062", "printed SR_drug", "independent test"),
        ("PXC-SAC", "R056", "R057", "R048", "SR_drug derived from printed SR_cocrystal",
         "comparison of two measured ratios"),
        ("IND-SAC", "R054", "R055", "R049", "SR_drug derived from printed SR_cocrystal",
         "comparison of two measured ratios")]
for name, rref, rsol, rsr, prov, kind in spec:
    a, b = num(byid[rref]["value_as_printed"]), num(byid[rsol]["value_as_printed"])
    obs = a / b
    obs_i = interval_ratio(a, b, 0.5, 0.5)
    s, u = num(byid[rsr]["value_as_printed"]), unc(byid[rsr]["value_as_printed"])
    if byid[rsr]["quantity"] == "SR_drug":
        pred, pred_i = math.sqrt(s), (math.sqrt(s - u), math.sqrt(s + u))
    else:  # derived: SR_drug = SR_cc^2, so the predicted reduction is SR_cc itself
        pred, pred_i = s, (s - u, s + u)
    T.append({"pair": name, "rows": [rref, rsol, rsr], "SR_provenance": prov, "kind": kind,
              "observed_point": round(obs, 3),
              "observed_interval": [round(x, 3) for x in obs_i],
              "predicted_point": round(pred, 3),
              "predicted_interval": [round(x, 3) for x in pred_i],
              "point_discrepancy_pct": round(100 * abs(pred - obs) / obs, 1),
              "discrepancy_interval_pct": disc_interval(obs_i, pred_i),
              "consistent_within_printed_precision": overlap(obs_i, pred_i)})
out["T_harmonization_with_precision"] = {
    "pass_criterion": "observed interval (SA read to nearest unit) overlaps predicted interval "
                      "(printed SR +/- printed uncertainty)",
    "pairs": T,
    "independent_tests": sum(1 for t in T if t["kind"] == "independent test"),
    "independent_tests_passing": sum(1 for t in T if t["kind"] == "independent test"
                                     and t["consistent_within_printed_precision"])}

# --------------------------------------------------------------------------- E
# epsilon in FeSSIF. With coformer solubilization, SR_cc = (eps * SR_drug)^(1/2)
# (Lipert & Rodriguez-Hornedo 2015, Mol Pharm, eq 15), so eps^(1/2) = SR_cc / SR_drug^(1/2),
# and the physical model (their eq 17) requires eps >= 1 whenever K_s(coformer) >= 0.
sd, sdu = num(byid["R062"]["value_as_printed"]), unc(byid["R062"]["value_as_printed"])
E = []
for rid in ("R050", "R051"):
    c, cu = num(byid[rid]["value_as_printed"]), unc(byid[rid]["value_as_printed"])
    pt = c / math.sqrt(sd)
    lo, hi = (c - cu) / math.sqrt(sd + sdu), (c + cu) / math.sqrt(sd - sdu)
    E.append({"row": rid, "coformer": byid[rid]["coformer"], "SR_cocrystal": c,
              "eps_half_point": round(pt, 3), "eps_half_interval": [round(lo, 3), round(hi, 3)],
              "eps_point": round(pt ** 2, 3)})
common = [max(e["eps_half_interval"][0] for e in E), min(e["eps_half_interval"][1] for e in E)]
gm = math.exp(statistics.mean(math.log(e["eps_half_point"]) for e in E))
out["E_epsilon_FeSSIF"] = {
    "drug": "Danazol", "media": "FeSSIF vs pH 5.00 acetate buffer", "SR_drug": [sd, sdu],
    "per_cocrystal": E,
    "single_eps_half_fit_geometric_mean": round(gm, 3),
    "single_eps_fit": round(gm ** 2, 3),
    "eps_half_range_consistent_with_both": [round(x, 3) for x in common]
    if common[0] <= common[1] else None,
    "eps_equal_1_consistent_with": [e["coformer"] for e in E
                                    if e["eps_half_interval"][0] <= 1 <= e["eps_half_interval"][1]],
    "sign": "measured SR_cocrystal is BELOW the epsilon = 1 prediction; coformer solubilization "
            "(eps >= 1) would push it ABOVE, so it cannot explain the residual"}

# --------------------------------------------------------------------------- V
# Inverse inference of SR_drug (danazol, Tween 80) checked against the primary source, which
# was identified during revision: Lipert & Rodriguez-Hornedo 2015, Mol Pharm 12:3535-3546.
def red_interval(rref, rsol, step_ref):
    a, b = num(byid[rref]["value_as_printed"]), num(byid[rsol]["value_as_printed"])
    return a / b, interval_ratio(a, b, step_ref / 2, 0.5)

eps_half_pred = {"4-hydroxybenzoic acid": 1.87, "Vanillin": 2.28}   # V08/V09, Table 3, 'pred'
eps_half_exp = {"4-hydroxybenzoic acid": num(V["V09"]["value_as_printed"]),
                "Vanillin": num(V["V08"]["value_as_printed"])}
sr_cc_t80 = {"4-hydroxybenzoic acid": num(V["V05"]["value_as_printed"]),
             "Vanillin": num(V["V06"]["value_as_printed"])}
VV = []
for cof, rref, rsol in (("4-hydroxybenzoic acid", "R063", "R065"), ("Vanillin", "R064", "R066")):
    red, ri = red_interval(rref, rsol, 1)
    e_lo, e_hi = (eps_half_pred[cof] - 0.005) ** 2, (eps_half_pred[cof] + 0.005) ** 2
    VV.append({"coformer": cof, "observed_reduction": round(red, 2),
               "SR_drug_inferred_eps1": round(red ** 2),
               "interval_eps1": [round(ri[0] ** 2), round(ri[1] ** 2)],
               "eps_pred_used": round(eps_half_pred[cof] ** 2, 3),
               "SR_drug_inferred_with_eps_pred": round(eps_half_pred[cof] ** 2 * red ** 2),
               "interval_with_eps_pred": [round(e_lo * ri[0] ** 2), round(e_hi * ri[1] ** 2)],
               "SR_drug_from_source_SRcc_over_eps_exp": round(
                   (sr_cc_t80[cof] / eps_half_exp[cof]) ** 2),
               "SR_drug_from_reduction_times_printed_SRcc": round(red * sr_cc_t80[cof])})
a, b = VV
out["V_tween80_check"] = {
    "medium_identified": "150 mM Tween 80 in pH 5 acetate buffer (V01, V02)",
    "printed_SR_drug_text": V["V07"]["value_as_printed"],
    "per_cocrystal": VV,
    "eps1_intervals_overlap": overlap(a["interval_eps1"], b["interval_eps1"]),
    "eps_pred_intervals_overlap": overlap(a["interval_with_eps_pred"], b["interval_with_eps_pred"]),
    "ratio_between_cocrystals_eps1": round(a["SR_drug_inferred_eps1"] / b["SR_drug_inferred_eps1"], 2),
    "ratio_between_cocrystals_eps_pred": round(a["SR_drug_inferred_with_eps_pred"]
                                               / b["SR_drug_inferred_with_eps_pred"], 2),
    "original_prediction_refuted": max(a["interval_eps1"][1], b["interval_eps1"][1]) < 20000,
    "factor_by_which_eps1_inference_underestimates_20000": [
        round(20000 / a["SR_drug_inferred_eps1"], 1), round(20000 / b["SR_drug_inferred_eps1"], 1)],
    "eps_pred_intervals_contain_20000": [x["interval_with_eps_pred"][0] <= 20000
                                         <= x["interval_with_eps_pred"][1] for x in VV],
    "predicted_SA_T80_from_source_values": {
        "4-hydroxybenzoic acid": round(770 * sr_cc_t80["4-hydroxybenzoic acid"]
                                       / a["SR_drug_from_source_SRcc_over_eps_exp"], 1),
        "Vanillin": round(370 * sr_cc_t80["Vanillin"] / b["SR_drug_from_source_SRcc_over_eps_exp"], 1),
        "note": "SA_T80 = SA_aq * SR_cc / SR_drug; compare the review's printed 10 and 6"}}

# --------------------------------------------------------------------------- C
ABSENT = {"", "not printed", "not stated", "n/a", "not applicable", "none stated"}


def present(v):
    s = (v or "").strip().lower()
    return s not in ABSENT and not s.startswith("not printed") and not s.startswith("not stated")


MICELLAR = ("surfactant-micellar", "biorelevant-micellar")
SR_PRINTED = {(r["source_short"], r["drug"], r["medium_class"]) for r in rows
              if r["quantity"] == "SR_drug"}
# item 10 is the only item scored by reading: the one source stating that the eutectic point
# was not unique (Li 2013), and whether each of its two water values says which point it uses.
ITEM10 = {"R028": 0, "R043": 1}


def items(r):
    """Return {item: 1/0} over the items APPLICABLE to this row."""
    s = {}
    s["1"] = int(present(r["definition_as_stated"]))
    s["2"] = int(present(r["denominator"]))
    if r["quantity"] != "SR_drug":
        s["3"] = int(present(r["stoichiometry"]))
    s["4"] = int(present(r["medium"]) and r["medium_class"] != "unstated")
    if r["medium_class"] in MICELLAR:
        s["5"] = int(present(r["surfactant_conc"]))
    elif r["medium_class"] == "unstated":
        s["5"] = 0
    else:
        s["5"] = 1          # water or buffer named: absence of surfactant is stated by the medium
    s["6"] = int(present(r["pH_as_printed"]) and "not stated" not in r["pH_as_printed"].lower())
    s["7"] = int(present(r["temperature_as_printed"]))
    s["8"] = int(present(r["measured_or_derived"]))
    if r["measured_or_derived"].startswith("third-party"):
        s["9"] = int("originally" in r["definition_as_stated"] or "ref " in r["definition_as_stated"])
    if r["row_id"] in ITEM10:
        s["10"] = ITEM10[r["row_id"]]
    if r["medium_class"] in MICELLAR and r["quantity"] != "SR_drug":
        s["11"] = int((r["source_short"], r["drug"], r["medium_class"]) in SR_PRINTED)
    return s


CORE7 = ["1", "2", "3", "4", "6", "7", "8"]
C = {"per_source": []}
for src in sorted(per_src, key=lambda s: -per_src[s]):
    rs = [items(r) for r in rows if r["source_short"] == src]
    frac = {}
    for it in [str(i) for i in range(1, 12)]:
        app = [x[it] for x in rs if it in x]
        if app:
            frac[it] = round(sum(app) / len(app), 2)
    C["per_source"].append({
        "source": src, "rows": len(rs), "item_fractions_over_applicable_rows": frac,
        "core7_mean": round(statistics.mean(frac[i] for i in CORE7 if i in frac), 2),
        "all11_mean": round(statistics.mean(frac.values()), 2),
        "items_applicable": sorted(frac, key=int)})
C["corpus_core7_mean"] = round(statistics.mean(s["core7_mean"] for s in C["per_source"]), 2)
C["corpus_all11_mean"] = round(statistics.mean(s["all11_mean"] for s in C["per_source"]), 2)
allrows = [items(r) for r in rows]
C["item_totals"] = {it: {"applicable_rows": sum(1 for x in allrows if it in x),
                         "satisfied": sum(x.get(it, 0) for x in allrows)}
                    for it in [str(i) for i in range(1, 12)]}
C["rules"] = {"5": "micellar rows: concentration printed; water/buffer rows: satisfied; "
                   "unstated medium: not satisfied",
              "9": "applicable to third-party rows only",
              "10": "applicable only where a source states the eutectic point is not unique; "
                    "scored by reading (R028 = 0, R043 = 1)",
              "11": "applicable to rows in a micellar medium (other than SR_drug rows); satisfied "
                    "if the same source prints SR_drug for that drug in that medium",
              "averaging": "per source: mean over applicable items of the fraction of applicable "
                           "rows satisfying the item; corpus: mean over the six sources"}
out["C_completeness_all_items"] = C

# strict counts: a value is 'stated' only if printed AT that value ('not stated at this value'
# was counted as stated by analyze_audit.py; the corrected counts are reported here)
out["C_strict_counts"] = {
    "no_pH_at_value": sum(1 for r in rows if not (present(r["pH_as_printed"]) and
                                                  "not stated" not in r["pH_as_printed"].lower())),
    "no_temperature_at_value": sum(1 for r in rows if not present(r["temperature_as_printed"])),
    "micellar_rows": sum(1 for r in rows if r["medium_class"] in MICELLAR),
    "micellar_rows_with_concentration": sum(1 for r in rows if r["medium_class"] in MICELLAR
                                            and present(r["surfactant_conc"]))}

(ROOT / "data" / "revision_results.json").write_text(json.dumps(out, indent=2) + "\n")
print(json.dumps(out, indent=2))
