import json, sys, os
S = sys.argv[1]
H = f"{S}/data/hist"
EV = [  # эмитент, дата первого техдефолта (вторичные источники), серии (secid)
    ("МГКЛ", "2026-10-30", ["RU000A104XJ9","RU000A105PJ2","RU000A106FW4","RU000A106MV2","RU000A107UB5","RU000A108ZU2","RU000A10ATC4","RU000A10C6U6","RU000A10CHX1"]),
    ("КЛВЗ", "2026-11-19", ["RU000A10AZG2","RU000A10AZF4"]),
    ("Урожай БО-04", "2026-11-12", ["RU000A108FE8"]),
    ("СибСульфур 1P2", "2026-11-11", ["RU000A10DDT6"]),
    ("СибСульфур 1P1", "2026-11-12", ["RU000A1098T4"]),
    ("Л-Старт", "2026-08-29", ["RU000A10CLZ8","RU000A10DLY9","RU000A10ES24","RU000A10F7K2"]),
    ("Идель Нефтемаш", "2026-09-28", ["RU000A10EYT0"]),
]
def load(s):
    p = f"{H}/{s}.json"
    return [(r[0], r[1], r[2] or 0) for r in json.load(open(p))] if os.path.exists(p) else []
out = []
for name, ev, series in EV:
    best = None
    for s in series:
        rows = load(s)
        i0 = next((i for i, r in enumerate(rows) if r[0] >= ev), None)
        if i0 is None or i0 < 21: continue
        vol = sum(r[2] for r in rows[max(0, i0-10):i0+10])
        if best is None or vol > best[0]: best = (vol, s, rows, i0)
    if not best: out.append((name, ev, None)); continue
    vol, s, rows, i0 = best
    p0 = rows[i0-1][1]; peak = max(r[1] for r in rows[i0-21:i0-1])
    res = {"series": s, "p0": p0, "pre_drop": 100*(p0/peak-1), "n_after": len(rows)-i0}
    for k in (1, 5, 30):
        j = i0 + k - 1
        res[k] = 100*(rows[j][1]/p0-1) if j < len(rows) else None
    w = [r[1] for r in rows[i0:i0+30]]
    res["min30"] = 100*(min(w)/p0-1) if w else None
    res["last"] = 100*(rows[-1][1]/p0-1)
    out.append((name, ev, res))
print("эмитент | дата | серия | цена до события | падение до события от макс. 20 дн. | +1 | +5 | +30 торг. дн. | мин. за 30 | торг. дней после данных")
for name, ev, r in out:
    if r is None: print(name, ev, "нет данных"); continue
    f = lambda x: "нет данных" if x is None else f"{x:+.1f}%"
    print(f"{name} | {ev} | {r['series']} | {r['p0']:.1f} | {r['pre_drop']:+.1f}% | {f(r[1])} | {f(r[5])} | {f(r[30])} | {f(r['min30'])} | {r['n_after']}")
