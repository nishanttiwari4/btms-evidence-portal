"""Leave-one-study-out validation of the portal estimator (same rules as portal/index.html) and
a check of the Wang 2011 ageing law against the cycle lives reported in that paper.
Writes fig_data/portal_loso.csv and fig_data/portal_validation_summary.json."""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
HERE = REPO / "data"  # database files
OUT = REPO  # portal files (studies.json, ranges.json) sit next to index.html
S = json.loads((OUT / "studies.json").read_text())


def wmed(v, w, q):
    o = np.argsort(v); v = np.asarray(v)[o]; w = np.asarray(w)[o]
    c = np.cumsum(w); return float(v[np.searchsorted(c, q * c[-1])])


def predict(target, C, pool, key="pts"):
    """Same distance rules as the portal: one C-rate doubling = 1; geometry 0.6, format 0.8,
    chemistry 0.4, scale 0.7; experiments weight 1.5; 12 nearest points, at most 3 per study."""
    P = []
    for s in pool:
        if s["ct"] != target["ct"]:
            continue
        pen = (0.6 if s["ge"] != target["ge"] else 0) + (0.8 if s["fm"] != target["fm"] else 0) \
            + (0.4 if s["ch"] != target["ch"] else 0) + (0.7 if s["sl"] != target["sl"] else 0)
        pts = s["pts"] if key == "pts" else [[c, v] for c, v in s.get("ox", {}).get(key, []) if c]
        for p in pts:
            d = abs(math.log(p[0] / C)) / math.log(2) + pen
            P.append((d, p[1], s["id"], (1.5 if s["ev"] == "Experiment" else 1) / (0.15 + d) ** 2))
    P.sort()
    used, per = [], {}
    for d, v, sid, w in P:
        if per.get(sid, 0) >= 3:
            continue
        per[sid] = per.get(sid, 0) + 1; used.append((d, v, sid, w))
        if len(used) >= (12 if key == "pts" else 10):
            break
    if not used:
        return None
    v = [u[1] for u in used]; w = [u[3] for u in used]
    near = len({u[2] for u in used if u[0] - 0 <= 1 + 0})
    return wmed(v, w, .5), wmed(v, w, .1), wmed(v, w, .9), len({u[2] for u in used})


rows = []
for key in ["pts", "dTmax"]:
    for s in S:
        pool = [x for x in S if x["id"] != s["id"]]
        pts = s["pts"] if key == "pts" else [[c, v] for c, v in s.get("ox", {}).get(key, []) if c]
        for p in pts:
            r = predict(s, p[0], pool, key)
            if r is None:
                continue
            # naive baseline: median of the same cooling type, other studies
            base = [q[1] for x in pool if x["ct"] == s["ct"]
                    for q in (x["pts"] if key == "pts" else [[c, v] for c, v in x.get("ox", {}).get(key, []) if c])]
            rows.append(dict(out="Tmax" if key == "pts" else "dTmax", study=s["id"], ct=s["ct"], ev=s["ev"],
                             C=p[0], obs=p[1], pred=r[0], lo=r[1], hi=r[2], n=r[3],
                             base=float(np.median(base)) if base else np.nan))
R = pd.DataFrame(rows)
R["err"] = R.pred - R.obs; R["berr"] = R.base - R.obs
R["inband"] = (R.obs >= R.lo) & (R.obs <= R.hi)
R.to_csv(HERE / "portal_loso.csv", index=False)


def summ(g):
    # one value per study (study mean) so that studies with many points do not dominate
    st = g.groupby("study").agg(obs=("obs", "mean"), pred=("pred", "mean"), err=("err", lambda e: np.mean(np.abs(e))),
                                berr=("berr", lambda e: np.mean(np.abs(e))), inb=("inband", "mean"))
    r2 = 1 - np.sum((g.obs - g.pred) ** 2) / np.sum((g.obs - g.obs.mean()) ** 2)
    return dict(points=int(len(g)), studies=int(g.study.nunique()), MAE=round(float(g.err.abs().mean()), 2),
                RMSE=round(float(np.sqrt((g.err ** 2).mean())), 2), R2=round(float(r2), 3),
                MAE_baseline=round(float(g.berr.abs().mean()), 2), bias=round(float(g.err.mean()), 2),
                in_band=round(float(g.inband.mean()), 3), study_MAE_median=round(float(st.err.median()), 2))


out = {}
for o in ["Tmax", "dTmax"]:
    g = R[R.out == o]
    out[o] = dict(all=summ(g), experiment=summ(g[g.ev == "Experiment"]),
                  by_type={ct: summ(x) for ct, x in g.groupby("ct") if x.study.nunique() >= 2})

# Wang 2011 law vs the cycle lives reported in Wang 2011 (Fig 2; C/2, 90 % DOD)
B = 31630; Ea = 31700 - 370.3 * 0.5


def cyc(Tc, dod=0.9):
    k = B * math.exp(-Ea / (8.314 * (Tc + 273.15)))
    return (20 / k) ** (1 / 0.55) / (2 * dod)


out["wang_check"] = [dict(T=45, reported=1707, predicted=round(cyc(45))),
                      dict(T=60, reported=754, predicted=round(cyc(60)))]
(HERE / "portal_validation_summary.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
