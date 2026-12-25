"""Cooling-performance statistics used in the review (peak temperature, temperature difference, pressure drop,
reporting completeness, validation) and the point files read by fig02_cluster_cooling.py.

Usage: python cooling_stats.py [datapoints.csv papers.csv out_dir]
Uses every cooling folder of the database; peak temperatures of the studies checked paper by paper
are taken from tmax_verified.csv.
"""
import json, re, sys
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1] / "data"
LP = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "btms_deep_datapoints.csv"
RP = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "btms_deep_papers.csv"
OUT = Path(sys.argv[3]) if len(sys.argv) > 3 else HERE
SNAP = sys.argv[4] if len(sys.argv) > 4 else "final"
OUT.mkdir(exist_ok=True)

L = pd.read_csv(LP, keep_default_na=False).astype({"value": str, "unit": str, "conditions": str})
R = pd.read_csv(RP, keep_default_na=False)
S = dict(zip(R["id"].str.split(":", n=1).str[1], R["scope"].astype(str)))
COOL = ["cold_plate", "pcm", "mlb"] if SNAP == "v1" else ["cold_plate", "cp2", "sd", "sd2", "pcm", "mlb", "imm"]


def num(s):
    return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?(?:[eE]-?\d+)?", str(s).replace(",", ""))]


def toC(v, u):
    return v - 273.15 if str(u).strip().startswith("K") and v > 150 else v


def crate(s):
    m = re.findall(r"(\d+(?:\.\d+)?)\s*C(?![a-zA-Z°])", str(s))
    return float(m[0]) if m else np.nan


L["nums"] = L.value.map(num)
L["v1"] = [n[0] if len(n) == 1 and not v.strip().startswith(("<", ">", "~", "≈")) else np.nan for n, v in zip(L.nums, L.value)]
L["crate"] = L.conditions.map(crate)
pc = L[L.Q == "Crate"].groupby("paper").value.apply(lambda s: sorted(set(sum([num(x) for x in s], []))))
L["crate2"] = [c if not np.isnan(c) else (pc.get(p)[0] if isinstance(pc.get(p), list) and len(pc.get(p)) == 1 else np.nan)
               for c, p in zip(L.crate, L.paper)]
FOLDER = L.groupby("paper").folder.first()


def ctype(p):
    s = S.get(p, "").lower()
    f = FOLDER.get(p)
    if "off-topic" in s or ("grid" in s and "storage" in s):
        return "off"
    if "immersion" in s or "dielectric" in s or f == "imm":
        return "Immersion"
    has_pcm = "pcm" in s or "phase change" in s or "paraffin" in s
    has_liq = any(k in s for k in ["cold plate", "liquid", "water", "coolant", "channel", "nanofluid", "minichannel", "mini-channel", "refrigerant"])
    has_air = "air" in s
    if has_pcm and (has_liq or has_air or "heat pipe" in s):
        return "Hybrid PCM"
    if has_pcm or f == "pcm":
        return "PCM"
    if has_liq or f in ("cold_plate", "cp2"):
        return "Liquid / cold plate"
    if has_air:
        return "Air"
    return "Other"


GROUPS = {}
if (LP.parent / "paper_groups.csv").exists():
    _g = pd.read_csv(LP.parent / "paper_groups.csv")
    GROUPS = dict(zip(_g.paper, _g.group))


def group(p):
    """Study group for the reporting-completeness panel (cold plate, PCM or immersion studies)."""
    if SNAP == "v1":
        return {"cold_plate": "Cold plate", "pcm": "PCM"}.get(FOLDER.get(p))
    g = GROUPS.get(p)
    return g if g in ("Cold plate", "PCM", "Immersion") else None


cool = L.folder.isin(COOL)
# peak temperatures checked paper by paper (tmax_verified.csv): rows are numbered in database order within each paper
L["vrow"] = np.where(L.Q == "Tmax", L.groupby(["paper", L.Q == "Tmax"]).cumcount() + 1, 0)
VP = LP.parent / "tmax_verified.csv"
VER = pd.read_csv(VP, keep_default_na=False) if VP.exists() and SNAP != "v1" else None
T = L[cool & (L.Q == "Tmax") & L.v1.notna() & ~L.unit.str.contains("%")].copy()
T["TC"] = [toC(v, u) for v, u in zip(T.v1, T.unit)]
if VER is not None:
    vk = VER.set_index(["paper", "row"])
    def _fl(x):
        try:
            return float(x)
        except ValueError:
            return np.nan
    keep, tc, cr = [], [], []
    for p_, r_, t0, c0 in zip(T.paper, T.vrow, T.TC, T.crate2):
        if (p_, r_) in vk.index:
            v = vk.loc[(p_, r_)]
            ok = v.verdict in ("ok", "fix") and not v.bound and not np.isnan(_fl(v["T"]))
            keep.append(ok); tc.append(_fl(v["T"]) if ok else t0)
            cr.append(_fl(v["C"]) if ok else np.nan)
        else:
            keep.append(True); tc.append(t0); cr.append(c0)
    T["TC"] = tc; T["crate2"] = cr; T = T[keep]
