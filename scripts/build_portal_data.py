"""Build portal/studies.json for the BTMS evidence portal prototype from the deep extraction table."""
import json, re, glob
from pathlib import Path
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
HERE = REPO / "data"  # database files
OUT = REPO  # portal files (studies.json, ranges.json) sit next to index.html
L = pd.read_csv(HERE / "btms_deep_datapoints.csv", keep_default_na=False).astype(str)
R = pd.read_csv(HERE / "btms_deep_papers.csv", keep_default_na=False).astype(str)
RF = pd.read_csv(HERE / "reference_records.csv", keep_default_na=False).astype(str)
S = dict(zip(R["id"].str.split(":", n=1).str[1], R["scope"].str.strip()))
status = dict(zip(R["id"].str.split(":", n=1).str[1], R["status"]))

# reference lookup by record key and by record 'file' stem
ref = {}
for _, r in RF.iterrows():  # bibliographic records shipped in data/reference_records.csv
    ref[r["key"]] = dict(a=r["author"], y=r["year"], j=r["journal"], doi=r["doi"])


def num(s):
    return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?(?:[eE]-?\d+)?", s.replace(",", ""))]


def one(v):
    n = num(v)
    return n[0] if len(n) == 1 and not v.strip().startswith(("<", ">", "~", "≈")) else None


def crate(s):
    m = re.findall(r"(\d+(?:\.\d+)?)\s*C(?![a-zA-Z°])", s)
    return float(m[0]) if m else None


sub = L[L.Q.isin(["cell", "other", "PCM_Tm"])]
celltxt = (sub.value + " " + sub.conditions).groupby(sub.paper).apply(" ".join).str.lower()


def ctype(s):
    s = s.lower()
    if "off-topic" in s:
        return None
    if "immersion" in s or "dielectric" in s:
        return "Immersion"
    pcm = "pcm" in s or "phase change" in s or "paraffin" in s
    liq = any(k in s for k in ["cold plate", "liquid", "water", "coolant", "channel", "nanofluid"])
    if pcm and (liq or "air" in s or "heat pipe" in s):
        return "Hybrid PCM"
    if pcm:
        return "PCM"
    if liq:
        return "Liquid cold plate"
    if "air" in s:
        return "Air"
    if "heat pipe" in s:
        return "Heat pipe"
    return None


GEOM = {
    "Liquid cold plate": [("serpentine", "Serpentine channel"), ("tesla", "Tesla valve"), ("pin", "Pin-fin"),
                          ("topolog", "Topology-optimised"), ("leaf|bionic|vein|fractal|tree|fishbone|spider", "Bionic / fractal"),
                          ("u-type|u-turn|u type|u-channel", "U-type"), ("parallel", "Parallel channels"),
                          ("mini|micro", "Mini/micro-channel"), ("tube|wavy|jacket", "Tube / jacket")],
    "PCM": [("foam", "Metal foam"), ("expanded graphite|\\beg\\b|graphite", "Expanded graphite"), ("fin", "Fins"),
            ("graphene|cnt|nano", "Nano-additive"), ("", "Pure / other PCM")],
    "Hybrid PCM": [("heat pipe", "PCM + heat pipe"), ("air", "PCM + air"), ("", "PCM + liquid")],
    "Air": [("stagger", "Staggered"), ("", "Aligned / other")],
    "Immersion": [("two-phase|boiling|sf33|novec 7000|ethanol", "Two-phase immersion"), ("spray", "Spray-assisted immersion"), ("serpentine|channel|baffle|flow control|guide", "Forced flow with channels or baffles"), ("static|passive|pool|no pump", "Static (pool) immersion"), ("", "Forced-flow immersion")],
    "Heat pipe": [("", "Heat pipe")],
}


def geom(ct, s):
    s = s.lower()
    for pat, lab in GEOM[ct]:
        if pat == "" or re.search(pat, s):
            return lab
    return GEOM[ct][-1][1]


def fmt(t):
    if re.search(r"18650|21700|26650|32140|4680|cylindr", t):
        m = re.search(r"18650|21700|26650|32140|4680", t)
        return "Cylindrical" , (m.group(0) if m else "")
    if "pouch" in t:
        return "Pouch", ""
    if "prismatic" in t or "blade" in t:
        return "Prismatic", ""
    return "Not stated", ""


def chem(t):
    for pat, lab in [("lfp|lifepo|lithium iron", "LFP"), ("nmc|ncm", "NMC"), ("nca", "NCA"), ("lto|titanate", "LTO"), ("lco|licoo", "LCO")]:
        if re.search(pat, t):
            return lab
    return "Not stated"


