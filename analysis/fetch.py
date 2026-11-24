import json, sys, os, random, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
S = sys.argv[1]
lst = json.load(open(f"{S}/data/list.json", encoding="utf-8"))
corp = [x for x in lst if x["isin"] and x["isin"].startswith("RU000A")]
dist = [x for x in corp if x["prev"] and x["prev"] < 40]
hy = [x for x in corp if x["prev"] and 90 <= x["prev"] <= 110 and x["ytm"] and x["ytm"] > 18]
random.seed(42)
ctrl = random.sample(hy, 150)
meta = {"dist": [x["secid"] for x in dist], "ctrl": [x["secid"] for x in ctrl]}
json.dump(meta, open(f"{S}/data/meta.json", "w"))
boards = {x["secid"]: x["board"] for x in dist + ctrl}
def get(secid):
    path = f"{S}/data/hist/{secid}.json"
    if os.path.exists(path): return
    rows, start = [], 0
    while True:
        url = (f"https://iss.moex.com/iss/history/engines/stock/markets/bonds/boards/{boards[secid]}/securities/{secid}.json"
               f"?iss.meta=off&iss.only=history&history.columns=TRADEDATE,CLOSE,VOLUME&from=2025-06-01&till=2026-11-21&limit=100&start={start}")
        for attempt in range(3):
            try:
                d = json.load(urllib.request.urlopen(url, timeout=40)); break
            except Exception:
                time.sleep(1.5)
        else:
            return
        data = d["history"]["data"]
        if not data: break
        rows += data; start += len(data)
        if len(data) < 100: break
    json.dump(rows, open(path, "w"))
with ThreadPoolExecutor(4) as ex:
    list(ex.map(get, list(boards)))
print("done", len(os.listdir(f"{S}/data/hist")))
