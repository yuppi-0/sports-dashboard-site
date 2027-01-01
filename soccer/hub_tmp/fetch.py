import json, re, time, requests
N = json.load(open("names.json", encoding="utf-8"))
UA = {"User-Agent": "SportsPlayerNotes/1.0 (hobby player guide; python-requests)"}
def query(params):
    for i in range(6):
        r = requests.get("https://en.wikipedia.org/w/api.php", headers=UA, timeout=60, params=params)
        if r.status_code == 200 and "query" in r.json(): return r.json()
        print("retry", r.status_code, r.text[:150]); time.sleep(30 * (i + 1))
    raise SystemExit("fetch failed")
out = {}
names = [n for n in N if "|" not in n]
for i in range(0, len(names), 50):
    chunk = names[i:i + 50]
    base = {"action": "query", "format": "json", "formatversion": 2, "prop": "langlinks|description", "lllang": "ja", "lllimit": "max", "redirects": 1, "titles": "|".join(chunk), "maxlag": 5}
    pages, back, cont = {}, {}, {}
    while True:
        j = query({**base, **cont})
        q = j["query"]
        for k in ("normalized", "redirects"):
            for x in q.get(k, []): back[x["to"]] = back.get(x["from"], x["from"])
        for pg in q["pages"]: pages.setdefault(pg["title"], {}).update(pg)
        if "continue" not in j: break
        cont = j["continue"]; time.sleep(1)
    for title, pg in pages.items():
        d = pg.get("description") or ""
        if not re.search(r"football|soccer|goalkeeper", d, re.I) or re.search("American football|Australian rules|gridiron|manager|coach", d): continue
        name = back.get(title, title)
        y = re.search(r"born (?:\d+ \w+ )?(\d{4})", d)
        if name not in N or (y and N[name] and abs(int(y[1]) - N[name]) > 1): continue
        ja = (pg.get("langlinks") or [{}])[0].get("title")
        out[name] = {"ja": ja, "jp": "Japanese" in d, "born": y and int(y[1])}
    time.sleep(2)
    if i % 500 == 0: print(i, len(out), flush=True)
json.dump(out, open("names_ja.json", "w", encoding="utf-8"), ensure_ascii=False)
print("found", len(out), "ja", sum(bool(v["ja"]) for v in out.values()))
