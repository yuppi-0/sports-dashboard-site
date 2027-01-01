import gzip, json, re, time, requests
UA = {"User-Agent": "SportsPlayerNotes/1.0 (hobby player guide; python-requests)"}
titles = json.load(open("titles.json", encoding="utf-8"))
def query(params):
    for i in range(7):
        r = requests.get("https://ja.wikipedia.org/w/api.php", headers=UA, timeout=90, params=params)
        if r.status_code == 200 and "query" in r.json(): return r.json()
        print("retry", r.status_code, r.text[:150], flush=True); time.sleep(30 * (i + 1))
    raise SystemExit("fetch failed")
def extract(w):
    w = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", w, flags=re.S | re.I)
    tables = [t for t in re.findall(r"^\{\|.*?^\|\}", w, flags=re.S | re.M) if re.search("出場|試合|Apps", t) and re.search(r"(19|20)\d\d", t)]
    awards = []
    parts = re.split(r"^(={2,5}[^=\n].*?={2,5})\s*$", w, flags=re.M)
    level0 = 0
    for head, body in zip(parts[1::2], parts[2::2]):
        level = len(head) - len(head.lstrip("="))
        if level0 and level <= level0: level0 = 0
        if re.search("タイトル|表彰|受賞|個人", head) and not re.search("成績", head): level0 = level0 or level
        if level0: awards.append(head + "\n" + body[:4000])
    stats, lv = [], 0
    for head, body in zip(parts[1::2], parts[2::2]):
        level = len(head) - len(head.lstrip("="))
        if lv and level <= lv: lv = 0
        if re.search("成績", head) and not re.search("代表", head): lv = lv or level
        if lv: stats.append(head + "\n" + body)
    return {"tables": [t[:20000] for t in tables[:6]], "awards": "\n".join(awards)[:8000], "stats": "\n".join(stats)[:24000]}
out = {}
for i in range(0, len(titles), 20):
    base = {"action": "query", "format": "json", "formatversion": 2, "prop": "revisions", "rvprop": "content", "rvslots": "main", "redirects": 1, "titles": "|".join(titles[i:i + 20]), "maxlag": 5}
    cont = {}
    while True:
        j = query({**base, **cont})
        for pg in j["query"]["pages"]:
            if pg.get("revisions"): out[pg["title"]] = extract(pg["revisions"][0]["slots"]["main"]["content"])
        if "continue" not in j: break
        cont = j["continue"]; time.sleep(1.5)
    time.sleep(3)
    if i % 400 == 0: print(i, len(out), flush=True)
    with gzip.open("stats.json.gz", "wt", encoding="utf-8") as f: json.dump(out, f, ensure_ascii=False)
print("found", len(out), "of", len(titles))
