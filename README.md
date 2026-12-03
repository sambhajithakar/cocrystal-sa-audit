# Cocrystal solubility-advantage provenance audit

A provenance-level audit of published cocrystal solubility-advantage, eutectic-constant,
solubilization-ratio and related values for drugs whose development is solubility-limited,
together with the code that reproduces every reported result.

**Every value in `data/sa_keu_audit.csv` is copied verbatim from a published source.** Nothing is
rounded, converted, averaged, recomputed, or read off a plotted curve. Each row carries its own
definition, denominator, medium, surfactant, pH, temperature, a measured-or-model-derived flag,
and the location in the source at which it can be re-checked.

## Contents

```
data/
  sa_keu_audit.csv          66 rows, 25 provenance columns
  audit_results.json        output of code/analyze_audit.py
  harmonization_results.json output of code/harmonization_test.py
  extended_results.json     output of code/extended_tests.py
  revision_results.json     output of code/revision_tests.py (revision 1)
  validation_lipert2015_molpharm.csv  nine printed values from the primary source behind rows
                            R063-R066, each with its locator (revision 1)
  sa_keu_audit.records.json the 66 rows as records conforming to schema/ (revision 1)
  smiles.csv                structures of all 12 compounds, from two independent sources
code/
  analyze_audit.py          composition, within-pair spread, K_eu position
  harmonization_test.py     cross-medium harmonization using SR_drug
  extended_tests.py         direct SR test, inverse inference, reporting completeness
  revision_tests.py         partition, source concentration, class recount, rounding check,
                            precision intervals, epsilon, Tween 80 check, 11-item completeness
  export_schema_records.py  writes and validates data/sa_keu_audit.records.json
  make_figures.py           all figures, from the outputs above, written to figures/
schema/
  cocrystal_performance_record.schema.json  JSON Schema (draft 2020-12) for one reported value:
                            field types, units, controlled vocabularies, range and
                            non-unique-eutectic encodings
figures/
  figure1_data_model.pdf    the medium- and pH-resolved data model
  figure2_harmonization.pdf observed vs predicted cross-medium reduction, with intervals
  figure3_tween80_check.pdf inverse inference for danazol in Tween 80 against the primary source
sources/
  kuminek2016_locators.md         locators for the definitions and relations relied on
                                  (verbatim quotations were removed in revision 1)
  extraction-log.md               the full extraction record, including sources not obtained
```

## Reproducing

```
python3 code/analyze_audit.py          # run from data/'s parent, or adjust paths
python3 code/harmonization_test.py
python3 code/extended_tests.py
python3 code/revision_tests.py
python3 code/export_schema_records.py
python3 code/make_figures.py
```

Requires Python 3; matplotlib for the figures; jsonschema for export_schema_records.py.

## The definition classes

Values are grouped only where the source's own definition, denominator and measured-or-derived
status all agree. Twelve classes emerged for cocrystal quantities, plus one supporting class for
the drug-only solubilization ratio. **Classes are never pooled.** Classes suffixed `x` hold values
a source quotes from another study and carry secondary provenance. `D6` (cocrystal solubilization
ratio) and `D9` (peak supersaturation) are *not* solubility advantages and are recorded only
because they appear beside solubility advantages in the same tables.

## Known discrepancies

Recorded, not reconciled. See the `notes` column of each affected row and `sources/extraction-log.md`:
one prints two different surfactant concentrations for the same table row; one reports the same
pair in neat water as both 319 and 130 depending on the eutectic composition chosen.

The SA = 25 / K_eu = 642 pair flagged in version 1.1 is not a discrepancy: SA = 25 printed to two
significant figures admits K_eu from 600 to 650. The flag was withdrawn in revision 1.

## Sources not obtained

Fourteen publications were surveyed for extractable values. Six were obtained and read verbatim
and supply every value in the audit table. Of the remaining eight, two publisher-paywalled papers
and one repository-hosted thesis could not be read, two further full texts were blocked by a
reCAPTCHA challenge at the host, and three were available in abstract only. Each is listed with
the outcome of its retrieval attempt in `sources/extraction-log.md`, so that the negative result
is reproducible.

## Licence

Released under the MIT licence; see `LICENSE`.

## Citation

Thakar, S. B.; Ghorpade, P. N. *Cocrystal solubility-advantage provenance audit.*
GitHub repository, 2026. https://github.com/sambhajithakar/cocrystal-sa-audit

The article reporting this audit is under consideration; its citation will be added here
on acceptance.
