import json, sys, os, statistics, datetime as dt
S = sys.argv[1]
H = f"{S}/data/hist3"                       # те же 300 случайных бумаг, цены закрытия без купонов
D = lambda s: dt.date.fromisoformat(s)
DEP = 0.16                                   # допущение: депозит 16% годовых, простой процент

def collapse_idx(rows):
    for i, r in enumerate(rows):
        if r[1] < 60:
            return i if i >= 20 and max(x[1] for x in rows[max(0, i-120):i]) >= 85 else -1
    return None

def simulate(rows, coup):
    """Стоимость 1 бумаги номиналом 100. coup: условный купон, годовых от номинала, пока цена >= 60."""
    ci = collapse_idx(rows)
    n = len(rows); s = 20; end = n - 1
    cash = [0.0] * n
    for i in range(1, n):
        dd = (D(rows[i][0]) - D(rows[i-1][0])).days
        cash[i] = cash[i-1] + (100 * coup * dd / 365 if rows[i-1][1] >= 60 else 0.0)
    cost = rows[s][1]
    days = (D(rows[end][0]) - D(rows[s][0])).days
    dep = lambda amt, i: amt * (1 + DEP * (D(rows[end][0]) - D(rows[i][0])).days / 365)
    hold = (rows[end][1] + cash[end] - cash[s]) / cost - 1
    res = {"hold": hold, "dep": DEP * days / 365, "days": days, "collapsed": ci is not None}
    for name, thr, frac in (("a50", .15, .5), ("b100", .25, 1.0)):
        sig = None
        for t in range(s + 1, end):
            peak = max(r[1] for r in rows[t-20:t])
            if rows[t][1] <= (1 - thr) * peak and (ci is None or t < ci + 1):
                sig = t; break
        if sig is None:
            res[name] = hold; res[name + "_sig"] = False; continue
        x = min(sig + 1, end)                         # исполнение на следующей торговой сессии
        total = (cash[x] - cash[s]) + dep(frac * rows[x][1], x) + (1 - frac) * (rows[end][1] + cash[end] - cash[x])
        res[name] = total / cost - 1; res[name + "_sig"] = True
    return res

import random
lst = json.load(open(f"{S}/data/list.json", encoding="utf-8"))
corp = {x["secid"]: x for x in lst if x["isin"] and x["isin"].startswith("RU000A")}
random.seed(7)
sample = random.sample(sorted(corp), 300)                  # ровно та же выборка, что в baserate.py
files = [f"{s}.json" for s in sample if os.path.exists(f"{H}/{s}.json")]
usable = []
for f in files:
    rows = [(r[0], r[1]) for r in json.load(open(f"{H}/{f}"))]
    if len(rows) >= 100 and collapse_idx(rows) != -1: usable.append(rows)
print(f"выборка {len(files)}, пригодных {len(usable)}, обвалилось {sum(collapse_idx(r) is not None for r in usable)}")
pc = lambda v: f"{100*v:+.0f}%"
for coup in (0.0, 0.16):
    R = [simulate(r, coup) for r in usable]
    col = [r for r in R if r["collapsed"]]; ok = [r for r in R if not r["collapsed"]]
    print(f"\n=== купон: {'не учитываем (только цена)' if coup == 0 else 'условный 16% годовых, пока цена ≥60'}; депозит {DEP*100:.0f}% ===")
    for label, g in (("обвалились", col), ("не обвалились", ok), ("все", R)):
        m = lambda k: statistics.mean(r[k] for r in g)
        md = lambda k: statistics.median(r[k] for r in g)
        print(f"{label} (n={len(g)}, срок ср. {statistics.mean(r['days'] for r in g):.0f} дн.): держать ср {pc(m('hold'))} мед {pc(md('hold'))} | "
              f"50% при ≥15%: ср {pc(m('a50'))} мед {pc(md('a50'))} (сигнал у {sum(r['a50_sig'] for r in g)}) | "
              f"100% при ≥25%: ср {pc(m('b100'))} мед {pc(md('b100'))} (сигнал у {sum(r['b100_sig'] for r in g)}) | депозит ср {pc(m('dep'))}")
    for name, lab in (("a50", "50% при ≥15%"), ("b100", "100% при ≥25%")):
        b = sum(r[name] > r["hold"] + 0.005 for r in R); w = sum(r[name] < r["hold"] - 0.005 for r in R)
        bc = sum(r[name] > r["hold"] + 0.005 for r in col); wo = sum(r[name] < r["hold"] - 0.005 for r in ok)
        print(f"  {lab}: лучше «держать» у {b} (из них обвалившихся {bc} из {len(col)}), хуже у {w} (из них у не обвалившихся {wo} из {len(ok)})")
