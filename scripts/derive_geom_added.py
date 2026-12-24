"""Derive geometry and operating-condition entries for batches added after the first geometry reading pass.
Reads data/btms_deep_datapoints.csv and writes data/btms_geom_answers_added.json, which build_portal_ranges.py appends."""
import re, sys
from pathlib import Path
import pandas as pd

HERE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "data"
ADDED = ["cp2", "sd", "sd2"]  # folders coded after the first geometry pass
MAP_Q = {"flow": "flow_rate", "velocity": "inlet_velocity", "Re": "Re", "Tin": "inlet_T", "Tamb": "ambient_T", "Crate": "C_rate"}
KEYS = [(r"channel width|width of (the )?channel|\bwc\b|channel w\b", "channel_width"),
        (r"channel (height|depth)|(height|depth) of (the )?channel|\bhc\b", "channel_height"),
        (r"number of channels|channel number|channel count", "channel_number"),
        (r"hydraulic diameter", "hydraulic_diameter"),
        (r"plate thickness|thickness of (the )?(cold )?plate", "plate_thickness"),
        (r"inlet diameter|outlet diameter|port diameter|inlet/outlet diameter", "port_diameter"),
        (r"fin thickness", "fin_thickness"), (r"fin (height|length)", "fin_height"), (r"fin pitch|fin spacing", "fin_pitch"),
        (r"number of fins|fin number", "fin_number"), (r"cell spacing|cell gap|spacing between cells", "cell_spacing"),
        (r"pcm thickness|thickness of (the )?pcm", "pcm_thickness"), (r"porosity", "foam_porosity"), (r"\bppi\b", "foam_ppi"),
        (r"number of cells|cells in (the )?(module|pack)", "n_cells")]

L = pd.read_csv(HERE / "btms_deep_datapoints.csv", keep_default_na=False).astype(str)
rows = {}
for _, r in L[L.folder.isin(ADDED)].iterrows():
    key = MAP_Q.get(r.Q)
    if key is None and r.Q == "other":
        c = r.conditions.lower()
        for pat, k in KEYS:
            if re.search(pat, c):
                key = k
                break
    if key is None:
        continue
    rows.setdefault((r.folder, r.paper), []).append(f"{key} | {r.value} | {r.unit} | {r.conditions}")
G = pd.DataFrame([dict(id=f"{f}:{p}", geo="", dims=d, quote=None, status="read") for (f, p), d in rows.items()])
G.to_json(HERE / "btms_geom_answers_added.json", orient="records", indent=1)
print(len(G), "papers,", sum(len(d) for d in rows.values()), "entries")
