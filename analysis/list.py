import json, sys, urllib.request, time
out = sys.argv[1]
base = "https://iss.moex.com/iss/engines/stock/markets/bonds/securities.json"
cols_s = "SECID,SHORTNAME,BOARDID,ISIN,PREVPRICE,FACEVALUE,MATDATE,LISTLEVEL"
cols_m = "SECID,BOARDID,LAST,YIELD,VALTODAY"
rows, start = {}, 0
while True:
    url = f"{base}?iss.meta=off&iss.only=securities,marketdata&securities.columns={cols_s}&marketdata.columns={cols_m}&start={start}"
    d = json.load(urllib.request.urlopen(url, timeout=40))
    sec = d["securities"]["data"]
    md = {(r[0], r[1]): r for r in d["marketdata"]["data"]}
    if not sec: break
    for r in sec:
        m = md.get((r[0], r[2]))
        rows[(r[0], r[2])] = dict(secid=r[0], name=r[1], board=r[2], isin=r[3], prev=r[4], face=r[5], mat=r[6], level=r[7],
                                  last=m[2] if m else None, ytm=m[3] if m else None, val=m[4] if m else None)
    start += len(sec)
    time.sleep(0.2)
    if start > 20000: break
json.dump(list(rows.values()), open(out, "w", encoding="utf-8"), ensure_ascii=False)
print("rows", len(rows), "pages end at", start)
