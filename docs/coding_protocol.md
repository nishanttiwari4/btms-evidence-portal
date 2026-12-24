# Coding protocol

This file sets out how each paper is turned into rows of `data/btms_deep_datapoints.csv`. Every batch added to the database follows the same rules, so that values from different releases can be compared.

## What is extracted

Every quantitative result or key condition that the paper reports for its own work. Values that a paper quotes from earlier studies (usually in the introduction) are not taken.

Each row holds five fields:

| Field | Content |
|---|---|
| `Q` | Quantity code (list below) |
| `value` | The number as printed; a range a–b or a list a / b / c is kept as printed |
| `unit` | Unit as printed (°C, K, Pa, kPa, W, L/min, m/s, J/g, W/m·K, %, cycles, s, …) |
| `conditions` | The case the value belongs to: design or case name, C-rate, ambient or inlet temperature, flow rate or Re, PCM, cell chemistry, format and capacity, SOC, simulation or experiment, and the data split for ML studies |
| `where` | Location in the paper: Table n, Fig. n, or the section name |

Rows also carry `folder` (the batch) and `paper` (the study key, which links to `data/reference_records.csv`).

## Quantity codes

Thermal: `Tmax`, `dTmax`, `Tavg`, `Tsurf`, `Tamb`, `Tin`, `Qgen`, `h`, `Nu`, `Rth`
Hydraulic: `dP`, `pump_power`, `flow`, `velocity`, `Re`, `PEC`
Operation and cell: `Crate`, `cell`, `SOC` (in conditions)
PCM: `PCM_Tm`, `latent`, `k_eff`, `cp`, `density`, `fraction`, `melt_frac`, `melt_time`, `mass`, `volume`
Machine learning: `R2`, `RMSE`, `MAE`, `MAPE`, `error`, `n_data`, `n_train`, `n_test`, `train_time`, `infer_time`
Ageing: `cycles`, `cap_fade`, `SOH`, `T_test`, `Ea`
Thermal runaway: `T1`, `T2`, `T3`, `ISC`, `dTdt`, `heat_release`, `prop_time`
Model quality and cost: `mesh`, `valid_err`, `cost`
Anything else of clear importance: `other`, with its meaning in `conditions`

## Rules

1. Numbers are copied as printed. Nothing is computed or converted at the extraction stage.
2. Every case of a parametric study is a separate row (for example, Tmax at 1C, 2C and 3C).
3. Table values are preferred over values in the text.
4. When the abstract, text and tables of one paper disagree, both values are kept, each with its own `where`.
5. Values that appear only as curves in a figure, with no number in the text or caption, are not taken.
6. The cell is described once per paper (`Q = cell`, value = chemistry, format and capacity).
7. Cold-plate and liquid-cooling studies: the coolant and its properties, the inlet temperature and the flow rate, velocity or Re of each case, every channel and plate dimension (as `other`, with the dimension named), the driving cycle where one is used, and each design variant (baseline and optimised) as separate rows.
8. Immersion studies: the coolant and its properties, and every dimension of the tank, cell spacing, baffles or channels.
9. Hybrid systems (PCM, heat pipe, refrigerant, slurry): the properties of the second medium as well.
10. Review papers: at most five values from the review's own quantitative synthesis.

## Checks before a batch is added

- Duplicates are removed by DOI against `data/reference_records.csv`.
- Every number in a new row is matched against the source text; rows that do not match are checked by hand.
- The portal data are rebuilt and the leave-one-study-out validation is rerun (see the README).

## Use in the portal

The portal uses peak temperatures reported with a C-rate. Where a row gives no C-rate, the single C-rate named in the study description is used, if there is one. Dimensions and operating conditions feed the design ranges after conversion to mm, L/min, m/s and °C.
