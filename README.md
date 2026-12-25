# BTMS evidence portal

An open, literature-based tool that accompanies the review *Machine learning for lithium-ion battery thermal management: a data-centric critical review* (N. Tiwari, under review).

**Live portal:** https://nishanttiwari4.github.io/btms-evidence-portal/

## What the portal does

You choose a cooling system (liquid cold plate, hybrid PCM, PCM, air or immersion), a geometry, a cell format, a chemistry, a battery scale and the load, either as a C-rate (0.2–8C) or as pack power and pack energy (the rate is their ratio, so 100 kW on a 50 kWh pack is 2C). The portal then:

- returns the published values closest to that design: maximum temperature, temperature difference, pressure drop and, where reported, average temperature, pumping power, heat transfer coefficient and PCM melting;
- lists the supporting studies with their DOIs, evidence type and tested dimensions, so each number can be traced to the original paper;
- shows the reported design ranges for each cooling type, so you can see whether a proposed design lies inside the tested space;
- runs a lumped heat balance at constant current, or at constant power when the load is given as power (heat generated against heat removed, with safe, caution, danger and runaway zones), a voltage curve and, for LFP cells, a capacity-fade estimate;
- saves an HTML report, CSV data or a text summary.

**How to read the estimates.** Every peak temperature used by the portal was checked against its paper: of 1,029 entries, 243 were removed (mostly values recorded during charging, or cold-plate rather than cell temperatures) and 56 corrected, leaving 652 values from 79 studies at 0.2–8C (`data/tmax_verified.csv`). Studies tested at high rates usually used stronger cooling, so the nearest published values can give a lower peak at a higher rate; the estimates on a grid of rates are therefore replaced by the closest curve that rises or stays level with rate (isotonic regression). A leave-one-study-out test against 640 published peak temperatures from 78 studies gave a mean absolute error of 8.4 K, against 7.7 K for the median of the cooling type, and 8.7 K against 9.0 K for experimental studies. The estimates show what comparable published tests reported; they are not a prediction for a new design.

## Contents

The database holds 9,808 values coded from 252 papers on liquid cold plates, PCM and hybrid PCM systems, immersion cooling, machine-learning thermal models, ageing and thermal runaway. It is the same database that the review article uses, so every number in the article can be checked against these files.

| Path | Content |
|---|---|
| `index.html` | The portal (a single static page) |
| `studies.json`, `ranges.json` | Data used by the portal |
| `data/btms_deep_datapoints.csv` | Coded database: one row per reported value (quantity, value, unit, conditions, location in the paper) |
| `data/btms_deep_papers.csv` | Coded papers and their scope |
| `data/paper_groups.csv` | Corpus group of each paper (cold plate, PCM, immersion, ML thermal, ML-BTMS, ageing, thermal runaway) |
| `data/reference_records.csv` | Bibliographic records (authors, year, journal, DOI) |
| `data/table8_ml_evidence.csv` | Study-level table of the machine-learning studies |
| `data/btms_geom_answers*.json` | Dimensions and operating conditions behind the design ranges |
| `data/accuracy_check_sample.csv` | Random sample of 200 coded values checked against the source papers (183 located, all matching; 2 assigned to the wrong quantity and corrected) |
| `data/tmax_corrections.csv` | The 299 peak-temperature entries removed or corrected in the check, with the reason |
| `data/tmax_verified.csv`, `data/tmax_verified_papers.csv` | Paper-by-paper check of every peak temperature used by the portal: verdict, corrected rate and temperature, measured or simulated, ambient and inlet temperature; cell capacity and count per study |
| `data/Supplementary_Table_S1.csv` | The 252 coded studies with DOIs (Supplementary Table S1 of the review) |
| `docs/tmax_verification_task.md` | Instructions used for the peak-temperature check |
| `data/cooling_*` | Peak-temperature, temperature-difference and pressure-drop points, reporting completeness and summary statistics used in the review |
| `data/portal_loso.csv`, `data/portal_validation_summary.json` | Leave-one-study-out validation results |
| `scripts/` | Python scripts that build the portal data, run the validation and compute the review statistics |
| `docs/coding_protocol.md` | Extraction rules used to code each paper |

## Reproducing the results

```
python scripts/paper_groups.py
python scripts/derive_geom_added.py
python scripts/build_portal_data.py
python scripts/build_portal_ranges.py
python scripts/portal_validation.py
python scripts/cooling_stats.py
```

The scripts need Python 3 with pandas and numpy. They rebuild `studies.json` and `ranges.json`, rerun the leave-one-study-out test and recompute the cooling statistics quoted in the review.

## Adding new studies

New papers are coded with the rules in `docs/coding_protocol.md` and appended to `data/btms_deep_datapoints.csv`, `data/btms_deep_papers.csv` and `data/reference_records.csv`; the scripts above are then rerun, so the validation figures stay current. Each update is published as a new release, and the archived DOI of every release stays fixed.

## Run locally

Open a terminal in this folder and run `python -m http.server`, then visit http://localhost:8000. The page needs a local server, not a double-click, because it loads its data files.

## Licence

- Code (`index.html`, `scripts/`): MIT licence, see `LICENSE`.
- Data (`*.json`, `data/`): Creative Commons Attribution 4.0 (CC BY 4.0), see `LICENSE-DATA`.

The values in the database come from the published studies cited with each record. Please cite the original studies as well as this resource.

## How to cite

Tiwari N. BTMS evidence portal: coded literature database and design tool for lithium-ion battery thermal management (v1.0.1). Zenodo; 2026. DOI: (added at the first release).

## Changelog

- **v1.0.1** — Every peak temperature used by the portal checked against its paper (243 entries removed, 56 corrected); rate range limited to 0.2–8C; load can be given as pack power and energy, with a constant-power heat balance; peak-temperature estimate made non-decreasing with rate (isotonic regression), chosen by leave-one-study-out error; Supplementary Table S1 added; a random sample of 200 coded values checked against the papers (98.9 % fully correct), and the two misfiled entries corrected.
- **v1.0.0** — First release: 9,808 values from 252 studies, portal, validation and review statistics.
