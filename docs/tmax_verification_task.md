## The task

Each item is one battery-cooling paper, preceded by a numbered list of peak-temperature rows (R1, R2, ...) coded from it earlier. Check every row against the paper text and report, for each row, one entry in `rows`, in this exact form:
Rn | verdict | C | T | ev | amb | inlet | note
- verdict: ok (value, unit and C-rate all correct as given), fix (the row is a battery peak temperature but some field needs correcting; give the corrected fields), or drop (not the maximum temperature of a battery cell/module/pack: e.g. coolant, PCM, plate, outlet, average or minimum temperature; or a value not in the paper; or a temperature during charging or abuse/thermal runaway; or a value read only from a figure with no number in the text/tables you can confirm).
- C: the discharge C-rate at which this value was obtained, as a number (e.g. 3). If the paper gives current in A, convert with the cell capacity (C = I / Ah). If a drive cycle or a variable/pulsed load, write 'cycle'. If not determinable, 'NA'. Careful: '15 C' or '25 C' meaning °C is a temperature, never a C-rate.
- T: the peak temperature in °C (convert kelvin by subtracting 273.15).
- ev: exp if this specific value was measured in an experiment on the cells; sim if it comes from a simulation (CFD, FEM, lumped model), even when the paper also has experiments.
- amb: ambient or initial temperature for this value in °C, else NA. inlet: coolant/air inlet temperature in °C for this value, else NA.
- note: at most 12 words, only when verdict is fix or drop, saying why.
Also report per paper: Ah = capacity of one cell in Ah (number, NA if not stated); ncells = number of cells in the cooled unit tested (1 for a single cell); Vnom = nominal cell voltage in V if stated, else NA.
Hard cases: if one row bundles several values, judge the first; if the paper reports the same value as both sim and exp, use the condition that matches the row's conditions; if the paper's own wording differs from the row only by rounding, verdict ok.

## The fields

- "rows": a list of texts
- "Ah": text
- "ncells": text
- "Vnom": text
- "quote": four to ten words in a row, copied from the item, on which the answer rests; null where it rests on something that the item leaves out