T = T[(T.TC > 15) & (T.TC < 120)]
D = L[cool & (L.Q == "dTmax") & L.v1.notna() & ~L.unit.str.contains("%")].copy()
D["dT"] = D.v1
Pp = L[cool & (L.Q == "dP") & L.v1.notna() & L.unit.isin(["Pa", "kPa"])].copy()
Pp["Pa"] = np.where(Pp.unit == "kPa", Pp.v1 * 1e3, Pp.v1)


def dp_in(s):
    m = re.search(r"(?:dP|ΔP|Δp|pressure drop)\s*[=:]?\s*(\d+(?:\.\d+)?)\s*(kPa|Pa)?", str(s))
    if not m:
        return np.nan
    v = float(m.group(1))
    return v * 1e3 if m.group(2) == "kPa" else v


T["dP_cond"] = T.conditions.map(dp_in)
for X in (T, D, Pp):
    X["ctype"] = X.paper.map(ctype)
T["cbin"] = pd.cut(T.crate2, [0, 1.01, 2.01, 3.01, 5.01, 8.01] if VER is not None else [0, 1.01, 2.01, 3.01, 5.01, 20],
                   labels=["≤1C", "2C", "3C", "4–5C", "6–8C" if VER is not None else ">5C"])
T[["paper", "folder", "ctype", "value", "unit", "TC", "crate2", "cbin", "dP_cond", "conditions", "where"]].to_csv(OUT / "cooling_Tmax_points.csv", index=False)
D[["paper", "folder", "ctype", "value", "unit", "dT", "crate2", "conditions", "where"]].to_csv(OUT / "cooling_dT_points.csv", index=False)
Pp[["paper", "folder", "ctype", "value", "unit", "Pa", "conditions", "where"]].to_csv(OUT / "cooling_dP_points.csv", index=False)

# reporting completeness by study group
need = ["Tmax", "dTmax", "dP", "pump_power", "valid_err", "mesh"]
M = pd.crosstab(L.paper, L.Q).reindex(columns=need, fill_value=0).gt(0)
M["grp"] = M.index.map(group)
M = M[M.grp.notna()]
M.reset_index().to_csv(OUT / "cooling_reporting_by_study.csv", index=False)
cpp = M[M.grp.isin(["Cold plate", "PCM"])] if SNAP == "v1" else M

TT = T[T.crate2.notna() & T.cbin.notna()]
Dd = D[(D.dT > 0) & (D.dT < 40)]
W = T[T.dP_cond.notna()]
k = W.groupby("paper").size()
k = k[k >= 5].index
WW = W[W.paper.isin(k)]
V = L[(L.Q == "valid_err") & L.folder.isin(COOL) & (L.unit.str.strip() == "%")].copy()
V["v"] = V.value.map(num)
V = V[V.v.map(len) == 1]
V["v"] = V.v.str[0].abs()
V = V[V.v < 30]
per = V.groupby("paper").v.max()
amb = T.conditions.str.contains("ambient|T_amb|Tamb|°C amb|inlet|Tin", case=False)

out = {
    "Tmax_single": [int(len(T)), int(T.paper.nunique())],
    "Tmax_with_C": [int(len(TT)), int(TT.paper.nunique())],
    "Tmax_bins": {str(b): [round(float(g.TC.median()), 1), int(len(g))] for b, g in TT.groupby("cbin", observed=True)},
    "Tmax_3C_range": [round(float(TT[TT.cbin == "3C"].TC.min()), 1), round(float(TT[TT.cbin == "3C"].TC.max()), 1)],
    "Tmax_amb_share": round(float(amb.mean()), 3),
    "dT_by_type": {t: [round(float(g.dT.median()), 1), int(len(g)), int(g.paper.nunique())] for t, g in Dd.groupby("ctype")},
    "dT_share_le5": round(float((Dd.dT <= 5).mean()), 3),
    "dP_by_type": {t: [round(float(g.Pa.median()), 0), int(len(g)), int(g.paper.nunique())] for t, g in Pp.groupby("ctype")},
    "dP_range": [float(Pp.Pa.min()), float(Pp.Pa.max())],
    "Tmax_studies_by_type": {t: int(g.paper.nunique()) for t, g in T.groupby("ctype")},
    "param_studies": [int(len(k)), int(len(WW)), {p: [round(float(s.dP_cond.min())), round(float(s.dP_cond.max())), round(float(s.TC.min()), 1), round(float(s.TC.max()), 1)] for p, s in WW.groupby("paper")}],
    "reporting_share": {g: dict(n=int(len(s)), **{q: round(float(s[q].mean()) * 100) for q in need}) for g, s in M.groupby("grp")},
    "n_cp_pcm": int(len(cpp)),
    "all_three": int((cpp.Tmax & cpp.dTmax & cpp.dP).sum()),
    "all_four": int((cpp.Tmax & cpp.dTmax & cpp.dP & cpp.pump_power).sum()),
    "valid_median": [round(float(per.median()), 1), int(len(per))],
}
(OUT / f"cooling_stats_{SNAP}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1, ensure_ascii=False))
