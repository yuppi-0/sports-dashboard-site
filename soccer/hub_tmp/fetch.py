import gzip, json, re, time, requests, mwparserfromhell
UA = {"User-Agent": "SportsPlayerNotes/1.0 (hobby player guide; python-requests)"}
titles = json.load(open("titles.json", encoding="utf-8"))
def query(params):
    for i in range(7):
        r = requests.get("https://ja.wikipedia.org/w/api.php", headers=UA, timeout=90, params=params)
        if r.status_code == 200 and "query" in r.json(): return r.json()
        print("retry", r.status_code, r.text[:150], flush=True); time.sleep(30 * (i + 1))
    raise SystemExit("fetch failed")
def plain(s):
    s = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", s, flags=re.S | re.I)
    s = re.sub(r"\{\{(?:仮リンク|[Ii]ll2|ill)\|([^|{}]*)[^{}]*\}\}", r"\1", s)
    s = re.sub(r"\{\|.*?\n\|\}", "", s, flags=re.S)
    s = re.sub(r"\[\[(?:ファイル|File|画像|Category|カテゴリ):(?:[^\[\]]|\[\[[^\]]*\]\])*\]\]", "", s, flags=re.I)
    return mwparserfromhell.parse(s).strip_code(normalize=True, collapse=True).strip()
def extract(w):
    code = mwparserfromhell.parse(w)
    info = {}
    for t in code.filter_templates(recursive=False):
        name = str(t.name).strip()
        if "サッカー選手" in name or "Infobox" in name and t.has("クラブ1"):
            for p in t.params:
                v = plain(str(p.value))
                if not v and "生年月日" in str(p.name): v = re.sub(r"\s+", "", str(p.value))[:80]
                if v: info[str(p.name).strip()] = v[:120]
            break
    secs, total = [], 0
    parts = re.split(r"^(={2,4}[^=\n].*?={2,4})\s*$", w, flags=re.M)
    lead = plain(parts[0])[:700]
    path = []
    for head, body in zip(parts[1::2], parts[2::2]):
        level = len(head) - len(head.lstrip("="))
        path = path[:level - 2] + [plain(head.strip("= "))]
        top = path[0] if path else ""
        if re.search("脚注|出典|関連項目|外部リンク|個人成績|クラブ成績|代表成績|試合数|参考文献", " ".join(path)): continue
        text = plain(body)
        if not text: continue
        limit = 2500 if re.search("人物|エピソード|プレースタイル|特徴|タイトル|表彰|記録", " ".join(path)) else 1800
        secs.append(["/".join(path), text[:limit]]); total += len(text[:limit])
        if total > 12000: break
    return {"info": info, "lead": lead, "sections": secs}
out = {}
for i in range(0, len(titles), 20):
    chunk = titles[i:i + 20]
    base = {"action": "query", "format": "json", "formatversion": 2, "prop": "revisions", "rvprop": "content", "rvslots": "main", "redirects": 1, "titles": "|".join(chunk), "maxlag": 5}
    back, cont = {}, {}
    while True:
        j = query({**base, **cont}); q = j["query"]
        for k in ("normalized", "redirects"):
            for x in q.get(k, []): back[x["to"]] = back.get(x["from"], x["from"])
        for pg in q["pages"]:
            if pg.get("revisions"):
                try:
                    out[back.get(pg["title"], pg["title"])] = {"title": pg["title"], **extract(pg["revisions"][0]["slots"]["main"]["content"])}
                except Exception as e:
                    print("parse error", pg["title"], repr(e)[:100])
        if "continue" not in j: break
        cont = j["continue"]; time.sleep(1.5)
    time.sleep(3)
    if i % 200 == 0: print(i, len(out), flush=True)
    with gzip.open("articles.json.gz", "wt", encoding="utf-8") as f: json.dump(out, f, ensure_ascii=False)
print("found", len(out), "of", len(titles))
