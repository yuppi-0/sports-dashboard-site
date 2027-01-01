import json, re, time, requests
N = json.load(open("names_ja.json", encoding="utf-8"))
UA = {"User-Agent": "SportsPlayerNotes/1.0 (hobby player guide; python-requests)"}
titles = sorted({v["ja"] for v in N.values() if v.get("ja")})
def query(params):
    for i in range(6):
        r = requests.get("https://ja.wikipedia.org/w/api.php", headers=UA, timeout=60, params=params)
        if r.status_code == 200 and "query" in r.json(): return r.json()
        print("retry", r.status_code, r.text[:150], flush=True); time.sleep(30 * (i + 1))
    raise SystemExit("fetch failed")
out = {}
for i in range(0, len(titles), 20):
    chunk = titles[i:i + 20]
    base = {"action": "query", "format": "json", "formatversion": 2, "prop": "extracts", "exintro": 1, "explaintext": 1, "exlimit": 20, "redirects": 1, "titles": "|".join(chunk), "maxlag": 5}
    back, cont = {}, {}
    while True:
        j = query({**base, **cont}); q = j["query"]
        for k in ("normalized", "redirects"):
            for x in q.get(k, []): back[x["to"]] = back.get(x["from"], x["from"])
        for pg in q["pages"]:
            if pg.get("extract"): out[back.get(pg["title"], pg["title"])] = pg["extract"][:300]
        if "continue" not in j: break
        cont = j["continue"]; time.sleep(1)
    time.sleep(2)
    if i % 400 == 0: print(i, len(out), flush=True)
json.dump(out, open("leads.json", "w", encoding="utf-8"), ensure_ascii=False)
print("found", len(out), "of", len(titles))
