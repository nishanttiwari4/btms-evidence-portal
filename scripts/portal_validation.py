"""Leave-one-study-out validation of the portal estimator (same rules as portal/index.html) and
a check of the Wang 2011 ageing law against the cycle lives reported in that paper.
Writes fig_data/portal_loso.csv and fig_data/portal_validation_summary.json."""
import json, math, re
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


def predict(target, C, pool, key="pts", k=0.0):
    """Same rules as the portal: one C-rate doubling = 1; geometry 0.6, format 0.8, chemistry 0.4,
    scale 0.7 (no penalty where the target field is None, i.e. 'Any'); measured points weight 1.5;
    12 nearest points, at most 3 per study. For peak temperature each neighbour's rise above its own
    inlet or ambient temperature (25 C if neither is stated) is scaled to the requested rate by (C/c)^k."""
    P = []
    for s in pool:
        if s["ct"] != target["ct"]:
            continue
        pen = sum(w for f, w in (("ge", .6), ("fm", .8), ("ch", .4), ("sl", .7))
                  if target.get(f) is not None and s[f] != target[f])
        pts = s["pts"] if key == "pts" else [[c, v] for c, v in s.get("ox", {}).get(key, []) if c]
        for p in pts:
            d = abs(math.log(p[0] / C)) / math.log(2) + pen
            if key == "pts":
                tr = p[5] if len(p) > 5 and p[5] is not None else 25.0
                v = tr + (p[1] - tr) * (C / p[0]) ** k
                wt = 1.5 if p[4] == "e" else 1
            else:
                v, wt = p[1], (1.5 if s["ev"] == "Experiment" else 1)
            P.append((d, v, s["id"], wt / (0.15 + d) ** 2))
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
    return wmed(v, w, .5), wmed(v, w, .1), wmed(v, w, .9), len({u[2] for u in used})


GRID = np.exp(np.linspace(np.log(0.2), np.log(8), 41))


def pav(y):
    """Pool-adjacent-violators: the closest non-decreasing sequence to y (equal weights)."""
    b = [[v, 1] for v in y]; i = 0
    while i < len(b) - 1:
        if b[i][0] > b[i + 1][0]:
            n = b[i][1] + b[i + 1][1]; b[i] = [(b[i][0] * b[i][1] + b[i + 1][0] * b[i + 1][1]) / n, n]; del b[i + 1]; i = max(i - 1, 0)
        else:
            i += 1
    return [v for v, n in b for _ in range(n)]


def estimate(target, C, pool, key="pts", k=0.0, mono=False):
    """The portal's peak-temperature estimate. With mono=True the raw estimates on a fixed grid of 41 rates from
    0.2C to 8C are replaced by their closest non-decreasing sequence (isotonic regression), and the value
    at C is interpolated on log rate, with the 10-90 % range shifted by the same amount."""
    r = predict(target, C, pool, key, k)
    if r is None or not mono:
        return r
    raw = []
    for c in GRID:
        q = predict(target, c, pool, key, k); raw.append(np.nan if q is None else q[0])
    raw = np.array(raw); ok = ~np.isnan(raw)
    fC = float(np.interp(np.log(C), np.log(GRID[ok]), pav(list(raw[ok]))))
    sh = fC - r[0]
    return r[0] + sh, r[1] + sh, r[2] + sh, r[3]


def loso(key, k, mono=False):
    rows = []
    for s in S:
        pool = [x for x in S if x["id"] != s["id"]]
        pts = s["pts"] if key == "pts" else [[c, v] for c, v in s.get("ox", {}).get(key, []) if c]
        for p in pts:
            r = estimate(s, p[0], pool, key, k, mono)
            if r is None:
                continue
            base = [q[1] for x in pool if x["ct"] == s["ct"]
                    for q in (x["pts"] if key == "pts" else [[c, v] for c, v in x.get("ox", {}).get(key, []) if c])]
            rows.append(dict(out="Tmax" if key == "pts" else "dTmax", study=s["id"], ct=s["ct"], ev=s["ev"],
                             pev=(p[4] if key == "pts" else ""), C=p[0], obs=p[1], pred=r[0], lo=r[1], hi=r[2], n=r[3],
                             base=float(np.median(base)) if base else np.nan))
    return pd.DataFrame(rows)


# compare estimators by leave-one-study-out error on peak temperature and keep the best
CAND = {}
for k in (0.0, 0.5, 1.0, 1.5):
    for mono in (False, True):
        t = loso("pts", k, mono); CAND[(k, mono)] = float((t.pred - t.obs).abs().mean())
K, MONO = min(CAND, key=lambda x: (round(CAND[x], 1), x[0], not x[1]))  # ties within 0.05 K: no scaling
print("MAE by (scaling exponent, monotone):", {f"k={a},mono={b}": round(v, 2) for (a, b), v in CAND.items()}, "->", K, MONO)

# within-study check: how the temperature rise above inlet/ambient grows with rate for one design
EX = []
for s in S:
    by = {}
    for p in s["pts"]:
        tr = p[5] if p[5] is not None else 25.0
        by.setdefault(re.sub(r"\b\d+(\.\d+)?\s?C\b", "", p[2]).strip(), []).append((p[0], p[1] - tr))
    for v in by.values():
        v = [x for x in v if x[1] > 0.5]
        if len({c for c, _ in v}) >= 2:
            EX.append((s["id"], float(np.polyfit(np.log([x[0] for x in v]), np.log([x[1] for x in v]), 1)[0])))
EXd = pd.DataFrame(EX, columns=["study", "k"])

R = pd.concat([loso("pts", K, MONO), loso("dTmax", 0.0)], ignore_index=True)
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


out["estimator"] = dict(scaling_exponent=K, monotone=MONO, candidates={f"k={a},monotone={b}": round(v, 2) for (a, b), v in CAND.items()})
out["within_study_rate_exponent"] = dict(series=int(len(EXd)), studies=int(EXd.study.nunique()), median=round(float(EXd.k.median()), 2), q25=round(float(EXd.k.quantile(.25)), 2), q75=round(float(EXd.k.quantile(.75)), 2))
out["wang_check"] = [dict(T=45, reported=1707, predicted=round(cyc(45))),
                      dict(T=60, reported=754, predicted=round(cyc(60)))]
(HERE / "portal_validation_summary.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
