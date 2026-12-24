"""Attach geometry/operating ranges from the geometry extraction to the portal data.
Writes portal/ranges.json (per cooling system and geometry) and adds 'dm' to portal/studies.json."""
import json, re
from pathlib import Path
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
HERE = REPO / "data"  # database files
OUT = REPO  # portal files (studies.json, ranges.json) sit next to index.html
G = pd.read_json(HERE / "btms_geom_answers.json")
if (HERE / "btms_geom_answers_added.json").exists():  # batches added after the first release
    G = pd.concat([G, pd.read_json(HERE / "btms_geom_answers_added.json")], ignore_index=True)
R = pd.read_csv(HERE / "btms_deep_papers.csv", keep_default_na=False).astype(str)
S = dict(zip(R["id"].str.split(":", n=1).str[1], R["scope"].str.strip()))
ns = {"__name__": "x", "__file__": str(Path(__file__).resolve().parent / "build_portal_data.py")}
src = (Path(__file__).resolve().parent / "build_portal_data.py").read_text()
exec(src.split("out = []")[0], ns)          # reuse ctype/geom/fmt/scale helpers without rebuilding
ctype, geom = ns["ctype"], ns["geom"]

PAR = {  # key: (label, unit, kind)
    "channel_width": ("Channel width", "mm", "len"), "channel_height": ("Channel height / depth", "mm", "len"),
    "channel_number": ("Number of channels", "-", "count"), "hydraulic_diameter": ("Hydraulic diameter", "mm", "len"),
    "channel_length": ("Channel length", "mm", "len"), "plate_thickness": ("Plate thickness", "mm", "len"),
    "port_diameter": ("Inlet/outlet diameter", "mm", "len"), "fin_number": ("Number of fins", "-", "count"),
    "fin_thickness": ("Fin thickness", "mm", "len"), "fin_height": ("Fin height / length", "mm", "len"),
    "fin_pitch": ("Fin pitch", "mm", "len"), "pcm_thickness": ("PCM thickness", "mm", "len"),
    "foam_porosity": ("Foam porosity", "%", "pct"), "foam_ppi": ("Foam PPI", "PPI", "count"),
    "additive_fraction": ("Additive fraction", "%", "pct"), "cell_spacing": ("Cell spacing / gap", "mm", "len"),
    "n_cells": ("Cells in module", "-", "count"), "flow_rate": ("Coolant flow rate", "L/min", "flow"),
    "inlet_velocity": ("Inlet velocity", "m/s", "vel"), "Re": ("Reynolds number", "-", "count"),
    "inlet_T": ("Coolant inlet temperature", "°C", "temp"), "ambient_T": ("Ambient temperature", "°C", "temp"),
    "C_rate": ("Discharge rate", "C", "count"),
}


def nums(s):
    s = s.replace(",", "").replace("−", "-")
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?(?:[eE]-?\d+)?", s)]


def conv(kind, vals, unit, note):
    u = unit.strip().lower().replace(" ", "")
    if kind == "len":
        f = {"mm": 1, "m": 1000, "cm": 10, "µm": 1e-3, "um": 1e-3, "μm": 1e-3}.get(u)
        return [v * f for v in vals] if f else None
    if kind == "pct":
        if u in ("%", "vol%", "wt%", "%porosity"):
            return vals
        if u in ("-", "", "fraction") and all(v <= 1 for v in vals):
            return [v * 100 for v in vals]
        return None
    if kind == "flow":
        f = {"l/min": 1, "lpm": 1, "ml/min": 1e-3, "mlmin-1": 1e-3, "ml/s": 0.06, "kg/s": 60, "g/s": 0.06,
             "kgs-1": 60, "gs-1": 0.06, "lmin-1": 1, "m3/s": 6e4, "m³/s": 6e4, "l/h": 1 / 60, "kg/h": 1 / 60, "g/min": 1e-3}.get(u)
        return [v * f for v in vals] if f else None
    if kind == "vel":
        f = {"m/s": 1, "ms-1": 1, "ms−1": 1, "mm/s": 1e-3, "cm/s": 0.01}.get(u)
        return [v * f for v in vals] if f else None
    if kind == "temp":
        if u in ("k",):
            return [v - 273.15 for v in vals]
        if u in ("°c", "℃", "degc", "c"):
            return vals
        return None
    return vals  # count


recs = []
for _, r in G.iterrows():
    if not isinstance(r.get("dims"), list):
        continue
    folder, paper = str(r["id"]).split(":", 1)
    sc = S.get(paper, "") or str(r.get("geo") or "")
    ct = ctype(sc)
    if not ct:
        continue
    ge = geom(ct, sc + " " + str(r.get("geo") or ""))
    for d in r["dims"]:
        f = [x.strip() for x in str(d).split("|")] + ["", "", "", ""]
        p, val, unit, note = f[0], f[1], f[2], f[3]
        if p not in PAR:
            continue
        lab, u, kind = PAR[p]
        v = nums(val)
        if not v or len(v) > 30:
            continue
        v = conv(kind, v, unit, note)
        if not v:
            continue
        if kind == "temp" and not all(-40 <= x <= 90 for x in v):
            continue
        recs.append(dict(paper=paper, ct=ct, ge=ge, p=p, lo=min(v), hi=max(v), opt="optim" in note.lower()))