def scale(t):
    n = None
    m = re.search(r"(\d+)\s*s\s*(\d+)\s*p\b", t)
    if m:
        n = int(m.group(1)) * int(m.group(2))
    if n is None:
        c = [int(x) for x in re.findall(r"(\d+)\s*[- ]?(?:cells?|batter(?:y|ies))\b", t) if 1 < int(x) < 2000]
        if c:
            n = max(c)
    if n is None:
        m = re.search(r"(\d+)\s*[x×]\s*(\d+)\s*(?:array|cells?)", t)
        if m:
            n = int(m.group(1)) * int(m.group(2))
    if n is not None and n > 1:
        return ("Module (2–20 cells)" if n <= 20 else "Pack (more than 20 cells)"), n
    if re.search(r"\bpack\b", t):
        return "Pack (more than 20 cells)", None
    if re.search(r"module", t):
        return "Module (2–20 cells)", None
    return "Single cell", None


VER = pd.read_csv(HERE / "tmax_verified.csv", keep_default_na=False)
PAP = {k: d for k, d in pd.read_csv(HERE / "tmax_verified_papers.csv", keep_default_na=False).set_index("paper").to_dict("index").items()}
out = []
for paper, g in L[L.folder.isin(["cold_plate", "cp2", "sd", "sd2", "pcm", "mlb", "ml", "imm"])].groupby("paper"):
    sc = S.get(paper, "")
    ct = ctype(sc)
    if not ct:
        continue
    t = (celltxt.get(paper, "") + " " + sc).lower()
    f, size = fmt(t)
    scl, ncell = scale(t)
    # peak temperatures come from the paper-by-paper verification (data/tmax_verified.csv):
    # only rows confirmed as a battery peak during discharge at a stated rate of 0.2-8C are used
    pts = []
    for _, r in VER[VER.paper == paper].iterrows():
        if r.verdict not in ("ok", "fix") or r.bound:
            continue
        try:
            c, T = float(r["C"]), float(r["T"])
        except ValueError:
            continue
        if not (0.2 <= c <= 8 and 15 < T < 120):
            continue
        tr = next((float(x) for x in (r.inlet, r.amb) if re.fullmatch(r"-?\d+(\.\d+)?", str(x))), None)
        pts.append([round(c, 2), round(T, 2), str(r.orig_conditions)[:90], str(r.where)[:30], "e" if r.ev == "exp" else "s", tr])
    if not pts:
        continue
    dts = [one(v) for v, u in zip(g[g.Q == "dTmax"].value, g[g.Q == "dTmax"].unit) if "%" not in u]
    dts = [d for d in dts if d is not None and 0 < d < 40]
    dps = []
    for v, u in zip(g[g.Q == "dP"].value, g[g.Q == "dP"].unit):
        x = one(v)
        if x is not None and u.strip() in ("Pa", "kPa"):
            dps.append(x * 1e3 if u.strip() == "kPa" else x)
    rf = ref.get(paper, {})
    exp = any(p[4] == "e" for p in pts)
    val = any(g.Q == "valid_err")
    out.append(dict(id=paper, a=rf.get("a", ""), y=rf.get("y", ""), j=rf.get("j", ""), doi=rf.get("doi", ""),
                    sc=sc[:220], ct=ct, sl=scl, nc=ncell, ge=geom(ct, sc), fm=f, sz=size, ch=chem(t),
                    ev="Experiment" if exp else ("Simulation, validated" if val else "Simulation only"),
                    pts=pts, dT=round(float(np.median(dts)), 2) if dts else None,
                    dp=round(float(np.median(dps)), 1) if dps else None, nv=int(len(g)),
                    ok=status.get(paper, "read") == "read", Ah=PAP.get(paper, {}).get("Ah"), ncell=PAP.get(paper, {}).get("ncells")))

(OUT / "studies.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
df = pd.DataFrame(out)
print(len(out), "studies;", sum(len(o["pts"]) for o in out), "Tmax points;", (df.doi != "").sum(), "with DOI")
print(pd.crosstab(df.ct, df.fm))
print(pd.crosstab(df.ct, df.sl)); print(df[["id","sl","nc"]].head(20).to_string())
print(df.groupby("ct").ge.value_counts().to_string())
print(df.ev.value_counts().to_dict(), df.ch.value_counts().to_dict())
print((OUT / "studies.json").stat().st_size, "bytes")
