import json, sys, os, statistics, datetime as dt
S = sys.argv[1]
meta = json.load(open(f"{S}/data/meta.json"))
def load(secid):
    p = f"{S}/data/hist/{secid}.json"
    if not os.path.exists(p): return None
    rows = [(r[0], r[1]) for r in json.load(open(p)) if r[1] is not None]
    rows.sort()
    return rows if len(rows) >= 100 else None
D = lambda s: dt.date.fromisoformat(s)
def signals(rows, thr, confirm=False):
    out = []
    for i in range(20, len(rows)):
        peak = max(c for _, c in rows[i-20:i])
        if rows[i][1] <= (1 - thr) * peak:
            if confirm:
                j = min(i + 5, len(rows) - 1)
                if rows[j][1] > (1 - 0.8 * thr) * peak: continue
            out.append(i)
    return out
def collapse_idx(rows):
    for i, (d, c) in enumerate(rows):
        if c < 60:
            if i >= 20 and max(x for _, x in rows[max(0, i-120):i]) >= 85: return i
            return -1
    return None
res = {"dist": [], "ctrl": []}
excl = {"dist": 0, "ctrl": 0}
for g in ("dist", "ctrl"):
    for s in meta[g]:
        rows = load(s)
        if not rows: excl[g] += 1; continue
        ci = collapse_idx(rows)
        res[g].append((s, rows, ci))
col = [(s, r, ci) for s, r, ci in res["dist"] if ci not in (None, -1)]
pre = [1 for s, r, ci in res["dist"] if ci == -1]
nocol_d = [(s, r, ci) for s, r, ci in res["dist"] if ci is None]
ctrl = [(s, r, ci) for s, r, ci in res["ctrl"] if ci is None]
print(f"distressed sample {len(meta['dist'])}: usable {len(res['dist'])}, collapsed in window {len(col)}, already <60 before window or never healthy {len(pre)}, not <60 in window {len(nocol_d)}")
print(f"control sample {len(meta['ctrl'])}: usable {len(res['ctrl'])}, never <60 {len(ctrl)}, excluded/collapsed {len(res['ctrl'])-len(ctrl)}")
def lead_stats(label, thr, confirm):
    leads = []
    for s, rows, ci in col:
        cd = D(rows[ci][0])
        sig = [i for i in signals(rows[:ci], thr, confirm) if (cd - D(rows[i][0])).days <= 180]
        leads.append((cd - D(rows[sig[0]][0])).days if sig else None)
    got = [l for l in leads if l is not None]
    ge7 = [l for l in got if l >= 7]; ge30 = [l for l in got if l >= 30]
    q = statistics.quantiles(ge7, n=4) if len(ge7) >= 4 else None
    fa = 0; years = 0.0; first_sig_bonds = 0
    for s, rows, ci in ctrl:
        sig = signals(rows, thr, confirm)
        years += (D(rows[-1][0]) - D(rows[0][0])).days / 365
        if sig: first_sig_bonds += 1
    n = len(col); m = len(ctrl)
    print(f"[{label}] collapsed with signal >=7d before: {len(ge7)}/{n}; >=30d: {len(ge30)}/{n}; median lead (>=7d) {statistics.median(ge7) if ge7 else None}; quartiles {q}")
    print(f"      control: bonds with any signal in window {first_sig_bonds}/{m} ({100*first_sig_bonds/max(1,m):.0f}%), of ~{years:.0f} bond-years")
for label, thr, conf in (("drop>=10%", .10, False), ("drop>=15%", .15, False), ("drop>=20%", .20, False), ("drop>=15% confirmed 5d", .15, True)):
    lead_stats(label, thr, conf)
# MGKL check