D = pd.DataFrame(recs)
print(len(D), "numeric dimension entries from", D.paper.nunique(), "studies")

# per study ranges (merge entries of the same parameter)
st = D.groupby(["paper", "ct", "ge", "p"]).agg(lo=("lo", "min"), hi=("hi", "max")).reset_index()
ranges = {}
for (ct, p), g in st.groupby(["ct", "p"]):
    lab, u, kind = PAR[p]
    ranges.setdefault(ct, {})[p] = dict(l=lab, u=u, lo=float(g.lo.quantile(0)), hi=float(g.hi.quantile(1)),
                                         p10=float(g.lo.quantile(0.1)), p90=float(g.hi.quantile(0.9)), n=int(g.paper.nunique()),
                                         s=[[round(a, 4), round(b, 4), pp, ge] for a, b, pp, ge in zip(g["lo"], g["hi"], g["paper"], g["ge"])])
(OUT / "ranges.json").write_text(json.dumps(dict(par={k: v[:2] for k, v in PAR.items()}, r=ranges), ensure_ascii=False, separators=(",", ":")))

studies = json.loads((OUT / "studies.json").read_text())
dm = {pp: {p: [round(a, 4), round(b, 4)] for p, a, b in zip(g["p"], g["lo"], g["hi"])} for pp, g in st.groupby("paper")}
for s in studies:
    s["dm"] = dm.get(s["id"], {})
(OUT / "studies.json").write_text(json.dumps(studies, ensure_ascii=False, separators=(",", ":")))
print(sum(1 for s in studies if s["dm"]), "of", len(studies), "portal studies have dimensions")
summ = st.groupby(["ct", "p"]).agg(n=("paper", "nunique"), lo=("lo", "min"), hi=("hi", "max")).reset_index()
print(summ[summ.n >= 3].to_string())

# ---------------------------------------------------------------- extra outputs per study (added 14 Dec)
L = pd.read_csv(HERE / "btms_deep_datapoints.csv", keep_default_na=False).astype(str)


def one(v):
    n = nums(v)
    return n[0] if len(n) == 1 and not v.strip().startswith(("<", ">", "~", "≈")) else None


def crate(s):
    m = re.findall(r"(\d+(?:\.\d+)?)\s*C(?![a-zA-Z°])", s)
    return float(m[0]) if m else None


def norm(q, v, u):
    u = u.strip().lower().replace(" ", "")
    if q in ("dTmax",):
        return v if u in ("k", "°c", "℃", "degc") and 0 < v < 40 else None
    if q == "Tavg":
        if u.startswith("k") and v > 150:
            v -= 273.15
        return v if u[:1] in ("k", "°", "℃", "d") and 15 < v < 120 else None
    if q == "dP":
        f = {"pa": 1, "kpa": 1e3, "mbar": 100, "bar": 1e5}.get(u)
        return v * f if f else None
    if q == "pump_power":
        f = {"w": 1, "mw": 1e-3, "kw": 1e3, "μw": 1e-6, "µw": 1e-6}.get(u)
        return v * f if f else None
    if q == "h":
        return v if ("w" in u and "k" in u and 0 < v < 1e5) else None
    if q == "Nu":
        return v if 0 < v < 1e4 else None
    if q == "melt_time":
        f = {"s": 1 / 60, "min": 1, "h": 60, "hr": 60}.get(u)
        return v * f if f else None
    if q == "melt_frac":
        if u in ("%",):
            return v if 0 <= v <= 100 else None
        if u in ("-", "") and 0 <= v <= 1:
            return v * 100
        return None
    return None


OUTQ = ["dTmax", "Tavg", "dP", "pump_power", "h", "Nu", "melt_time", "melt_frac"]
pc = {p: [c for v in g.value for c in nums(v)] for p, g in L[L.Q == "Crate"].groupby("paper")}
ex = {}
for _, r in L[L.Q.isin(OUTQ)].iterrows():
    v = one(r.value)
    if v is None or "%" in r.unit and r.Q != "melt_frac":
        continue
    x = norm(r.Q, v, r.unit)
    if x is None:
        continue
    c = crate(r["conditions"])
    if c is None and len(set(pc.get(r.paper, []))) == 1:
        c = pc[r.paper][0]
    ex.setdefault(r.paper, {}).setdefault(r.Q, []).append([round(c, 2) if c else None, round(x, 5)])
studies = json.loads((OUT / "studies.json").read_text())
for s in studies:
    s["ox"] = ex.get(s["id"], {})
(OUT / "studies.json").write_text(json.dumps(studies, ensure_ascii=False, separators=(",", ":")))
cnt = pd.DataFrame([(s["ct"], q, len(v), sum(1 for a in v if a[0])) for s in studies for q, v in s["ox"].items()],
                   columns=["ct", "q", "vals", "with_c"])
print(cnt.groupby(["q", "ct"]).agg(studies=("vals", "size"), vals=("vals", "sum"), with_c=("with_c", "sum")).to_string())
